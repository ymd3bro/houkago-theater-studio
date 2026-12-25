# 放課後シアター スタジオ

台本を書くと、声と字幕つきの会話劇の動画になる Windows 用のアプリです。ゲームの素材や声のソフトがなくても動きます。

![画面](docs/window.png)

> 非公式のファンツールです。Yostar、NEXON Games とは関係ありません。ゲームの素材は入っていません。

## 使い方

1. [Releases](https://github.com/ymd3bro/houkago-theater-studio/releases/latest) から zip をダウンロードして、「すべて展開」します。
2. `放課後シアタースタジオ.exe` を開いて、**「準備を始める」** を押します（最初の 1 回だけ。約 130MB をダウンロードします）。
3. 見本の台本が出たら、文字を書きかえて、右上の **「書き出し」** を押します。

これで動画（MP4）とサムネイルができます。2 回目からは exe を開くだけです。くわしい操作は [使い方.txt](使い方.txt) にあります。

- Windows 10 / 11（64bit）で、空き容量が 1.2GB ほど必要です。
- 「Windows によって PC が保護されました」と出るのは、個人が作った署名のない exe だからです。[中身のコード](プログラム/起動.cs)を確かめたうえで使う場合は、「詳細情報」→「実行」で開きます。

## できること

- **縦と横の動画**: ショート用の 1080×1920 と、1920×1080。720p〜4K、30 / 60fps で書き出せます。
- **声**: [VOICEVOX](https://voicevox.hiroshiba.jp/) か AivisSpeech が入っていれば、自動で読み上げます。なければ字幕だけで作れます。
- **オリジナルキャラ**: 自分の絵に、名前や所属を付けて使えます。
- **字幕の見た目**: 形、フォント、色、大きさを変えられます。
- **AI**: Gemini か Claude に、台本を書いてもらえます（自分の API キーが必要です）。
- **ゲームの素材**: [ブルアカ素材抽出](https://github.com/ymd3bro/blue-archive-asset-extractor) で自分の PC のゲームから取り出した立ち絵・背景・曲を使えます。

## 動画を公開する前に

- 公式の二次創作ガイドラインと利用規約を、[公式サイト](https://bluearchive.jp/)で確かめてください（非営利であること、ゲームの素材をそのまま使うだけのものにしないこと など）。
- VOICEVOX や AivisSpeech の声を使ったら、`VOICEVOX:四国めたん` のような表記が必要です。アプリの「情報」タブに、コピー用の文が出ます。
- 絵・曲・フォントは、自分で作ったものか、使ってよいと分かっているものだけを使ってください。
- 作った動画の内容と公開は、使う人の責任です。

---

# くわしい説明

必要なところだけ開いて読んでください。

<details>
<summary><b>自分の背景・曲・キャラを使う</b></summary>

![オリジナルキャラを作る画面](docs/original-character.png)

- **背景・曲・効果音・フォント**: メニュー「声・素材 → 自分の素材のフォルダーを開く」で出るフォルダーの `背景`・`曲`・`効果音`・`字体` に入れて、「素材を読み直す」を押します。
- **キャラ**: 表情ごとの絵に、名前・所属・性格のメモを付けて登録します。モブなど、いまあるキャラの名前だけを変えて、別のキャラとして登録することもできます（もとのキャラは残ります）。
- **素材がないとき**: 背景はアプリが描く 10 色（空・夕やけ・夜 など）、絵のないキャラは名前とセリフだけで出ます。先生は、らくがきの絵が入っています。

</details>

<details>
<summary><b>ゲームの素材を使う</b></summary>

左の「抽出」タブのボタンから [ブルアカ素材抽出](https://github.com/ymd3bro/blue-archive-asset-extractor) をダウンロードすると、アプリが自動で見つけます。取り出した素材は、そのまま一覧に出ます。

新しい生徒や別の衣装も、取り出せば自動で一覧に増えます。顔の位置は自動で測りますが、目を閉じた絵がないキャラは目分量になります。

</details>

<details>
<summary><b>声の種類</b></summary>

| 声 | 使い方 |
|---|---|
| VOICEVOX / AivisSpeech | PC に入れておくと、自動で見つけて起動します。メニュー「声・素材 → 声の設定」で、キャラごとに声をえらびます |
| A.I.VOICE | A.I.VOICE Editor が入っている PC で使えます（動かして確かめていません） |
| VOICEROID など | そのソフトで保存した音声ファイルを、セリフに割り当てます |
| 声なし | 「動画の設定 → 声なしで作る」 |

</details>

<details>
<summary><b>AI を使う</b></summary>

メニュー「声・素材 → AI の設定」で、Gemini か Claude をえらんで、自分の API キーを入れます。キーがなくても、注文文をコピーして Gemini や Claude の画面に貼る方法で使えます。

- キーは、この PC の `設定` フォルダーにだけ保存します。
- お題やキャラの名前・メモなどは、えらんだ AI の会社（Google か Anthropic）に送られます。
- 料金は、キーの持ち主にかかります。Claude の API は、claude.ai の有料プランとは別の料金です。
- Claude では、はじめは Claude Opus 5.6 を使います。送った内容が 30 日間保存される設定の組織でだけ使えます。モデルは「AI の設定」で変えられます。
- Claude が安全上の理由で答えられないときは、別のモデルが自動で書き直します（Anthropic の「refusal fallbacks」）。
- 「全部 AI におまかせ」は、題名と大まかな内容だけで動画まで作る機能ですが、おすすめしません。キャラの口調や設定をまちがえることがあるので、公開する前にかならず見直してください。
- 本物の API キーでは、まだ確かめていません。

</details>

<details>
<summary><b>うまく動かないとき</b></summary>

| 困ったこと | すること |
|---|---|
| ダウンロードできない | インターネットを確かめて、もう一度「準備を始める」を押します。ダウンロードずみのものは、そのまま使います |
| 「フォルダーの場所が長すぎます」と出る | `D:\放課後シアタースタジオ` のような短い場所に、フォルダーごと動かします |
| 窓ではなくブラウザーで開く | Microsoft Edge WebView2 が入っていない PC では、そうなります。終わるときは「ファイル → 終了」です |
| 声が出ない | VOICEVOX などが入っているか確かめます |
| exe が開けない | Windows 11 の「スマート アプリ コントロール」が有効な PC では、開けないことがあります。`プログラム\exeを作り直す.bat` で、自分の PC で exe を作ることもできます |

直らないときは、`キャッシュ\app.log` の中身を [Issues](https://github.com/ymd3bro/houkago-theater-studio/issues) に書いてください。フォルダーの場所にあなたの名前が入っていたら、消してから貼ってください。

作者の PC（Windows 11）では、準備から書き出しまで動くことを確かめました。ほかの PC では、まだ試せていません。

</details>

<details>
<summary><b>フォルダーの中身と、新しい版への入れかえ</b></summary>

| 場所 | 中身 |
|---|---|
| `放課後シアタースタジオ.exe` | アプリの入り口（zip にだけ入っています） |
| `プログラム` | アプリの本体 |
| `台本`・`できた動画`・`自分の素材`・`設定`・`キャッシュ` | 使うとできます |

新しい版に入れかえるときは、いちばん下の 5 つを新しいフォルダーにコピーします。やめるときは、フォルダーごと消すだけです。

</details>

<details>
<summary><b>はじめの準備でダウンロードする部品</b></summary>

次の部品は zip に入っておらず、python.org と pypi.org からダウンロードします（入れたあとは約 400MB。版と SHA-256 は[部品.tsv](プログラム/部品.tsv)）。それぞれのライセンスに従って使ってください。

- [Python](https://www.python.org/)、NumPy、Pillow、OpenCV（opencv-python-headless）
- [FFmpeg](https://ffmpeg.org/)（imageio-ffmpeg に入っているもの）
- [pywebview](https://pywebview.flowrl.com/) と関連の部品（pythonnet、clr_loader、cffi、pycparser、proxy_tools、bottle、typing_extensions）
- [Anthropic の Python ライブラリ](https://github.com/anthropics/anthropic-sdk-python) と関連の部品（pydantic、httpx2 など）
- certifi、Microsoft Visual C++ ランタイム

</details>

## ライセンス

コードと、先生のらくがきの絵（`プログラム\engine\sensei.png`）は [MIT License](LICENSE) です。ゲームの素材の権利は、Yostar、NEXON Games などの権利者にあります。

権利者の方から連絡があれば、公開をやめるなどの対応をします。[Issues](https://github.com/ymd3bro/houkago-theater-studio/issues) からお願いします。

台本を Python で書きたい人には、[放課後シアター キット](https://github.com/ymd3bro/houkago-theater-kit) もあります。
