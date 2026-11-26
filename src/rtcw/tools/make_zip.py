# 配布用の zip（winmm.dll・読んでください.txt・OFL.txt）を作る
import os, zipfile, shutil
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
REL = os.path.join(ROOT, 'release')
VER = '1.1'
README = """リターン・トゥ・キャッスル・ウルフェンシュタイン 日本語化パッチ v{ver}
==============================================================

Steam 版「Return to Castle Wolfenstein」（PC、シングルプレイ）を日本語で遊べるようにする、
非公式のファンメイド日本語化パッチです。開発元・販売元とは関係ありません。

メニューや設定の画面、作戦の指令書と手帳、ドイツ側の文書や日記、任務の目標、
アイテムの名前やゲーム中の知らせを日本語にしています。
ムービーや兵士の会話には、日本語の字幕が出ます（声は英語のままです）。

■ 入れ方
1. この zip の中の winmm.dll を、ゲームのフォルダ（WolfSP.exe があるフォルダ）に置きます。
   Steam のライブラリでゲームを右クリック →「管理」→「ローカルファイルを閲覧」で開けます。
2. いつもどおり Steam から起動します（シングルプレイ）。

■ 外し方
ゲームのフォルダから winmm.dll を消せば、英語版に戻ります。
ゲームのファイルは書き換えません。
パッチは日本語のデータを %LOCALAPPDATA%\RTCW_JP フォルダに置いて使います。
外したあとは、このフォルダも消してかまいません。

■ 遊ぶときの注意
・セーブデータは英語版と共通です。パッチを入れたり外したりしても続きから遊べます。
  セーブの説明（経過時間・体力）は、セーブしたときの言語で残ります。
・字幕は、声の入った会話とムービーに出ます。叫び声や物音、わざと聞き取れないつぶやきには出ません。
・読み込み中の画面の大きな文字（please wait など）、タイトルのロゴ、地図や絵に描かれた文字、
  スタッフクレジット、キーの名前（ENTER など）、武器の型番（MP40 など）は英語のままです。
・マルチプレイ（WolfMP.exe）は対象外です。
・ほかの MOD やツールが winmm.dll を使っているときは、同時には使えません。

■ 更新履歴
v1.1（2026-11-26）
・字幕が出ていなかった音声に字幕を付けました（ロケット基地の場内放送、
  クーゲルシュタットの戦車長の無線、教会と地下墓所の会話など 26 件）。
・セーブデータが無いときの表示「(no savegames)」を日本語にしました。
v1.0（2026-11-26）
・最初の公開。

■ クレジット
・日本語の文字は Noto Serif JP（SIL Open Font License 1.1）から作った絵を winmm.dll に入れて使っています。
  ライセンスは同梱の OFL.txt をご覧ください。
・このパッチの使用は自己責任でお願いします。
・配布物には原作のプログラムやデータは入っていません。

Return to Castle Wolfenstein と Wolfenstein は id Software LLC（ZeniMax Media 傘下）の商標です。
ゲームの画像・文章の権利は原作の権利者にあります。

ご意見・誤訳の報告: https://github.com/higesho/wolfenstein-ja/issues
サイト: https://higesho.github.io/wolfenstein-ja/rtcw/
"""
def main():
    os.makedirs(REL, exist_ok=True)
    rd = README.format(ver=VER).replace('\n', '\r\n')
    open(os.path.join(REL, '読んでください.txt'), 'w', encoding='utf-8-sig', newline='').write(rd)
    ofl = open(r'L:\project4\lego-ja-work\release\hp1\OFL.txt', encoding='utf-8-sig').read()
    ofl = ofl.replace('dinput8.dll', 'winmm.dll').replace('(Bold instance)', '(SemiBold, weight 600)')
    open(os.path.join(REL, 'OFL.txt'), 'w', encoding='utf-8-sig', newline='').write(ofl)
    shutil.copy(os.path.join(ROOT, 'build', 'winmm.dll'), os.path.join(REL, 'winmm.dll'))
    zp = os.path.join(REL, 'RTCW_JP.zip')
    with zipfile.ZipFile(zp, 'w', zipfile.ZIP_DEFLATED) as z:
        for f in ('winmm.dll', '読んでください.txt', 'OFL.txt'):
            z.write(os.path.join(REL, f), f)
    print(zp, os.path.getsize(zp))
main()
