# DLL の中に直に書かれた英語の差し替え表（text/dll_strings.json）から build/strings.bin を作り、使った字を build/chars.txt に足す
#   kind: 1 = uix86.dll, 2 = cgamex86.dll, 3 = qagamex86.dll
#   make_text.py のあと、make_font.py の前に動かす
import os, json, struct
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))

def main():
    ents = json.load(open(os.path.join(ROOT, 'text', 'dll_strings.json'), encoding='utf-8'))
    out = struct.pack('<I', len(ents))
    chars = set()
    for e in ents:
        en = e['en'].encode('latin-1')
        ja = e['ja'].encode('euc_jp')
        chars |= set(c for c in e['ja'] if ord(c) > 0x7F)
        out += struct.pack('<BH', e['kind'], len(en)) + en + struct.pack('<H', len(ja)) + ja
    open(os.path.join(ROOT, 'build', 'strings.bin'), 'wb').write(out)
    cp = os.path.join(ROOT, 'build', 'chars.txt')
    old = open(cp, encoding='utf-8').read() if os.path.exists(cp) else ''
    open(cp, 'w', encoding='utf-8').write(''.join(sorted(set(old) | chars)))
    print(len(ents), 'strings', len(out), 'bytes')

if __name__ == '__main__':
    main()
