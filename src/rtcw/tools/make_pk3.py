# build/pk3/ の中身を build/zzjp.pk3 にまとめる
import os, zipfile
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
src = os.path.join(ROOT, 'build', 'pk3')
out = os.path.join(ROOT, 'build', 'zzjp.pk3')
with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for d, _, fs in os.walk(src):
        for f in sorted(fs):
            p = os.path.join(d, f)
            a = os.path.relpath(p, src).replace(os.sep, '/')
            zi = zipfile.ZipInfo(a, (2002, 1, 1, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(zi, open(p, 'rb').read())
print(out, os.path.getsize(out))
