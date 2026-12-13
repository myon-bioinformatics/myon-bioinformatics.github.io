# 🎨 アイコン（絵文字）のレジストリ

画面に出る絵文字は、概念（`id`）ごとに1つだけ割り当てる。同じ画面に同時に見える
スコープ（`site`＝サイト共通chrome、`world`＝ワールド内ヘッダー／サイド／HUD）で
絵文字が重なってはいけない。重なってよいのは、片方が隠れている場合だけ
（`hidden_when` に条件を書く）。検査は `tests/test_world.py` の `test_one_concept_one_emoji_and_no_visible_duplicates`。

サイト側の絵文字は PySaiyanWeBoo の `add_site_chrome` が正本で、予約リストは
同リポジトリの `_CHROME_TAKEN`（private）。ここはその写しと、ワールド側の割り当てを
並べたもので、ずれはテストが検出する（`WORLD_BUILTIN_TOOLS` との照合）。
PSWB 側を公開定数にするのは別リポジトリの仕事。

ワールド側は意味が違えば絵文字も分ける（2026-12-13）:
🛖 このワールドのホーム（🏠 はサイトの Tools 一覧）、
🕹️ このワールドの設定（⚙️ はサイト設定。🎛️ は表示モードで使用中）、
⁝ 画面の操作（⋯ はサイト側メニュー）。

```toon
icons[24]{id,emoji,scope,label,hidden_when}:
  site.home,🏠,site,Toolsカード一覧,""
  site.favorites,⭐,site,お気に入り,""
  site.settings,⚙️,site,サイト設定,""
  site.menu,⋯,site,サイト側メニュー,""
  site.places,☰,site,ページの節一覧,""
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
```

## 特殊記号の候補（未使用）

絵文字は「物・生き物」が得意で、特殊記号は「操作・状態・関係」が得意。
役割を分けると、意味の重複を避けながら選べる範囲が広がる（⁝ 画面の操作は
この考え方で採用した）。以下はまだ使っていない候補のカタログで、上の
レジストリとは別物。採用するときは、レジストリに概念として登録してから
使うこと。

操作系:

- ⋮ ⁝ ⋯ ⋰ ⋱ … メニュー・続き
- ⤢ ⤡ 拡大・縮小
- ⇱ ⇲ 全画面
- ⟳ ↻ ↺ 再読み込み・回転
- ⇄ 入れ替え
- ⇅ 並び替え
- ⧉ ❐ 複製
- ⎘ コピー
- ⌂ ホーム

状態系:

- ● ○ ◐ ◑ 進行度・オンオフ
- ◔ ◕ 進行度（円グラフ的）
- ✓ ✔ ✕ ✗ 完了・閉じる
- ⚠ 注意
- ★ ☆ お気に入り
- ♥ ♡
- ⏸ ▶ ⏭ メディア

関係・構造系:

- → ⇒ ↦ 変換・対応
- ⊂ ∈ ∋ 包含・所属
- ≡ 同一
- ≠ 差分
- ≈ 近似
- ⊕ ⊗ 合成・直積
- ∪ ∩ 和・共通
- ∅ 空
- ⧗ 時間

区切り・装飾:

- ◆ ◇ ■ □ ▲ △ 階層マーカー
- ❖ ✦ ✧ 区切り
- ⁂ セクション区切り
- ⌘ ⌥ ⇧ ⌃ キーボード
- ⌫ ⌦ 削除

注意: 特殊記号はフォント依存で、環境によって豆腐（□）になったり、
絵文字化（VS16）したりすることがある。採用時はレジストリに概念登録し、
実機で見え方を確認すること。
