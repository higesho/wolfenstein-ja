/* Return to Castle Wolfenstein 日本語化パッチ（winmm.dll）
 *
 * - 日本語のデータ（メニュー・文章・フォントの表・字の画像）は zzjp.pk3 にまとめて DLL に入れてある。
 *   起動時に %LOCALAPPDATA%\RTCW_JP\zzjp.pk3 に書き出し、Main フォルダにあるように見せてゲームに読ませる。
 * - 文章は EUC-JP。フォントの表では 0xA1-0xFE を「日本語の字の半分」の印（jpfont/mark）にしてある。
 *   ui と cgame の描画の呼び出し（syscall）に割り込み、印の 2 つ組を日本語の字 1 つに描き換える。
 */
#include <windows.h>
#include <stdio.h>
#include <string.h>
#include "resource.h"

void proxy_init(void);
void strings_apply(HMODULE mod, int kind);

static HMODULE g_self;
static char g_gamedir[MAX_PATH];
static char g_pk3[MAX_PATH];

typedef int (__cdecl *sys_t)(int, ...);

/* 字の番号表 */
int g_cell = 48, g_page = 2048, g_npages = 0, g_perrow, g_perpage;
unsigned short g_gmap[94 * 94];
void subs_load(void *data, DWORD size);
void subs_register(const char *name, int handle);
void subs_sound(int handle);
void subs_stream(const char *name);
void subs_reset(void);
void subs_frame(sys_t sys, int time);

#ifdef RTCWJP_TEST
static FILE *g_log;
void jlog(const char *fmt, ...)
{
    va_list ap;
    if (!g_log) {
        char p[MAX_PATH];
        sprintf(p, "%s\\rtcwjp_log.txt", g_gamedir);
        g_log = fopen(p, "w");
        if (!g_log) return;
    }
    va_start(ap, fmt); vfprintf(g_log, fmt, ap); va_end(ap);
    fputc('\n', g_log); fflush(g_log);
}
#else
#define jlog(...) ((void)0)
#endif

static void *res_data(int id, DWORD *size)
{
    HRSRC r = FindResourceA(g_self, MAKEINTRESOURCEA(id), (LPCSTR)RT_RCDATA);
    HGLOBAL g;
    if (!r) return NULL;
    g = LoadResource(g_self, r);
    if (!g) return NULL;
    *size = SizeofResource(g_self, r);
    return LockResource(g);
}

#ifdef RTCWJP_TEST
/* 試験版は DLL のそばのファイルを優先する（作り直しのたびに DLL を作らなくてよいように） */
static void *file_data(const char *name, DWORD *size)
{
    char p[MAX_PATH]; FILE *f; void *buf; long n;
    sprintf(p, "%s\\%s", g_gamedir, name);
    f = fopen(p, "rb");
    if (!f) return NULL;
    fseek(f, 0, SEEK_END); n = ftell(f); fseek(f, 0, SEEK_SET);
    buf = malloc(n);
    fread(buf, 1, n, f); fclose(f);
    *size = n;
    return buf;
}
#endif

static void load_subs(void)
{
    DWORD n = 0;
    void *d = NULL;
#ifdef RTCWJP_TEST
    d = file_data("rtcwjp_subs.bin", &n);
#endif
    if (!d) d = res_data(IDR_SUBS, &n);
    subs_load(d, n);
}

static void load_glyphmap(void)
{
    DWORD n = 0;
    unsigned char *d = NULL;
#ifdef RTCWJP_TEST
    d = file_data("rtcwjp_glyph.bin", &n);
#endif
    if (!d) d = res_data(IDR_GLYPHMAP, &n);
    if (!d || n < 6 + sizeof(g_gmap)) return;
    g_cell = *(unsigned short *)d;
    g_page = *(unsigned short *)(d + 2);
    g_npages = *(unsigned short *)(d + 4);
    memcpy(g_gmap, d + 6, sizeof(g_gmap));
    g_perrow = g_page / g_cell;
    g_perpage = g_perrow * g_perrow;
}

