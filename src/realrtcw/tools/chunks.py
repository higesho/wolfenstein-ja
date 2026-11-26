# 訳の分担
#   python chunks.py make        → text/chunks/cNN.json（{id, kind, en, where, ref…} の並び）
#                                   RTCW 版と英語が同じもの（ref があるメニュー・短い文字列・同じ文章）は text/out/c_ref.json に入れて訳さない
#   python chunks.py check [NN]  → text/out/cNN.json を調べる（足りない id、行の数、色の印など）
#   python chunks.py merge       → text/ja/all.json（text/ja/fix.json の直しを最後に重ねる）
import os, sys, json, re, glob
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
T = os.path.join(ROOT, 'text')
LIMIT = 6000

def make():
    m = json.load(open(os.path.join(T, 'master.json'), encoding='utf-8'))
    os.makedirs(os.path.join(T, 'chunks'), exist_ok=True)
    os.makedirs(os.path.join(T, 'out'), exist_ok=True)
    pre = {}
    todo = []
    for x in m:
        if x.get('ref') and x['kind'] in ('key', 'str', 'menu', 'file'):
            pre[x['id']] = x['ref']
        else:
            todo.append(x)
    json.dump(pre, open(os.path.join(T, 'out', 'c_ref.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    chunks, cur, size = [], [], 0
    def flush():
        nonlocal cur, size
        if cur: chunks.append(cur)
        cur, size = [], 0
    # 種類ごと。字幕はマップごとにまとめる（会話の流れが切れないよう、マップの途中ではなるべく切らない）
    for kind in ('key', 'bonus', 'str', 'menu', 'file'):
        for x in todo:
            if x['kind'] != kind: continue
            n = len(x['en']) + 60 + len(x.get('ref_old') or '')
            if size + n > LIMIT: flush()
            cur.append(x); size += n
        flush()
    maps = []
    for x in todo:
        if x['kind'] == 'sub' and x['where'][0] not in maps: maps.append(x['where'][0])
    for mp in maps:
        items = [x for x in todo if x['kind'] == 'sub' and x['where'][0] == mp]
        n = sum(len(x['en']) + 60 + len(x.get('ref') or '') for x in items)
        if size + n > LIMIT: flush()
        for x in items:
            k = len(x['en']) + 60 + len(x.get('ref') or '')
            if size + k > LIMIT * 1.4: flush()
            cur.append(x); size += k
    flush()
    for f in glob.glob(os.path.join(T, 'chunks', 'c*.json')): os.remove(f)
    for i, c in enumerate(chunks):
        json.dump(c, open(os.path.join(T, 'chunks', 'c%02d.json' % i), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(len(pre), 'from RTCW;', len(chunks), 'chunks', [len(c) for c in chunks])

def problems(x, ja):
    p = []
    en = x['en']
    if not isinstance(ja, str) or (not ja.strip() and en.strip()): return ['空']
    if sorted(re.findall(r'\^\w', en)) != sorted(re.findall(r'\^\w', ja)): p.append('色の印が違う')
    if x['kind'] != 'sub' and en.count('\\n') != ja.count('\\n'): p.append('\\n の数が違う')
    if re.findall(r'%[-0-9.]*[sdif]', en) != re.findall(r'%[-0-9.]*[sdif]', ja): p.append('書式が違う')
    if x['kind'] == 'file' and en.count('\n') != ja.count('\n'):
        p.append('行の数が違う（英語 %d 行、日本語 %d 行）' % (en.count('\n') + 1, ja.count('\n') + 1))
    if '"' in ja: p.append('" を使っている')
    try:
        ja.replace('〜', '').replace('～', '').encode('euc_jp')
    except UnicodeEncodeError as e:
        p.append('EUC-JP にない字: %r' % ja[e.start:e.end])
    if re.search(r'[｡-ﾟ]', ja): p.append('半角カタカナ')
    if x['kind'] in ('key', 'menu') and en.rstrip().endswith(':') and not ja.rstrip().endswith(':'): p.append('終わりの : がない')
    return p

def check(only=None):
    bad = 0
    for cp in sorted(glob.glob(os.path.join(T, 'chunks', 'c*.json'))):
        n = os.path.basename(cp)[1:3]
        if only and n not in only: continue
        c = json.load(open(cp, encoding='utf-8'))
        op = os.path.join(T, 'out', 'c%s.json' % n)
        if not os.path.exists(op): print(n, 'まだない'); bad += 1; continue
        try: o = json.load(open(op, encoding='utf-8'))
        except Exception as e: print(n, 'JSON が壊れている', e); bad += 1; continue
        for x in c:
            if x['id'] not in o: print(n, x['id'], 'がない'); bad += 1; continue
            for p in problems(x, o[x['id']]):
                print(n, x['id'], p); bad += 1
    print('問題', bad)
    return bad

def merge():
    allj = {}
    for op in sorted(glob.glob(os.path.join(T, 'out', 'c*.json'))):
        allj.update(json.load(open(op, encoding='utf-8')))
    fix = os.path.join(T, 'ja', 'fix.json')
    os.makedirs(os.path.join(T, 'ja'), exist_ok=True)
    if os.path.exists(fix): allj.update(json.load(open(fix, encoding='utf-8')))
    json.dump(allj, open(os.path.join(T, 'ja', 'all.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(len(allj))

if __name__ == '__main__':
    c = sys.argv[1]
    if c == 'make': make()
    elif c == 'check': check(sys.argv[2:])
    elif c == 'merge': merge()
