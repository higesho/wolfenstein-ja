# 訳す英語を集めて text/master.json に書く
#   menu: .menu の text と cvarStrList / cvarFloatList の見出し（同じ英語は 1 つにまとめる）
#   file: text/EnglishUSA/*.txt（ファイルごと。クレジットは除く）
#   str : text/strings.txt と text/pickupnames.txt の各行
import os, re, json, glob
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
EN = os.path.join(ROOT, 'work', 'en')

def menus():
    """原作で実際に使われる .menu（sp_pak3 にあるものはそちらが優先）"""
    m = {}
    for pak in ('sp_pak1', 'sp_pak3'):
        for p in glob.glob(os.path.join(EN, pak, 'ui', '*.menu')):
            m[os.path.basename(p).lower()] = p
    return m

STR = r'"((?:[^"\\]|\\.)*)"'

def menu_strings(src):
    """(開始位置, 終了位置, 文字列) を返す。行コメントの中は見ない"""
    out = []
    # コメントを同じ長さの空白に置き換えてから探す
    masked = re.sub(r'//[^\n]*', lambda m: ' ' * len(m.group()), src)
    masked = re.sub(r'/\*.*?\*/', lambda m: re.sub(r'[^\n]', ' ', m.group()), masked, flags=re.S)
    for m in re.finditer(r'\btext\s+' + STR, masked):
        out.append((m.start(1), m.end(1), src[m.start(1):m.end(1)]))
    for m in re.finditer(r'\b(cvarStrList|cvarFloatList)\s*\{([^}]*)\}', masked, flags=re.I):
        body0 = m.start(2)
        toks = list(re.finditer(STR + r'|[^\s",]+', m.group(2)))
        for i in range(0, len(toks), 2):
            t = toks[i]
            if t.group(1) is not None:
                out.append((body0 + t.start(1), body0 + t.end(1), src[body0 + t.start(1):body0 + t.end(1)]))
    return sorted(out)

def need(s):
    return re.search(r'[A-Za-z]{2}', s) is not None

def main():
    master = []
    seen = {}
    for name, p in sorted(menus().items()):
        src = open(p, 'rb').read().decode('latin-1')
        for a, b, s in menu_strings(src):
            if not need(s): continue
            if s not in seen:
                seen[s] = len(master)
                master.append({'id': 'm%04d' % len(master), 'kind': 'menu', 'en': s, 'where': [name]})
            elif name not in master[seen[s]]['where']:
                master[seen[s]]['where'].append(name)
    files = {}
    for pak in ('sp_pak1', 'sp_pak3'):
        for p in glob.glob(os.path.join(EN, pak, 'text', 'EnglishUSA', '*.txt')):
            files[os.path.basename(p).lower()] = p
    for name, p in sorted(files.items()):
        if name.startswith('credit') or name == 'blank.txt': continue
        t = open(p, 'rb').read().decode('latin-1').replace('\r\n', '\n').replace('\r', '\n')
        if not need(t): continue
        master.append({'id': 'f_' + name[:-4], 'kind': 'file', 'en': t, 'where': [name]})
    for fn in ('strings.txt', 'pickupnames.txt'):
        t = open(os.path.join(EN, 'sp_pak1', 'text', fn), 'rb').read().decode('latin-1')
        for i, m in enumerate(re.finditer(r'"([^"]*)"', t)):
            s = m.group(1)
            if not need(s) or s.startswith('fail '): continue
            key = s
            if key in seen: continue
            seen[key] = len(master)
            master.append({'id': 's%04d' % len(master), 'kind': 'str', 'en': s, 'where': [fn]})
    json.dump(master, open(os.path.join(ROOT, 'text', 'master.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    from collections import Counter
    print(Counter(x['kind'] for x in master), sum(len(x['en']) for x in master), 'chars')

if __name__ == '__main__':
    main()
