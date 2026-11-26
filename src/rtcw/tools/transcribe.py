# sound/scenaric/ の会話の音声を書き起こす → work/transcript.json（{"sound/scenaric/x/y.wav": "英語"}）
import os, sys, json, zipfile
from faster_whisper import WhisperModel
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
MAIN = os.path.join(os.path.dirname(ROOT), 'Main')
SND = os.path.join(ROOT, 'work', 'snd')
files = {}
for pk in ['pak0.pk3', 'sp_pak1.pk3', 'sp_pak2.pk3', 'sp_pak3.pk3', 'sp_pak4.pk3']:
    z = zipfile.ZipFile(os.path.join(MAIN, pk))
    for n in z.namelist():
        l = n.lower()
        if l.startswith('sound/scenaric/') and l.endswith('.wav'):
            p = os.path.join(SND, l.replace('/', os.sep))
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, 'wb').write(z.read(n))
            files[l] = p
print(len(files), 'files', flush=True)
out = os.path.join(ROOT, 'work', 'transcript.json')
res = json.load(open(out, encoding='utf-8')) if os.path.exists(out) else {}
try:
    model = WhisperModel('large-v3', device='cuda', compute_type='float16')
except Exception as e:
    print('cuda なし', e, flush=True)
    model = WhisperModel('large-v3', device='cpu', compute_type='int8')
for i, (k, p) in enumerate(sorted(files.items())):
    if k in res: continue
    segs, info = model.transcribe(p, language='en', beam_size=5, vad_filter=False)
    res[k] = ' '.join(s.text.strip() for s in segs).strip()
    if i % 20 == 0:
        json.dump(res, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print(i, k, res[k], flush=True)
json.dump(res, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('done', len(res))
