# 📍 地図URL・座標ピン留め

実在の緯度・経度から Apple Maps と Google Maps の URL を作り、地点をピン留めして共有します。最初の地点は 🪐 仮想・拡張エリアの東京と同じです。

```toon
app: maps
words[53]{name,text}:
  title,地点
  lead,緯度・経度から Apple Maps と Google Maps の URL を作成。ピンはこのブラウザに保存できます。
  place,パラレル東京の地点
  free,自由入力
  lat,緯度
  lon,経度
  name,地点名（任意）
  url,地図URLから読み取る（任意。短縮URLは展開しません）
  use,URLから座標を入力
  valid,有効な座標です。
  bad_point,緯度は−90〜90、経度は−180〜180の数値を入力してください。
  bad_url,URLから座標を読み取れませんでした。
  tolerance,範囲
  r0,指定なし（地点のみ）
  r25,GPS
  r100,建物
  r350,駅
  r1000,公園
  r3000,地区
  custom,自由指定
  custom_radius,半径（m、自由指定のとき）
  zoom,タイルのズーム（0〜22）
  open_google,Google Mapsを開く
  open_apple,Apple Mapsを開く
  open_place,パラレル東京の対応地点へ
  pin,ピン留め
  repin,ピンを更新
  unpin,解除
  pins,ピン留めした地点
  no_pins,ピンはまだありません。
  pin_note,このブラウザに保存。地点リンクを渡せば、相手も同じ座標を開けます。
  saved,このブラウザに保存しました。
  unsaved,ブラウザに保存できません。この画面を閉じるまでのピン留めです。
  unreadable,保存済みピンを読めませんでした。この画面ではピン留めできます。
  full,ピンは100件までです。不要なピンを解除してください。
  pinned,ピン留めしました。
  copy_google,Google URLをコピー
  copy_apple,Apple URLをコピー
  copy_link,地点リンクをコピー
  share,共有
  share_text,共有テキスト
  copied,コピーしました。
  uncopied,コピーできませんでした。選択したテキストをコピーしてください。
  shared,共有しました。
  nearby,範囲内の東京の地点
  within,"{n}件（中心からの直線距離）"
  point_only,地点のみ
  radius,"半径: {n} m"
  link,地点リンク
  details,範囲データ・すべての形式
  json,範囲データ（JSON）
  g_area,Google Maps（範囲）
  a_area,Apple Maps（範囲）
tokyo[6]{name,text}:
  link,この地点の地図URL・座標ピン留め
  back,元の指定範囲へ戻る
  range,"指定範囲：半径 {n} m。地点を選んだ後も半径を引き継ぎます。"
  unread,指定範囲を読み取れませんでした。
  noscript,座標の入力・ピン留めにはJavaScriptが必要です。
  open,パラレル東京を開く
```

東京の地点は PySaiyanWeBoo のミニチュア用の概略座標で、施設の正確な入口の位置ではありません。範囲 URL は地図に見せる広さの指定で、地図の上に円や四角を描くものではありません。

## ❓ 使い方

| 操作 | できること |
| --- | --- |
| 📍 地点 | パラレル東京の地点を選ぶか、緯度・経度を打つ。◀ ▶ ▲ ▼ で隣の地点へ |
| URLから座標を入力 | Apple Maps・Google Maps の URL から座標を読み取る（短縮 URL は展開しない） |
| 範囲 | GPS・建物・駅・公園・地区か自由指定の半径で、地図に見せる広さを決める |
| ピン留め | 地点をこのブラウザに残す。地点リンクを渡すと、相手も同じ座標を開ける |
| コピー・共有 | Google・Apple の URL、地点リンク、共有テキストをコピー |

## 💡 ヒント

```toon
hints[3]{target,title,text}:
  "#map-place",地点,パラレル東京の地点を選ぶと、緯度・経度と地図の URL がそろいます。
  "#map-lat",緯度・経度,好きな場所は緯度・経度を打ちます。地図の URL を貼って読み取ることもできます。
  "#map-share",共有テキスト,ここをコピーして渡すと、相手も同じ地点を開けます。
```
