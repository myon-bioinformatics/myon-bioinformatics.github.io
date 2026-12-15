# 📝 Better than Word

文章・表・図・数式を Markdown＋TOON で打つと、右に描けた形が出ます。図や表の中身は `toon` フェンスに書きます。書き方は 📂 の「📗 書き方の手引き」に、原稿と出来上がりを並べてあります。

```toon
app: better-than-word
```

## ❓ 使い方

| 操作 | 場所 | できること |
| --- | --- | --- |
| 🔍 | 原稿の上 | 仕上がりの代わりに中間データ（ブロック・HTML・見出しとリンク・Base64）を見る |
| 📂 | サイド | 📗 手引きと 📚 解説ノートを開く。Markdown・Word・HTML・CSV・JSON・TXT・データ・コード・Base64 を読み込む |
| 💾 | サイド | 📂 と同じ並びで保存し、PowerPoint・Excel にも書き出す |
| 📋 | サイド | 原稿や中間データをコピー |

HTML は貼っても読み込めます（見出し・本文・表・リンクを Markdown に）。Base64 は 📂 で元のファイルに戻し、🔍 で SHA-256 と並べて確かめます。原稿は端末の中で描き、どこにも送りません。

### HTMLをページに分けて保存する

チャットを開かなくても、次の3コマで手順を確認できます。

```toon
frames:
  title: 改ページHTMLの保存
  guide: true
  frames[3]:
    - label: 区切りを入れる
      ui-mock:
        parts[1]:
          - kind: input
            text: "---"
      note: 前後を空行にして「---」だけの行を入れます。通常のプレビューでは水平線です。
    - label: 保存形式を選ぶ
      ui-mock:
        parts[1]:
          - kind: chip
            text: 💾 → HTML（---で改ページ）
      note: サイドの 💾 から「HTML（---で改ページ）」を選ぶと、HTMLを1ファイルで保存できます。
    - label: 保存したHTMLを開く
      ui-mock:
        parts[1]:
          - kind: text
            text: markdown-pages.html
      note: 保存したファイルを開き、区切りの後が次のページに移ったことを確かめます。
```

## 💡 ヒント

```toon
hints[3]{target,title,text}:
  "#rich-markdown-source",原稿,ここに Markdown＋TOON を打つと、そのたびに右へ描き直します。
  "#rich-markdown-layer",🔍 中間データ,仕上がりの代わりに、ブロック・HTML・見出しとリンク・Base64 を見られます。
  "#rich-markdown-preview",仕上がり,描けた形です。💾 で Markdown・Word・HTML などに保存できます。
```
