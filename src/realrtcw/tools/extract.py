# 英語の文章を集めて text/master.json を作る（RTCW 日本語化パッチの訳があれば ref に入れる）
#   kind: key   text/text.txt のキーと言葉（メニュー）         id = k:キー
#         bonus text/bonus_strings.txt                          id = b:キー
#         str   text/strings.txt・pickupnames.txt の言葉       id = s:番号（同じ英語は 1 つ）
#         menu  メニューに直に書かれた英語                      id = m:番号
#         file  text/EnglishUSA/*.txt（字幕の maps/ 以外）     id = f:名前
#         sub   text/EnglishUSA/maps/*.txt の字幕               id = u:マップ:キー
import os, re, json, glob, zipfile
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
EN = os.path.join(ROOT, 'work', 'en')
LOC = os.path.join(EN, 'z_realrtcw_localization', 'text')
RTCW = os.path.join(os.path.dirname(os.path.dirname(ROOT)), 'Return to Castle Wolfenstein')
RJP = os.path.join(RTCW, '_jp')

def rd(p):
    return open(p, 'rb').read().decode('latin-1')

def kv_pairs(s):
    """{ KEY "value" ... } の並び（キーは引用符あり・なしの両方）"""
    return re.findall(r'^\s*"?([\w\-\.\?]+)"?\s+"((?:[^"\\]|\\.)*)"', s, flags=re.M)

def menu_raw(src):
    """メニューの text "..." のうち、@キーでも空でもない英語（位置つき）"""
    out = []
    for m in re.finditer(r'\btext\s+"([^"]*)"', src):
        t = m.group(1)
        if not t or t.startswith('@') or not re.search('[A-Za-z]', t): continue
        out.append((m.start(1), m.end(1), t))
    return out

# 表示に使われないもの（メニューの中で見えない仮の文字列）
SKIP_MENU = {'cover', 'savegameinfo', "no 'popup' or bad 'popup' specified in the entity", 'there is no script set for this clipboard'}

def rtcw_refs():
    """RTCW 版の訳: 英語 → 日本語（メニュー・短い文字列）と、ファイル名 → (英語, 日本語)"""
    m = json.load(open(os.path.join(RJP, 'text', 'master.json'), encoding='utf-8'))
    ja = json.load(open(os.path.join(RJP, 'text', 'ja', 'all.json'), encoding='utf-8'))
    by_en, files = {}, {}
    for x in m:
        j = ja.get(x['id'])
        if j is None: continue
        if x['kind'] == 'file': files[x['where'][0].lower()] = (x['en'], j)
        else: by_en.setdefault(x['en'], j)
    return by_en, files

def sound_map():
    """音の台本の名前 → wav（元のゲームの pk3 と RealRTCW の pk3。後のものが優先）"""
    paks = sorted(glob.glob(os.path.join(RTCW, 'Main', '*.pk3'))) + \
        [os.path.join(os.path.dirname(ROOT), 'Main', 'z_zzrealrtcw_scripts.pk3')]
    out = {}
    for pk in paks:
        z = zipfile.ZipFile(pk)
        for n in z.namelist():
            if not n.lower().endswith('.sounds'): continue
            s = re.sub(r'//[^\n]*', '', z.read(n).decode('latin-1'))
            for m in re.finditer(r'([\w\?\-\.]+)\s*\{([^}]*)\}', s):
                w = re.findall(r'\bsound\s+(\S+)', m.group(2))
                if w: out[m.group(1).lower()] = w[0].replace('\\', '/').lower()
    return out

def main():
    by_en, rfiles = rtcw_refs()
    subs_ja = {}
    for f in glob.glob(os.path.join(RJP, 'text', 'subs_out', '*.json')):
        subs_ja.update(json.load(open(f, encoding='utf-8')))
    snd = sound_map()
    master = []
    def add(id, kind, en, where, **kw):
        x = dict(id=id, kind=kind, en=en, where=where)
        x.update({k: v for k, v in kw.items() if v})
        master.append(x)

    for k, v in kv_pairs(rd(os.path.join(LOC, 'text.txt'))):
        add('k:' + k, 'key', v, ['text.txt'], ref=by_en.get(v))
    for k, v in kv_pairs(rd(os.path.join(LOC, 'bonus_strings.txt'))):
        add('b:' + k, 'bonus', v, ['bonus_strings.txt'])
    seen = {}
    for fn in ('strings.txt', 'pickupnames.txt'):
        for v in re.findall(r'"([^"]*)"', re.sub(r'//[^\n]*', '', rd(os.path.join(LOC, fn)))):
            if v in seen or not re.search('[A-Za-z]', v): continue
            seen[v] = 's:%04d' % len(seen)
            add(seen[v], 'str', v, [fn], ref=by_en.get(v))
    n = 0
    for p in sorted(glob.glob(os.path.join(EN, 'z_zrealrtcw_ui', 'ui', '*.menu')) + glob.glob(os.path.join(EN, 'z_zrealrtcw_ui', 'ui', 'hud', '*.menu'))):
        for a, b, t in menu_raw(rd(p)):
            if t in SKIP_MENU or any(x['kind'] == 'menu' and x['en'] == t for x in master): continue
            add('m:%03d' % n, 'menu', t, [os.path.relpath(p, os.path.join(EN, 'z_zrealrtcw_ui')).replace(os.sep, '/')], ref=by_en.get(t)); n += 1
    for p in sorted(glob.glob(os.path.join(LOC, 'EnglishUSA', '*.txt'))):
        name = os.path.basename(p)
        en = rd(p).replace('\r\n', '\n')
        if not en.strip(): continue
        r = rfiles.get(name.lower())
        add('f:' + name, 'file', en, [name], ref=r[1] if r and r[0] == en else None, ref_old=r[1] if r and r[0] != en else None)
    for p in sorted(glob.glob(os.path.join(LOC, 'EnglishUSA', 'maps', '*.txt'))):
        mp = os.path.basename(p)[:-4]
        for k, v in kv_pairs(rd(p)):
            if not v.strip(): continue
            w = snd.get(k.lower())
            add('u:%s:%s' % (mp, k), 'sub', v, [mp], wav=w, ref=subs_ja.get(w) if w else None)
    json.dump(master, open(os.path.join(ROOT, 'text', 'master.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    import collections
    c = collections.Counter(x['kind'] for x in master)
    r = collections.Counter(x['kind'] for x in master if x.get('ref'))
    print(len(master), dict(c), 'ref', dict(r))

if __name__ == '__main__':
    main()
