# 試験用の道具: 試験版の DLL を入れて RealRTCW を起動し、固有のウインドウ名「RRJP TEST」で画面を取ったり命令を送ったりする。
#   python rt.py start [追加の起動引数...]
#   python rt.py cmd "コンソールのコマンド" ["!key 13" ...]
#   python rt.py shot 名前          → _jp/capture/名前.png（ゲームの screenshot コマンド）
#   python rt.py wshot 名前         → 窓の中身を PrintWindow で撮る
#   python rt.py stop / focus / log / con
# セーブや設定は _jp/work/home に書かせる（ふだんの Documents\RealRTCW には触れない）。
import os, sys, time, shutil, subprocess, ctypes, glob
from ctypes import wintypes
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
GAME = os.path.dirname(ROOT)
HOME = os.path.join(ROOT, 'work', 'home')
TITLE = 'RRJP TEST'
EXE = 'RealRTCW.x64.exe'
CAP = os.path.join(ROOT, 'capture')
u32 = ctypes.windll.user32
gdi = ctypes.windll.gdi32
u32.SetProcessDPIAware()

def hwnd():
    return u32.FindWindowW(None, TITLE)

def start(extra):
    stop()
    shutil.copy(os.path.join(ROOT, 'build', 'test', 'winmm.dll'), os.path.join(GAME, 'winmm.dll'))
    shutil.copy(os.environ.get('PK3') or os.path.join(ROOT, 'build', 'jp.pk3'), os.path.join(GAME, 'rrjp_test.pk3'))
    shutil.copy(os.path.join(ROOT, 'build', 'glyphmap.bin'), os.path.join(GAME, 'rrjp_glyph.bin'))
    os.makedirs(HOME, exist_ok=True)
    # 前回を強制終了すると次の起動で「安全な画面設定にするか」と聞かれるので、その目印を消す
    for p in glob.glob(os.path.join(HOME, '**', '*.pid'), recursive=True): os.remove(p)
    args = [os.path.join(GAME, EXE), '+set', 'fs_homepath', HOME, '+set', 'r_fullscreen', '0', '+set', 'r_mode', '-1',
            '+set', 'r_customwidth', '1280', '+set', 'r_customheight', '720',
            '+set', 'com_introplayed', '1', '+set', 'r_ignorehwgamma', '1'] + extra
    subprocess.Popen(args, cwd=GAME)
    for i in range(90):
        time.sleep(1)
        if hwnd(): print('window up', i); time.sleep(1); focus(); return
    print('no window')

def focus():
    """固有の題名の窓を手前に出す"""
    h = hwnd()
    if not h: return
    fg = u32.GetForegroundWindow()
    t1 = u32.GetWindowThreadProcessId(fg, None); t2 = u32.GetWindowThreadProcessId(h, None)
    u32.keybd_event(0x12, 0, 0, 0); u32.keybd_event(0x12, 0, 2, 0)
    u32.AttachThreadInput(t1, t2, True)
    u32.ShowWindow(h, 9); u32.SetForegroundWindow(h); u32.BringWindowToTop(h)
    u32.AttachThreadInput(t1, t2, False)

def stop():
    subprocess.run(['taskkill', '/f', '/im', EXE], capture_output=True)
    time.sleep(1)

def cmd(lines):
    p = os.path.join(GAME, 'rrjp_cmd.txt')
    for i in range(50):
        if not os.path.exists(p): break
        time.sleep(0.1)
    with open(p, 'w', encoding='latin-1') as f:
        for l in lines: f.write(l + '\n')

def shot(name):
    """ゲーム自身の screenshot コマンドで撮る（窓が隠れていても撮れる）"""
    from PIL import Image
    d = os.path.join(HOME, 'Main', 'screenshots')
    if os.path.isdir(d):
        for f in os.listdir(d): os.remove(os.path.join(d, f))
    cmd(['screenshotJPEG' if os.environ.get('JPG') else 'screenshot'])
    for i in range(50):
        time.sleep(0.2)
        fs = os.listdir(d) if os.path.isdir(d) else []
        if fs:
            time.sleep(0.5)
            os.makedirs(CAP, exist_ok=True)
            p = os.path.join(CAP, name + '.png')
            Image.open(os.path.join(d, fs[0])).convert('RGB').save(p); print(p); return
    print('no screenshot')

def wshot(name):
    from PIL import Image
    h = hwnd()
    if not h: print('no window'); return
    r = wintypes.RECT(); u32.GetClientRect(h, ctypes.byref(r))
    w, hh = r.right, r.bottom
    wdc = u32.GetWindowDC(h); dc = gdi.CreateCompatibleDC(wdc)
    bmp = gdi.CreateCompatibleBitmap(wdc, w, hh); gdi.SelectObject(dc, bmp)
    u32.PrintWindow(h, dc, 3)
    class BI(ctypes.Structure):
        _fields_ = [('biSize', ctypes.c_uint32), ('biWidth', ctypes.c_int32), ('biHeight', ctypes.c_int32), ('biPlanes', ctypes.c_uint16),
                    ('biBitCount', ctypes.c_uint16), ('biCompression', ctypes.c_uint32), ('biSizeImage', ctypes.c_uint32),
                    ('a', ctypes.c_int32), ('b', ctypes.c_int32), ('c', ctypes.c_uint32), ('d', ctypes.c_uint32)]
    bi = BI(40, w, -hh, 1, 32, 0, 0, 0, 0, 0, 0)
    buf = ctypes.create_string_buffer(w * hh * 4)
    gdi.GetDIBits(dc, bmp, 0, hh, buf, ctypes.byref(bi), 0)
    gdi.DeleteObject(bmp); gdi.DeleteDC(dc); u32.ReleaseDC(h, wdc)
    im = Image.frombuffer('RGBA', (w, hh), buf, 'raw', 'BGRA', 0, 1).convert('RGB')
    os.makedirs(CAP, exist_ok=True)
    p = os.path.join(CAP, name + '.png'); im.save(p); print(p, im.size)

def con():
    """ゲームのコンソールの記録（condump）を出す"""
    p = os.path.join(HOME, 'Main', 'rrjp_con.txt')
    if os.path.exists(p): os.remove(p)
    cmd(['condump rrjp_con.txt'])
    for i in range(30):
        time.sleep(0.2)
        if os.path.exists(p):
            time.sleep(0.3); print(open(p, encoding='latin-1').read()[-6000:]); return
    print('no condump')

if __name__ == '__main__':
    c = sys.argv[1]
    if c == 'start': start(sys.argv[2:])
    elif c == 'stop': stop()
    elif c == 'focus': focus()
    elif c == 'cmd': cmd(sys.argv[2:])
    elif c == 'shot': shot(sys.argv[2])
    elif c == 'wshot': wshot(sys.argv[2])
    elif c == 'con': con()
    elif c == 'log': print(open(os.path.join(GAME, 'rrjp_log.txt'), encoding='latin-1').read()[-4000:])
