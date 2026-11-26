# メニューの文字入り画像（ui/assets/realrtcw_*.png）の英語を日本語に描き換えて build/pk3/ui/assets/ に書く
#   日本語は text/ui_images.json（画像の名前 → 行ごとの日本語。行は tools/ui_rows.py の分け方）
#   - 白い帯（どくろの飾り付きのボタン）: 字の部分を帯の無地の列で塗り直し、日本語の長さに合わせて帯を伸ばす
#   - 字だけの行（一覧・下の説明）: 消して、同じ色・影で日本語を描く
#   python make_ui.py [名前...]   → 名前を指定するとその画像だけ（見本は work/ui_preview/）
import os, sys, json, glob
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
sys.path.insert(0, os.path.dirname(__file__))
from ui_rows import rows_of, SRC
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
OUT = os.path.join(ROOT, 'build', 'pk3', 'ui', 'assets')
PREV = os.path.join(ROOT, 'work', 'ui_preview')
FONT = r'C:\Windows\Fonts\NotoSansJP-VF.ttf'

def font(size, weight=800):
    f = ImageFont.truetype(FONT, max(8, int(size)))
    try: f.set_variation_by_axes([weight])
    except Exception: pass
    return f

def parts(t):
    return t if isinstance(t, list) else [None, t]

def text_size(t, size):
    small, big = parts(t)
    fb = font(size); w = fb.getlength(big)
    if small:
        fs = font(size * 0.62, 700); w += fs.getlength(small) + size * 0.35
    return w

def draw_text(im, x, ybase, t, size, color, shadow):
    """ybase: 字の下の線（全角の字の底）"""
    small, big = parts(t)
    layer = Image.new('RGBA', im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    fb = font(size)
    if small:
        fs = font(size * 0.62, 700)
        d.text((x, ybase), small, font=fs, fill=color, anchor='ls')
        x += fs.getlength(small) + size * 0.35
    d.text((x, ybase), big, font=fb, fill=color, anchor='ls')
    if shadow:
        a = layer.getchannel('A')
        sh = Image.new('RGBA', im.size, (0, 0, 0, 0))
        sh.putalpha(a.point(lambda v: v * 150 // 255))
        sh = sh.transform(im.size, Image.AFFINE, (1, 0, -3, 0, 1, -4)).filter(ImageFilter.GaussianBlur(2))
        im.alpha_composite(sh)
    im.alpha_composite(layer)

def is_banner(a, r):
    reg = a[r['y0']:r['y1'], r['x0']:r['x1']]
    op = reg[:, :, 3] > 200
    return op.mean() > 0.5 and (r['y1'] - r['y0']) > 40 and (r['x1'] - r['x0']) > 250

def text_color(reg):
    op = reg[:, :, 3] > 200
    px = reg[op][:, :3].astype(int)
    if not len(px): return (255, 255, 255, 255)
    lum = px.sum(axis=1)
    top = px[lum >= np.percentile(lum, 60)]
    c = np.median(top, axis=0).astype(int)
    return (int(c[0]), int(c[1]), int(c[2]), 255)

def do_banner(im, a, r, t):
    y0, y1, x0, x1 = r['y0'], r['y1'], r['x0'], r['x1']
    reg = a[y0:y1, x0:x1]
    lum = reg[:, :, :3].astype(int).sum(axis=2)
    rgb = reg[:, :, :3].astype(int)
    sat = rgb.max(axis=2) - rgb.min(axis=2)
    dark = (reg[:, :, 3] > 200) & (lum < 300) & (sat < 60)
    cols = np.where(dark.any(axis=0))[0]
    tstart, tend = int(cols[0]), int(cols[-1])
    # どくろの飾り: 字の後ろで、灰色（暗めの不透明）の点がまとまって出てくる列
    gray = ((reg[:, :, 3] > 200) & ((lum < 600) | (sat > 60))).sum(axis=0)
    skull = next((c for c in range(tend + 10, reg.shape[1]) if gray[c] > 4), None)
    if skull is None: raise ValueError('no skull')
    clean = tend + (skull - tend) // 2
    rows = np.where(dark[:, tstart:tend + 1].any(axis=1))[0]
    cap = rows[-1] - rows[0] + 1
    # 帯の背の明るい部分の上下（字はその真ん中に置く）
    light = (reg[:, clean, 3] > 200) & (lum[:, clean] > 600)
    ly = np.where(light)[0]
    band_mid = (ly[0] + ly[-1]) / 2 if len(ly) else (rows[0] + rows[-1]) / 2
    size = cap * 1.22
    jw = int(text_size(t, size) + 0.5)
    gap = clean - tend
    left = reg[:, :tstart]
    fill = np.repeat(reg[:, clean:clean + 1], jw + gap, axis=1)
    right = reg[:, clean:]
    new = np.concatenate([left, fill, right], axis=1)
    out = Image.new('RGBA', im.size, (0, 0, 0, 0))
    # 元の帯を消して、新しい帯を置く
    arr = np.array(im); arr[y0:y1, x0:x1] = 0
    im.paste(Image.fromarray(arr))
    nb = Image.fromarray(new.astype(np.uint8))
    im.alpha_composite(nb, (x0, y0))
    draw_text(im, x0 + tstart, y0 + band_mid + size * 0.40, t, size, (0, 0, 0, 255), False)

def do_text(im, a, r, t, hmed=None):
    y0, y1, x0, x1 = r['y0'], r['y1'], r['x0'], r['x1']
    reg = a[y0:y1, x0:x1]
    color = text_color(reg)
    h = y1 - y0
    arr = np.array(im); arr[max(0, y0 - 2):y1 + 2, max(0, x0 - 2):x1 + 2] = 0
    im.paste(Image.fromarray(arr))
    # 画面の下の説明（y が 1500 より下）は大きさをそろえる。上の一覧の項目は行の高さに合わせる
    # 一覧の項目は、同じ画像の項目の高さの中央値にそろえる（Q のように下に出る字で行が高くなるため）
    size = 54 if y0 > 1500 else (hmed or h) * 1.0
    room = 2000 - x0 - 30
    while text_size(t, size) > room: size *= 0.95
    draw_text(im, x0, y0 + h / 2 + size * 0.40, t, size, color, True)

def make(name, table):
    im = Image.open(os.path.join(SRC, name + '.png')).convert('RGBA')
    a = np.array(im)
    rs = rows_of(im)
    want = table[name]
    if len(rs) != len(want):
        print(name, '行の数が違う', len(rs), len(want)); return None
    hs = [r['y1'] - r['y0'] for r, t in zip(rs, want) if t is not None and not is_banner(a, r) and r['y0'] <= 1500]
    hmed = float(np.median(hs)) if len(hs) >= 3 else None
    for r, t in zip(rs, want):
        if t is None: continue
        if is_banner(a, r): do_banner(im, a, r, t)
        else: do_text(im, a, r, t, hmed)
    return im

def main():
    table = json.load(open(os.path.join(ROOT, 'text', 'ui_images.json'), encoding='utf-8'))
    names = sys.argv[1:] or [k for k in table if k != '_']
    os.makedirs(OUT, exist_ok=True); os.makedirs(PREV, exist_ok=True)
    chars = set()
    for n in names:
        im = make(n, table)
        if im is None: continue
        im.save(os.path.join(OUT, n + '.png'), optimize=True)
        bb = im.getchannel('A').getbbox()
        bg = Image.new('RGBA', im.size, (70, 70, 90, 255)); bg.alpha_composite(im)
        bg.crop(bb).convert('RGB').save(os.path.join(PREV, n + '.png'))
    print(len(names), 'images')

if __name__ == '__main__':
    main()
