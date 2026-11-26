# 書き起こし（work/transcript.json）と .sounds の定義から、字幕にする会話の一覧 text/subs_master.json を作る
#   voice のチャンネルで鳴る音、または .sounds に無い scenaric の音（スクリプトから直接鳴らすもの）を候補にする
import os, re, json, zipfile, wave
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
MAIN = os.path.join(os.path.dirname(ROOT), 'Main')

def sound_defs():
    d = {}
    for pk in ['pak0.pk3', 'sp_pak1.pk3', 'sp_pak2.pk3', 'sp_pak3.pk3', 'sp_pak4.pk3']:
        z = zipfile.ZipFile(os.path.join(MAIN, pk))
        for n in z.namelist():
            if not n.lower().endswith('.sounds'): continue
            t = re.sub(r'//[^\n]*', '', z.read(n).decode('latin-1'))
            for m in re.finditer(r'(\S+)\s*\{([^}]*)\}', t):
                body = m.group(2).lower()
                ch = 'voice' if re.search(r'\bvoice\b', body) else 'other'
                for w in re.findall(r'sound\s+(\S+\.wav)', body):
                    d[w.replace(chr(92), '/')] = (ch, m.group(1), os.path.basename(n))
    return d

def duration(k):
    p = os.path.join(ROOT, 'work', 'snd', k.replace('/', os.sep))
    try:
        with wave.open(p) as w: return w.getnframes() / w.getframerate()
    except Exception:
        return 0

# voice 以外のチャンネルで鳴るが、せりふ・場内放送・無線なので字幕にする音
ALSO = {'church/dispatch.wav', 'crypt1/chase.wav', 'rocket/mech1pa_stand_clear.wav'} |     {'rocket/ls_%s.wav' % x for x in ('1098765sec', '15sec', '1min', '1min30sec', '2min', '30sec', '54321', 'attention',
                                       'fueling', 'intruder', 'launch', 'launch_aborted', 'tower', 'v2_test_complete')} |     {'sfm/tank_com_%02d.wav' % i for i in range(1, 10)}

def main():
    tr = json.load(open(os.path.join(ROOT, 'work', 'transcript.json'), encoding='utf-8'))
    defs = sound_defs()
    out = []
    for k in sorted(tr):
        t = tr[k].strip()
        ch, name, src = defs.get(k, ('none', '', ''))
        if ch == 'other' and k.split('/', 2)[2] not in ALSO: continue
        if not re.search(r'[A-Za-z]{2}', t): continue
        out.append({'id': k, 'en': t, 'sec': round(duration(k), 2), 'name': name, 'map': k.split('/')[2]})
    json.dump(out, open(os.path.join(ROOT, 'text', 'subs_master.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(len(out), 'lines', sum(len(x['en']) for x in out), 'chars')

if __name__ == '__main__':
    main()
