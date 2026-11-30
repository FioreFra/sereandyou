#!/usr/bin/env python3
"""Compone le slide di un carosello TikTok Sere&You (1080x1350, 4:5).

Ogni foto si passa come:   foto.jpg[@top,bottom,cx][::testo sulla slide]
  - @top,bottom,cx  = cima della testa, punta dei piedi, centro della persona (frazioni 0-1)
  - ::testo         = testo da scrivere sulla slide (box nero, serif bianco, come la copertina)

Esempio:
  python3 render.py --out /tmp/post --cover "cop.jpg@0.05,0.97,0.5" \
      --hook "Outfit da Fashion Week…|Cervicale da Voltaren 🤣" --tag "Inverno 2027  Over 40" \
      --cta whatsapp --layout auto  "a.jpg@0.06,0.95,0.5"  "b.jpg@0.02,0.98,0.48::Il mio preferito 😍"

--layout: auto (default) = 1 foto per slide fino a AUTO_MAX_SINGLE foto interne, oltre 2 foto per slide
          1 = sempre una per slide · 2 = sempre due per slide (se dispari, l'ultima resta da sola)

Output: 01.jpg (copertina), 02.jpg …, NN_cta-<tipo>.jpg (slide finale).
"""
import argparse
import os
import re

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

W, H = 1080, 1350
PURPLE = (121, 42, 197)  # #792AC5
SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SERIF = os.path.join(SKILL, 'assets', 'fonts', 'PlayfairDisplay.ttf')
CTA = {'segui': os.path.join(SKILL, 'assets', 'cta_segui.png'),
       'whatsapp': os.path.join(SKILL, 'assets', 'cta_whatsapp.png')}
EMOJI_FONTS = ['/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf',
               '/usr/share/fonts/noto/NotoColorEmoji.ttf']
EMOJI_RE = re.compile('([\U0001F000-\U0001FAFF☀-➿⭐✨]️?)')
AUTO_MAX_SINGLE = 10      # oltre 10 foto interne -> 2 per slide
MAX_SLIDES_INNER = 10     # tetto di slide interne (oltre, le foto in più vengono escluse)
GAP = 0                   # spazio tra le due foto affiancate (0 = attaccate, come nei post Canva)
PAD_TOP, PAD_BOTTOM = 0.035, 0.025   # aria sopra la testa / sotto i piedi
WARN = []


def load(path):
    return ImageOps.exif_transpose(Image.open(path)).convert('RGB')


def parse_photo(arg):
    """'foto.jpg[@top,bottom[,cx]][::testo]' -> (path, top, bottom, cx, testo)."""
    text = ''
    if '::' in arg:
        arg, text = arg.split('::', 1)
    if '@' in arg:
        path, spec = arg.rsplit('@', 1)
        v = [float(x) for x in spec.split(',')]
        return path, v[0], v[1], (v[2] if len(v) > 2 else 0.5), text.strip()
    return arg, 0.0, 1.0, 0.5, text.strip()


# ---------- inquadratura ----------

def mirror_fill(strip, width, side):
    """Riempie `width` pixel a lato della foto con il bordo specchiato e sfocato."""
    out = Image.new('RGB', (width, strip.height))
    src = ImageOps.mirror(strip)
    x = 0
    while x < width:
        out.paste(src, (x, 0))
        x += src.width
        src = ImageOps.mirror(src)
    if side == 'left':
        out = ImageOps.mirror(out)
    return out.filter(ImageFilter.GaussianBlur(22))


