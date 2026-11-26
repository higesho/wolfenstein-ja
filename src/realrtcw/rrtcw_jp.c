/* RealRTCW 日本語化パッチ（winmm.dll、64 ビット）
 *
 * - 日本語のデータ（文章・メニューの言葉の表・フォントの表・字の画像）は z~jp.pk3 にまとめて DLL に入れてある。
 *   起動時に %LOCALAPPDATA%\RealRTCW_JP\z~jp.pk3 に書き出し、RealRTCW\Main にあるように見せてゲームに読ませる。
 *   （名前は z_zzzsurvival.pk3 などより後に並ぶ = いちばん優先される）
 * - 文章は EUC-JP。フォントの表では 0xA1-0xFE を「日本語の字の半分」の印（jpfont/mark）にしてある。
 *   ui と cgame の描画の呼び出し（syscall）に割り込み、印の 2 つ組を日本語の字 1 つに描き換える。
 * - ゲームは ui / cgame の DLL を SDL_LoadObject / SDL_LoadFunction で読むので、exe の import 表の SDL_LoadFunction に割り込む。
 */
#include <windows.h>
#include <stdio.h>
#include <string.h>
#include <stdint.h>
#include <io.h>
#include "resource.h"

void proxy_init(void);
void strings_apply(HMODULE mod, int kind);
const char *menu_word(const char *en);

static HMODULE g_self;
static char g_gamedir[MAX_PATH];
static char g_pk3[MAX_PATH];

typedef intptr_t (*sys_t)(intptr_t, ...);

/* 字の番号表 */
int g_cell = 48, g_page = 2048, g_npages = 0, g_perrow, g_perpage;
unsigned short g_gmap[94 * 94];

