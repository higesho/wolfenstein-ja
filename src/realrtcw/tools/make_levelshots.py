# 読み込み画面（levelshots/*.jpg, 1920x1080）の紙の英文を消して日本語を書き込む → build/pk3/levelshots/
#   設定は text/levelshots.json（座標は元の 1920x1080 の画素）:
#     "マップ名": {"erase": [範囲, ...],   英文を消す範囲。[x0,y0,x1,y1] か、傾いた紙なら 4 点 [[x,y],[x,y],[x,y],[x,y]]
#                  "keep": [範囲, ...],   消さない所（クリップ・弾など、範囲にかかる物）。形は erase と同じ
#                  "blocks": [{"box": [x0,y0,x1,y1],   字を置く範囲（angle があれば紙の向きで見た範囲。左上が回転の中心）
#                              "text": "…" ／ "@rtcw"（RTCW 日本語化パッチの <マップ>.txt の本文）,
#                              "head": "見出し（本文の前に置く）", "tail": "本文の後に足す文",
#                              "style": "type"（タイプ文字）| "hand"（青いペン）| "bubble"（吹き出し・中央ぞろえ）,
#                              "size": 字の大きさ（入りきらなければ小さくする）, "lh": 行の高さ（字の大きさの倍数）,
#                              "angle": 傾き（度、右下がりは負）}]}
#     文の中の ~~…~~ は取り消し線を引く（済んだ目標）
#   python make_levelshots.py [マップ名...]   → 見本は work/ls_preview/
import os, sys, json, re
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
SRC = os.path.join(ROOT, 'work', 'en', 'z_realrtcw_localization', 'levelshots')
OUT = os.path.join(ROOT, 'build', 'pk3', 'levelshots')
PREV = os.path.join(ROOT, 'work', 'ls_preview')
RJP = os.path.join(os.path.dirname(os.path.dirname(ROOT)), 'Return to Castle Wolfenstein', '_jp')
STYLES = {'type': (r'C:\Windows\Fonts\BIZ-UDMinchoM.ttc', (45, 45, 55), 1.45),
          # 手書きの目標は Klee One（SIL OFL。github.com/google/fonts の ofl/kleeone から work/fonts/kleeone に置く）
          'hand': (os.path.join(ROOT, 'work', 'fonts', 'kleeone', 'KleeOne-SemiBold.ttf'), (30, 40, 150), 1.35),
          'bubble': (r'C:\Windows\Fonts\NotoSansJP-VF.ttf', (25, 30, 60), 1.25)}
NO_BEFORE = set('、。，．・：；？！」』）］｝〉》】ゝゞーぁぃぅぇぉっゃゅょゎァィゥェォッャュョヮヵヶ々…‥〜')
_rtcw = None

def rtcw_text(mp):
    global _rtcw
    if _rtcw is None:
        m = json.load(open(os.path.join(RJP, 'text', 'master.json'), encoding='utf-8'))
        ja = json.load(open(os.path.join(RJP, 'text', 'ja', 'all.json'), encoding='utf-8'))
        _rtcw = {x['where'][0].lower(): ja[x['id']] for x in m if x['kind'] == 'file'}
    t = _rtcw[mp + '.txt']
    lines = [l.strip() for l in t.split('\n') if '^8' not in l]
    return re.sub(r'\n{3,}', '\n\n', '\n'.join(lines)).strip('\n')

def region_mask(shape, r):
    """範囲 r の全体画像での印（uint8）と外接の四角"""
    m = np.zeros(shape[:2], np.uint8)
    if isinstance(r[0], list):
        pts = np.array(r, np.int32)
        cv2.fillPoly(m, [pts], 255)
        x0, y0 = pts.min(axis=0); x1, y1 = pts.max(axis=0)
    else:
        x0, y0, x1, y1 = r
        m[y0:y1, x0:x1] = 255
    return m, (int(x0), int(y0), int(x1), int(y1))

def erase(img, rects, keep):
    """英文を消した画像と、上に戻す物（クリップ・弾）の印を返す。
    keep の中では、文字より明るいインク（針金・弾）は消さずに残し、字を書いた後でそこだけ元に戻す（字が物の下に入る）"""
    a = np.array(img); orig = a.copy()
    kp = np.zeros(a.shape[:2], np.uint8)
    for r in keep: kp |= region_mask(a.shape, r)[0]
    obj = np.zeros(a.shape[:2], np.uint8)
    for r in rects:
        area, (x0, y0, x1, y1) = region_mask(a.shape, r)
        x0 = max(0, x0 - 20); y0 = max(0, y0 - 20); x1 = min(a.shape[1], x1 + 20); y1 = min(a.shape[0], y1 + 20)
        reg = a[y0:y1, x0:x1].copy()
        g = cv2.cvtColor(reg, cv2.COLOR_RGB2GRAY)
        bg = cv2.medianBlur(g, 31).astype(np.int16)
        # 紙より暗い点、または紙より色の濃い点（青いペン）をインクとみなす
        hsv = cv2.cvtColor(reg, cv2.COLOR_RGB2HSV)
        hbg = cv2.medianBlur(hsv[:, :, 1], 31).astype(np.int16)
        ink = ((bg - g.astype(np.int16)) > 20) | ((hsv[:, :, 1].astype(np.int16) - hbg) > 30)
        k = kp[y0:y1, x0:x1] > 0
        # keep の中: インクのつながりのうち縦か横に長いもの（針金・弾）は残す。字（小さいつながり）は消す
        thing = np.zeros_like(k)
        core = ((bg - g.astype(np.int16)) > 40) & k
        core = cv2.erode(core.astype(np.uint8), np.ones((2, 2), np.uint8))
        kin = core
        n, lab, st, _ = cv2.connectedComponentsWithStats(kin, connectivity=8)
        for i in range(1, n):
            if max(st[i, cv2.CC_STAT_HEIGHT], st[i, cv2.CC_STAT_WIDTH]) > 45:
                thing |= lab == i
        thing = cv2.dilate(thing.astype(np.uint8) * 255, np.ones((7, 7), np.uint8)) > 0
        thing &= k & ink
        mask = cv2.dilate(ink.astype(np.uint8) * 255, np.ones((5, 5), np.uint8))
        mask &= area[y0:y1, x0:x1]
        mask[thing] = 0
        a[y0:y1, x0:x1] = cv2.inpaint(reg, mask, 6, cv2.INPAINT_TELEA)
        obj[y0:y1, x0:x1] |= (thing & (area[y0:y1, x0:x1] > 0)).astype(np.uint8)
    return Image.fromarray(a), obj.astype(bool), orig

