"""
SEO e miniaturas, 100% local (sem APIs pagas).
Títulos, descrição com capítulos, tags e texto da miniatura são gerados por regras simples.
O usuário pode editar tudo na interface, e a miniatura é regenerada.
"""
import json
import re
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

STOP = {"de", "do", "da", "dos", "das", "o", "a", "os", "as", "e", "em", "no", "na",
        "um", "uma", "que", "para", "por", "com", "sem", "ao", "aos", "the"}
FONT_CANDIDATES = [
    "DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
]
GENERIC_TAGS = ["documentário", "mistério", "curiosidades", "história"]


def font(size):
    for f in FONT_CANDIDATES:
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            pass
    return ImageFont.load_default()


def _fmt_ts(seconds):
    s = int(seconds)
    return f"{s // 60:02d}:{s % 60:02d}"


def _words(text):
    return [w for w in re.findall(r"\w+", text.lower()) if w not in STOP and len(w) > 2]


def generate(topic, niche_label, sections, durations):
    t = topic.strip().rstrip(".!?")
    titles = [
        f"Por que ninguém explica: {t}"[:100],
        f"{t}: o que os registros não contam"[:100],
        f"{t} | {niche_label}"[:100],
    ]
    chapters, start = [], 0.0
    for (title, _), dur in zip(sections, durations):
        chapters.append(f"{_fmt_ts(start)} {title}")
        start += dur
    description = "\n".join([
        sections[0][1], "",
        "Capítulos:", *chapters, "",
        "Conteúdo informativo e de entretenimento. Fatos verificáveis são apresentados como tais; "
        "lendas e relatos não comprovados são identificados como tal.",
    ])
    tags = list(dict.fromkeys(_words(t) + _words(niche_label) + GENERIC_TAGS))[:15]
    thumb = " ".join(w for w in t.split() if w.lower() not in STOP)[:40].upper() or t[:40].upper()
    return {"titles": titles, "title": titles[0], "description": description,
            "tags": tags, "thumb_text": thumb}


def save(project_dir, data):
    path = Path(project_dir) / "seo.json"
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def load(project_dir):
    return json.loads((Path(project_dir) / "seo.json").read_text(encoding="utf-8"))


def make_thumbnail(text, out):
    """Miniatura 1280x720 estilo dark: fundo escuro, barra de destaque e texto grande."""
    W, H = 1280, 720
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    for y in range(H):
        v = int(30 * (1 - y / H)) + 6
        d.line([(0, y), (W, y)], fill=(v, v // 4, v // 4))
    d.rectangle([0, 0, 22, H], fill=(192, 57, 43))

    text = text.upper()
    for size in range(170, 50, -10):
        f = font(size)
        lines = textwrap.wrap(text, 16) or [""]
        widths = [d.textbbox((0, 0), ln, font=f)[2] for ln in lines]
        block_h = len(lines) * size * 1.05
        if max(widths) <= W - 140 and block_h <= H - 140:
            break
    y = (H - block_h) / 2
    for ln in lines:
        w = d.textbbox((0, 0), ln, font=f)[2]
        d.text(((W - w) / 2 + 10, y), ln, font=f, fill=(245, 245, 245),
               stroke_width=8, stroke_fill=(0, 0, 0))
        y += size * 1.05
    img.save(out)