/* zzjp.pk3 を %LOCALAPPDATA%\RTCW_JP に書き出す（中身が同じなら書かない） */
static void write_pk3(void)
{
    DWORD n = 0, got;
    void *d = NULL;
    char dir[MAX_PATH];
    HANDLE h;
#ifdef RTCWJP_TEST
    d = file_data("rtcwjp_test.pk3", &n);
#endif
    if (!d) d = res_data(IDR_PK3, &n);
    if (!d) return;
    if (!GetEnvironmentVariableA("LOCALAPPDATA", dir, MAX_PATH)) GetTempPathA(MAX_PATH, dir);
    strcat(dir, "\\RTCW_JP");
    CreateDirectoryA(dir, NULL);
    sprintf(g_pk3, "%s\\zzjp.pk3", dir);
    h = CreateFileA(g_pk3, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING, 0, NULL);
    if (h != INVALID_HANDLE_VALUE) {
        DWORD sz = GetFileSize(h, NULL);
        int same = 0;
        if (sz == n) {
            void *old = malloc(n);
            if (old && ReadFile(h, old, n, &got, NULL) && got == n && !memcmp(old, d, n)) same = 1;
            free(old);
        }
        CloseHandle(h);
        if (same) return;
    }
    h = CreateFileA(g_pk3, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, 0, NULL);
    if (h == INVALID_HANDLE_VALUE) { g_pk3[0] = 0; return; }
    WriteFile(h, d, n, &got, NULL);
    CloseHandle(h);
}

/* ---------------- syscall への割り込み ---------------- */

typedef int (__cdecl *draw_t)(int, float, float, float, float, float, float, float, float, int);
typedef int (__cdecl *reg_t)(int, const char *);

typedef struct {
    sys_t real;
    int cmdDraw, cmdRegNoMip;
    int mark;
    int pages[16];
} mod_t;

static mod_t M_ui = { 0, 31, 22 };
static mod_t M_cg = { 0, 62, 74 };
static int g_hud = -1;           /* gfx/2d/hudchars（cgame の CG_DrawChar の字の画像） */

/* 描きかけの「字の前半」。影付きの文字は「前半の影・前半・後半の影・後半」の順に来るので、
 * 高さ（y）が同じで右にある印を後半とみなして組にする。 */
typedef struct { int on, code; float x, y, w, h; } half_t;
#define NHALF 4
static half_t g_half[NHALF];
static int g_half_next;

static void jp_register(mod_t *M)
{
    char name[32];
    int i;
    M->mark = ((reg_t)M->real)(M->cmdRegNoMip, "jpfont/mark");
    for (i = 0; i < g_npages && i < 16; i++) {
        sprintf(name, "jpfont/p%d", i);
        M->pages[i] = ((reg_t)M->real)(M->cmdRegNoMip, name);
    }
    jlog("register mark=%d p0=%d", M->mark, M->pages[0]);
}

static int jp_draw(mod_t *M, float x, float y, float w, float h, float s1, float t1, float s2, float t2, int sh)
{
    int code = -1, hud = 0;
    draw_t draw = (draw_t)M->real;
    if (sh && sh == M->mark) {
        code = (int)(s1 + 0.5f);
    } else if (sh && sh == g_hud) {
        int col = (int)(s1 * 16.0f + 0.5f), row = (int)(t1 * 16.0f + 0.5f);
        code = row * 16 + col;
        hud = 1;
    }
    if (code >= 0xA1 && code <= 0xFE) {
        int idx, g, page, cell, i;
        float X, Y, W, H, cs;
        half_t *p = NULL;
        for (i = 0; i < NHALF; i++) {
            half_t *q = &g_half[i];
            if (q->on && q->y > y - 0.5f && q->y < y + 0.5f && x > q->x + 0.01f) { p = q; break; }
        }
        if (!p) {
            p = &g_half[g_half_next]; g_half_next = (g_half_next + 1) % NHALF;
            p->on = 1; p->code = code; p->x = x; p->y = y; p->w = w; p->h = h;
            return 0;
        }
        p->on = 0;
        idx = (p->code - 0xA1) * 94 + (code - 0xA1);
        g = g_gmap[idx];
        if (g == 0xFFFF || !g_npages) return 0;
        page = g / g_perpage; cell = g % g_perpage;
        X = p->x; Y = p->y; W = x + w - p->x; H = p->h > h ? p->h : h;
        if (hud) {
            /* 2 マス分の横長の枠: 正方形にして真ん中に置く */
            if (W > H) { X += (W - H) / 2; W = H; }
            else if (H > W) { Y += (H - W) / 2; H = W; }
        }
        cs = (float)g_cell / g_page;
        return draw(M->cmdDraw, X, Y, W, H,
                    (cell % g_perrow) * cs, (cell / g_perrow) * cs,
                    (cell % g_perrow + 1) * cs, (cell / g_perrow + 1) * cs, M->pages[page]);
    }
    memset(g_half, 0, sizeof(g_half));
    return draw(M->cmdDraw, x, y, w, h, s1, t1, s2, t2, sh);
}

