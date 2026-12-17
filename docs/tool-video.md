# 🎬 動画工房

読み上げ・効果音・GIF／画像を同じタイムラインに載せ、プレビューします。動画ファイルが要るときだけ WebM を書き出します。ファイルは端末の中だけで、どこにも送りません。

```toon
app: video
words[59]{name,text}:
  drawing,対話図
  story,▶ Story
  back,タイムラインに戻る
  story_help,図とStoryを切り替えられます。Storyの指定がない場合は読み上げ欄の文章と時間を字幕に使います。WebMにはStoryの音声が入ります。工房の効果音と読み上げ音声は含みません。
  story_error,図またはStoryを開けませんでした。入力とブラウザの対応状況を確認してください。
  story_ready,Storyを表示中です。WebMでこのStoryを書き出します。
  diagram_ready,対話図を表示中です。Storyに切り替えると動画を書き出せます。
  story_busy,処理中です。停止してから開いてください。
  preview,プレビューと再生
  play,▶ 再生
  stop,■ 停止
  export,💾 WebM
  export_io,WebM を書き出す
  export_tip,タイムラインまたは表示中の Story を WebM にします
  save_plan,🧾 計画
  save_plan_io,計画 JSON を書き出す
  save_plan_tip,中間の計画だけを JSON で残します
  open_plan,📂 計画・図
  open_plan_io,計画または Archify の図を JSON で読み込む
  ready,見本は資料を PDF に保存する手順です。▶ で再生し、読み上げや画像・効果音を編集できます。
  stage,プレビュー
  layers,🔍 中間データ
  layer_done,📄 仕上がり（プレビュー）
  layer_plan,🧱 計画 JSON
  layer_tracks,🎚 トラック要約
  tracks,トラック
  sound,🔊 サウンド
  speech,🗣️ 読み上げ
  speech_note,1行が1フレーズ。任意で `|1200` のように長さ（ms）を付けます。未指定は文字数から見積ります。
  speech_example,"画面右上の共有ボタンを押します|4000\nPDF形式を選んで保存します|4000\n保存したファイルを確認します|4000"
  sfx,💿 効果音
  sfx_note,音声ファイルを追加し、開始時刻（秒）を書きます。端末の中だけです。
  sfx_open,📂 効果音
  sfx_io,効果音を追加
  sfx_list,効果音クリップ
  visual,🎞 映像
  gif,🎞 GIF・画像
  gif_note,追加順がタイムライン上のコマです。各コマの表示時間（ms）を変えられます。
  gif_open,📂 画像・GIF
  gif_io,GIF・画像を追加
  hold,既定の長さ
  clips,映像クリップ
  noscript,▶ と 💾 には JavaScript が必要です。
  captions,表示
  timeline,動画タイムライン
  no_timeline,"タイムラインを表示できません: "
  empty,読み上げか GIF／画像を入れてください。
  exporting,💾 WebM を書き出し中…（読み上げ音声はプレビュー用。書き出しは字幕＋効果音です）
  playing,▶ 再生中
  no_webm,WebM を書けませんでした（このブラウザでは録画できません）。
  saved_webm,💾 video-kobo.webm を書き出しました。
  ended,再生が終わりました。
  cannot_play,"再生できません: "
  hold_of,{name} の表示時間（ms）
  start_of,{name} の開始（秒）
  stopped,停止しました。
  saved_plan,🧾 video-plan.json を書き出しました。
  restored,計画の読み上げを復元しました。GIF／効果音ファイルは改めて📂してください。
  unreadable_plan,計画 JSON を読めませんでした。
```

## ❓ 使い方

| 操作 | できること |
| --- | --- |
| 🗣️ 読み上げ | 1行＝1フレーズ。`\|1200` で長さ（ms）を指定 |
| 💿 効果音 | 音声を追加し、開始秒を指定 |
| 🎞 GIF・画像 | コマを追加し、表示時間（ms）を指定 |
| ▶ ■ | タイムライン再生・停止（読み上げはブラウザの音声合成） |
| 🔍 | 計画 JSON など中間データを表示 |
| 💾 WebM | 同じタイムラインを WebM に書き出し（字幕＋効果音。合成音声はプレビュー用） |
| 🧾 / 📂 計画 | 計画 JSON の書き出し・読み込み（媒体ファイルは再選択） |

## 対話図と Story

「📂 計画・図」で Archify の図 JSON を開きます。図の検索・拡大や階層の折り畳みは図種に応じて使えます。
Story を選ぶと、読み上げ欄の文章と指定時間を字幕にした動画を確認できます。
場面や注目点を指定する場合は、図を `diagram`、公式の第2版の原稿または第1版のショット計画を `story` に入れた JSON を開きます。
「💾 WebM」で表示中の Story を出力します。HTTPS または localhost で、VP9 と Opus の WebCodecs エンコードに対応したブラウザが必要です。
処理中の「■ 停止」は書き出しを中止します。「タイムラインに戻る」で元の編集内容に戻ります。

## 💡 ヒント

```toon
hints[3]{target,title,text}:
  "#video-speech",🗣️ 読み上げ,資料の PDF 保存手順の見本のように、フレーズ単位で字幕と読み上げを進めます。
  "#video-clips",🎞 GIF・画像,音楽工房のトラックと同じく、コマをタイムラインに並べます。
  "#video-export",💾 WebM,動画ファイルが要るときだけ書き出します。普段は ▶ のプレビューで足ります。
```
