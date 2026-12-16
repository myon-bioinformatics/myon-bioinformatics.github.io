# 📝 Better than Word

文章・表・図・数式を Markdown＋TOON で打つと、右に描けた形が出ます。図や表の中身は `toon` フェンスに書きます。書き方は 📂 の「📗 書き方の手引き」に、原稿と出来上がりを並べてあります。

```toon
app: better-than-word
```

## ❓ 使い方

| 操作 | 場所 | できること |
| --- | --- | --- |
| 🔍 | 原稿の上 | 仕上がり・改ページプレビュー・中間データ（ブロック・HTML・見出しとリンク・Base64）を切り替える |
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

### 画像とスライドを原稿に入れる

次の原稿を貼り、🔍 で「改ページプレビュー」を選ぶと、1ページ目に画像、2ページ目にスライドが2枚並びます。仕上がりで水平線になる `---` が、保存するHTMLと同じ位置でページを区切ります。コード内の `---` は区切りません。

````markdown
```toon
scene:
  width: 320
  height: 180
  layers[1]{id,kind,x,y,w,h,text,fontSize,fill}:
    title,text,24,60,272,60,観測記録,28,"#194566"
```

---

```toon
slides[2]:
  - width: 320
    height: 180
    layers[1]{id,kind,x,y,w,h,text,fontSize,fill}:
      a,text,24,60,272,60,変更前,28,"#194566"
  - width: 320
    height: 180
    layers[1]{id,kind,x,y,w,h,text,fontSize,fill}:
      b,text,24,60,272,60,変更後,28,"#157047"
```
````

画像・スライド工房と同じレイヤーを使います。背景は既定で白です。PNGを入れる場合は `kind` を `image` にし、文字用の3列を `src` に替え、`"data:image/png;base64,…"` を指定します。外部画像は読み込みません。

`slides[n]` は同じ寸法で1〜20枚です。`scene` と `slides` には、原稿の読込上限（UTF-8で16 MiB）まで、PNGを含む大きなブロックを使えます。その他のTOONは1ブロック65,536バイトまでです。警告の下に残ったブロックを原稿側で直すと、再び描かれます。再編集するにはMarkdownまたはBase64（復号後16 MiBまで）、表示用には改ページHTMLを保存してください。

## 💡 ヒント

```toon
hints[3]{target,title,text}:
  "#rich-markdown-source",原稿,ここに Markdown＋TOON を打つと、そのたびに右へ描き直します。
  "#rich-markdown-layer",🔍 プレビュー・中間データ,改ページプレビューでHTMLの区切りを確認できます。ブロック・HTML・見出しとリンク・Base64 も見られます。
  "#rich-markdown-preview",仕上がり,描けた形です。💾 で Markdown・Word・HTML などに保存できます。
```
