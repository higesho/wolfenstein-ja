# PE を読んで、文字列・参照・逆アセンブルを調べる道具
import pefile, capstone, struct, re, sys
class Img:
    def __init__(s, path):
        s.pe = pefile.PE(path)
        s.base = s.pe.OPTIONAL_HEADER.ImageBase
        s.mem = bytearray(s.pe.get_memory_mapped_image())
        s.md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
        s.md.detail = False
        t = [x for x in s.pe.sections if x.Name.startswith(b'.text')][0]
        s.text = (s.base + t.VirtualAddress, s.base + t.VirtualAddress + t.Misc_VirtualSize)
    def rd(s, va, n): return bytes(s.mem[va - s.base: va - s.base + n])
    def u32(s, va): return struct.unpack('<I', s.rd(va, 4))[0]
    def cstr(s, va):
        o = va - s.base; e = s.mem.index(0, o); return bytes(s.mem[o:e])
    def find(s, pat):
        out = []; i = s.mem.find(pat)
        while i >= 0: out.append(s.base + i); i = s.mem.find(pat, i + 1)
        return out
    def str_va(s, txt):
        return [v for v in s.find(txt.encode() + b'\0') if v == s.base or s.mem[v - s.base - 1] == 0]
    def refs(s, va):
        return s.find(struct.pack('<I', va))
    def func_start(s, va):
        # 直前の CC/C3 埋めの後ろを関数の頭とみなす
        o = va - s.base
        while o > 0:
            if s.mem[o - 1] in (0xCC, 0x90) and (s.mem[o - 2] in (0xCC, 0x90, 0xC3) ): return s.base + o
            if s.mem[o-1]==0xC3 and s.mem[o] in (0x55,0x56,0x57,0x53,0x83,0x81,0x8B,0xD9,0xA1,0x6A,0x68):
                return s.base+o
            o -= 1
        return None
    def dis(s, va, n=40, stop_ret=True):
        out = []
        for ins in s.md.disasm(s.rd(va, n * 8), va):
            out.append('%08x  %-24s %s %s' % (ins.address, ins.bytes.hex(), ins.mnemonic, ins.op_str))
            n -= 1
            if n <= 0 or (stop_ret and ins.mnemonic == 'ret'): break
        return '\n'.join(out)
    def calls_to(s, target):
        out = []
        lo, hi = s.text
        m = s.mem
        for o in range(lo - s.base, hi - s.base - 5):
            if m[o] == 0xE8:
                d = struct.unpack('<i', m[o+1:o+5])[0]
                if s.base + o + 5 + d == target: out.append(s.base + o)
        return out
