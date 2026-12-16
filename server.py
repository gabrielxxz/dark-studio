"""
Dark Studio - servidor web (FastAPI).
Execute:  uvicorn server:app --host 127.0.0.1 --port 8000
"""
import base64
import json
import os
import secrets
import shutil
import threading
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import dark_studio as ds
import seo

HOME = Path(os.environ.get("DARK_STUDIO_HOME", "projetos")).resolve()
HOME.mkdir(parents=True, exist_ok=True)
ACCESS_PASSWORD = os.environ.get("ACCESS_PASSWORD", "")
ICON_SVG = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">'
            '<rect width="512" height="512" rx="96" fill="#0b0b0f"/>'
            '<rect x="60" y="60" width="40" height="392" fill="#c0392b"/>'
            '<text x="270" y="310" font-family="Arial, sans-serif" font-weight="bold" font-size="190" '
            'text-anchor="middle" fill="#ececf1">DS</text></svg>')

LOCK = threading.RLock()  # reentrante: write_meta chama read_meta
JOBS: dict = {}   # project_id -> threading.Event (sinal de cancelamento)
GATES: dict = {}  # project_id -> threading.Event (aprovação no modo manual)

app = FastAPI(title="Dark Studio")


@app.middleware("http")
async def require_password(request: Request, call_next):
    """Senha única (variável ACCESS_PASSWORD). O Chrome pede usuário e senha uma vez."""
    if ACCESS_PASSWORD:
        auth = request.headers.get("authorization", "")
        ok = False
        if auth.startswith("Basic "):
            try:
                _, _, pw = base64.b64decode(auth[6:]).decode("utf-8").partition(":")
                ok = secrets.compare_digest(pw.encode(), ACCESS_PASSWORD.encode())
            except Exception:
                ok = False
        if not ok:
            return Response("Senha necessária", status_code=401,
                            headers={"WWW-Authenticate": 'Basic realm="Dark Studio"'})
    return await call_next(request)


class NewProject(BaseModel):
    title: str = Field(min_length=2, max_length=120)
    niche: str
    format: str = "16:9"
    speed: float = Field(1.0, ge=0.5, le=2.0)
    lang: str = "pt"
    mode: str = "automatico"
    music_volume: float = Field(0.15, ge=0.0, le=0.6)
    images: str = "banco"


class Roteiro(BaseModel):
    sections: list[dict]


class SeoUpdate(BaseModel):
    title: str = Field(min_length=2, max_length=100)
    description: str = Field(max_length=5000)
    tags: list[str] = Field(max_length=30)
    thumb_text: str = Field(min_length=1, max_length=60)


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def project_dir(pid: str) -> Path:
    if not pid.isalnum():
        raise HTTPException(404, "Projeto não encontrado")
    p = HOME / pid
    if not (p / "project.json").exists():
        raise HTTPException(404, "Projeto não encontrado")
    return p


def read_meta(p: Path) -> dict:
    with LOCK:
        return json.loads((p / "project.json").read_text(encoding="utf-8"))


def save_meta(p: Path, meta: dict):
    """Escrita atômica: nunca deixa um project.json pela metade."""
    tmp = p / "project.json.tmp"
    tmp.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, p / "project.json")


def write_meta(p: Path, **fields) -> dict:
    with LOCK:
        meta = read_meta(p)
        meta.update(fields, updated=now())
        save_meta(p, meta)
        return meta


def make_gate(pid: str, p: Path, cancel: threading.Event):
    """Pausa a produção até o usuário aprovar (ou cancelar)."""
    def gate(stage, pct, msg):
        ev = threading.Event()
        with LOCK:
            GATES[pid] = ev
        write_meta(p, status="aguardando", stage=stage, progress=pct, message=msg)
        try:
            while not ev.wait(0.5):
                if cancel.is_set():
                    raise ds.Cancelled()
        finally:
            with LOCK:
                GATES.pop(pid, None)
        write_meta(p, status="running", stage=None, message="Continuando produção")
    return gate