static int __cdecl ui_draw(int cmd, float x, float y, float w, float h, float s1, float t1, float s2, float t2, int sh)
{
    return jp_draw(&M_ui, x, y, w, h, s1, t1, s2, t2, sh);
}
static int __cdecl cg_draw(int cmd, float x, float y, float w, float h, float s1, float t1, float s2, float t2, int sh)
{
    return jp_draw(&M_cg, x, y, w, h, s1, t1, s2, t2, sh);
}
static int __cdecl ui_font(int cmd, const char *name, int size, void *font)
{
    int r = M_ui.real(cmd, name, size, font);
    jp_register(&M_ui);
    return r;
}
static int __cdecl cg_font(int cmd, const char *name, int size, void *font)
{
    int r = M_cg.real(cmd, name, size, font);
    jp_register(&M_cg);
    return r;
}
static int __cdecl cg_regshader(int cmd, const char *name)
{
    int r = ((reg_t)M_cg.real)(cmd, name);
    if (name && !_stricmp(name, "gfx/2d/hudchars")) g_hud = r;
    return r;
}

static int __cdecl cg_regsound(int cmd, const char *name)
{
    int r = ((reg_t)M_cg.real)(cmd, name);
    subs_register(name, r);
    return r;
}
static int __cdecl cg_startsound(int cmd, void *org, int ent, int ch, int sfx, int flags)
{
    subs_sound(sfx);
    return M_cg.real(cmd, org, ent, ch, sfx, flags);
}
static int __cdecl cg_stream(int cmd, const char *intro, const char *loop, int ent, int ch, int att)
{
    subs_stream(intro);
    return M_cg.real(cmd, intro, loop, ent, ch, att);
}

static __declspec(naked) int ui_sys(void)
{
    __asm {
        mov eax, [esp + 4]
        cmp eax, 31
        je d_
        cmp eax, 65
        je f_
        jmp dword ptr [M_ui.real]
    d_: jmp ui_draw
    f_: jmp ui_font
    }
}
static __declspec(naked) int cg_sys(void)
{
    __asm {
        mov eax, [esp + 4]
        cmp eax, 62
        je d_
        cmp eax, 50
        je f_
        cmp eax, 47
        je r_
        cmp eax, 39
        je rs_
        cmp eax, 31
        je ss_
        cmp eax, 32
        je ss_
        cmp eax, 43
        je st_
        jmp dword ptr [M_cg.real]
    d_: jmp cg_draw
    f_: jmp cg_font
    r_: jmp cg_regshader
    rs_: jmp cg_regsound
    ss_: jmp cg_startsound
    st_: jmp cg_stream
    }
}

/* ---------------- dllEntry / vmMain ---------------- */

typedef void (__cdecl *dllentry_t)(void *);
typedef int (__cdecl *vmmain_t)(int, int, int, int, int, int, int, int, int, int, int, int, int);
static dllentry_t ui_entry, cg_entry;
static vmmain_t ui_main, cg_main;

static void __cdecl ui_dllEntry(void *sys) { M_ui.real = (sys_t)sys; ui_entry((void *)ui_sys); }
static void __cdecl cg_dllEntry(void *sys) { M_cg.real = (sys_t)sys; cg_entry((void *)cg_sys); }

#ifdef RTCWJP_TEST
void test_poll(int cg, sys_t sys, vmmain_t vm);
#endif

