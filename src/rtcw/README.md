# リターン・トゥ・キャッスル・ウルフェンシュタイン 日本語化の組み立て

Steam 版 Return to Castle Wolfenstein（シングルプレイ、`WolfSP.exe`）を日本語にする `winmm.dll` のソースと道具です。

## しくみ

- `winmm.dll` はシステムの winmm.dll にすべての関数を渡す代理の DLL です（`proxy.c` `winmm.def` は `tools/gen_proxy.py` で作ります）。
- 日本語のメニュー・文章・字の絵・字幕を入れた pk3 を DLL の中に持ち、起動時に `%LOCALAPPDATA%\RTCW_JP\zzjp.pk3` に書き出します。
  exe の `FindFirstFileA` / `FindNextFileA` / `CreateFileA` を横取りして、`Main` の pk3 の一覧に `zz~jp.pk3` を足し、開くときはそのファイルに向けます。
  名前は英語の pk3 よりあとに並ぶ（あとのものが優先される）ように選んでいます。
- 文章は EUC-JP で書きます。ゲームのフォントの 0xA1〜0xFE の字は「目印の字」に作り変え、
  ui と cgame が絵を描く命令（`trap_R_DrawStretchPic`）を横取りして、目印の字が 2 つ並んだところを日本語の字の絵に描き替えます。
  字と字のあいだにはタブ（幅 0）を入れて、ゲームの自動折り返しが日本語でも働くようにしています（行頭・行末の禁則つき）。
- cgame の文字幅の計算が字の番号を符号つきで読むところを、符号なしで読むように直します。
- 字幕: cgame が鳴らす音（`trap_S_StartSound` / `trap_S_StartStreamingSound`）の名前を見て、字幕の表にあれば画面の下に出します。
  元の英語は音声を faster-whisper で書き起こしたものです（`tools/transcribe.py`）。

## ファイル

- `rtcw_jp.c` … DLL 本体（API の横取り、ui / cgame の命令の横取り、日本語の字の描画）
- `subs.c` … 字幕、`strings.c` … DLL の中に直に書かれた英語の文字列の差し替え（`tools/make_strings.py` で作る表）
- `testio.c` … 試験版だけに入る道具（命令ファイルからのコンソール命令・キー・クリックの注入）。`build.bat test` で試験版を作ります
- `build.bat` … 配布版（`..\build\winmm.dll`）を作ります。中に入れるデータは `..\build` に置きます
- `tools/extract.py` … pk3 からメニュー・文章・文字列を取り出す
- `tools/chunks.py` … 訳を分けて頼み、確かめ、まとめる（色の指定・改行・書式・行数・EUC-JP の確認）
- `tools/make_text.py` `tools/make_subs.py` `tools/make_font.py` `tools/make_pk3.py` … 日本語のメニュー・文章・字幕・字の絵・pk3 を作る
- `tools/check_menus.py` … 日本語のメニューが、訳した文字列のほかは英語版と同じ並びか確かめる
- `tools/rt.py` … 試験版を起動して命令を送り、ゲームの screenshot 命令で画面を撮る
- `glossary.tsv` `style.md` … 用語集と訳し方の決まり

組み立ての順: `extract.py` → 訳 → `chunks.py merge` → `make_text.py` → `make_subs.py` → `make_strings.py` → `make_font.py build/chars.txt` → `make_pk3.py` → `build.bat` → `make_zip.py`
