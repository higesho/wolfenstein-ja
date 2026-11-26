/* 試験用: ゲームのフォルダの rrjp_cmd.txt を毎フレーム見て、書かれた命令を実行する。
 *   ふつうの行     → コンソールのコマンドとして実行
 *   !key N         → ui にキー N を押して離したことにする
 *   !click X Y     → ui のカーソルを 640x480 の (X,Y) に動かして左クリック
 *   !move X Y      → カーソルを動かすだけ
 *   !mouse DX DY   → ui にマウスの移動を送る
 * ファイルは先に読んで消してから実行する（実行中に同じ処理が入れ子で呼ばれても二重に実行しない）。 */
#include <windows.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <stdint.h>
typedef intptr_t (*sys_t)(intptr_t, ...);
typedef intptr_t (*vmmain_t)(intptr_t, intptr_t, intptr_t, intptr_t, intptr_t, intptr_t, intptr_t,
                             intptr_t, intptr_t, intptr_t, intptr_t, intptr_t, intptr_t);
extern void jlog(const char *fmt, ...);

static char g_cmd[MAX_PATH];
static DWORD g_last[2];

static void key(vmmain_t vm, int k)
{
    vm(3, k, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0);
    vm(3, k, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0);
}

void test_poll(int cg, sys_t sys, vmmain_t vm)
{
    static int busy;
    static char all[8192];
    char line[1024], *cur, *nl;
    size_t n;
    FILE *f;
    DWORD now = GetTickCount();
    if (busy || now - g_last[cg != 0] < 100) return;
    g_last[cg != 0] = now;
    if (!g_cmd[0]) {
        char *s;
        GetModuleFileNameA(NULL, g_cmd, MAX_PATH);
        s = strrchr(g_cmd, '\\'); strcpy(s + 1, "rrjp_cmd.txt");
    }
    f = fopen(g_cmd, "rb");
    if (!f) return;
    n = fread(all, 1, sizeof(all) - 1, f);
    all[n] = 0;
    fclose(f);
    /* cgame の中からは ui を呼べない。! の行は ui の番まで待つ */
    if (cg && (all[0] == '!' || strstr(all, "\n!"))) return;
    if (!DeleteFileA(g_cmd)) { jlog("delete failed %lu", GetLastError()); return; }
    busy = 1;
    for (cur = all; *cur; cur = nl ? nl + 1 : cur + strlen(cur)) {
        nl = strchr(cur, '\n');
        n = nl ? (size_t)(nl - cur) : strlen(cur);
        while (n && (cur[n - 1] == '\r')) n--;
        if (n > sizeof(line) - 2) n = sizeof(line) - 2;
        memcpy(line, cur, n); line[n] = '\n'; line[n + 1] = 0;
        if (!n) continue;
        jlog("cmd: %s", line);
        if (!strncmp(line, "!key ", 5)) {
            if (vm) key(vm, atoi(line + 5));
        } else if (!strncmp(line, "!click ", 7) || !strncmp(line, "!move ", 6)) {
            int x = 0, y = 0;
            sscanf(strchr(line, ' ') + 1, "%d %d", &x, &y);
            if (vm) {
                vm(4, -2000, -2000, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0);
                vm(4, x, y, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0);
                if (line[1] == 'c') key(vm, 178);
            }
        } else if (!strncmp(line, "!mouse ", 7)) {
            int dx = 0, dy = 0;
            sscanf(line + 7, "%d %d", &dx, &dy);
            if (vm) vm(4, dx, dy, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0);
        } else if (sys) {
            if (cg) sys(14 /* CG_SENDCONSOLECOMMAND */, line);
            else sys(12 /* UI_CMD_EXECUTETEXT */, 2 /* EXEC_APPEND */, line);
        }
    }
    busy = 0;
}
