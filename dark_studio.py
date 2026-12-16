#!/usr/bin/env python3
"""
Dark Studio - pipeline open source para vídeos dark:
roteiro -> narração -> imagens -> legendas -> MP4.

Requisitos:
  - Python 3.9+
  - FFmpeg com libass (para legendas embutidas)
  - pip install gTTS Pillow
Opcional (roteiro com IA local):
  - Ollama rodando localmente: OLLAMA_MODEL=llama3.2 python dark_studio.py ...
"""
import argparse
import json
import os
import subprocess
import textwrap
import urllib.request
from pathlib import Path

import seo
import stock

from PIL import Image, ImageDraw, ImageFont

NICHES = {
    "terror": "Terror e histórias assustadoras",
    "misterio": "Mistérios e acontecimentos inexplicáveis",
    "curiosidades": "Curiosidades",
    "crimes": "Crimes e investigações históricas",
    "historias-reais": "Histórias reais",
    "documentarios": "Documentários",
    "historia": "História e acontecimentos antigos",
    "ciencia": "Ciência e tecnologia",
    "espaco": "Espaço e universo",
    "fatos": "Fatos interessantes",
}

FONT_CANDIDATES = [
    "DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
]


TRANSITION = 0.6  # segundos de transição (fade pelo preto) entre cenas


def log(step, msg):
    print(f"[{step}] {msg}", flush=True)


def run(cmd, cwd=None):
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd)
    if r.returncode != 0:
        raise RuntimeError(f"{cmd[0]} falhou: {r.stderr[-500:]}")
    return r.stdout


def duration(path):
    out = run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
               "-of", "default=nw=1:nk=1", str(path)])
    return float(out.strip())


def font(size):
    for f in FONT_CANDIDATES:
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            pass
    return ImageFont.load_default()


# ---------- 1. Roteiro ----------

def offline_script(topic, niche):
    """Roteiro-base sem IA. Substitua pelo Ollama para textos reais."""
    return [
        ("Gancho", f"Existe algo sobre {topic} que quase ninguém conta. Fique até o final."),
        ("Contexto", f"Para entender {topic}, precisamos voltar ao começo e observar o cenário em que tudo começou."),
        ("Os fatos", "Os registros disponíveis mostram sinais que, isoladamente, parecem pequenos. Juntos, levantam perguntas difíceis."),
        ("A virada", "Foi nesse ponto que a história tomou um rumo que ninguém esperava."),
        ("Conclusão", "Até hoje parte dessa história continua sem resposta definitiva. E você, o que acha que aconteceu?"),
    ]


def script_prompt(topic, niche):
    return (
        f"Escreva um roteiro em português para um vídeo dark de YouTube sobre: {topic}. "
        f"Nicho: {niche}. Use apenas fatos verificáveis e marque lendas como lendas. "
        "Responda SOMENTE em JSON no formato {\"sections\": [{\"title\": \"...\", \"text\": \"...\"}]} "
        "com 5 seções: gancho, contexto, fatos, virada, conclusão. "
        "Cada texto deve ter de 3 a 5 frases."
    )


def parse_sections(data):
    if isinstance(data, dict):
        data = next(iter(data.values()))
    sections = [(s["title"], s["text"]) for s in data]
    if not sections:
        raise ValueError("roteiro vazio")
    return sections


