# 日本語のメニュー（build/pk3/ui）が、訳した文字列のほかは英語版と同じ並びになっているか確かめる
import os, re, glob, json
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))

def toks(b):
    s = b.decode('latin-1')
    s = re.sub(r'//[^\n]*', '', s)
    s = re.sub(r'/\*.*?\*/', '', s, flags=re.S)
    return re.findall(r'"(?:[^"\\]|\\.)*"|[{}(),;]|[^\s"{}(),;]+', s)

def main():
    m = json.load(open(os.path.join(ROOT, 'text', 'master.json'), encoding='utf-8'))
    ens = set(x['en'] for x in m if x['kind'] == 'menu')
    src = {}
    for pak in ('sp_pak1', 'sp_pak3'):
        for p in glob.glob(os.path.join(ROOT, 'work', 'en', pak, 'ui', '*.menu')):
            src[os.path.basename(p).lower()] = p
    bad = 0
    for name, p in sorted(src.items()):
        q = os.path.join(ROOT, 'build', 'pk3', 'ui', name)
        if not os.path.exists(q):
            print('MISSING', name); continue
        a, b = toks(open(p, 'rb').read()), toks(open(q, 'rb').read())
        if len(a) != len(b):
            print('LEN', name, len(a), len(b)); bad += 1; continue
        for x, y in zip(a, b):
            if x != y and not (x.startswith('"') and x[1:-1] in ens):
                print('DIFF', name, x[:60], '->', y[:60].encode('latin-1').decode('euc_jp', 'replace')); bad += 1
            # 訳した文字列の中に、メニューの構文を壊す字（" や改行）がないか
            if x != y and ('\n' in y or '\r' in y):
                print('NEWLINE', name, x[:60]); bad += 1
    out = set(os.path.basename(p).lower() for p in glob.glob(os.path.join(ROOT, 'build', 'pk3', 'ui', '*.menu')))
    print('menus', len(src), 'bad', bad, 'extra', out - set(src))

if __name__ == '__main__':
    main()
