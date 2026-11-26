# build/strings.bin を作る（DLL の strings.c が読む）
#   kind 1/2/3: ui / cgame / qagame の DLL に直に書かれた英語（text/dll_strings.json: [{kind, en, ja}]）
#   kind 4    : メニューに直に書かれた英語の言葉（master.json の menu。メニューを読むときに置き換える）
import os, json, struct
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))

def main():
    master = json.load(open(os.path.join(ROOT, 'text', 'master.json'), encoding='utf-8'))
    ja = json.load(open(os.path.join(ROOT, 'text', 'ja', 'all.json'), encoding='utf-8'))
    items = []
    p = os.path.join(ROOT, 'text', 'dll_strings.json')
    if os.path.exists(p):
        for x in json.load(open(p, encoding='utf-8')): items.append((x['kind'], x['en'], x['ja']))
    for x in master:
        if x['kind'] == 'menu' and x['id'] in ja: items.append((4, x['en'], ja[x['id']]))
    out = bytearray(struct.pack('<I', len(items)))
    chars = set()
    for k, en, j in items:
        e = en.encode('latin-1'); jb = j.replace('～', '〜').encode('euc_jp')
        chars.update(c for c in j if ord(c) >= 0x80)
        out += struct.pack('<BH', k, len(e)) + e + struct.pack('<H', len(jb)) + jb
    open(os.path.join(ROOT, 'build', 'strings.bin'), 'wb').write(out)
    # 使った字を chars.txt に足す
    cp = os.path.join(ROOT, 'build', 'chars.txt')
    old = set(open(cp, encoding='utf-8').read()) if os.path.exists(cp) else set()
    open(cp, 'w', encoding='utf-8').write(''.join(sorted(old | chars)))
    print(len(items), 'strings')

if __name__ == '__main__':
    main()