def ollama_script(topic, niche):
    """Ollama local (só para quem roda o projeto no próprio computador)."""
    body = json.dumps({"model": os.environ["OLLAMA_MODEL"], "prompt": script_prompt(topic, niche),
                       "stream": False, "format": "json"}).encode()
    req = urllib.request.Request(os.environ.get("OLLAMA_URL", "http://localhost:11434") + "/api/generate",
                                 data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        return parse_sections(json.loads(json.loads(r.read())["response"]))


def llm_script(topic, niche):
    """API na nuvem compatível com OpenAI (ex.: Groq, que tem plano gratuito). Funciona no celular."""
    body = json.dumps({"model": os.environ.get("LLM_MODEL", "llama-3.1-8b-instant"),
                       "messages": [{"role": "user", "content": script_prompt(topic, niche)}],
                       "response_format": {"type": "json_object"}}).encode()
    req = urllib.request.Request(
        os.environ["LLM_BASE_URL"].rstrip("/") + "/chat/completions", data=body,
        headers={"Content-Type": "application/json",
                 "Authorization": "Bearer " + os.environ["LLM_API_KEY"]})
    with urllib.request.urlopen(req, timeout=120) as r:
        content = json.loads(r.read())["choices"][0]["message"]["content"]
    return parse_sections(json.loads(content))


def build_script(topic, niche):
    try:
        if os.environ.get("LLM_BASE_URL") and os.environ.get("LLM_API_KEY"):
            return llm_script(topic, niche)
        if os.environ.get("OLLAMA_MODEL"):
            return ollama_script(topic, niche)
    except Exception as e:
        log("aviso", f"IA indisponível ({e}). Usando roteiro-base.")
    return offline_script(topic, niche)


# ---------- 2. Narração ----------

def narrate(sections, out_dir, lang, speed):
    from gtts import gTTS  # gratuito, usa o serviço público do Google TTS
    files = []
    for i, (_, text) in enumerate(sections):
        raw = out_dir / f"voz_{i:02d}.mp3"
        gTTS(text, lang=lang).save(str(raw))
        if abs(speed - 1.0) > 1e-3:
            fast = out_dir / f"voz_{i:02d}_x{speed}.mp3"
            run(["ffmpeg", "-y", "-v", "error", "-i", str(raw),
                 "-filter:a", f"atempo={speed}", str(fast)])
            raw = fast
        files.append(raw)
    return files


def join_audio(files, out):
    lst = out.parent / "audio_list.txt"
    lst.write_text("".join(f"file '{f.name}'\n" for f in files), encoding="utf-8")
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst.name,
         "-c:a", "libmp3lame", "-q:a", "2", out.name], cwd=out.parent)


# ---------- 3. Imagens e cenas ----------

