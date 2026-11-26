/* 会話の字幕。cgame が鳴らす音（ファイル名）を見て、字幕の表にあれば画面の下に出す。
 * build/subs.bin（tools/make_subs.py）: [u32 個数] { u32 名前のハッシュ, u32 文字列の位置, u32 長さ(ミリ秒) } の並び（ハッシュの順）、続けて EUC-JP の文字列（NUL 終わり）
 * 長いせりふは make_subs.py が「\n」で区切った「ページ」にしてあり、長さを字数で割り振って順に出す。 */
#include <windows.h>
#include <string.h>
#include <stdlib.h>
#include "resource.h"

typedef int (__cdecl *sys_t)(int, ...);
typedef int (__cdecl *draw_t)(int, float, float, float, float, float, float, float, float, int);
typedef int (__cdecl *reg_t)(int, const char *);
extern void jlog(const char *fmt, ...);
#ifndef RTCWJP_TEST
#define jlog(...) ((void)0)
#endif

/* rtcw_jp.c の字の表 */
extern int g_cell, g_page, g_npages, g_perrow, g_perpage;
extern unsigned short g_gmap[94 * 94];

static unsigned char *g_data;
static DWORD g_count;
static unsigned int *g_tab;

/* 音の番号 → 名前のハッシュ */
#define MAXSFX 4096
static unsigned int g_sfx[MAXSFX];

/* 今出している字幕 */
static const char *g_text;
static int g_start, g_len, g_now;
static int g_white = -1, g_pages[16], g_reg;

static unsigned int hash_name(const char *s)
{
    unsigned int h = 2166136261u;
    for (; *s; s++) {
        unsigned char c = (unsigned char)*s;
        if (c == '\\') c = '/';
        if (c >= 'A' && c <= 'Z') c += 32;
        h = (h ^ c) * 16777619u;
    }
    return h;
}

void subs_load(void *data, DWORD size)
{
    if (!data || size < 4) return;
    g_data = data;
    g_count = *(DWORD *)data;
    g_tab = (unsigned int *)((char *)data + 4);
}

static int find(unsigned int h)
{
    int lo = 0, hi = (int)g_count - 1;
    while (lo <= hi) {
        int m = (lo + hi) / 2;
        if (g_tab[m * 3] == h) return m;
        if (g_tab[m * 3] < h) lo = m + 1; else hi = m - 1;
    }
    return -1;
}

static void start(unsigned int h)
{
    int i = find(h);
    jlog("subs start %08x -> %d\n", h, i);
    if (i < 0) return;
    g_text = (const char *)g_data + g_tab[i * 3 + 1];
    g_len = g_tab[i * 3 + 2];
    g_start = g_now;
}

void subs_register(const char *name, int handle)
{
    if (name && handle > 0 && handle < MAXSFX) g_sfx[handle] = hash_name(name);
}
void subs_sound(int handle)
{
    if (handle > 0 && handle < MAXSFX && g_sfx[handle]) start(g_sfx[handle]);
}
void subs_stream(const char *name)
{
    if (name && *name) { jlog("stream %s\n", name); start(hash_name(name)); }
}
void subs_reset(void)
{
    g_text = NULL;
    g_reg = 0;
}

/* ---- 描画 ---- */

static int glyph_of(const unsigned char *s)
{
    if (s[0] < 0xA1 || s[0] > 0xFE || s[1] < 0xA1 || s[1] > 0xFE) return -1;
    {
        int g = g_gmap[(s[0] - 0xA1) * 94 + (s[1] - 0xA1)];
        return g == 0xFFFF ? -1 : g;
    }
}

/* 行の頭に置かない字（EUC-JP）: 、。，．・？！ー…）」』 と小さいかな */
static int kinsoku(const unsigned char *s)
{
    static const unsigned char p1[] = { 0xA2, 0xA3, 0xA4, 0xA5, 0xA6, 0xA9, 0xAA, 0xBC, 0xC4, 0xCB, 0xD7, 0xD9, 0 };
    static const unsigned char p45[] = { 0xA1, 0xA3, 0xA5, 0xA7, 0xA9, 0xC3, 0xE3, 0xE5, 0xE7, 0 };
    const unsigned char *t;
    if (s[0] == 0xA1) { for (t = p1; *t; t++) if (s[1] == *t) return 1; }
    else if (s[0] == 0xA4 || s[0] == 0xA5) { for (t = p45; *t; t++) if (s[1] == *t) return 1; }
    return 0;
}

