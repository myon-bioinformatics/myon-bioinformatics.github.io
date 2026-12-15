# 📗 書き方の手引き

このポートフォリオのページは、どれも Markdown＋TOON の原稿から作ります。直したいところの原稿を開き、文章は Markdown、表・図・カードは `toon` フェンスで書きます。この手引きも原稿から作っているので、原稿を直すと次のビルドでここも変わります。📚 で開けば、このまま書き換えて 💾 で保存できます。

## 🗺️ どこを直すと何が変わるか

```toon
gather:
  manuscripts: site
```

## 🧰 道具のページを足す・作り直す

```toon
checklist:
  title: 道具のページは原稿1枚
  sections[1]:
    - heading: 足す順番
      items[4]{label,state,note}:
        1. カードを足す,done,docs/intro.md の 🧰 Tools の tools に1行（id・名前・説明）。words に訳語の1行。
        2. ページを足す,done,同じ TOON の pages に1行（id・原稿のパス・作りに使ったリポジトリ）。
        3. 原稿を書く,done,docs/*.md の1行目を「# 」とカードの名前にし、あとは文章と toon フェンス。
        4. 動く道具なら,todo,道具を置きたい場所に app: <id> のフェンスを1つ。その上と下の文章が道具の上と下に出る。
```

動く道具の原稿は、こう書きます（📍 地図の例）。

````markdown
# 📍 地図URL・座標ピン留め

実在の緯度・経度から地図の URL を作ります。

```toon
app: maps
```

ここに書いた文章は道具の下に出ます。
````

ノートにある図を集めたページは `gather:` で作れます（🪄 は `kind: ffss` で、ノートの回路をすべて並べています）。

## 🧩 図・表・数式の書き方

`toon` フェンスの最初のキーが図の種類です（`checklist:`・`graph:`・`multi-series:` など）。下は 📝 リッチMarkdown ガイドの原稿にあるフェンスを、書き方と出来上がりで並べたものです。

```toon
gather:
  examples: docs/rich-markdown.md
```

## 📏 決まりごと

- 原稿の1行目は `# ` とページの名前。道具のページはカードの名前と同じにします。
- 道具のカードの説明は70字まで。
- 図は動かさず、1枚で変化が分かる形にします（動く GIF は DRAgoWing の書き出しで別に作ります）。
- 公開している JSON（`profile.json`・`projects.json`）は `docs/intro.md` から作るので、JSON は直接直しません。
