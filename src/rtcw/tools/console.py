# 試験中のゲームのコンソール窓（クラス Wolf WinConsole、題名 RTCWJP TEST）の文字を読む
import ctypes, sys
from ctypes import wintypes
u = ctypes.windll.user32
h = u.FindWindowW('Wolf WinConsole', sys.argv[2] if len(sys.argv) > 2 else 'RTCWJP TEST')
out = []
def cb(h2, l):
    n = u.SendMessageW(h2, 0x000E, 0, 0)
    if n > 50:
        b = ctypes.create_unicode_buffer(n + 1); u.SendMessageW(h2, 0x000D, n + 1, b); out.append(b.value)
    return True
u.EnumChildWindows(h, ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)(cb), 0)
t = '\n'.join(out).replace('\r\n', '\n')
print(t[-int(sys.argv[1]) if len(sys.argv) > 1 else -3000:])
