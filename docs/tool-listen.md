# 🎵 音楽スタジオ

歌詞・コード進行・曲順を組んで作曲します。4 種の試験音を、無加工・LPF・HPF・BPF で聴き比べられます。

```toon
app: listen
words[22]{name,text}:
  sine,〰️ 正弦波（440 Hz）
  chord,🎹 A メジャーコード
  noise,🌫️ ノイズ（シード固定）
  padded,🔇 前後が無音の 440 Hz
  none,無加工
  lowpass,LPF
  highpass,HPF
  bandpass,BPF
  x_title,周波数（Hz）
  y_title,振幅（dB）
  dominant,主周波数
  silence,無音区間
  no_silence,なし
  span,"{start}–{end} フレーム（{from}–{to} s）"
  and,、
  play,▶ 再生
  stop,⏹ 停止
  spectrum,"{id} のスペクトル（Hz と dB）"
  open,🎧 試聴する
  intro,"{rate} Hz・16 bit・モノラルの短い試験音を、無加工と LPF・HPF・BPF で聴き比べます。▶ を押したときだけ鳴ります。数値は clips.json（SSIS で計算）のまま、スペクトルは DRAgoWing の図です。"
  noscript,▶ の再生には JavaScript が必要です。
  missing,—（null）
abbr[5]{name,text}:
  Hz,Hertz（1秒あたりの振動数）
  bit,bit（量子化ビット数）
  LPF,Low-Pass Filter（低域通過フィルタ）
  HPF,High-Pass Filter（高域通過フィルタ）
  BPF,Band-Pass Filter（帯域通過フィルタ）
```

## ❓ 使い方

| 操作 | できること |
| --- | --- |
| キー・BPM・音の長さ | 曲の土台を決める |
| ✍️ 入力 | 音名（C4 E4 G4）・度数（I V vi IV）・休符（null）を空白区切りで書く。記法は ❓ 記法に |
| ⌨️ PC鍵盤 | 1〜7 で度数、8 9 で1オクターブ上、0 で休符、Shift で半音下げやキー・オクターブの切り替え |
| ▶ ■ 🔁 | 再生・停止・繰り返し |
| 💾 📂 | 曲を保存・読み込み（💾 は MusicXML） |
| 👂 🎛 🔊 | 蝸牛モデル・サンプラーと XY パッド・サウンドとマイクのテスト |
| 🎧 試聴する | 4 種の試験音を無加工・LPF・HPF・BPF で聴き比べる（▶ を押したときだけ鳴る） |

## 💡 ヒント

```toon
hints[5]{target,title,text}:
  "#song-order",曲順,パートの名前を並べると、その順に再生します。
  "#song-play",▶ 再生,書いた曲をこのキーと BPM で鳴らします。
  "#song-xy-pad",XY パッド,触れて動かすと、音階を弾いたりフィルタをかけたりできます。
  "#song-key-stamp",✍️ 入力,オンのあいだは、押した音がそのままトラックに書き足されます。
  "#song-pc-keys",⌨️ PC鍵盤,数字キーの 1 がキーの音です。0 で休符、Shift と組み合わせると半音下げやオクターブの切り替えになります。
```