def expand(fg, cx_px, tw, th):
    """Foto più stretta del riquadro: la tiene intera in altezza e allarga lo sfondo ai lati."""
    canvas = Image.new('RGB', (tw, th))
    x0 = int(min(max(tw / 2 - cx_px, 0), tw - fg.width))
    gl, gr = x0, tw - (x0 + fg.width)
    if gl > 0:
        canvas.paste(mirror_fill(fg.crop((0, 0, min(gl, fg.width), th)), gl, 'left'), (0, 0))
    if gr > 0:
        canvas.paste(mirror_fill(fg.crop((fg.width - min(gr, fg.width), 0, fg.width, th)), gr, 'right'),
                     (x0 + fg.width, 0))
    canvas.paste(fg, (x0, 0))
    canvas = canvas.filter(ImageFilter.GaussianBlur(10))
    feather = min(40, max(8, fg.width // 10))
    mask = Image.new('L', fg.size, 255)
    d = ImageDraw.Draw(mask)
    for i in range(feather):
        a = int(255 * (i + 1) / feather)
        if gl > 0:
            d.line([(i, 0), (i, th)], fill=a)
        if gr > 0:
            d.line([(fg.width - 1 - i, 0), (fg.width - 1 - i, th)], fill=a)
    canvas.paste(fg, (x0, 0), mask)
    return canvas


def fit(im, top=0.0, bottom=1.0, cx=0.5, name='', tw=W, th=H):
    """Porta la foto al riquadro tw x th.
    1. Zoom: ritaglia il più vicino possibile alla persona SENZA tagliare testa e piedi.
    2. Se la foto è troppo stretta, la tiene intera in altezza e ALLARGA lo sfondo ai lati."""
    w, h = im.size
    y0 = max(0, int((top - PAD_TOP) * h))
    y1 = min(h, int((bottom + PAD_BOTTOM) * h))
    ch = y1 - y0
    cw = round(ch * tw / th)
    scale = th / ch
    if cw <= w:
        x = int(min(max(cx * w - cw / 2, 0), w - cw))
        out = im.crop((x, y0, x + cw, y1)).resize((tw, th), Image.LANCZOS)
    else:
        fg = im.crop((0, y0, w, y1)).resize((round(w * scale), th), Image.LANCZOS)
        out = expand(fg, cx * fg.width, tw, th)
    if scale > 2.2:
        WARN.append(f'{name}: ingrandita {scale:.1f}x, potrebbe risultare sgranata')
    return out


# ---------- testo ----------

def emoji_img(ch, size):
    path = next((p for p in EMOJI_FONTS if os.path.exists(p)), None)
    if not path:
        return None
    f = ImageFont.truetype(path, 109)
    im = Image.new('RGBA', (150, 150), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((0, 0), ch, font=f, embedded_color=True)
    bbox = im.getbbox()
    if not bbox:
        return None
    im = im.crop(bbox)
    return im.resize((size, round(im.height * size / im.width)), Image.LANCZOS)


def _measure(d, parts, font):
    asc, _ = font.getmetrics()
    esz = int(asc * 0.95)
    return [esz + 8 if EMOJI_RE.fullmatch(p) else d.textlength(p, font=font) for p in parts], esz


def boxed_line(img, text, y, size, fg, bg, padx=28, pady=12, cx=None, max_w=None, min_size=36):
    """Riga di testo (con emoji) in un box pieno, centrata su cx. Riduce il font se troppo lunga."""
    d = ImageDraw.Draw(img)
    cx = img.width / 2 if cx is None else cx
    max_w = (img.width - 120) if max_w is None else max_w
    parts = [p for p in EMOJI_RE.split(text) if p]
    while True:
        font = ImageFont.truetype(SERIF, size)
        widths, esz = _measure(d, parts, font)
        if sum(widths) <= max_w or size <= min_size:
            break
        size -= 2
    asc, desc = font.getmetrics()
    tw, h = sum(widths), asc + desc
    x0 = cx - tw / 2
    d.rectangle((x0 - padx, y, x0 + tw + padx, y + h + 2 * pady), fill=bg)
    x = x0
    for p, w in zip(parts, widths):
        if EMOJI_RE.fullmatch(p):
            e = emoji_img(p[0], esz)
            if e:
                img.paste(e, (int(x + 4), int(y + pady + (asc - e.height) * 0.6)), e)
        else:
            d.text((x, y + pady), p, font=font, fill=fg)
        x += w
    return y + h + 2 * pady


def text_block(img, text, y, cx, max_w, size):
    """Testo libero su più righe (a capo automatico, oppure '|' per andare a capo a mano)."""
    font = ImageFont.truetype(SERIF, size)
    d = ImageDraw.Draw(img)

    def width(s):
        return sum(_measure(d, [p for p in EMOJI_RE.split(s) if p], font)[0])

    def wrap(words, limit):
        out, cur = [], ''
        for wd in words:
            test = (cur + ' ' + wd).strip()
            if width(test) <= limit or not cur:
                cur = test
            else:
                out.append(cur)
                cur = wd
        return out + ([cur] if cur else [])

    lines = []
    for chunk in text.split('|'):
        words = chunk.split()
        first = wrap(words, max_w)
        # righe bilanciate: evita l'ultima riga con una parola sola
        target = min(max_w, width(chunk) / len(first) * 1.12)
        balanced = wrap(words, target)
        lines += balanced if len(balanced) == len(first) else first
    for i, line in enumerate(lines):
        y = boxed_line(img, line, y - (6 if i else 0), size, 'white', 'black', padx=22, pady=10,
                       cx=cx, max_w=max_w, min_size=28)
    return y


# ---------- slide ----------

def cover(arg, hook_lines, tag, y_start):
    path, t, b, cx, _ = parse_photo(arg)
    img = fit(load(path), t, b, cx, 'copertina')
    y = y_start
    for i, line in enumerate(hook_lines):
        y = boxed_line(img, line.strip(), y - (6 if i else 0), 64, 'white', 'black')
    if tag:
        boxed_line(img, tag.upper(), y + 26, 56, 'white', PURPLE, padx=40, pady=14)
    return img


def slide(photos, n, text_y):
    """1 o 2 foto sulla stessa slide, ciascuna con il suo eventuale testo."""
    img = Image.new('RGB', (W, H), 'white')
    k = len(photos)
    pw = (W - GAP * (k - 1)) // k
    for i, (path, t, b, cx, text) in enumerate(photos):
        panel = fit(load(path), t, b, cx, f'slide {n:02d}' + (f' foto {i + 1}' if k > 1 else ''), pw, H)
        x = i * (pw + GAP)
        img.paste(panel, (x, 0))
        if text:
            size = 50 if k == 1 else 40
            text_block(img, text, text_y, x + pw / 2, pw - 70, size)
    return img


def group(photos, layout, groups=None):
    """Decide quante foto per slide. Ritorna una lista di slide (liste di 1 o 2 foto).
    groups = es. [1, 2, 2, 1]: composizione esplicita, slide per slide (vince su layout)."""
    if groups:
        if sum(groups) != len(photos) or any(g not in (1, 2) for g in groups):
            raise SystemExit(f'--groups {groups}: la somma deve essere {len(photos)} e ogni valore 1 o 2')
        slides, i = [], 0
        for g in groups:
            slides.append(photos[i:i + g])
            i += g
        if len(slides) > MAX_SLIDES_INNER:
            WARN.append(f'{len(slides)} slide interne: più del solito massimo ({MAX_SLIDES_INNER}), lasciate tutte perché scelte da Serena')
        return slides
    if layout == 'auto':
        layout = '1' if len(photos) <= AUTO_MAX_SINGLE else '2'
    per = int(layout)
    slides = [photos[i:i + per] for i in range(0, len(photos), per)]
    if len(slides) > MAX_SLIDES_INNER:
        dropped = sum(len(s) for s in slides[MAX_SLIDES_INNER:])
        WARN.append(f'troppe foto: {dropped} escluse (massimo {MAX_SLIDES_INNER} slide interne)')
        slides = slides[:MAX_SLIDES_INNER]
    return slides


def inspect(paths, out):
    """Foglio con griglia (ogni 5%) per leggere testa/piedi/centro di ogni foto."""
    th = []
    for i, p in enumerate(paths, 1):
        im = load(p)
        im = im.resize((round(im.width * 600 / im.height), 600))
        d = ImageDraw.Draw(im)
        for k in range(0, 101, 5):
            y = int(k / 100 * (im.height - 1))
            d.line([(0, y), (im.width, y)], fill=(255, 0, 0) if k % 10 == 0 else (255, 160, 160), width=1)
            if k % 10 == 0:
                d.text((2, y + 1), f'{k / 100:.1f}', fill=(255, 255, 0))
        for k in range(10, 100, 10):
            x = int(k / 100 * im.width)
            d.line([(x, 0), (x, im.height)], fill=(0, 200, 255), width=1)
        d.text((im.width - 30, 4), f'#{i}', fill=(0, 255, 0))
        th.append(im)
    sheet = Image.new('RGB', (sum(t.width + 8 for t in th), 600), 'white')
    x = 0
    for t in th:
        sheet.paste(t, (x, 0))
        x += t.width + 8
    sheet.save(out, quality=88)
    print(f'griglia salvata: {out}')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--inspect', help='crea solo il foglio-griglia in questo file e termina')
    ap.add_argument('--out')
    ap.add_argument('--cover', help='foto copertina, anche con @top,bottom,cx')
    ap.add_argument('--hook', help='testo copertina, righe separate da |')
    ap.add_argument('--tag', default='', help='riga viola, es. "Inverno 2027  Over 40"')
    ap.add_argument('--cta', choices=list(CTA))
    ap.add_argument('--layout', choices=['auto', '1', '2'], default='auto',
                    help='foto per slide: auto (in base al numero), 1 o 2')
    ap.add_argument('--groups', help='composizione esplicita: quante foto in ogni slide, es. "1,2,2,1" '
                                     '(le foto si passano in ordine; vince su --layout)')
    ap.add_argument('--text-y', type=int, default=600, help='altezza del primo box in copertina (0-1350)')
    ap.add_argument('--slide-text-y', type=int, default=880,
                    help='altezza del testo sulle slide interne (0-1350)')
    ap.add_argument('photos', nargs='+', help='foto interne in ordine: foto.jpg[@top,bottom,cx][::testo]')
    a = ap.parse_args()

    if a.inspect:
        inspect([parse_photo(p)[0] for p in a.photos], a.inspect)
        return
    if not (a.out and a.cover and a.hook and a.cta):
        ap.error('servono --out, --cover, --hook e --cta')
    groups = [int(x) for x in a.groups.split(',')] if a.groups else None
    slides = group([parse_photo(p) for p in a.photos], a.layout, groups)   # valida prima di generare
    os.makedirs(a.out, exist_ok=True)
    cover(a.cover, a.hook.split('|'), a.tag, a.text_y).save(os.path.join(a.out, '01.jpg'), quality=92)
    n = 1
    for s in slides:
        n += 1
        slide(s, n, a.slide_text_y).save(os.path.join(a.out, f'{n:02d}.jpg'), quality=92)
    load(CTA[a.cta]).resize((W, H)).save(os.path.join(a.out, f'{n + 1:02d}_cta-{a.cta}.jpg'), quality=92)
    for w in WARN:
        print('ATTENZIONE', w)
    per = 'mista' if len({len(s) for s in slides}) > 1 else f'{len(slides[0])} foto per slide'
    print(f'OK: {n + 1} slide in {a.out} ({per})')


if __name__ == '__main__':
    main()
