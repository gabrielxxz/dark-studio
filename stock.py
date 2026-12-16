"""
Imagens reais de banco gratuito: Wikimedia Commons (sem chave de API).
Só usa arquivos com licença que permite uso comercial (CC0, domínio público, CC BY, CC BY-SA)
e guarda autor, licença e página de origem para os créditos do vídeo.
"""
import html
import json
import re
import textwrap
import urllib.parse
import urllib.request

from PIL import Image, ImageDraw

from seo import font

API = "https://commons.wikimedia.org/w/api.php"
UA = {"User-Agent": "DarkStudio/1.0 (projeto pessoal de criação de vídeos)"}


def _get_json(params):
    url = API + "?" + urllib.parse.urlencode({**params, "format": "json", "origin": "*"})
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
        return json.loads(r.read())


def _clean(text):
    return re.sub(r"<[^>]+>", "", html.unescape(text or "")).strip()


def license_ok(lic):
    """Aceita licenças livres para uso comercial; recusa NC (não comercial) e ND (sem derivados)."""
    l = lic.lower()
    allowed = any(k in l for k in ("cc0", "public domain", "cc by", "pd-"))
    return allowed and not any(k in l for k in ("nc", "nd"))


def search_photos(query, limit=15, min_width=1280):
    data = _get_json({"action": "query", "generator": "search", "gsrnamespace": 6,
                      "gsrsearch": query, "gsrlimit": limit, "prop": "imageinfo",
                      "iiprop": "url|size|mime|extmetadata|descriptionurl",
                      "iiurlwidth": 1920})
    pages = sorted(data.get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 0))
    results = []
    for p in pages:
        info = (p.get("imageinfo") or [{}])[0]
        if info.get("mime") not in ("image/jpeg", "image/png") or info.get("thumbwidth", 0) < min_width:
            continue
        meta = info.get("extmetadata", {})
        results.append({
            "title": p.get("title", "").replace("File:", "").rsplit(".", 1)[0],
            "url": info.get("thumburl"),
            "page": info.get("descriptionurl"),
            "license": _clean(meta.get("LicenseShortName", {}).get("value")),
            "artist": _clean(meta.get("Artist", {}).get("value")),
        })
    return results


def find_photo(query, used, out):
    """Baixa a primeira imagem válida ainda não usada. Retorna o crédito ou None."""
    for c in search_photos(query):
        if not c["url"] or c["url"] in used or not license_ok(c["license"]):
            continue
        with urllib.request.urlopen(urllib.request.Request(c["url"], headers=UA), timeout=30) as r:
            out.write_bytes(r.read())
        used.add(c["url"])
        return {"title": c["title"], "license": c["license"], "artist": c["artist"],
                "page": c["page"], "source": "Wikimedia Commons"}
    return None


def make_photo_scene(src, title, idx, w, h, out):
    """Recorta a foto no formato da cena, escurece e coloca o título na parte de baixo."""
    img = Image.open(src).convert("RGB")
    iw, ih = img.size
    ratio = w / h
    if iw / ih > ratio:
        nw = int(ih * ratio)
        left = (iw - nw) // 2
        img = img.crop((left, 0, left + nw, ih))
    else:
        nh = int(iw / ratio)
        top = (ih - nh) // 2
        img = img.crop((0, top, iw, top + nh))
    img = Image.blend(img.resize((w, h)), Image.new("RGB", (w, h), (0, 0, 0)), 0.45)
    d = ImageDraw.Draw(img)
    big = font(max(28, h // 12))
    small = font(max(18, h // 30))
    d.text((w * 0.08, h * 0.10), f"{idx:02d}", font=small, fill=(192, 57, 43),
           stroke_width=3, stroke_fill=(0, 0, 0))
    y = h * 0.68
    for line in textwrap.wrap(title.upper(), 22 if w >= h else 16):
        d.text((w * 0.08, y), line, font=big, fill=(240, 240, 240), stroke_width=5, stroke_fill=(0, 0, 0))
        y += big.size * 1.2
    img.save(out)