static HMODULE g_uimod;
/* ui の syscall の入口（割り込んでいないときは uix86.dll の中の変数から読む） */
static sys_t ui_sysptr(void)
{
    if (M_ui.real) return M_ui.real;
    return g_uimod ? *(sys_t *)((char *)g_uimod + 0x2e010) : NULL;
}

static HMODULE g_cgmod;
static sys_t cg_sysptr(void)
{
    if (M_cg.real) return M_cg.real;
    return g_cgmod ? *(sys_t *)((char *)g_cgmod + 0x6c6a8) : NULL;
}

static int __cdecl ui_vmMain(int c, int a, int b, int d, int e, int f, int g, int h, int i, int j, int k, int l, int m)
{
#ifdef RTCWJP_TEST
    if (c == 5 /* UI_REFRESH */) test_poll(0, ui_sysptr(), ui_main);
#endif
    return ui_main(c, a, b, d, e, f, g, h, i, j, k, l, m);
}
static int __cdecl cg_vmMain(int c, int a, int b, int d, int e, int f, int g, int h, int i, int j, int k, int l, int m)
{
#ifdef RTCWJP_TEST
    if (c == 3 /* CG_DRAW_ACTIVE_FRAME */) test_poll(1, cg_sysptr(), NULL);
#endif
    if (c == 0 /* CG_INIT */) subs_reset();
    if (c == 3 /* CG_DRAW_ACTIVE_FRAME */ && M_cg.real) {
        int r = cg_main(c, a, b, d, e, f, g, h, i, j, k, l, m);
        subs_frame(M_cg.real, a);
        return r;
    }
    return cg_main(c, a, b, d, e, f, g, h, i, j, k, l, m);
}

/* cgame の CG_Text_Width / Height / Paint は字を符号付きで表の番号にしているので、符号なしに直す */
static void patch_cgame(HMODULE mod)
{
    static const DWORD rva[] = { 0x8d4a, 0x8e29, 0x8fe6 };
    int i;
    for (i = 0; i < 3; i++) {
        unsigned char *p = (unsigned char *)mod + rva[i];
        DWORD old;
        if (p[0] == 0x0F && p[1] == 0xBE) {
            VirtualProtect(p, 2, PAGE_EXECUTE_READWRITE, &old);
            p[1] = 0xB6;
            VirtualProtect(p, 2, old, &old);
        }
    }
}

static int module_kind(HMODULE h)
{
    char p[MAX_PATH], *b;
    if (!GetModuleFileNameA(h, p, MAX_PATH)) return 0;
    b = strrchr(p, '\\'); b = b ? b + 1 : p;
    if (!_stricmp(b, "uix86.dll")) return 1;
    if (!_stricmp(b, "cgamex86.dll")) return 2;
    if (!_stricmp(b, "qagamex86.dll")) return 3;
    return 0;
}

/* ---------------- Windows の関数への割り込み（exe の import 表を書き換える） ---------------- */

static FARPROC (WINAPI *r_GetProcAddress)(HMODULE, LPCSTR);
static HANDLE (WINAPI *r_CreateFileA)(LPCSTR, DWORD, DWORD, LPSECURITY_ATTRIBUTES, DWORD, DWORD, HANDLE);
static HANDLE (WINAPI *r_FindFirstFileA)(LPCSTR, LPWIN32_FIND_DATAA);
static BOOL (WINAPI *r_FindNextFileA)(HANDLE, LPWIN32_FIND_DATAA);
static HWND (WINAPI *r_CreateWindowExA)(DWORD, LPCSTR, LPCSTR, DWORD, int, int, int, int, HWND, HMENU, HINSTANCE, LPVOID);

