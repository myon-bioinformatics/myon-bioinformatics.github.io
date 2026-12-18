# 🎵 音楽スタジオ

歌詞・コード進行・曲順を組んで作曲します。4 種の試験音を、無加工・LPF・HPF・BPF で聴き比べられます。

```toon
app: listen
words[155]{name,text}:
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
  song_title,Tone.js で作曲する
  song_key,キー
  song_bpm,BPM
  song_major,長調（五度圏の順）
  song_minor,短調（平行調）
  song_order,曲順
  song_orders,Aメロ サビ サビ、Aメロ Bメロ サビ、イントロ Aメロ サビ アウトロ
  song_example,"例：{text}"
  song_tracks,トラック
  song_melody,🎤 メロディ
  song_chords,🎹 コード
  song_rhythm,🥁 リズム
  song_sfx,💿 効果音
  song_chord_text,"Aメロ = I V vi IV\nサビ = IV V I I"
  song_voice_of,"{name} の音色"
  song_transpose,トランスポーズ（半音）
  song_transpose_of,"{name} のトランスポーズ（半音）"
  song_chords_title,コードを1音ずつ鳴らす
  song_chords_of,"{name} をコードとして鳴らす"
  song_loop_title,曲の長さまで繰り返す
  song_loop_of,"{name} を曲の長さまで繰り返す"
  song_solo_title,このトラックだけソロで再生する
  song_solo_of,"{name} をソロで再生する"
  song_mute_title,このトラックをミュートする
  song_mute_of,"{name} をミュートする"
  song_text_of,"{name}（音名・I〜vii・null は休符、♩ などの音符で長さ、コードは I7・♭III・I on III、( … )*2 で繰り返し。パート名 = … の行は曲順どおりに並びます）"
  song_keypad,🎹 鍵盤（鳴らして、押した音を最後に触れたトラックの終わりに足す）
  song_backspace,⌫ 最後の音を消す
  song_octave,オクターブ
  song_unit,音の長さ
  song_whole,全音符
  song_half,二分音符
  song_quarter,四分音符
  song_eighth,八分音符
  song_sixteenth,十六分音符
  song_stamp_title,押した音をトラックに足す
  song_stamp,✍️ 入力
  song_pc_title,PCキーボードの数字キーで、キーの音階を弾く（1＝キーの音）
  song_pc,⌨️ PC鍵盤
  song_bind_title,任意のPCキーを鍵盤に割り当てる
  song_bind,🎛 キー割当
  song_syntax_title,トラック記法の説明を開く
  song_syntax,❓ 記法
  song_credit,"🎼 録音: nbrosowsky/tonejs-instruments（CC BY 3.0）・sonic-pi-net/sonic-pi（CC0）・karolpiczak/ESC-50 の ESC-10（CC BY 3.0）"
  song_syntax_heading,✍️ トラック記法
  song_syntax_notes,音名（`C4 E4 G4`）・度数（`I V vi IV`）・休符（`null`）を空白区切りで書きます。
  song_syntax_more,長さは音符（🎶 全〜♬ 16分）、繰り返しは `(C4 E4)*2`、パート分けは `サビ = ...` です。
  song_pc_degrees,🎵 度数（1＝キーの音）
  song_pc_up,⤴️ 1・2 の1オクターブ上
  song_pc_rest,⏸ 休符 null
  song_pc_flat,♭ 半音下げ
  song_pc_fifths,⭕ キーを五度圏の隣へ
  song_pc_octave,🎚 オクターブ
  song_play,▶ 再生
  song_stop,■ 停止
  song_repeat,曲を繰り返し再生する
  song_export,MusicXML を書き出す
  song_export_en,Export MusicXML
  song_import,MusicXML を読み込む
  song_import_en,Import MusicXML
  song_apply,選択中トラックのトランスポーズを譜面テキストへ反映
  song_lyrics,歌詞メモ
  song_lyrics_en,Lyrics notes
  song_lyrics_hint,歌詞をメモ（任意・再生には使いません）
  song_lyrics_hint_en,Optional lyrics notes (not used in playback)
  song_lyrics_note,曲データに保存されます。再生時に歌う機能ではありません。
  song_lyrics_note_en,Saved with the score. These notes are not sung during playback.
  song_cochlea,👂 聴覚器（蝸牛 ERB モデル）
  song_cochlea_about,"外耳・中耳の通過特性 → 蝸牛基底膜（16 ERB 帯域: 100–3800 Hz）→ 有毛細胞整流・対数圧縮による発火分布をリアルタイム表示します。"
  song_mic,🎙 マイクで聴く
  song_cochlea_python,🐍 Python 蝸牛モデルで解析
  song_cochlea_map,蝸牛 ERB 発火マップ
  song_cochlea_hint,鍵盤を押すかマイクを開くと基底膜の発火を表示します。
  song_sampler,🎛 サンプラー＆XYパッド（エフェクター・音階演奏）
  song_record,⏺ 録音して鍵盤化（2秒）
  song_sample_title,録音した音を鍵盤で鳴らす
  song_sample_use,🎹 録音音で弾く
  song_sample_hint,録音すると、その音程を基準に鍵盤で音階演奏できます。
  song_mode,モード
  song_xy_scale,"🎹 音階スワイプ（X: 音階 / Y: LPF・ビブラート）"
  song_xy_effect,"🎛 エフェクター（X: LPF周波数 / Y: レゾナンスQ）"
  song_xy_pad,XY エフェクター・音階パッド
  song_xy_hint,パッドに触れて動かすと演奏・フィルタ操作ができます。
  song_soundtest,🔊 サウンド＆マイクテスト
  song_left,◀ 左 (L)
  song_right,▶ 右 (R)
  song_sweep,〰️ スイープ (100–3800 Hz)
  song_mic_level,🎙 マイクレベル確認
  song_soundtest_hint,L/R・スイープ出力やマイク入力レベル（dBFS / クリップ）を確認できます。
  song_ended,試聴が終わりました。
  song_timeline,試聴タイムライン
  song_no_timeline,"タイムラインを表示できません: "
  song_playing,"{count}音を再生します。"
  song_timeout,音源の起動がタイムアウトしました。
  song_cannot_play,"試聴できません: "
  song_no_python,"⚠️ 🐍 Python を読み込めません: "
  song_empty,トラックに音を入れてください（例 C4 E4 G4）。
  song_check_input,入力を確認してください。
  song_stopped,停止しました。
  song_peak,"👂 最大発火: ch{channel} ({hz} Hz) / 強度 {share}%"
  song_silent,👂 無音（鍵盤を押すかマイクを開くと基底膜の発火を表示します）
  song_no_mic,⚠️ このブラウザではマイク入力を使えません。
  song_mic_stop,⏹ マイクを止める
  song_mic_failed,"⚠️ マイクを開けません: "
  song_cochlea_busy,⏳ 🐍 蝸牛モデルを計算中…
  song_cochlea_peak,"🐍 A{octave} ({hz} Hz) → 最大発火 ch{channel} ({center} Hz, Q={q}, 発火 {share}%)"
  song_cannot_analyse,"解析できません: "
  song_no_sampler,⚠️ このブラウザでは録音サンプラーを使えません。
  song_recorded,"🎙 録音完了（{seconds}s / 基準音 {name}）— 鍵盤で弾けます。"
  song_cannot_convert,"⚠️ 録音を変換できません: "
  song_record_stop,⏹ 録音停止
  song_recording,⏺ 録音中（最大2秒）…
  song_cannot_record,"⚠️ 録音できません: "
  song_sweeping,〰️ 100 → 3800 Hz スイープ再生中
  song_left_playing,◀ 左 (L) 440 Hz 再生中
  song_right_playing,▶ 右 (R) 440 Hz 再生中
  song_mic_test_stopped,マイクテストを停止しました。
  song_level_stop,⏹ レベル確認を止める
  song_bind_start,割り当てたい鍵盤（C〜B）を押してから、使いたいPCキーを押してください。
  song_bind_end,キー割当モードを終了しました。
  song_bind_ask,"🎹 {note} に割り当てる PC キーを押してください（Esc で中止）。"
  song_bind_cancel,キー割当を中止しました。
  song_bound,"✅ {code} → {note} を割り当てました。"
  song_key_now,"⭕ キー {key}"
  song_octave_now,"🎚 オクターブ {octave}"
  song_no_transpose,トランスポーズが 0 です。
  song_transposing,⏳ 🐍 譜面を移調中…
  song_transposed,"{track}: {sign}{semitones} 半音を譜面へ反映しました。"
  song_cannot_transpose,"移調できません: "
  song_cannot_save,"保存できません: "
  song_opened,"📂 {name}（{shown} / {count} トラック）"
  song_cannot_open,"開けません: "
  song_all_muted,ミュートを解除してください。
abbr[8]{name,text}:
  Hz,Hertz（1秒あたりの振動数）
  bit,bit（量子化ビット数）
  LPF,Low-Pass Filter（低域通過フィルタ）
  HPF,High-Pass Filter（高域通過フィルタ）
  BPF,Band-Pass Filter（帯域通過フィルタ）
  BPM,beats per minute（1分あたりの拍数）
  ERB,Equivalent Rectangular Bandwidth（聴覚フィルタの等価矩形帯域幅）
  dBFS,decibels relative to full scale（フルスケール基準のデシベル）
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