#ifdef RRJP_TEST
static FILE *g_log;
void jlog(const char *fmt, ...)
{
    va_list ap;
    if (!g_log) {
        char p[MAX_PATH];
        sprintf(p, "%s\\rrjp_log.txt", g_gamedir);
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

#ifdef RRJP_TEST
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

static void load_glyphmap(void)
{
    DWORD n = 0;
    unsigned char *d = NULL;
#ifdef RRJP_TEST
    d = file_data("rrjp_glyph.bin", &n);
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

/* pk3 を %LOCALAPPDATA%\RealRTCW_JP に書き出す（中身が同じなら書かない） */
static void write_pk3(void)
{
    DWORD n = 0, got;
    void *d = NULL;
    char dir[MAX_PATH];
    HANDLE h;
#ifdef RRJP_TEST
    d = file_data("rrjp_test.pk3", &n);
#endif
    if (!d) d = res_data(IDR_PK3, &n);
    if (!d) return;
    if (!GetEnvironmentVariableA("LOCALAPPDATA", dir, MAX_PATH)) GetTempPathA(MAX_PATH, dir);
    strcat(dir, "\\RealRTCW_JP");
    CreateDirectoryA(dir, NULL);
    sprintf(g_pk3, "%s\\z~jp.pk3", dir);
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

/* 浮動小数は int のビットのまま渡される（PASSFLOAT） */
static float F(intptr_t v) { union { int i; float f; } u; u.i = (int)v; return u.f; }
static intptr_t P(float f) { union { int i; float f; } u; u.f = f; return (intptr_t)u.i; }

typedef struct {
    sys_t real;
    int cmdDraw;
    int mark;
    int pages[16];
} mod_t;

static mod_t M_ui = { 0, 31 };
static mod_t M_cg = { 0, 62 };
static int g_hud = -1;           /* gfx/2d/hudchars（cgame の CG_DrawChar の字の画像） */

/* 描きかけの「字の前半」。影付きの文字は「前半の影・前半・後半の影・後半」の順に来るので、
 * 高さ（y）が同じで右にある印を後半とみなして組にする。 */
typedef struct { int on, code; float x, y, w, h; } half_t;
#define NHALF 4
static half_t g_half[NHALF];
static int g_half_next;

static void jp_register(mod_t *M, int cmdRegNoMip)
{
    char name[32];
    int i;
    M->mark = (int)M->real(cmdRegNoMip, "jpfont/mark");
    for (i = 0; i < g_npages && i < 16; i++) {
        sprintf(name, "jpfont/p%d", i);
        M->pages[i] = (int)M->real(cmdRegNoMip, name);
    }
    jlog("register mark=%d p0=%d", M->mark, M->pages[0]);
}

static intptr_t jp_draw(mod_t *M, float x, float y, float w, float h, float s1, float t1, float s2, float t2, int sh)
{
    int code = -1, hud = 0;
    if (sh && sh == M->mark) {
        code = (int)(s1 + 0.5f);
    } else if (sh && sh == g_hud && M == &M_cg) {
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
            /* 2 マス分の横長の枠: 幅の 0.92 倍の正方形にして、枠の真ん中に置く（上下は少しはみ出してよい） */
            float S = W * 0.92f;
            X += (W - S) / 2; Y += (H - S) / 2; W = H = S;
        }
        cs = (float)g_cell / g_page;
        return M->real(M->cmdDraw, P(X), P(Y), P(W), P(H),
                       P((cell % g_perrow) * cs), P((cell / g_perrow) * cs),
                       P((cell % g_perrow + 1) * cs), P((cell / g_perrow + 1) * cs), (intptr_t)M->pages[page]);
    }
    memset(g_half, 0, sizeof(g_half));
    return M->real(M->cmdDraw, P(x), P(y), P(w), P(h), P(s1), P(t1), P(s2), P(t2), (intptr_t)sh);
}

#define ARGS intptr_t c, intptr_t a1, intptr_t a2, intptr_t a3, intptr_t a4, intptr_t a5, intptr_t a6, \
             intptr_t a7, intptr_t a8, intptr_t a9, intptr_t a10, intptr_t a11, intptr_t a12, intptr_t a13, intptr_t a14
#define PASS c, a1, a2, a3, a4, a5, a6, a7, a8, a9, a10, a11, a12, a13, a14

static intptr_t ui_sys(ARGS)
{
    if (c == 31 /* UI_R_DRAWSTRETCHPIC */)
        return jp_draw(&M_ui, F(a1), F(a2), F(a3), F(a4), F(a5), F(a6), F(a7), F(a8), (int)a9);
    if (c == 70 /* UI_PC_READ_TOKEN */) {
        /* メニューに直に書かれた英語の言葉（"POINTS" など）を読み込みのときに日本語にする */
        intptr_t r = M_ui.real(PASS);
        struct { int type, subtype, intvalue; float floatvalue; char string[1024]; } *t = (void *)a2;
        if (r && t && t->type == 1 /* TT_STRING */) {
            const char *j = menu_word(t->string);
            if (j) strcpy(t->string, j);
        }
        return r;
    }
    if (c == 65 /* UI_R_REGISTERFONT */) {
        intptr_t r = M_ui.real(PASS);
        jp_register(&M_ui, 22 /* UI_R_REGISTERSHADERNOMIP */);
        return r;
    }
    return M_ui.real(PASS);
}

static intptr_t cg_sys(ARGS)
{
    if (c == 62 /* CG_R_DRAWSTRETCHPIC */)
        return jp_draw(&M_cg, F(a1), F(a2), F(a3), F(a4), F(a5), F(a6), F(a7), F(a8), (int)a9);
    if (c == 50 /* CG_R_REGISTERFONT */) {
        intptr_t r = M_cg.real(PASS);
        jp_register(&M_cg, 74 /* CG_R_REGISTERSHADERNOMIP */);
        return r;
    }
    if (c == 47 /* CG_R_REGISTERSHADER */) {
        intptr_t r = M_cg.real(PASS);
        if (a1 && !_stricmp((const char *)a1, "gfx/2d/hudchars")) g_hud = (int)r;
        return r;
    }
    return M_cg.real(PASS);
}

/* ---------------- dllEntry / vmMain ---------------- */

typedef void (*dllentry_t)(void *);
typedef intptr_t (*vmmain_t)(intptr_t, intptr_t, intptr_t, intptr_t, intptr_t, intptr_t, intptr_t,
                             intptr_t, intptr_t, intptr_t, intptr_t, intptr_t, intptr_t);
static dllentry_t ui_entry, cg_entry;
static vmmain_t ui_main, cg_main;

static void ui_dllEntry(void *sys) { M_ui.real = (sys_t)sys; ui_entry((void *)ui_sys); }
static void cg_dllEntry(void *sys) { M_cg.real = (sys_t)sys; cg_entry((void *)cg_sys); }

#ifdef RRJP_TEST
void test_poll(int cg, sys_t sys, vmmain_t vm);
#endif

#define VARGS intptr_t c, intptr_t a, intptr_t b, intptr_t d, intptr_t e, intptr_t f, intptr_t g, \
              intptr_t h, intptr_t i, intptr_t j, intptr_t k, intptr_t l, intptr_t m
#define VPASS c, a, b, d, e, f, g, h, i, j, k, l, m

static intptr_t ui_vmMain(VARGS)
{
#ifdef RRJP_TEST
    if (c == 5 /* UI_REFRESH */) test_poll(0, M_ui.real, ui_main);
#endif
    return ui_main(VPASS);
}
static intptr_t cg_vmMain(VARGS)
{
#ifdef RRJP_TEST
    if (c == 3 /* CG_DRAW_ACTIVE_FRAME */) test_poll(1, M_cg.real, NULL);
#endif
    return cg_main(VPASS);
}

static int module_kind(HMODULE h)
{
    char p[MAX_PATH], *b;
    if (!h || !GetModuleFileNameA(h, p, MAX_PATH)) return 0;
    b = strrchr(p, '\\'); b = b ? b + 1 : p;
    if (!_stricmp(b, "ui_sp_x64.dll")) return 1;
    if (!_stricmp(b, "cgame_sp_x64.dll")) return 2;
    if (!_stricmp(b, "qagame_sp_x64.dll")) return 3;
    return 0;
}

/* ---------------- exe の import 表への割り込み ---------------- */

static void *(*r_SDL_LoadFunction)(void *, const char *);
static intptr_t (*r_findfirst)(const char *, void *);
static int (*r_findnext)(intptr_t, void *);
static FILE *(*r_fopen)(const char *, const char *);

static void *h_SDL_LoadFunction(void *lib, const char *name)
{
    void *r = r_SDL_LoadFunction(lib, name);
    int k = module_kind((HMODULE)lib);
    if (!r || !name || !k) return r;
    if (!strcmp(name, "dllEntry")) {
        jlog("dllEntry kind=%d base=%p", k, lib);
#ifdef RRJP_TEST
        if (!g_pk3[0]) return r;
#endif
        strings_apply((HMODULE)lib, k);
        if (k == 1) { ui_entry = (dllentry_t)r; return (void *)ui_dllEntry; }
        if (k == 2) { cg_entry = (dllentry_t)r; return (void *)cg_dllEntry; }
    } else if (!strcmp(name, "vmMain")) {
#ifdef RRJP_TEST
        if (!g_pk3[0]) return r;
#endif
        if (k == 1) { ui_main = (vmmain_t)r; return (void *)ui_vmMain; }
        if (k == 2) { cg_main = (vmmain_t)r; return (void *)cg_vmMain; }
    }
    return r;
}

/* RealRTCW\Main\*.pk3 の一覧の最後に z~jp.pk3 を足す。
 * _finddata_t の形（時刻が 4 バイトか 8 バイトか）に頼らないよう、直前の本物の結果を写し、名前の場所だけ書き換える。 */
static char g_maindir[MAX_PATH];
static intptr_t g_find = -1;
static int g_find_add;
static unsigned char g_last_fd[1024];

static intptr_t h_findfirst(const char *pat, void *fd)
{
    intptr_t h = r_findfirst(pat, fd);
    if (h != -1 && g_pk3[0] && pat && !_stricmp(pat, g_maindir)) {
        g_find = h; g_find_add = 1;
        memcpy(g_last_fd, fd, 300);
        jlog("find %s", pat);
    }
    return h;
}

static int h_findnext(intptr_t h, void *fd)
{
    int r = r_findnext(h, fd);
    if (h != g_find || !g_find_add) return r;
    if (r != -1) { memcpy(g_last_fd, fd, 300); return r; }
    g_find_add = 0;
    {
        /* 名前の場所は時刻が 8 バイトなら 36、4 バイトなら 20。直前の結果で .pk3 の名前があるほうを使う
         * （その前のファイルの大きさの欄が 0 を含まないと、手前から探すと大きさの欄から読み始めてしまう） */
        static const int cand[] = { 36, 20 };
        int o = -1, i;
        for (i = 0; i < 2; i++) {
            const char *s = (const char *)g_last_fd + cand[i];
            size_t n = strnlen(s, 260);
            if (n > 4 && n < 260 && !_stricmp(s + n - 4, ".pk3")) { o = cand[i]; break; }
        }
        if (o < 0) { jlog("find: name offset not found"); return r; }
        memcpy(fd, g_last_fd, 300);
        strcpy((char *)fd + o, "z~jp.pk3");
        jlog("find: add z~jp.pk3 at %d", o);
        return 0;
    }
}

static int is_jp_pk3(const char *p)
{
    size_t n = p ? strlen(p) : 0;
    return n >= 9 && !_stricmp(p + n - 9, "\\z~jp.pk3") && _stricmp(p, g_pk3);
}

static FILE *h_fopen(const char *p, const char *m)
{
#ifdef RRJP_TEST
    if (p && strstr(p, ".pk3")) jlog("fopen %s", p);
#endif
    if (g_pk3[0] && is_jp_pk3(p)) {
        jlog("open pk3 %s", p);
        return r_fopen(g_pk3, "rb");
    }
    return r_fopen(p, m);
}

static FILE *(*r_wfopen)(const wchar_t *, const wchar_t *);
static FILE *h_wfopen(const wchar_t *p, const wchar_t *m)
{
    size_t n = p ? wcslen(p) : 0;
#ifdef RRJP_TEST
    if (p && wcsstr(p, L".pk3")) jlog("wfopen %ls", p);
#endif
    if (g_pk3[0] && n >= 9 && !_wcsicmp(p + n - 9, L"\\z~jp.pk3")) {
        wchar_t w[MAX_PATH];
        MultiByteToWideChar(CP_ACP, 0, g_pk3, -1, w, MAX_PATH);
        jlog("wopen pk3");
        return r_wfopen(w, L"rb");
    }
    return r_wfopen(p, m);
}

static void hook_iat(HMODULE mod, void *real, void *hook, void **save)
{
    IMAGE_DOS_HEADER *dos = (IMAGE_DOS_HEADER *)mod;
    IMAGE_NT_HEADERS *nt = (IMAGE_NT_HEADERS *)((char *)mod + dos->e_lfanew);
    IMAGE_DATA_DIRECTORY *dd = &nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_IMPORT];
    IMAGE_IMPORT_DESCRIPTOR *imp = (IMAGE_IMPORT_DESCRIPTOR *)((char *)mod + dd->VirtualAddress);
    int n = 0;
    if (!real) { jlog("hook: no real"); return; }
    *save = real;
    for (; imp->Name; imp++) {
        void **t = (void **)((char *)mod + imp->FirstThunk);
        for (; *t; t++) {
            if (*t == real) {
                DWORD old;
                VirtualProtect(t, sizeof(void *), PAGE_READWRITE, &old);
                *t = hook;
                VirtualProtect(t, sizeof(void *), old, &old);
                n++;
            }
        }
    }
    jlog("hook %p -> %d", real, n);
}

#ifdef RRJP_TEST
/* 試験版: ゲームの窓の題名を固有のもの（RRJP TEST）にし続ける */
static BOOL CALLBACK title_cb(HWND w, LPARAM lp)
{
    DWORD pid = 0;
    wchar_t t[64], cls[32];
    GetWindowThreadProcessId(w, &pid);
    GetClassNameW(w, cls, 32);
    if (pid == GetCurrentProcessId() && IsWindowVisible(w) && !GetParent(w) && !wcscmp(cls, L"SDL_app")) {
        GetWindowTextW(w, t, 64);
        if (wcscmp(t, L"RRJP TEST")) SetWindowTextW(w, L"RRJP TEST");
    }
    return TRUE;
}
static DWORD WINAPI title_thread(LPVOID p)
{
    for (;;) { EnumWindows(title_cb, 0); Sleep(500); }
    return 0;
}
#endif

static void install(void)
{
    HMODULE exe = GetModuleHandleA(NULL);
    HMODULE sdl = GetModuleHandleA("SDL3.dll"), crt = GetModuleHandleA("msvcrt.dll");
    char *s;
#ifdef RRJP_TEST
    char dummy[8];
#endif
    GetModuleFileNameA(exe, g_gamedir, MAX_PATH);
    s = strrchr(g_gamedir, '\\'); if (s) *s = 0;
    sprintf(g_maindir, "%s\\Main\\*.pk3", g_gamedir);
    load_glyphmap();
#ifdef RRJP_TEST
    if (!GetEnvironmentVariableA("RRJP_VANILLA", dummy, sizeof(dummy)))
#endif
    write_pk3();
    jlog("gamedir=%s pk3=%s pages=%d sdl=%p crt=%p", g_gamedir, g_pk3, g_npages, sdl, crt);
    if (sdl) hook_iat(exe, (void *)GetProcAddress(sdl, "SDL_LoadFunction"), h_SDL_LoadFunction, (void **)&r_SDL_LoadFunction);
    if (crt) {
        hook_iat(exe, (void *)GetProcAddress(crt, "_findfirst"), h_findfirst, (void **)&r_findfirst);
        hook_iat(exe, (void *)GetProcAddress(crt, "_findnext"), h_findnext, (void **)&r_findnext);
        hook_iat(exe, (void *)GetProcAddress(crt, "fopen"), h_fopen, (void **)&r_fopen);
        hook_iat(exe, (void *)GetProcAddress(crt, "_wfopen"), h_wfopen, (void **)&r_wfopen);
    }
#ifdef RRJP_TEST
    CreateThread(NULL, 0, title_thread, NULL, 0, NULL);
#endif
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