#ifdef RTCWJP_TEST
/* 調べ用: FS_FileForHandle（exe 0x41f540）に範囲外のハンドルが来たら、スタックの中のコードらしい値を記録する */
static DWORD g_ffh_back = 0x41f545;
static void __cdecl ffh_log(DWORD *sp)
{
    int i;
    char b[1024]; int n = 0;
    n += sprintf(b + n, "FS_FileForHandle(%d) stack:", (int)sp[1]);
    for (i = 0; i < 64 && n < 900; i++) {
        DWORD v = sp[i];
        if ((v > 0x401000 && v < 0x4d7000) || (v > 0x20000000 && v < 0x200a0000) || (v > 0x30000000 && v < 0x30070000) || (v > 0x40000000 && v < 0x40030000))
            n += sprintf(b + n, " [%d]%08lx", i, v);
    }
    jlog("%s", b);
}
static __declspec(naked) void ffh_hook(void)
{
    __asm {
        mov eax, [esp + 4]
        cmp eax, 0
        jl bad
        cmp eax, 0x40
        jle ok
    bad:
        push esp
        call ffh_log
        add esp, 4
    ok:
        push esi
        mov esi, [esp + 8]
        jmp dword ptr [g_ffh_back]
    }
}
static void test_patch_exe(void)
{
    static int done;
    unsigned char *p = (unsigned char *)0x41f540;
    DWORD old;
    if (done) return;
    done = 1;
    if (p[0] != 0x56 || p[1] != 0x8b || p[2] != 0x74) { jlog("ffh: bytes differ"); return; }
    VirtualProtect(p, 5, PAGE_EXECUTE_READWRITE, &old);
    p[0] = 0xE9; *(DWORD *)(p + 1) = (DWORD)ffh_hook - (DWORD)(p + 5);
    VirtualProtect(p, 5, old, &old);
}
#endif

static FARPROC WINAPI h_GetProcAddress(HMODULE h, LPCSTR name)
{
    FARPROC r = r_GetProcAddress(h, name);
#ifdef RTCWJP_TEST
    test_patch_exe();
#endif
    if (r && HIWORD(name)) {
        int k = module_kind(h);
        if (k == 1) g_uimod = h;
        if (k == 2) g_cgmod = h;
        if (k == 1 || k == 2) {
            if (!strcmp(name, "dllEntry")) {
                jlog("dllEntry kind=%d base=%p", k, h);
#ifdef RTCWJP_TEST
                if (!g_pk3[0]) return r;
#endif
                strings_apply(h, k);
                if (k == 1) { ui_entry = (dllentry_t)r; return (FARPROC)ui_dllEntry; }
                patch_cgame(h);
                cg_entry = (dllentry_t)r; return (FARPROC)cg_dllEntry;
            }
            if (!strcmp(name, "vmMain")) {
                if (k == 1) { ui_main = (vmmain_t)r; return (FARPROC)ui_vmMain; }
                cg_main = (vmmain_t)r; return (FARPROC)cg_vmMain;
            }
        } else if (k == 3 && !strcmp(name, "dllEntry")) {
            strings_apply(h, k);
        }
    }
    return r;
}

static int is_jp_pk3(LPCSTR p)
{
    size_t n = p ? strlen(p) : 0;
    return n >= 10 && !_stricmp(p + n - 10, "\\zz~jp.pk3");
}

static HANDLE WINAPI h_CreateFileA(LPCSTR p, DWORD a, DWORD s, LPSECURITY_ATTRIBUTES sa, DWORD c, DWORD f, HANDLE t)
{
    if (g_pk3[0] && is_jp_pk3(p)) {
        jlog("open pk3 %s", p);
        return r_CreateFileA(g_pk3, GENERIC_READ, FILE_SHARE_READ, sa, OPEN_EXISTING, f, t);
    }
    return r_CreateFileA(p, a, s, sa, c, f, t);
}

static HANDLE g_find;      /* Main\*.pk3 を探しているハンドル */
static int g_find_add;

static HANDLE WINAPI h_FindFirstFileA(LPCSTR pat, LPWIN32_FIND_DATAA d)
{
    HANDLE h = r_FindFirstFileA(pat, d);
    size_t n = pat ? strlen(pat) : 0;
    if (h != INVALID_HANDLE_VALUE && g_pk3[0] &&
        ((n >= 11 && !_stricmp(pat + n - 11, "\\main\\*.pk3")) || (n >= 7 && !_stricmp(pat + n - 7, "\\main\\*")))) {
        g_find = h; g_find_add = 1;
        jlog("find %s", pat);
    }
    return h;
}