def worker(pid: str, p: Path, cancel: threading.Event):
    def progress(pct, msg):
        write_meta(p, status="running", progress=pct, message=msg, stage=None)

    try:
        meta = read_meta(p)
        gate = make_gate(pid, p, cancel) if meta.get("mode") == "manual" else None
        final, total = ds.run_pipeline(meta["title"], meta["niche"], meta["format"],
                                       meta["speed"], meta["lang"], p, progress, cancel, gate=gate,
                                       music_volume=meta.get("music_volume", 0.15),
                                       images=meta.get("images", "gerado"))
        write_meta(p, status="done", progress=100, message="Concluído",
                   video=final.name, duration=round(total, 1), error=None)
    except ds.Cancelled:
        write_meta(p, status="cancelled", message="Cancelado pelo usuário")
    except Exception as e:  # erro é salvo para o usuário ver e tentar de novo
        write_meta(p, status="error", message="Erro na produção", error=str(e)[-800:])
    finally:
        with LOCK:
            JOBS.pop(pid, None)


def start_job(pid: str, p: Path):
    cancel = threading.Event()
    with LOCK:
        JOBS[pid] = cancel
    write_meta(p, status="queued", progress=0, message="Na fila", error=None)
    threading.Thread(target=worker, args=(pid, p, cancel), daemon=True).start()


@app.on_event("startup")
def recover_interrupted():
    """Projetos que estavam rodando quando o servidor parou viram 'interrompido'."""
    for p in HOME.iterdir():
        if (p / "project.json").exists():
            meta = read_meta(p)
            if meta["status"] in ("queued", "running", "aguardando") and meta["id"] not in JOBS:
                write_meta(p, status="interrupted", message="Interrompido (servidor reiniciado)")


@app.get("/api/niches")
def niches():
    return [{"key": k, "label": v} for k, v in ds.NICHES.items()]


@app.get("/api/projects")
def list_projects():
    items = []
    for p in HOME.iterdir():
        if (p / "project.json").exists():
            items.append(read_meta(p))
    items.sort(key=lambda m: m["created"], reverse=True)
    return items


@app.post("/api/projects", status_code=201)
def create_project(body: NewProject):
    if body.niche not in ds.NICHES:
        raise HTTPException(422, "Nicho inválido")
    if body.format not in ("16:9", "9:16"):
        raise HTTPException(422, "Formato inválido")
    if body.images not in ("banco", "gerado"):
        raise HTTPException(422, "Tipo de imagem inválido")
    if body.mode not in ("automatico", "manual"):
        raise HTTPException(422, "Modo inválido")
    pid = uuid.uuid4().hex[:10]
    p = HOME / pid
    p.mkdir()
    meta = {"id": pid, "title": body.title.strip(), "niche": body.niche,
            "niche_label": ds.NICHES[body.niche], "format": body.format,
            "speed": body.speed, "lang": body.lang, "mode": body.mode, "stage": None,
            "music_volume": body.music_volume, "images": body.images,
            "created": now(), "updated": now()}
    save_meta(p, meta)
    start_job(pid, p)
    return read_meta(p)


@app.get("/api/projects/{pid}")
def get_project(pid: str):
    p = project_dir(pid)
    meta = read_meta(p)
    roteiro = p / "roteiro.json"
    meta["sections"] = json.loads(roteiro.read_text(encoding="utf-8"))["sections"] if roteiro.exists() else []
    cred = p / "creditos.json"
    meta["credits"] = json.loads(cred.read_text(encoding="utf-8")) if cred.exists() else []
    meta["files"] = sorted(f.name for f in p.iterdir() if f.is_file() and f.suffix in (".mp3", ".srt", ".mp4", ".png"))
    return meta


@app.post("/api/projects/{pid}/cancel")
def cancel_project(pid: str):
    p = project_dir(pid)
    with LOCK:
        ev = JOBS.get(pid)
    if ev is None:
        raise HTTPException(409, "Não há produção em andamento")
    ev.set()
    write_meta(p, message="Cancelando...")
    return {"ok": True}


@app.post("/api/projects/{pid}/retry")
def retry_project(pid: str):
    p = project_dir(pid)
    meta = read_meta(p)
    if meta["status"] not in ("error", "cancelled", "interrupted"):
        raise HTTPException(409, "Este projeto não pode ser reiniciado")
    with LOCK:
        busy = pid in JOBS
    if busy:
        raise HTTPException(409, "Produção já em andamento")
    start_job(pid, p)
    return read_meta(p)


