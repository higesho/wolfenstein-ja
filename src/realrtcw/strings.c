/* ui / cgame / qagame の中に直に書かれた英語の文字列を日本語（EUC-JP）に差し替える。
 * build/strings.bin（tools/make_strings.py）: [u32 個数] 続けて { u8 kind, u16 英語の長さ, 英語, u16 日本語の長さ, 日本語 }
 * 同じ長さ以下ならその場で書き換える。長いものは近くに置き場所を取り、
 *   - 再配置表（DIR64）で見つけたポインタ
 *   - コードの中の lea reg, [rip+X]（48/4C 8D, modrm の mod=00 rm=101）
 * を付け替える。 */
#include <windows.h>
#include <string.h>
#include <stdlib.h>
#include <stdint.h>
#include "resource.h"

extern void jlog(const char *fmt, ...);
#ifndef RRJP_TEST
#define jlog(...) ((void)0)
#endif

static unsigned char *g_str;
static DWORD g_strn;

static void load(void)
{
    HMODULE self;
    HRSRC r;
    if (g_str) return;
    GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT, (LPCSTR)load, &self);
    r = FindResourceA(self, MAKEINTRESOURCEA(IDR_STRINGS), (LPCSTR)RT_RCDATA);
    if (!r) return;
    g_strn = SizeofResource(self, r);
    g_str = LockResource(LoadResource(self, r));
}

/* モジュールの近く（±2GB 以内）に置き場所を取る */
static unsigned char *g_pool, *g_pool_end;
static unsigned char *near_alloc(HMODULE mod, size_t n)
{
    if (!g_pool || g_pool + n > g_pool_end) {
        uintptr_t base = (uintptr_t)mod, a;
        size_t sz = 0x10000;
        g_pool = NULL;
        for (a = (base + 0x10000000) & ~(uintptr_t)0xFFFF; a > base - 0x40000000 && a > 0x10000; a -= 0x10000) {
            g_pool = VirtualAlloc((void *)a, sz, MEM_RESERVE | MEM_COMMIT, PAGE_READWRITE);
            if (g_pool) break;
        }
        if (!g_pool) return NULL;
        g_pool_end = g_pool + sz;
    }
    {
        unsigned char *r = g_pool;
        g_pool += (n + 15) & ~(size_t)15;
        return r;
    }
}

static int repoint(HMODULE mod, uintptr_t target, uintptr_t repl)
{
    IMAGE_NT_HEADERS *nt = (IMAGE_NT_HEADERS *)((char *)mod + ((IMAGE_DOS_HEADER *)mod)->e_lfanew);
    IMAGE_DATA_DIRECTORY *dd = &nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_BASERELOC];
    unsigned char *p = (unsigned char *)mod + dd->VirtualAddress, *e = p + dd->Size;
    IMAGE_SECTION_HEADER *sec = IMAGE_FIRST_SECTION(nt);
    int n = 0, i;
    DWORD old;
    while (p < e) {
        IMAGE_BASE_RELOCATION *b = (IMAGE_BASE_RELOCATION *)p;
        WORD *w = (WORD *)(b + 1);
        int cnt;
        if (!b->SizeOfBlock) break;
        cnt = (b->SizeOfBlock - sizeof(*b)) / 2;
        for (i = 0; i < cnt; i++) {
            if ((w[i] >> 12) == IMAGE_REL_BASED_DIR64) {
                uintptr_t *at = (uintptr_t *)((char *)mod + b->VirtualAddress + (w[i] & 0xFFF));
                if (*at == target) {
                    VirtualProtect(at, 8, PAGE_EXECUTE_READWRITE, &old);
                    *at = repl;
                    VirtualProtect(at, 8, old, &old);
                    n++;
                }
            }
        }
        p += b->SizeOfBlock;
    }
    /* コードの中の rip 相対の lea */
    for (i = 0; i < nt->FileHeader.NumberOfSections; i++) {
        unsigned char *s, *se;
        if (!(sec[i].Characteristics & IMAGE_SCN_MEM_EXECUTE)) continue;
        s = (unsigned char *)mod + sec[i].VirtualAddress;
        se = s + sec[i].Misc.VirtualSize - 7;
        for (; s < se; s++) {
            if ((s[0] == 0x48 || s[0] == 0x4C) && s[1] == 0x8D && (s[2] & 0xC7) == 0x05) {
                int32_t d = *(int32_t *)(s + 3);
                uintptr_t t = (uintptr_t)(s + 7) + d;
                if (t == target) {
                    intptr_t nd = (intptr_t)repl - (intptr_t)(s + 7);
                    if (nd != (int32_t)nd) continue;
                    VirtualProtect(s + 3, 4, PAGE_EXECUTE_READWRITE, &old);
                    *(int32_t *)(s + 3) = (int32_t)nd;
                    VirtualProtect(s + 3, 4, old, &old);
                    n++;
                }
            }
        }
    }
    return n;
}