static BOOL WINAPI h_FindNextFileA(HANDLE h, LPWIN32_FIND_DATAA d)
{
    BOOL r = r_FindNextFileA(h, d);
    if (!r && h == g_find && g_find_add) {
        HANDLE f = r_CreateFileA(g_pk3, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING, 0, NULL);
        g_find_add = 0;
        if (f != INVALID_HANDLE_VALUE) {
            memset(d, 0, sizeof(*d));
            d->dwFileAttributes = FILE_ATTRIBUTE_ARCHIVE;
            d->nFileSizeLow = GetFileSize(f, NULL);
            GetFileTime(f, &d->ftCreationTime, &d->ftLastAccessTime, &d->ftLastWriteTime);
            CloseHandle(f);
            strcpy(d->cFileName, "zz~jp.pk3");
            SetLastError(0);
            return TRUE;
        }
    }
    return r;
}

#ifdef RTCWJP_TEST
static HWND WINAPI h_CreateWindowExA(DWORD ex, LPCSTR cls, LPCSTR title, DWORD st, int x, int y, int w, int h, HWND par, HMENU m, HINSTANCE in, LPVOID p)
{
    if (title && HIWORD(title) && !par) title = "RTCWJP TEST";
    return r_CreateWindowExA(ex, cls, title, st, x, y, w, h, par, m, in, p);
}
#endif

static void hook_iat(HMODULE mod, void *real, void *hook, void **save)
{
    IMAGE_DOS_HEADER *dos = (IMAGE_DOS_HEADER *)mod;
    IMAGE_NT_HEADERS *nt = (IMAGE_NT_HEADERS *)((char *)mod + dos->e_lfanew);
    IMAGE_DATA_DIRECTORY *dd = &nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_IMPORT];
    IMAGE_IMPORT_DESCRIPTOR *imp = (IMAGE_IMPORT_DESCRIPTOR *)((char *)mod + dd->VirtualAddress);
    if (!real) return;
    *save = real;
    for (; imp->Name; imp++) {
        void **t = (void **)((char *)mod + imp->FirstThunk);
        for (; *t; t++) {
            if (*t == real) {
                DWORD old;
                VirtualProtect(t, 4, PAGE_READWRITE, &old);
                *t = hook;
                VirtualProtect(t, 4, old, &old);
            }
        }
    }
}

static void install(void)
{
    HMODULE exe = GetModuleHandleA(NULL);
    HMODULE k32 = GetModuleHandleA("kernel32.dll"), u32 = GetModuleHandleA("user32.dll");
    char *s;
#ifdef RTCWJP_TEST
    char dir_dummy[8];
#endif
    GetModuleFileNameA(exe, g_gamedir, MAX_PATH);
    s = strrchr(g_gamedir, '\\'); if (s) *s = 0;
    load_glyphmap();
    load_subs();
#ifdef RTCWJP_TEST
    if (!GetEnvironmentVariableA("RTCWJP_VANILLA", dir_dummy, sizeof(dir_dummy)))
#endif
    write_pk3();
    jlog("gamedir=%s pk3=%s pages=%d", g_gamedir, g_pk3, g_npages);
    hook_iat(exe, GetProcAddress(k32, "GetProcAddress"), h_GetProcAddress, (void **)&r_GetProcAddress);
    hook_iat(exe, GetProcAddress(k32, "CreateFileA"), h_CreateFileA, (void **)&r_CreateFileA);
    hook_iat(exe, GetProcAddress(k32, "FindFirstFileA"), h_FindFirstFileA, (void **)&r_FindFirstFileA);
    hook_iat(exe, GetProcAddress(k32, "FindNextFileA"), h_FindNextFileA, (void **)&r_FindNextFileA);
#ifdef RTCWJP_TEST
    hook_iat(exe, GetProcAddress(u32, "CreateWindowExA"), h_CreateWindowExA, (void **)&r_CreateWindowExA);
#endif
    (void)u32;
}

BOOL WINAPI DllMain(HINSTANCE h, DWORD why, LPVOID r)
{
    if (why == DLL_PROCESS_ATTACH) {
        g_self = h;
        DisableThreadLibraryCalls(h);
        proxy_init();
        install();
    }
    return TRUE;
}