@app.post("/api/projects/{pid}/approve")
def approve_stage(pid: str):
    p = project_dir(pid)
    with LOCK:
        ev = GATES.get(pid)
    if ev is None:
        raise HTTPException(409, "Nada aguardando aprovação")
    ev.set()
    return {"ok": True}


@app.put("/api/projects/{pid}/roteiro")
def save_roteiro(pid: str, body: Roteiro):
    p = project_dir(pid)
    meta = read_meta(p)
    if meta["status"] != "aguardando" or meta.get("stage") != "roteiro":
        raise HTTPException(409, "O roteiro só pode ser editado durante a revisão")
    secs = []
    for s in body.sections:
        title, text = str(s.get("title", "")).strip(), str(s.get("text", "")).strip()
        if not title or not text:
            raise HTTPException(422, "Títulos e textos não podem ficar vazios")
        if len(text) > 1500:
            raise HTTPException(422, "Cada seção deve ter no máximo 1500 caracteres")
        secs.append((title[:80], text))
    if not 1 <= len(secs) <= 15:
        raise HTTPException(422, "O roteiro precisa ter de 1 a 15 seções")
    data = json.loads((p / "roteiro.json").read_text(encoding="utf-8"))
    data["sections"] = secs
    (p / "roteiro.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "sections": len(secs)}


@app.get("/api/projects/{pid}/seo")
def get_seo(pid: str):
    p = project_dir(pid)
    if not (p / "seo.json").exists():
        raise HTTPException(409, "SEO disponível quando o vídeo estiver pronto")
    return seo.load(p)


@app.put("/api/projects/{pid}/seo")
def put_seo(pid: str, body: SeoUpdate):
    p = project_dir(pid)
    if read_meta(p)["status"] != "done":
        raise HTTPException(409, "SEO disponível quando o vídeo estiver pronto")
    data = seo.load(p)
    data.update(title=body.title.strip(), description=body.description,
                tags=[t.strip()[:40] for t in body.tags if t.strip()],
                thumb_text=body.thumb_text.strip())
    seo.save(p, data)
    seo.make_thumbnail(data["thumb_text"], p / "thumbnail.png")
    return data


@app.delete("/api/projects/{pid}")
def delete_project(pid: str):
    p = project_dir(pid)
    with LOCK:
        if pid in JOBS:
            raise HTTPException(409, "Cancele a produção antes de excluir")
    shutil.rmtree(p)
    return {"ok": True}


@app.get("/api/stats")
def stats():
    projects = list_projects()
    count = lambda s: sum(1 for m in projects if m["status"] == s)
    return {"total": len(projects), "done": count("done"),
            "running": count("running") + count("queued") + count("aguardando"),
            "errors": count("error") + count("interrupted") + count("cancelled")}


@app.get("/api/config")
def config():
    ollama_url = os.environ.get("OLLAMA_URL", "http://localhost:11434")
    ollama_online = False
    try:
        urllib.request.urlopen(ollama_url + "/api/tags", timeout=1)
        ollama_online = True
    except Exception:
        pass
    try:
        import gtts  # noqa: F401
        gtts_ok = True
    except ImportError:
        gtts_ok = False
    return {"ffmpeg": shutil.which("ffmpeg") is not None,
            "ffprobe": shutil.which("ffprobe") is not None,
            "gtts": gtts_ok,
            "ollama_model": os.environ.get("OLLAMA_MODEL"),
            "llm": bool(os.environ.get("LLM_BASE_URL") and os.environ.get("LLM_API_KEY")),
            "ollama_online": ollama_online,
            "home": str(HOME)}


# Arquivos gerados (vídeo, áudio, legendas) ficam disponíveis em /media
app.mount("/media", StaticFiles(directory=HOME), name="media")
@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "index.html")


@app.get("/icon.svg")
def icon():
    return Response(ICON_SVG, media_type="image/svg+xml")


@app.get("/manifest.webmanifest")
def manifest():
    data = {"name": "Dark Studio", "short_name": "Dark Studio", "start_url": "/",
            "display": "standalone", "background_color": "#0b0b0f", "theme_color": "#0b0b0f",
            "icons": [{"src": "/icon.svg", "sizes": "any", "type": "image/svg+xml"}]}
    return Response(json.dumps(data), media_type="application/manifest+json")
