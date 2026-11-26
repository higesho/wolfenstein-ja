# メニューの文字入り画像（ui/assets/realrtcw_*.png, 2000x2000）を「行」に分ける。
#   python ui_rows.py sheet   → work/ui_rows/ に各画像の行の切り抜きと一覧（rows.json, 見本の画像）を作る
# 行の種類: banner（白い帯に黒い字＋どくろの飾り）／ text（白などの字だけ）
import os, sys, json, glob
from PIL import Image, ImageDraw
import numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
SRC = os.path.join(ROOT, 'work', 'en', 'z_realrtcw_localization', 'ui', 'assets')
OUT = os.path.join(ROOT, 'work', 'ui_rows')

def rows_of(im):
    a = np.array(im)
    al = a[:, :, 3]
    ys = np.where(al.max(axis=1) > 40)[0]
    rows = []
    if not len(ys): return rows
    start = prev = ys[0]
    for y in list(ys[1:]) + [None]:
        if y is None or y > prev + 6:
            band = al[start:prev + 1]
            xs = np.where(band.max(axis=0) > 40)[0]
            x0, x1 = int(xs[0]), int(xs[-1]) + 1
            reg = a[start:prev + 1, x0:x1]
            op = reg[:, :, 3] > 200
            light = (reg[:, :, :3].min(axis=2) > 200) & op
            kind = 'banner' if light.sum() > 0.35 * op.sum() and (x1 - x0) > 300 and (prev - start) > 40 else 'text'
            rows.append(dict(y0=int(start), y1=int(prev) + 1, x0=x0, x1=x1, kind=kind))
            if y is not None: start = y
        if y is not None: prev = y
    return rows

def sheet():
    os.makedirs(OUT, exist_ok=True)
    allr = {}
    tiles = []
    for p in sorted(glob.glob(os.path.join(SRC, '*.png'))):
        n = os.path.basename(p)[:-4]
        im = Image.open(p).convert('RGBA')
        rs = rows_of(im)
        allr[n] = rs
        for i, r in enumerate(rs):
            c = im.crop((r['x0'], r['y0'], r['x1'], r['y1']))
            bg = Image.new('RGBA', c.size, (70, 70, 90, 255)); bg.alpha_composite(c)
            tiles.append(('%s#%d %s' % (n, i, r['kind']), bg.convert('RGB')))
    json.dump(allr, open(os.path.join(OUT, 'rows.json'), 'w'), indent=1)
    # 一覧の画像（1 枚に 40 行ずつ）
    for k in range(0, len(tiles), 40):
        part = tiles[k:k + 40]
        H = 0; ims = []
        for name, t in part:
            s = 40 / t.size[1] if t.size[1] > 40 else 1
            t = t.resize((max(1, int(t.size[0] * s)), max(1, int(t.size[1] * s))))
            ims.append((name, t)); H += t.size[1] + 22
        sh = Image.new('RGB', (1000, H), (0, 0, 0)); d = ImageDraw.Draw(sh); y = 0
        for name, t in ims:
            d.text((2, y), name, fill=(255, 255, 0)); sh.paste(t.crop((0, 0, min(t.size[0], 1000), t.size[1])), (0, y + 12)); y += t.size[1] + 22
        sh.save(os.path.join(OUT, 'sheet%d.png' % (k // 40)))
    print(sum(len(v) for v in allr.values()), 'rows', (len(tiles) + 39) // 40, 'sheets')

if __name__ == '__main__':
    sheet()
