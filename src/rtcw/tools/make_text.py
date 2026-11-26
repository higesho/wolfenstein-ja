# 訳（text/ja/all.json）をゲームのデータの形にして build/pk3/ に書き、使った字を build/chars.txt に書く
#   ui/*.menu、text/EnglishUSA/*.txt、text/strings.txt、text/pickupnames.txt（どれも EUC-JP）
import os, re, json, glob, sys
sys.path.insert(0, os.path.dirname(__file__))
from extract import menus, menu_strings, EN, ROOT

OUT = os.path.join(ROOT, 'build', 'pk3')
BREAK = '\t'   # 改行してよい所の印（フォントの表で幅 0 にしてある）
NO_BEFORE = set('、。，．・：；？！」』）］｝〉》】ゝゞーぁぃぅぇぉっゃゅょゎァィゥェォッャュョヮヵヶ々…‥〜')
NO_AFTER = set('「『（［｛〈《【')
chars = set()

def norm(s):
    return s.replace('～', '〜').replace('−', '－').replace('·', '・')

def enc(s):
    s = norm(s)
    for c in s:
        if ord(c) >= 0x80: chars.add(c)
    return s.encode('euc_jp', errors='strict')

def wide(c):
    return ord(c) >= 0x80

def add_breaks(s):
    """日本語の字と字のあいだに改行してよい印を入れる（禁則の字の前後には入れない）"""
    out = []
    for i, c in enumerate(s):
        if i > 0:
            p = s[i - 1]
            if (wide(p) or wide(c)) and p not in ' \t\n' and c not in ' \t\n' \
                    and c not in NO_BEFORE and p not in NO_AFTER and not (p == '^' or (i > 1 and s[i - 2] == '^')) \
                    and not (not wide(p) and not wide(c)):
                # 英数字が続くところ（ASCII どうし）には入れない
                if not (p.isascii() and p.isalnum() and c.isascii()) and not (c.isascii() and c.isalnum() and p.isascii()):
                    out.append(BREAK)
        out.append(c)
    return ''.join(out)

def main():
    master = json.load(open(os.path.join(ROOT, 'text', 'master.json'), encoding='utf-8'))
    ja = json.load(open(os.path.join(ROOT, 'text', 'ja', 'all.json'), encoding='utf-8'))
    by_en = {x['en']: ja.get(x['id']) for x in master if x['kind'] in ('menu', 'str')}
    missing = [x['id'] for x in master if x['id'] not in ja]
    if missing: print('訳がない:', len(missing), missing[:10])

    # メニュー
    os.makedirs(os.path.join(OUT, 'ui'), exist_ok=True)
    for name, p in menus().items():
        src = open(p, 'rb').read().decode('latin-1')
        out, last = [], 0
        for a, b, s in menu_strings(src):
            t = by_en.get(s)
            if t is None: continue
            t = t.replace('"', '”')
            if len(t) > 12: t = add_breaks(t)
            out.append(src[last:a]); out.append(t); last = b
        out.append(src[last:])
        open(os.path.join(OUT, 'ui', name), 'wb').write(enc(''.join(out)))

    # 文章
    os.makedirs(os.path.join(OUT, 'text', 'EnglishUSA'), exist_ok=True)
    big = []
    for x in master:
        if x['kind'] != 'file' or x['id'] not in ja: continue
        t = add_breaks(ja[x['id']]).replace('\n', '\r\n')
        b = enc(t)
        if len(b) >= 4000: big.append((x['where'][0], len(b)))
        open(os.path.join(OUT, 'text', 'EnglishUSA', x['where'][0]), 'wb').write(b)
    if big: print('4000 バイトを超える文章（ui の読み込み口は 4096 まで）:', big)

    # strings.txt / pickupnames.txt（順番で対応するので、引用符の中だけを差し替える）
    for fn in ('strings.txt', 'pickupnames.txt'):
        src = open(os.path.join(EN, 'sp_pak1', 'text', fn), 'rb').read().decode('latin-1')
        def rep(m):
            t = by_en.get(m.group(1))
            return '"%s"' % t.replace('"', '”') if t else m.group(0)
        out = re.sub(r'"([^"]*)"', rep, src)
        b = enc(out)
        if len(b) >= 20000: print(fn, 'が 20000 バイトを超える')
        open(os.path.join(OUT, 'text', fn), 'wb').write(b)

    # language.cfg（起動時に exec される。セーブの説明に入る「Leveltime」「Health」の言葉）
    lang = 'set svg_timestring "経過時間"\r\nset svg_healthstring "体力"\r\n'
    for c in lang:
        if wide(c): chars.add(c)
    open(os.path.join(OUT, 'language.cfg'), 'wb').write(enc(lang))

    extra = open(os.path.join(ROOT, 'text', 'extra_chars.txt'), encoding='utf-8').read() if os.path.exists(os.path.join(ROOT, 'text', 'extra_chars.txt')) else ''
    for c in extra:
        if wide(c): chars.add(c)
    open(os.path.join(ROOT, 'build', 'chars.txt'), 'w', encoding='utf-8').write(''.join(sorted(chars)))
    print(len(chars), 'chars')

if __name__ == '__main__':
    main()
