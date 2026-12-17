# 🧊 3D工房

頂点と三角形の面で立体を作り、ブラウザで回転・拡大して確認する。初期例は四角錐。Plotly の mesh3d JSON をそのまま編集・保存する。

```toon
app: model-studio
words[13]{name,text}:
  preview,立体プレビュー
  source,メッシュ JSON
  apply,▶️ プレビュー更新
  sample,四角錐に戻す
  open,📂 メッシュ JSON
  save,💾 メッシュ JSON
  ready,描画中…
  rendered,頂点と三角形を描画しました。
  changed,編集内容をプレビュー更新で反映します。
  invalid,有限の頂点座標と有効な三角形の添字を指定してください。
  unavailable,3D描画を開始できません。JSON の編集・保存はできます。
  too_large,256 KiB 以下の JSON を開いてください。
  noscript,3Dプレビューには JavaScript が必要です。
```

## ❓ 使い方

| 操作 | できること |
| --- | --- |
| 頂点 | x・y・z の各配列を同じ長さにする |
| 面 | i・j・k に頂点の添字（0 始まり）を並べる。各面は異なる3頂点 |
| プレビュー更新 | 編集した立体を描画。ドラッグで回転、ホイールやピンチで拡大 |
| 📂 / 💾 | Plotly の mesh3d トレースを JSON として開く・保存する |

1,000 頂点・2,000 三角形まで。入力と保存は端末内で完結する。CAD・テクスチャ・リギング・STL/OBJ の入出力は対象外。

## 💡 ヒント

```toon
hints[2]{target,title,text}:
  "#model-view",立体プレビュー,ドラッグで回転し拡大して面を確認する。
  "#model-source",メッシュ JSON,x・y・z と i・j・k を編集してプレビュー更新。
```
