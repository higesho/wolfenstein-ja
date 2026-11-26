# 訳（text/ja/all.json）をゲームのデータの形にして build/pk3/ に書き、使った字を build/chars.txt に書く（どれも EUC-JP）
#   text/text.txt、bonus_strings.txt、strings.txt、pickupnames.txt、text/EnglishUSA/*.txt、text/EnglishUSA/maps/*.txt（字幕）
#   元の RTCW の文章ファイル（ブリーフィングなど）は RTCW 日本語化パッチの出来上がりをそのまま入れる
#   language.cfg（起動時に exec される: 字幕を出す・セーブの説明の言葉）
import os, re, json, glob, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
LOC = os.path.join(ROOT, 'work', 'en', 'z_realrtcw_localization', 'text')
RJP = os.path.join(os.path.dirname(os.path.dirname(ROOT)), 'Return to Castle Wolfenstein', '_jp')
OUT = os.path.join(ROOT, 'build', 'pk3')
BREAK = '\t'   # 改行してよい所の印（フォントの表で幅 0 にしてある）
NO_BEFORE = set('、。，．・：；？！」』）］｝〉》】ゝゞーぁぃぅぇぉっゃゅょゎァィゥェォッャュョヮヵヶ々…‥〜')
NO_AFTER = set('「『（［｛〈《【')
SUB_LINE = 46   # 字幕 1 行のバイト数の上限（cgame は 50 バイトで切る）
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
                    and c not in NO_BEFORE and p not in NO_AFTER and not (p == '^' or (i > 1 and s[i - 2] == '^')):
                if not (p.isascii() and p.isalnum() and c.isascii()) and not (c.isascii() and c.isalnum() and p.isascii()):
                    out.append(BREAK)
        out.append(c)
    return ''.join(out)

def blen(s):
    return len(norm(s).encode('euc_jp'))

