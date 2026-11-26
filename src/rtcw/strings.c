/* ui / cgame / qagame の中に直に書かれた英語の文字列を日本語（EUC-JP）に差し替える。
 * build/strings.bin（tools/make_strings.py）: [u32 個数] 続けて { u8 kind, u16 英語の長さ, 英語, u16 日本語の長さ, 日本語 }
 * 同じ長さ以下ならその場で書き換え、長ければ新しい場所に置いて、再配置表で見つけた参照を付け替える。 */
#include <windows.h>
#include <string.h>
#include <stdlib.h>
#include "resource.h"

extern void jlog(const char *fmt, ...);
#ifndef RTCWJP_TEST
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

/* 再配置表から、ptr を指している場所をすべて付け替える */
static int repoint(HMODULE mod, DWORD target, DWORD repl)
{
    IMAGE_NT_HEADERS *nt = (IMAGE_NT_HEADERS *)((char *)mod + ((IMAGE_DOS_HEADER *)mod)->e_lfanew);
    IMAGE_DATA_DIRECTORY *dd = &nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_BASERELOC];
    unsigned char *p = (unsigned char *)mod + dd->VirtualAddress, *e = p + dd->Size;
    int n = 0;
    while (p < e) {
        IMAGE_BASE_RELOCATION *b = (IMAGE_BASE_RELOCATION *)p;
        WORD *w = (WORD *)(b + 1);
        int i, cnt = (b->SizeOfBlock - sizeof(*b)) / 2;
        if (!b->SizeOfBlock) break;
        for (i = 0; i < cnt; i++) {
            if ((w[i] >> 12) == IMAGE_REL_BASED_HIGHLOW) {
                DWORD *at = (DWORD *)((char *)mod + b->VirtualAddress + (w[i] & 0xFFF));
                if (*at == target) {
                    DWORD old;
                    VirtualProtect(at, 4, PAGE_EXECUTE_READWRITE, &old);
                    *at = repl;
                    VirtualProtect(at, 4, old, &old);
                    n++;
                }
            }
        }
        p += b->SizeOfBlock;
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
            /* イメージの中の英語の文字列（NUL で始まり NUL で終わるもの）をすべて差し替える */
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
                    char *n = malloc(jn + 1);
                    memcpy(n, js, jn); n[jn] = 0;
                    int r = repoint(mod, (DWORD)s, (DWORD)n);
                    if (!r) jlog("no ref for %s", es);
                    else jlog("strings: %s -> %d refs", es, r);
                }
                s += en;
            }
        }
    }
}