def make_image(title, idx, w, h, path):
    img = Image.new("RGB", (w, h), (8, 8, 12))
    d = ImageDraw.Draw(img)
    for y in range(h):  # gradiente escuro vertical
        v = int(22 * (1 - y / h)) + 4
        d.line([(0, y), (w, y)], fill=(v, v // 3, v // 3 + 4))
    big = font(max(28, h // 11))
    small = font(max(18, h // 30))
    d.text((w * 0.08, h * 0.10), f"{idx:02d}", font=small, fill=(170, 40, 40))
    y = h * 0.40
    for line in textwrap.wrap(title.upper(), 18 if w < h else 24):
        d.text((w * 0.08, y), line, font=big, fill=(232, 232, 232))
        y += big.size * 1.25
    img.save(path)


def make_clip(img, audio, out, w, h, dur, fade_in=0.0, fade_out=0.0):
    """Cena com zoom lento (Ken Burns), sincronizada com a narração e com fades de entrada/saída."""
    frames = int(dur * 30) + 2
    vf = (f"scale={int(w * 1.3)}:{int(h * 1.3)},"
          f"zoompan=z='min(zoom+0.0006,1.12)':d={frames}:"
          f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={w}x{h}:fps=30,format=yuv420p")
    if fade_in > 0:
        vf += f",fade=t=in:st=0:d={fade_in:.2f}"
    if fade_out > 0:
        vf += f",fade=t=out:st={max(0.0, dur - fade_out):.2f}:d={fade_out:.2f}"
    run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-i", str(img), "-i", str(audio),
         "-vf", vf, "-t", f"{dur:.2f}", "-c:v", "libx264", "-preset", "veryfast",
         "-c:a", "aac", "-b:a", "192k", "-af", "apad", str(out)])


# ---------- Trilha sonora ----------

def make_music(duration, out):
    """Trilha ambiente escura sintetizada pelo FFmpeg: original, sem direitos autorais de terceiros."""
    d = max(1.0, duration)
    expr = ("0.35*sin(2*PI*55*t)+0.25*sin(2*PI*82.4*t)"
            "+0.15*sin(2*PI*110*t+2*sin(2*PI*0.07*t))"
            "+0.08*sin(2*PI*146.8*t*(1+0.002*sin(2*PI*0.2*t)))")
    fx = ("lowpass=f=600,aecho=0.6:0.5:800:0.3,"
          f"afade=t=in:st=0:d=3,afade=t=out:st={max(0.0, d - 4):.2f}:d=4")
    run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi",
         "-i", f"aevalsrc={expr}:s=44100:d={d:.2f}",
         "-af", fx, "-ac", "2", "-c:a", "libmp3lame", "-q:a", "4", str(out)])
    return out


def mix_music(video, narration, music, out, music_volume, total):
    """Mistura narração + trilha (a trilha baixa quando a voz fala) e corta na duração do roteiro."""
    fc = (f"[2:a]volume={music_volume}[m];"
          "[1:a]asplit=2[nsc][nmix];"
          "[m][nsc]sidechaincompress=threshold=0.03:ratio=8:attack=30:release=500[md];"
          "[nmix][md]amix=inputs=2:duration=first:normalize=0[a]")
    run(["ffmpeg", "-y", "-v", "error", "-i", str(video), "-i", str(narration), "-i", str(music),
         "-filter_complex", fc, "-map", "0:v", "-map", "[a]", "-t", f"{total:.2f}",
         "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", str(out)])
    return out


# ---------- 4. Legendas e montagem ----------

def srt_time(t):
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def build_srt(sections, durations, path):
    lines, idx, start = [], 1, 0.0
    for (_, text), dur in zip(sections, durations):
        words = text.split()
        chunks = [" ".join(words[i:i + 7]) for i in range(0, len(words), 7)]
        step = dur / max(1, len(chunks))
        for k, chunk in enumerate(chunks):
            lines += [str(idx),
                      f"{srt_time(start + k * step)} --> {srt_time(start + (k + 1) * step)}",
                      chunk, ""]
            idx += 1
        start += dur
    path.write_text("\n".join(lines), encoding="utf-8")


def concat_video(clips, out):
    lst = out.parent / "video_list.txt"
    lst.write_text("".join(f"file '{c.name}'\n" for c in clips), encoding="utf-8")
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst.name,
         "-c", "copy", out.name], cwd=out.parent)


def join_clips(clips, out):
    """Junta as cenas já com fades. Sem sobreposição: a duração total é a soma das narrações."""
    lst = out.parent / "video_list.txt"
    lst.write_text("".join(f"file '{c.name}'\n" for c in clips), encoding="utf-8")
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst.name,
         "-an", "-c:v", "copy", out.name], cwd=out.parent)


def burn_subtitles(src, srt, out, w):
    size = 52 if w >= 1920 else 40  # legenda maior para 9:16
    style = (f"FontName=DejaVu Sans,FontSize={size},PrimaryColour=&H00FFFFFF,"
             f"OutlineColour=&H00000000,Outline=3,Alignment=2,MarginV={size * 2}")
    run(["ffmpeg", "-y", "-v", "error", "-i", src.name,
         "-vf", f"subtitles={srt.name}:force_style='{style}'",
         "-c:a", "copy", "-c:v", "libx264", "-preset", "veryfast", out.name], cwd=out.parent)


# ---------- Orquestração ----------

class Cancelled(Exception):
    """Produção cancelada pelo usuário."""