def parse(t):
    """~~…~~ を取り除き、字ごとの取り消し線の印を返す"""
    out = []; strike = False; i = 0
    while i < len(t):
        if t.startswith('~~', i): strike = not strike; i += 2; continue
        out.append((t[i], strike)); i += 1
    return out

def wrap(chars, f, width):
    lines = []; cur = []
    def w(cs): return f.getlength(''.join(c for c, _ in cs))
    for c, s in chars:
        if c == '\n':
            lines.append(cur); cur = []; continue
        if cur and w(cur + [(c, s)]) > width:
            if c in NO_BEFORE:      # 行頭に来てはいけない字は前の行にぶら下げる
                cur.append((c, s)); continue
            lines.append(cur); cur = [(c, s)]
        else:
            cur.append((c, s))
    lines.append(cur)
    return lines

def load_font(path, size):
    f = ImageFont.truetype(path, size)
    if 'VF' in path:
        try: f.set_variation_by_axes([600])
        except Exception: pass
    return f

def layout(b, t):
    path, color, lh0 = STYLES[b.get('style', 'type')]
    x0, y0, x1, y1 = b['box']
    size = b.get('size', 20)
    chars = parse(t)
    while True:
        f = load_font(path, size)
        lh = size * b.get('lh', lh0)
        lines = wrap(chars, f, x1 - x0)
        h = sum(lh if l else lh * 0.6 for l in lines) - (lh - size)
        if h <= y1 - y0 + 2 or size <= 12: break
        size -= 1
    return f, size, lh, lines, h, color

def draw_block(img, b, mp):
    t = rtcw_text(mp) if b['text'] == '@rtcw' else b['text']
    if b.get('head'): t = b['head'] + '\n\n' + t
    if b.get('tail'): t = t + b['tail']
    f, size, lh, lines, h, color = layout(b, t)
    if size != b.get('size', 20): print(mp, '字を小さくした', b.get('size', 20), '→', size)
    x0, y0, x1, y1 = b['box']
    M = 120
    W, H = x1 - x0, max(y1 - y0, int(h))
    layer = Image.new('RGBA', (W + 2 * M, H + 2 * M), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    bubble = b.get('style') == 'bubble'
    y = M + ((y1 - y0 - h) / 2 if bubble else 0)
    for l in lines:
        s = ''.join(c for c, _ in l)
        x = M + ((W - f.getlength(s)) / 2 if bubble else 0)
        d.text((x, y), s, font=f, fill=color + (240,))
        # 取り消し線
        i = 0
        while i < len(l):
            if l[i][1]:
                j = i
                while j < len(l) and l[j][1]: j += 1
                sx = x + f.getlength(s[:i]); ex = x + f.getlength(s[:j])
                bb = f.getbbox('目')          # 線は字の上下のまん中に引く
                yy = y + (bb[1] + bb[3]) / 2
                d.line((sx - 2, yy, ex + 2, yy + 1), fill=color + (230,), width=max(2, size // 9))
                i = j
            else:
                i += 1
        y += lh if l else lh * 0.6
    if b.get('angle'):
        layer = layer.rotate(b['angle'], resample=Image.BICUBIC, center=(M, M))
    img.paste(layer, (x0 - M, y0 - M), layer)

def main():
    cfg = json.load(open(os.path.join(ROOT, 'text', 'levelshots.json'), encoding='utf-8'))
    names = sys.argv[1:] or [k for k in cfg if not k.startswith('_')]
    os.makedirs(OUT, exist_ok=True); os.makedirs(PREV, exist_ok=True)
    for mp in names:
        c = cfg[mp]
        img = Image.open(os.path.join(SRC, mp + '.jpg')).convert('RGB')
        img, obj, orig = erase(img, c.get('erase', []), c.get('keep', []))
        for b in c.get('blocks', []): draw_block(img, b, mp)
        a = np.array(img); a[obj] = orig[obj]; img = Image.fromarray(a)
        img.save(os.path.join(OUT, mp + '.jpg'), quality=90)
        img.resize((1280, 720), Image.LANCZOS).save(os.path.join(PREV, mp + '.png'))
    print(len(names), 'levelshots')

if __name__ == '__main__':
    main()
