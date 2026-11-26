# 動いている WolfSP.exe のメモリから exe のイメージを読み出す（SteamStub をほどいた後の姿）
import ctypes, subprocess, sys, os
k = ctypes.windll.kernel32
out = subprocess.run(['tasklist', '/fi', 'imagename eq WolfSP.exe', '/fo', 'csv', '/nh'], capture_output=True, text=True).stdout
pid = int(out.split(',')[1].strip('"'))
h = k.OpenProcess(0x0410, False, pid)
size = 0xdce000
buf = ctypes.create_string_buffer(size)
data = bytearray()
for off in range(0, size, 0x1000):
    b = ctypes.create_string_buffer(0x1000); n = ctypes.c_size_t()
    if k.ReadProcessMemory(h, ctypes.c_void_p(0x400000 + off), b, 0x1000, ctypes.byref(n)): data += b.raw
    else: data += b'\0' * 0x1000
open(os.path.join(os.path.dirname(__file__), '..', 'work', 'wolfsp_mem.bin'), 'wb').write(data)
print(len(data))
