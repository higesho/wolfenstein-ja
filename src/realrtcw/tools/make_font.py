# 日本語の字の画像（jpfont/pN.tga）と、字の番号表（build/glyphmap.bin）と、
# EUC-JP の 2 バイトを受け持つように直したフォントの表（fonts/fontImage_N.dat）を作る。
# 使い方: python make_font.py build/chars.txt
import os, sys, struct
from PIL import Image, ImageFont, ImageDraw
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
OUT = os.path.join(ROOT, 'build', 'pk3')
ORIG = os.path.join(ROOT, 'work', 'en', 'z_realrtcw_localization', 'fonts')
FONT = r'C:\Windows\Fonts\NotoSansJP-VF.ttf'
CELL, EM, PAGE = 48, 44, 2048
PER_ROW = PAGE // CELL
PER_PAGE = PER_ROW * PER_ROW

def euc_index(ch):
    b = ch.encode('euc_jp')
    if len(b) != 2 or not (0xA1 <= b[0] <= 0xFE and 0xA1 <= b[1] <= 0xFE):
        return None
    return (b[0] - 0xA1) * 94 + (b[1] - 0xA1)

def main():
    chars = open(sys.argv[1], encoding='utf-8').read()
    seen, glyphs = set(), []
    for c in chars:
        if c in seen or ord(c) < 0x80: continue
        seen.add(c)
        if euc_index(c) is None:
            print('EUC-JP にない字:', repr(c)); continue
        glyphs.append(c)
    gmap = [0xFFFF] * (94 * 94)
    font = ImageFont.truetype(FONT, EM)
    try: font.set_variation_by_axes([700])
    except Exception as e: print('太さを変えられない:', e)
    os.makedirs(os.path.join(OUT, 'jpfont'), exist_ok=True)
    npages = (len(glyphs) + PER_PAGE - 1) // PER_PAGE
    for p in range(npages):
        im = Image.new('L', (PAGE, PAGE), 0)
        d = ImageDraw.Draw(im)
        for k, c in enumerate(glyphs[p * PER_PAGE:(p + 1) * PER_PAGE]):
            i = p * PER_PAGE + k
            gmap[euc_index(c)] = i
            x0 = (k % PER_ROW) * CELL; y0 = (k // PER_ROW) * CELL
            adv = font.getlength(c)
            d.text((x0 + (CELL - adv) / 2, y0 + (CELL - EM) / 2 + EM * 0.88), c, font=font, fill=255, anchor='ls')
        # 白い字＋透明度の 32 ビット TGA（左下が原点なので上下を入れ替えて書く）
        rgba = Image.merge('RGBA', (Image.new('L', im.size, 255),) * 3 + (im,))
        rgba.save(os.path.join(OUT, 'jpfont', 'p%d.tga' % p))
    Image.new('RGBA', (8, 8), (255, 255, 255, 0)).save(os.path.join(OUT, 'jpfont', 'mark.tga'))
    sh = []
    for p in range(npages):
        sh.append('jpfont/p%d\n{\n\tnopicmip\n\t{\n\t\tmap jpfont/p%d.tga\n\t\tblendfunc blend\n\t\trgbGen vertex\n\t\talphaGen vertex\n\t}\n}\n' % (p, p))
    sh.append('jpfont/mark\n{\n\tnopicmip\n\tnomipmaps\n\t{\n\t\tmap jpfont/mark.tga\n\t\tblendfunc blend\n\t\trgbGen vertex\n\t\talphaGen vertex\n\t}\n}\n')
    os.makedirs(os.path.join(OUT, 'scripts'), exist_ok=True)
    open(os.path.join(OUT, 'scripts', 'jpfont.shader'), 'w', newline='\n').write('\n'.join(sh))
    with open(os.path.join(ROOT, 'build', 'glyphmap.bin'), 'wb') as f:
        f.write(struct.pack('<HHH', CELL, PAGE, npages))
        f.write(struct.pack('<%dH' % len(gmap), *gmap))
    # フォントの表: 0xA1-0xFE を「日本語の半分」の印にする
    os.makedirs(os.path.join(OUT, 'fonts'), exist_ok=True)
    for size in (12, 16, 17, 20, 24):
        d = bytearray(open(os.path.join(ORIG, 'fontImage_%d.dat' % size), 'rb').read())
        # RealRTCW のフォントは大きな単位で作られている。H の高さから全角 1 字の大きさを決める
        em = round(struct.unpack('<i', d[72 * 80:72 * 80 + 4])[0] / 0.71)
        top = round(em * 0.88)
        for code in range(0xA1, 0xFF):
            o = code * 80
            d[o:o + 48] = struct.pack('<7i4fi', top, top, 0, em // 2, em // 2, em // 2, em, float(code), 0.0, 0.0, 0.0, 0)
            d[o + 48:o + 80] = b'jpfont/mark'.ljust(32, b'\0')
        # タブ（改行してよい所の印）は幅 0 で何も描かない
        o = 9 * 80
        d[o:o + 28] = struct.pack('<7i', 0, 0, 0, 0, 0, 0, 0)
        open(os.path.join(OUT, 'fonts', 'fontImage_%d.dat' % size), 'wb').write(d)
    print(len(glyphs), 'glyphs,', npages, 'pages')

main()
