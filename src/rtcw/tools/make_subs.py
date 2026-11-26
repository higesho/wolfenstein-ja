# 字幕の訳（text/subs_out/*.json）から build/subs.bin を作り、使った字を build/chars.txt に足す
#   make_text.py のあと、make_font.py の前に動かす
import os, re, json, glob, struct
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
PAGE = 40   # 1 ページの字数のめやす（画面では 2 行ほど）

def fnv(s):
    h = 2166136261
    for c in s.lower().replace('\\', '/').encode('latin-1'):
        h = ((h ^ c) * 16777619) & 0xFFFFFFFF
    return h

def zen(s):
    """英数字と記号を全角にする（字幕の字は日本語の字の画像だけで描くため）"""
    out = []
    for c in s:
        o = ord(c)
        if c == ' ': out.append('　')
        elif 0x21 <= o <= 0x7E: out.append(chr(o + 0xFEE0))
        else: out.append(c)
    return ''.join(out).replace('～', '〜').replace('－', '−' if False else '－')

def split_pages(t):
    """文の終わりで区切って、PAGE 字ほどのページにする"""
    sents = re.findall(r'[^。！？…]*[。！？…]+[」』）]?|[^。！？…]+$', t)
    sents = [s for s in sents if s]
    parts = []
    for s in sents:
        while len(s) > PAGE:
            k = s.rfind('、', 0, PAGE)
            if k < PAGE // 3: k = PAGE - 1
            parts.append(s[:k + 1]); s = s[k + 1:]
        if s: parts.append(s)
    pages, cur = [], ''
    for s in parts:
        if cur and len(cur) + len(s) > PAGE:
            pages.append(cur); cur = s
        else:
            cur += s
    if cur: pages.append(cur)
    return pages

def main():
    master = {x['id']: x for x in json.load(open(os.path.join(ROOT, 'text', 'subs_master.json'), encoding='utf-8'))}
    ja = {}
    for p in sorted(glob.glob(os.path.join(ROOT, 'text', 'subs_out', '*.json'))):
        ja.update(json.load(open(p, encoding='utf-8')))
    fix = os.path.join(ROOT, 'text', 'subs_fix.json')
    if os.path.exists(fix): ja.update(json.load(open(fix, encoding='utf-8')))
    ents, chars = [], set()
    for k, t in ja.items():
        t = zen(re.sub(r'\s+', ' ', t or '').strip())
        if not t or k not in master: continue
        pages = split_pages(t)
        txt = '\n'.join(pages)
        for c in txt:
            if c != '\n': chars.add(c)
        b = txt.encode('euc_jp')
        ms = int(max(master[k]['sec'], 1.0) * 1000)
        ents.append((fnv(k), b, ms))
    ents.sort()
    for a, b in zip(ents, ents[1:]):
        if a[0] == b[0]: print('ハッシュが重なった', a, b)
    head = struct.pack('<I', len(ents))
    off = 4 + 12 * len(ents)
    tab, blob = b'', b''
    for h, b, ms in ents:
        tab += struct.pack('<III', h, off + len(blob), ms)
        blob += b + b'\0'
    open(os.path.join(ROOT, 'build', 'subs.bin'), 'wb').write(head + tab + blob)
    cp = os.path.join(ROOT, 'build', 'chars.txt')
    old = open(cp, encoding='utf-8').read() if os.path.exists(cp) else ''
    open(cp, 'w', encoding='utf-8').write(''.join(sorted(set(old) | chars)))
    print(len(ents), 'subtitles', len(head + tab + blob), 'bytes')

if __name__ == '__main__':
    main()
