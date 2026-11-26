# 目標の知らせの画像（gfx/2d/youGotMail.tga・youGotObjective.tga, 1300x288）を日本語にする
#   上の行（金色の字、背景は透明）は消して描き直す。下の行（黒い帯の上の白い字）は帯だけ残して描き直す
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
SRC = os.path.join(ROOT, 'work', 'en', 'z_realrtcw_localization', 'gfx', '2d')
OUT = os.path.join(ROOT, 'build', 'pk3', 'gfx', '2d')
FONT = r'C:\Windows\Fonts\NotoSansJP-VF.ttf'
ITEMS = {'youGotMail': ('目標を更新', '詳しくは手帳を確かめよ'),
         'youGotObjective': ('目標を達成', '詳しくは手帳を確かめよ')}

def font(size, w=800):
    f = ImageFont.truetype(FONT, size)
    try: f.set_variation_by_axes([w])
    except Exception: pass
    return f

def text_layer(size, xy, s, color, f):
    l = Image.new('RGBA', size, (0, 0, 0, 0))
    ImageDraw.Draw(l).text(xy, s, font=f, fill=color, anchor='ls')
    sh = Image.new('RGBA', size, (0, 0, 0, 0)); sh.putalpha(l.getchannel('A').point(lambda v: v * 170 // 255))
    sh = sh.transform(size, Image.AFFINE, (1, 0, -3, 0, 1, -3)).filter(ImageFilter.GaussianBlur(2))
    sh.alpha_composite(l)
    return sh

def main():
    os.makedirs(OUT, exist_ok=True)
    for name, (title, sub) in ITEMS.items():
        im = Image.open(os.path.join(SRC, name + '.tga')).convert('RGBA')
        a = np.array(im)
        gold = (a[:, :, 0] > 150) & (a[:, :, 2] < 150) & (a[:, :, 3] > 150)
        ys, xs = np.where(gold[:, 150:])
        gc = np.median(a[:, 150:][gold[:, 150:]][:, :3], axis=0).astype(int)
        a[60:150, 165:1300] = 0                      # 上の行を消す
        bar_a = a[180, :, 3].copy()                  # 帯の透明度（列ごと）
        a[188:262, 165:1260, :3] = 0                 # 下の行の字を消して帯に戻す
        a[188:262, 165:1260, 3] = bar_a[165:1260]
        im = Image.fromarray(a)
        im.alpha_composite(text_layer(im.size, (180, 129), title, (int(gc[0]), int(gc[1]), int(gc[2]), 255), font(54)))
        im.alpha_composite(text_layer(im.size, (180, 246), sub, (255, 255, 255, 255), font(48)))
        im.save(os.path.join(OUT, name + '.tga'))
        print(name)

if __name__ == '__main__':
    main()
