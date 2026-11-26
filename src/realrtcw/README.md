# RealRTCW 日本語化の組み立て

Steam 版 RealRTCW 5.44 系（シングルプレイ、`RealRTCW.x64.exe`、64 ビット）を日本語にする `winmm.dll` のソースと道具です。
しくみの多くは `../rtcw/` と同じです。

## しくみ

- `winmm.dll` はシステムの winmm.dll にすべての関数を渡す代理の DLL です（`proxy.c` `proxy_jmp.asm` `winmm.def`）。
- 日本語のメニュー・文章・字の絵・画像を入れた pk3 を DLL の中に持ち、起動時に `%LOCALAPPDATA%\RealRTCW_JP\z~jp.pk3` に書き出します。
  exe の `_findfirst` / `_findnext`（msvcrt）を横取りして `Main\*.pk3` の一覧に `z~jp.pk3` を足し、`fopen` / `_wfopen` でそのファイルに向けます。
  名前は英語の pk3（`z_zzzsurvival.pk3` など）よりあとに並ぶように選んでいます。
- ui / cgame の DLL は `SDL_LoadObject` / `SDL_LoadFunction` で読まれるので、exe の `SDL_LoadFunction` を横取りして
  `dllEntry` と `vmMain` を差し替え、ゲームの命令（syscall）を横取りします。
- 文章は EUC-JP で書きます。ゲームのフォントの 0xA1〜0xFE の字は「目印の字」に作り変え、
  絵を描く命令（ui 31 / cgame 62）を横取りして、目印の字が 2 つ並んだところを日本語の字の絵に描き替えます。
  字と字のあいだにはタブ（幅 0）を入れて、ゲームの自動折り返しが日本語でも働くようにしています。
- 字幕は RealRTCW が持っている字幕の仕組み（`text/EnglishUSA/maps/<マップ>.txt`）を使い、1 行 46 バイト以内に折り返して入れます。
  `language.cfg` で `cg_drawSubtitles` を 1 にします。
- メニューに直に書かれた英語は、メニューを読むときの命令（`PC_READ_TOKEN`）で差し替えます。
  DLL に直に書かれた英語は `strings.c` で差し替えます（表は `text/dll_strings.json` と `tools/make_strings.py`）。
- 文字入りの画像（メニューのボタン、目標の知らせ、読み込み画面の指令書）は、英語を消して日本語を描いた画像に置き換えます
  （`tools/make_ui.py` `tools/make_gfx.py` `tools/make_levelshots.py`）。

## ファイル

- `rrtcw_jp.c` … DLL 本体、`strings.c` … 文字列の差し替え、`testio.c` … 試験版だけに入る道具（`build.bat test`）
- `tools/extract.py` … pk3 から文章を取り出す。RTCW 日本語化パッチの訳と同じ英語のものは、その訳を使う
- `tools/chunks.py` … 訳を分けて頼み、確かめ、まとめる
- `tools/make_text.py` `tools/make_strings.py` `tools/make_font.py` `tools/make_ui.py` `tools/make_gfx.py` `tools/make_levelshots.py` `tools/make_pk3.py` … 組み立て
- `tools/make_zip.py` … 配布用の zip
- `tools/rt.py` `tools/pkey.py` … 試験版を起動し、固有のウインドウ名「RRJP TEST」の窓に命令やキーを送って画面を撮る
- `text/glossary.tsv` `text/style.md` … 用語集と訳し方の決まり。`text/ui_images.json` `text/levelshots.json` … 画像に描く日本語と位置

## 組み立ての順

```
python tools/make_text.py
python tools/make_strings.py
python tools/make_font.py build/chars.txt
python tools/make_ui.py
python tools/make_gfx.py
python tools/make_levelshots.py
python tools/make_pk3.py
src\build.bat
python tools/make_zip.py
```