def run_pipeline(topic, niche_key, fmt, speed, lang, project_dir, progress=None, cancel=None,
                 gate=None, music_volume=0.15, images="banco"):
    """Executa o pipeline completo em project_dir. Retorna (caminho_do_mp4, duração_em_segundos).
    images: "banco" (fotos reais de banco gratuito, com fallback) ou "gerado" (cenas com texto)."""
    progress = progress or (lambda pct, msg: None)

    def check():
        if cancel is not None and cancel.is_set():
            raise Cancelled()

    W, H = (1280, 720) if fmt == "16:9" else (720, 1280)  # 720p: mais leve no plano gratuito
    d = Path(project_dir)
    d.mkdir(parents=True, exist_ok=True)

    check()
    progress(5, "Gerando roteiro")
    sections = build_script(topic, NICHES[niche_key])
    (d / "roteiro.json").write_text(json.dumps(
        {"topic": topic, "niche": niche_key, "sections": sections},
        ensure_ascii=False, indent=2), encoding="utf-8")
    if gate:  # modo manual: pausa para revisão do roteiro (pode ter sido editado)
        gate("roteiro", 10, "Roteiro pronto: revise e aprove para gerar a narração")
    sections = [tuple(s) for s in json.loads((d / "roteiro.json").read_text(encoding="utf-8"))["sections"]]

    check()
    progress(15, "Gerando narração")
    audios = narrate(sections, d, lang, speed)
    check()
    durs = [duration(f) for f in audios]
    join_audio(audios, d / "narracao_completa.mp3")
    if gate:  # modo manual: pausa para ouvir a narração
        gate("narracao", 60, "Narração pronta: ouça e aprove para montar o vídeo")

    n = len(sections)
    used, credits, stock_ok = set(), [], images == "banco"
    for i, ((title, _), audio, dur) in enumerate(zip(sections, audios, durs)):
        check()
        progress(20 + int(60 * i / n), f"Montando cena {i + 1}/{n}")
        img, clip = d / f"cena_{i:02d}.png", d / f"clip_{i:02d}.mp4"
        photo = None
        if stock_ok:
            try:
                photo = stock.find_photo(topic, used, d / f"foto_{i:02d}.jpg")
            except Exception as e:
                log("aviso", f"Banco de imagens indisponível ({e}). Usando cenas geradas.")
                stock_ok = False
        if photo:
            stock.make_photo_scene(d / f"foto_{i:02d}.jpg", title, i + 1, W, H, img)
            credits.append({"cena": i + 1, **photo})
        else:
            make_image(title, i + 1, W, H, img)
        make_clip(img, audio, clip, W, H, dur,
                  fade_in=TRANSITION / 2 if i > 0 else 0.0,
                  fade_out=TRANSITION / 2 if i < n - 1 else 0.0)
    (d / "creditos.json").write_text(json.dumps(credits, ensure_ascii=False, indent=2), encoding="utf-8")

    check()
    progress(85, "Transições e montagem")
    srt = d / "legendas.srt"
    build_srt(sections, durs, srt)
    join_clips([d / f"clip_{i:02d}.mp4" for i in range(n)], d / "sem_legenda.mp4")
    check()
    progress(90, "Trilha sonora e áudio")
    music = make_music(sum(durs), d / "trilha.mp3")
    mix_music(d / "sem_legenda.mp4", d / "narracao_completa.mp3", music, d / "com_trilha.mp4",
              music_volume, sum(durs))
    check()
    final = d / f"video_{fmt.replace(':', 'x')}.mp4"
    burn_subtitles(d / "com_trilha.mp4", srt, final, W)
    progress(95, "Miniatura e SEO")
    seo_data = seo.generate(topic, NICHES[niche_key], sections, durs)
    seo.save(d, seo_data)
    seo.make_thumbnail(seo_data["thumb_text"], d / "thumbnail.png")
    progress(100, "Concluído")
    return final, sum(durs)


def main():
    ap = argparse.ArgumentParser(description="Dark Studio - gerador de vídeos dark (CLI)")
    ap.add_argument("--topic", required=True, help="tema do vídeo")
    ap.add_argument("--niche", choices=list(NICHES), default="misterio")
    ap.add_argument("--format", choices=["16:9", "9:16"], default="16:9")
    ap.add_argument("--speed", type=float, default=1.0, help="velocidade da narração (0.5 a 2.0)")
    ap.add_argument("--lang", default="pt", help="código de idioma do gTTS")
    ap.add_argument("--out", default="projetos")
    a = ap.parse_args()
    if not 0.5 <= a.speed <= 2.0:
        ap.error("--speed deve estar entre 0.5 e 2.0")

    slug = "".join(c if c.isalnum() else "-" for c in a.topic.lower())[:40].strip("-") or "projeto"
    try:
        final, total = run_pipeline(a.topic, a.niche, a.format, a.speed, a.lang,
                                    Path(a.out) / slug, progress=lambda p, m: log(f"{p:3}%", m))
        log("ok", f"Pronto: {final} ({total:.0f}s)")
    except Cancelled:
        log("cancelado", "operação interrompida")
    except Exception as e:
        log("erro", str(e))
        raise SystemExit(1)


if __name__ == "__main__":
    main()