static void draw_line(sys_t sys, const unsigned char *s, int n, float x, float y, float size)
{
    draw_t draw = (draw_t)sys;
    float cs = (float)g_cell / g_page;
    int i;
    for (i = 0; i + 1 < n; i += 2) {
        int g = glyph_of(s + i), page, cell;
        if (g >= 0 && g / g_perpage < 16) {
            page = g / g_perpage; cell = g % g_perpage;
            draw(62, x, y, size, size,
                 (cell % g_perrow) * cs, (cell / g_perrow) * cs,
                 (cell % g_perrow + 1) * cs, (cell / g_perrow + 1) * cs, g_pages[page]);
        }
        x += size;
    }
}

/* 毎フレーム（CG_DRAW_ACTIVE_FRAME のあと）。time はサーバーの時刻（ミリ秒） */
void subs_frame(sys_t sys, int time)
{
    const char *page, *p;
    int pages = 0, total = 0, k, elapsed, acc;
    HWND w;
    RECT rc;
    float W, H, size, y, maxw;
    static const float black[4] = { 0, 0, 0, 0.55f }, white[4] = { 1, 1, 1, 1 }, shadow[4] = { 0, 0, 0, 1 };
    g_now = time;
    if (!g_text || !sys || !g_npages) return;
    elapsed = g_now - g_start;
    if (elapsed < 0 || elapsed > g_len + 400) { g_text = NULL; return; }
    if (!g_reg) {
        char name[16];
        int i;
        g_white = ((reg_t)sys)(74, "white");
        for (i = 0; i < g_npages && i < 16; i++) {
            wsprintfA(name, "jpfont/p%d", i);
            g_pages[i] = ((reg_t)sys)(74, name);
        }
        g_reg = 1;
    }
    /* ページを選ぶ（\n で区切ってある。長さは字数で割り振る） */
    for (p = g_text; ; p++) { if (*p == '\n' || !*p) { pages++; if (!*p) break; } else total++; }
    acc = 0; page = g_text;
    for (k = 0, p = g_text; ; p++) {
        if (*p == '\n' || !*p) {
            int n = (int)(p - page);
            acc += n;
            if (!*p || (float)elapsed * total < (float)acc * (g_len + 1)) break;
            page = p + 1;
        }
    }
    p = strchr(page, '\n');
    {
        int n = p ? (int)(p - page) : (int)strlen(page);
        int per, lines, i;
        w = FindWindowA("Wolfenstein", NULL);
        if (!w || !GetClientRect(w, &rc)) { jlog("subs: no window\n"); return; }
#ifdef RTCWJP_TEST
        { static const char *last; if (last != page) { last = page; jlog("subs draw %d el=%d len=%d %dx%d\n", n, elapsed, g_len, rc.right, rc.bottom); } }
#endif
        W = (float)rc.right; H = (float)rc.bottom;
        size = H * 0.042f;
        maxw = W * 0.72f;
        per = (int)(maxw / size); if (per < 4) per = 4;
        lines = (n / 2 + per - 1) / per;
        if (lines > 8) lines = 8;
        per = (n / 2 + lines - 1) / lines;   /* 行の長さをそろえる */
        {
            /* 行の切れ目。行の頭に句読点や小さい字が来るときは前の行に入れる */
            int br[9], widest = 0;
            br[0] = 0;
            for (i = 0; i < lines; i++) {
                int a = br[i], b = a + per * 2;
                if (b > n || i == lines - 1) b = n;
                while (b < n && kinsoku((const unsigned char *)page + b)) b += 2;
                br[i + 1] = b;
                if ((b - a) / 2 > widest) widest = (b - a) / 2;
                if (b >= n) { lines = i + 1; break; }
            }
            y = H * 0.915f - lines * size * 1.25f;
            ((sys_t)sys)(61, black);
            ((draw_t)sys)(62, (W - widest * size) / 2 - size * 0.4f, y - size * 0.2f, widest * size + size * 0.8f, lines * size * 1.25f + size * 0.15f, 0, 0, 0, 0, g_white);
        for (i = 0; i < lines; i++) {
            int a = br[i], b = br[i + 1];
            float x, ly = y + i * size * 1.25f;
            x = (W - (b - a) / 2 * size) / 2;
            ((sys_t)sys)(61, shadow);
            draw_line(sys, (const unsigned char *)page + a, b - a, x + size * 0.06f, ly + size * 0.06f, size);
            ((sys_t)sys)(61, white);
            draw_line(sys, (const unsigned char *)page + a, b - a, x, ly, size);
        }
        }
        ((sys_t)sys)(61, NULL);
    }
}