def wrap_sub(s):
    """字幕を 1 行 SUB_LINE バイト以下の行に分ける。行の長さはなるべくそろえ、句読点の後ろで切りやすくする"""
    s = norm(s).replace('\r', '').replace('\n', '').replace('\\n', '')
    if blen(s) <= SUB_LINE: return s
    n = -(-blen(s) // SUB_LINE)
    while True:
        target = blen(s) / n
        lines, cur = [], ''
        rest = s
        ok = True
        for k in range(n - 1):
            # rest の頭から、target に近く、禁則に触れない切れ目を探す
            best, bscore = None, None
            acc = 0
            for i in range(1, len(rest)):
                acc = blen(rest[:i])
                if acc > SUB_LINE: break
                a, b = rest[i - 1], rest[i]
                if b in NO_BEFORE or a in NO_AFTER: continue
                if a.isascii() and b.isascii() and a != ' ' and b != ' ': continue
                if a == '^' or (i > 1 and rest[i - 2] == '^'): continue
                score = abs(acc - target)
                if a in '、。！？…' or a == ' ': score -= 6
                if bscore is None or score < bscore: best, bscore = i, score
            if best is None: ok = False; break
            lines.append(rest[:best].rstrip()); rest = rest[best:].lstrip()
        lines.append(rest)
        if ok and all(blen(l) <= SUB_LINE for l in lines): return '\n'.join(lines)
        n += 1
        if n > 40: raise ValueError('字幕を分けられない: ' + s)

def kv_replace(src, tr, keyq=None, keypat=r'[\w\-\.\?]+'):
    """「キー "値"」の並び（キーの引用符はあってもなくてもよい）の値だけを差し替える"""
    pat = r'^(\s*"?)(' + keypat + r')("?\s+)"((?:[^"\\]|\\.)*)"'
    def rep(m):
        t = tr(m.group(2), m.group(4))
        if t is None: return m.group(0)
        t = t.replace('"', '”')
        return '%s%s%s"%s"' % (m.group(1), m.group(2), m.group(3), t)
    return re.sub(pat, rep, src, flags=re.M)

def rd(p):
    return open(p, 'rb').read().decode('latin-1')

def main():
    master = json.load(open(os.path.join(ROOT, 'text', 'master.json'), encoding='utf-8'))
    ja = json.load(open(os.path.join(ROOT, 'text', 'ja', 'all.json'), encoding='utf-8'))
    missing = [x['id'] for x in master if x['id'] not in ja]
    if missing: print('訳がない:', len(missing), missing[:10])
    os.makedirs(os.path.join(OUT, 'text', 'EnglishUSA', 'maps'), exist_ok=True)

    # text.txt（メニューの言葉の表）: 長いもの（説明）には改行してよい印を入れる
    def tr_key(k, v):
        t = ja.get('k:' + k)
        if t is None: return None
        # 地図の名前（CAMP_MAP_*）は arena の情報文字列に入るので印を入れない（入れると一覧の次の行が消える）
        return add_breaks(t) if len(t) > 12 and not k.startswith('CAMP_MAP_') else t
    open(os.path.join(OUT, 'text', 'text.txt'), 'wb').write(enc(kv_replace(rd(os.path.join(LOC, 'text.txt')), tr_key, False)))

    # サバイバルのマップ名（z_zzzsurvival の scripts/arenas.txt の longname）。同じ名前のファイルで上書きする
    SV_NAMES = {'Castle Keep': '城の天守', 'Defiled Church': '冒涜された教会', 'Kugelstadt': 'クーゲルシュタット',
                'Castle Wolfenstein': 'ウルフェンシュタイン城', 'Dig': '発掘現場', 'Karsiah': 'カルシア',
                'River Outpost': '川辺の前哨基地', 'Barn': '納屋', 'Safe': '隠れ家', 'Norway': 'ノルウェー', 'Crypt': '地下墓所'}
    src = rd(os.path.join(ROOT, 'work', 'en', 'z_zzzsurvival', 'scripts', 'arenas.txt'))
    def sv(m):
        en = m.group(2)
        if en not in SV_NAMES: print('サバイバルの名前の訳がない:', en); return m.group(0)
        return m.group(1) + '"' + SV_NAMES[en] + '"'
    os.makedirs(os.path.join(OUT, 'scripts'), exist_ok=True)
    open(os.path.join(OUT, 'scripts', 'arenas.txt'), 'wb').write(enc(re.sub(r'(longname\s+)"([^"]*)"', sv, src)))

    # bonus_strings.txt
    def tr_bonus(k, v):
        return ja.get('b:' + k)
    open(os.path.join(OUT, 'text', 'bonus_strings.txt'), 'wb').write(enc(kv_replace(rd(os.path.join(LOC, 'bonus_strings.txt')), tr_bonus, True)))

    # strings.txt / pickupnames.txt（順番で対応するので、引用符の中だけを差し替える）
    by_en = {x['en']: ja.get(x['id']) for x in master if x['kind'] == 'str'}
    for fn in ('strings.txt', 'pickupnames.txt'):
        def rep(m):
            t = by_en.get(m.group(1))
            return '"%s"' % t.replace('"', '”') if t else m.group(0)
        out = re.sub(r'"([^"]*)"', rep, rd(os.path.join(LOC, fn)))
        b = enc(out)
        if len(b) >= 20000: print(fn, 'が 20000 バイトを超える')
        open(os.path.join(OUT, 'text', fn), 'wb').write(b)

    # 文章（RealRTCW のもの）
    big = []
    for x in master:
        if x['kind'] != 'file' or x['id'] not in ja: continue
        b = enc(add_breaks(ja[x['id']]).replace('\n', '\r\n'))
        if len(b) >= 4000: big.append((x['where'][0], len(b)))
        open(os.path.join(OUT, 'text', 'EnglishUSA', x['where'][0]), 'wb').write(b)
    if big: print('4000 バイトを超える文章（ui の読み込み口は 4096 まで）:', big)

    # 元の RTCW の文章（RTCW 日本語化パッチで作ったもの）。RealRTCW に同じ名前があればそちらが優先
    mine = set(x['where'][0].lower() for x in master if x['kind'] == 'file')
    n = 0
    for p in glob.glob(os.path.join(RJP, 'build', 'pk3', 'text', 'EnglishUSA', '*.txt')):
        if os.path.basename(p).lower() in mine: continue
        b = open(p, 'rb').read()
        for c in b.decode('euc_jp'):
            if wide(c): chars.add(c)
        open(os.path.join(OUT, 'text', 'EnglishUSA', os.path.basename(p)), 'wb').write(b); n += 1
    print('RTCW の文章', n)

    # 字幕（マップごと）
    subs = {}
    for x in master:
        if x['kind'] == 'sub': subs[x['id']] = x
    sub_by_en = {x['en']: ja[x['id']] for x in subs.values() if x['id'] in ja}
    rp = os.path.join(RJP, 'text', 'subs_out', 's5.json')
    rtcw5 = json.load(open(rp, encoding='utf-8')) if os.path.exists(rp) else {}
    R = 'sound/scenaric/rocket/'
    SUB_EXTRA = {
        'Attention, all personnel. V2 rocket test to commence in...': rtcw5.get(R + 'ls_attention.wav'),
        '5... 4... 3... 2... 1...': rtcw5.get(R + 'ls_54321.wav'),
        'V2 rocket test complete. Telemetric operators, commence pre-launch calibration procedures.': rtcw5.get(R + 'ls_v2_test_complete.wav'),
        'Achtung! All launch supervisors report final readiness. V2 launch will commence in two minutes!': rtcw5.get(R + 'ls_2min.wav'),
        'Launch will commence in 30 seconds!': rtcw5.get(R + 'ls_30sec.wav'),
        'Launch aborted! All safety crews on station...!': rtcw5.get(R + 'ls_launch_aborted.wav'),
        'Achtung! Intruder alert! intruder alert! Security teams, report immediately!': rtcw5.get(R + 'ls_intruder.wav'),
        'Achtung, launch tower supervisor! Verify auto-release sequencer.': rtcw5.get(R + 'ls_tower.wav'),
        'Achtung! Fuel crews, complete final check of safety seals.': rtcw5.get(R + 'ls_fueling.wav'),
        "'38 Latour, '38 Latour... There is no such wine down here!": '38年のラトゥール、38年のラトゥール……そんなワインはここには無いぞ！',
    }
    SUB_EXTRA = {k: v for k, v in SUB_EXTRA.items() if v}
    for p in glob.glob(os.path.join(LOC, 'EnglishUSA', 'maps', '*.txt')):
        mp = os.path.basename(p)[:-4]
        def tr_sub(k, v):
            t = ja.get('u:%s:%s' % (mp, k))
            # 音声ファイル名や ' の入ったキーは extract.py が拾っていないので、同じ英語の訳か SUB_EXTRA を使う
            if t is None: t = sub_by_en.get(v) or SUB_EXTRA.get(v)
            if t is None and v.strip() and re.search('[A-Za-z]{3}', v) and not re.match(r'(buy_|\w+_buy)', k):
                print('字幕の訳がない', mp, k)
            if t is None or not v.strip(): return None
            w = wrap_sub(t)
            if blen(w) > 1000: print('字幕が 1000 バイトを超える（cgame は 1024 まで）', mp, k, blen(w))
            return w
        b = enc(kv_replace(rd(p), tr_sub, True, keypat=r'[^"\s{}]+'))
        if len(b) >= 19000: print('字幕が大きすぎる', mp, len(b))
        open(os.path.join(OUT, 'text', 'EnglishUSA', 'maps', mp + '.txt'), 'wb').write(b)

    # language.cfg（起動時に exec される）。字幕を出し、セーブの説明の言葉を日本語にする
    lang = 'set cg_drawSubtitles 1\r\nset svg_timestring "経過時間"\r\nset svg_healthstring "体力"\r\n'
    open(os.path.join(OUT, 'language.cfg'), 'wb').write(enc(lang))

    extra = os.path.join(ROOT, 'text', 'extra_chars.txt')
    if os.path.exists(extra):
        for c in open(extra, encoding='utf-8').read():
            if wide(c): chars.add(c)
    open(os.path.join(ROOT, 'build', 'chars.txt'), 'w', encoding='utf-8').write(''.join(sorted(chars)))
    print(len(chars), 'chars')

if __name__ == '__main__':
    main()
