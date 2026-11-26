import ctypes, sys, time
u = ctypes.windll.user32
w = u.FindWindowW(None, "RRJP TEST")
vk = int(sys.argv[1], 0)
sc = u.MapVirtualKeyW(vk, 0)
u.PostMessageW(w, 0x100, vk, 1 | (sc << 16))
time.sleep(0.05)
u.PostMessageW(w, 0x101, vk, 1 | (sc << 16) | 0xC0000000)
