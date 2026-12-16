# 📍 地図URL・座標ピン留め

実在の緯度・経度から Apple Maps と Google Maps の URL を作り、地点をピン留めして共有します。緯度・経度・地点名は自分で打ち、よく使う地点だけ代表地点から選べます。

```toon
app: maps
words[52]{name,text}:
  title,地点
  lead,緯度・経度・地点名を打つか代表地点を選ぶと、地図の URL ができます。ピンはすぐ下に並び、URL はサイドの 📤 から共有できます。
  place,代表地点
  free,自分で入力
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
  nearby,範囲内の代表地点
  within,"{n}件（中心からの直線距離）"
  point_only,地点のみ
  radius,"半径: {n} m"
  link,地点リンク
  details,範囲データ・すべての形式
  json,範囲データ（JSON）
  g_area,Google Maps（範囲）
  a_area,Apple Maps（範囲）
places[8]{id,label,lat,lon}:
  tokyo-station,東京駅,35.681236,139.767125
  nagoya-station,名古屋駅,35.170915,136.881537
  osaka-station,大阪駅,34.702485,135.495951
  kyoto-station,京都駅,34.985849,135.758767
  sapporo-station,札幌駅,43.068661,141.350755
  hakata-station,博多駅,33.589728,130.420727
  nagoya-dome,バンテリンドーム ナゴヤ,35.185833,136.947778
  mount-fuji,富士山（剣ヶ峰）,35.360556,138.727778
tokyo[2]{name,text}:
  link,この地点の地図URL・座標ピン留め
  noscript,座標の入力・ピン留めにはJavaScriptが必要です。
```

代表地点は駅や施設のおおよその中心で、入口の正確な位置ではありません。範囲 URL は地図に見せる広さの指定で、地図の上に円や四角を描くものではありません。🗼 パラレル東京の各地点からも、その場所の座標でこの地図を開けます。

## ❓ 使い方

| 操作 | できること |
| --- | --- |
| 📍 地点 | 緯度・経度・地点名を打つ。よく使う地点は代表地点のプルダウンから選ぶ |
| 📌 ピン留め | 地点のすぐ下に並び、このブラウザに残る。押すとその地点に戻る |
| URLから座標を入力 | Apple Maps・Google Maps の URL から座標を読み取る（短縮 URL は展開しない） |
| 範囲 | GPS・建物・駅・公園・地区か自由指定の半径で、地図に見せる広さを決める |
| 📤 共有 | サイドの 📤 に地点リンク、Google・Apple の URL、共有テキストが並ぶ |

## 💡 ヒント

```toon
hints[3]{target,title,text}:
  "#map-lat",緯度・経度,行きたい場所の緯度・経度と地点名を打ちます。地図の URL を貼って読み取ることもできます。
  "#map-place",代表地点,よく使う地点はここから選ぶと、緯度・経度と地点名がそろいます。
  ".ui-chrome [data-menu=more] > summary",⋯ この画面の操作,地点リンクや地図の URL はここからコピーして渡せます。
```
