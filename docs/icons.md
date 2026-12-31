# 🎨 アイコン（絵文字）のレジストリ

画面に出る絵文字は、概念（`id`）ごとに1つだけ割り当てる。同じ画面に同時に見える
スコープ（`site`＝サイト共通chrome、`world`＝ワールド内ヘッダー／サイド／HUD）で
絵文字が重なってはいけない。重なってよいのは、片方が隠れている場合だけ
（`hidden_when` に条件を書く）。検査は `tests/test_world.py` の `test_one_concept_one_emoji_and_no_visible_duplicates`。

サイト側の絵文字は PySaiyanWeBoo の `add_site_chrome` が正本で、予約リストは
同リポジトリの `_CHROME_TAKEN`（private）。ここはその写しと、ワールド側の割り当てを
並べたもので、ずれは実際に生成された chrome の操作との照合テストが検出する。
予約のうち ❓ 使い方・💡 ヒントは載せない。載せると、ワールドの原稿が `tools` で使えなくなる
（この表の絵文字は `scripts/world.py` がワールドの道具に断る）。
ワールドのホーム・設定・場所一覧・追加操作・お気に入り・持ち物・進捗の描画と予約絵文字はこの表を直接参照する。
PSWB 側を公開定数にするのは別リポジトリの仕事。

ワールド側は意味が違えば絵文字も分ける（2026-12-13）:
🛖 このワールドのホーム（🏠 はサイトの Tools 一覧）、
🕹️ このワールドの設定（⚙️ はサイト設定。🎛️ は表示モードで使用中）、
⁝ 画面の操作（⋮ はサイト側メニュー）。

```toon
icons[24]{id,emoji,scope,label,hidden_when}:
  site.home,🏠,site,Toolsカード一覧,""
  site.favorites,⭐,site,お気に入り,""
  site.settings,⚙️,site,サイト設定,""
  site.menu,⋮,site,サイト側メニュー,""
  site.places,═,site,ページの節一覧,""
  site.language,🌐,site,言語,""
  site.door,🚪,site,各ページへの入口,""
  site.spell,📜,site,復活の呪文,サイト設定メニューが閉じているとき
  site.checklist,📋,site,チェックリスト,メニューが閉じているとき
  site.clear,🧹,site,予約（PSWB chrome）,""
  world.home,🛖,world,このワールドのホーム,""
  world.settings,🕹️,world,このワールドの設定,""
  world.more,⁝,world,画面の操作,""
  world.favorites,⭐,world,お気に入り,埋め込み表示ではCSSで隠す
  world.language,🌐,world,言語,埋め込み表示ではCSSで隠す
  world.places,📍,world,場所一覧,""
  world.bag,🎒,world,持ち物,""
  world.progress,🏆,world,学習の進み具合,""
  world.floors,🛗,world,フロア移動,""
  world.backdrop,🖼️,world,背景の写真・カメラ,""
  world.camera,📷,world,カメラのフロア,""
  world.journal,📜,world,冒険手帳,""
  world.journal-rescue,📋,world,消防ヒーロー手帳,別のワールドでのみ表示
  world.journal-detective,📋,world,捜査手帳,別のワールドでのみ表示
graph:
  nodes[1]{table,id,type,name}:
    icons,id,Icon,label
  edges[1]{table,column,relation,type}:
    icons,emoji,shownAs,Emoji
```

## QueRyuとの登録連携

Portfolioの既存TOONコーデックでこの原稿を読み、QueRyuの既存絵文字登録ルートへ渡す。
QueRyu #144 が統合された環境で、例えば次のように実行できる（2リポジトリを隣接チェックアウト）。

```sh
uv run --locked --only-group pages python scripts/world.py icons | \
  python ../QueRyu/queryu.py emoji --cache ../QueRyu/data/raw/npm --names ../QueRyu/emoji_names.toon --use -
```

キャッシュ取得済みなら `--offline` を付けられる。QueRyuはxprobeでUnicode絵文字のみに絞り、
⁝ などの特殊記号や顔文字・画像名は別扱いにする。同じ絵文字の名称は1回だけ登録し、未取得は未知として報告する。
用途ラベルはこのTOON原稿の責務で、CLDR名称と混同しない。JSONは一時的な受け渡しであり、登録原稿を複製しない。

## 特殊記号の候補と使用済み

絵文字は「物・生き物」が得意で、特殊記号は「操作・状態・関係」が得意。
役割を分けると、意味の重複を避けながら選べる範囲が広がる（⁝ 画面の操作は
この考え方で採用した）。以下は候補のカタログで、上のレジストリとは別物。
採用するときは、レジストリに概念として登録してから使うこと。
使用済みの記号は、すでに画面や文章で使っているので、別の意味で流用しないこと
（2026-12-31 に `scripts/`・`tools/rich_markdown.py`・`docs/site.md`・`docs/world-*.md` を走査。
📗 手引きと 🗃️ 例の工房の見本は数えない）。どのファイルにあるかは `git grep -F` で引ける。

| 種類 | 使用済み | 未使用の候補 |
| --- | --- | --- |
| 操作 | ⁝ 画面の操作（`world.more`）・⋮ サイト側メニュー（`site.menu`）・═ ページの節一覧（`site.places`）・☰ 節一覧（世界の説明文での呼び名）・⋯ 個別工房のその他・中間データ・… 省略・⇄ 入れ替え | ⋰ ⋱ メニュー・⤢ ⤡ 拡大縮小・⇱ ⇲ 全画面・⟳ ↻ ↺ 回転・⇅ 並び替え・⧉ ❐ 複製・⎘ コピー・⌂ ホーム |
| 状態 | ● ○ 進み具合・✓ 完了・✕ 閉じる・✖ 閉じる／失敗・⚠ 注意・★ ☆ 評価・⏸ ▶ ◀ ⏹ ⏺ ⏭ 再生と録音 | ◐ ◑ ◔ ◕ 進み具合・✔ ✗ 完了／失敗・♥ ♡（❤ は使用済み） |
| 関係 | → 変換と方向・≈ 近似・≥ ≤ ∞ 比較・∈ 含まれる（式の説明）・↗ ↘ ↙ ↖ ⬆ ⬇ ⬅ ➡ ↔ 方向 | ⇒ ↦ 対応・⊂ ∋ 包含・≡ 同一・≠ 差分・⊕ ⊗ 合成・∪ ∩ ∅ 集合・⧗ 時間（⏳ は使用済み） |
| 区切り・装飾 | ■ 停止・▲ ▼ 上下・◻ ⬜ 四角・› 階層の区切り | ◆ ◇ □ △ 階層・❖ ✦ ✧ ⁂ 区切り・• 箇条書き |
| 鍵盤・音楽・性別 | ⌨ ⌘ ⇧ ⌫ 鍵盤・♭ ♯ ♩ ♪ ♬ 音楽・♂ 性別 | ⌥ ⌃ ⌦ 鍵盤 |

注意: 特殊記号はフォント依存で、環境によって豆腐（□）になったり、
絵文字化（VS16）したりすることがある。採用時はレジストリに概念登録し、
実機で見え方を確認すること。