static int is_start(unsigned char *base, unsigned char *s)
{
    return s == base || s[-1] == 0;
}

void strings_apply(HMODULE mod, int kind)
{
    IMAGE_NT_HEADERS *nt = (IMAGE_NT_HEADERS *)((char *)mod + ((IMAGE_DOS_HEADER *)mod)->e_lfanew);
    unsigned char *img = (unsigned char *)mod, *p, *e;
    DWORD size = nt->OptionalHeader.SizeOfImage, cnt, i;
    load();
    if (!g_str || g_strn < 4) return;
    p = g_str; e = g_str + g_strn;
    cnt = *(DWORD *)p; p += 4;
    for (i = 0; i < cnt && p < e; i++) {
        int k = p[0];
        WORD en = *(WORD *)(p + 1), jn;
        unsigned char *es = p + 3, *js;
        jn = *(WORD *)(es + en);
        js = es + en + 2;
        p = js + jn;
        if (k != kind) continue;
        {
            unsigned char *s = img, *end = img + size - en - 1;
            MEMORY_BASIC_INFORMATION mbi;
            for (; s < end; s++) {
                if (s[0] != es[0] || memcmp(s, es, en) || s[en] != 0 || !is_start(img, s)) continue;
                if (!VirtualQuery(s, &mbi, sizeof(mbi)) || mbi.State != MEM_COMMIT) continue;
                if (jn <= en) {
                    DWORD old;
                    VirtualProtect(s, en + 1, PAGE_READWRITE, &old);
                    memcpy(s, js, jn);
                    memset(s + jn, 0, en + 1 - jn);
                    VirtualProtect(s, en + 1, old, &old);
                } else {
                    unsigned char *n = near_alloc(mod, jn + 1);
                    int r;
                    if (!n) continue;
                    memcpy(n, js, jn); n[jn] = 0;
                    r = repoint(mod, (uintptr_t)s, (uintptr_t)n);
                    if (!r) jlog("no ref for %s", es);
                    else jlog("strings: %s -> %d refs", es, r);
                }
                s += en;
            }
        }
    }
}

/* メニューの直書きの言葉（kind 4）: 英語と同じなら日本語を返す */
const char *menu_word(const char *en)
{
    unsigned char *p, *e;
    DWORD cnt, i;
    size_t n = strlen(en);
    load();
    if (!g_str || g_strn < 4) return NULL;
    p = g_str; e = g_str + g_strn;
    cnt = *(DWORD *)p; p += 4;
    for (i = 0; i < cnt && p < e; i++) {
        int k = p[0];
        WORD en_n = *(WORD *)(p + 1), jn;
        unsigned char *es = p + 3, *js;
        jn = *(WORD *)(es + en_n);
        js = es + en_n + 2;
        p = js + jn;
        if (k == 4 && en_n == n && !memcmp(es, en, n)) {
            static char buf[8][256];
            static int bi;
            char *b = buf[bi++ & 7];
            if (jn > 255) jn = 255;
            memcpy(b, js, jn); b[jn] = 0;
            return b;
        }
    }
    return NULL;
}
