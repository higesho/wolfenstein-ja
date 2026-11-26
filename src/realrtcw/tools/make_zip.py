# 配布用の zip（winmm.dll・読んでください.txt・OFL.txt）を作る
import os, zipfile, shutil
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
REL = os.path.join(ROOT, 'release')
VER = '1.1'
README = """RealRTCW 日本語化パッチ v{ver}
==============================

Steam 版「RealRTCW」（5.44 系、シングルプレイ）を日本語で遊べるようにする、
非公式のファンメイド日本語化パッチです。RealRTCW の開発者とは関係ありません。

メニューや設定の画面、作戦の指令書と手帳、読み込み画面の指令書、ドイツ側の文書や日記、
任務の目標、アイテムの名前、マルタの拠点の会話、ゲーム中の知らせを日本語にしています。
ムービーや兵士の会話には、日本語の字幕が出ます（声は英語のままです）。

■ 入れ方
1. この zip の中の winmm.dll を、ゲームのフォルダ（RealRTCW.x64.exe があるフォルダ）に置きます。
   Steam のライブラリでゲームを右クリック →「管理」→「ローカルファイルを閲覧」で開けます。
2. いつもどおり Steam から起動します。

■ 外し方
ゲームのフォルダから winmm.dll を消せば、英語版に戻ります。
ゲームのファイルは書き換えません。
パッチは日本語のデータを %LOCALAPPDATA%\RealRTCW_JP フォルダに置いて使います。
外したあとは、このフォルダも消してかまいません。

■ 遊ぶときの注意
・字幕を出す設定（cg_drawSubtitles）を、パッチが入っているあいだはオンにします。
・セーブデータは英語版と共通です。パッチを入れたり外したりしても続きから遊べます。
・タイトルのロゴ、地図や写真に描かれた文字、スタッフの名前、キーの名前（ENTER など）、
  武器の型番（MP40 など）、セーブの日付は英語のままです。
・アドオンのキャンペーン「Karsiah Raid」と、マルチプレイ・協力プレイは対象外です。
・ほかの MOD やツールが winmm.dll を使っているときは、同時には使えません。

■ 更新履歴
v1.1（2026-11-26）
・読み込み画面の手書きの目標の字を、フリーフォントの Klee One に替えました。
v1.0（2026-11-26）
・最初の公開。

■ クレジット
・メニューと字幕の文字は Noto Sans JP、読み込み画面の手書きの文字は Klee One
  （どちらも SIL Open Font License 1.1）から作った絵を winmm.dll に入れて使っています。
  ライセンスは同梱の OFL.txt をご覧ください。
・作戦の文書の訳の一部は、同じ作者の「Return to Castle Wolfenstein 日本語化パッチ」と共通です。
・このパッチの使用は自己責任でお願いします。
・配布物には原作のプログラムやデータは入っていません。

RealRTCW は WolfETPlayer ほかの作者による MOD です。
Return to Castle Wolfenstein と Wolfenstein は id Software LLC（ZeniMax Media 傘下）の商標です。
ゲームの画像・文章の権利は原作の権利者にあります。

ご意見・誤訳の報告: https://github.com/higesho/wolfenstein-ja/issues
サイト: https://higesho.github.io/wolfenstein-ja/realrtcw/
"""
def main():
    os.makedirs(REL, exist_ok=True)
    rd = README.format(ver=VER).replace('\n', '\r\n')
    open(os.path.join(REL, '読んでください.txt'), 'w', encoding='utf-8-sig', newline='').write(rd)
    ofl = open(r'L:\project4\lego-ja-work\release\hp1\OFL.txt', encoding='utf-8-sig').read()
    body = ofl[ofl.index('This Font Software is licensed'):]
    ofl = ('The Japanese characters drawn by winmm.dll, and the Japanese text in the replaced menu\n'
           'images, are bitmap images rendered from Noto Sans JP (variable font, weights 600-800).\n'
           'The handwritten Japanese on the loading screens is rendered from Klee One (SemiBold).\n'
           'No font file is included.\n\n'
           "Noto Sans JP: Copyright 2014-2021 Adobe (http://www.adobe.com/), with Reserved Font Name 'Source'.\n"
           'Klee One: Copyright 2020 The Klee Project Authors (https://github.com/fontworks-fonts/Klee)\n\n') + body
    open(os.path.join(REL, 'OFL.txt'), 'w', encoding='utf-8-sig', newline='').write(ofl)
    shutil.copy(os.path.join(ROOT, 'build', 'winmm.dll'), os.path.join(REL, 'winmm.dll'))
    zp = os.path.join(REL, 'RealRTCW_JP.zip')
    with zipfile.ZipFile(zp, 'w', zipfile.ZIP_DEFLATED) as z:
        for f in ('winmm.dll', '読んでください.txt', 'OFL.txt'):
            z.write(os.path.join(REL, f), f)
    print(zp, os.path.getsize(zp))
main()
