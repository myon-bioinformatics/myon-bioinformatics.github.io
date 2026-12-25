# 🌍 村

はじまりの村から6つの土地を渡り歩き、話しかけ、拾い、戦って強くなる RPG のエリアです。この原稿が 🪐 仮想・拡張エリアの 村 そのものです。最初の TOON がワールド全体、`##` ごとの TOON が `floor:` なら1フロア、`rpg:` なら RPG の一部です。土地を足すときは `##` を1つ足し、`land:` にテーマと種を書きます。

```toon
world:
  id: overworld
  title: Overworld (prototype)
  zoom_max: 4
  names: dots
  move: confirm
  avatars[12]: 🙂,🧙,🧝,🦸,🐱,🐶,🦊,🐉,🦄,⚔️,🛡️,🚀
  tools:
    "🧭":
      label: 町
      label_en: Towns
      labels:
        fr: Villes
        es: Pueblos
        de: Orte
        zh: 城镇
      spots[5]: meadow-town,forest-town,desert-town,coast-town,castle-town
    "🗺️":
      label: 冒険ガイド
      label_en: RPG Guide
      labels:
        fr: Guide RPG
        es: Guía RPG
        de: RPG-Führer
        zh: 冒险指南
      spots[5]: meadow-npc-cat,meadow-npc-fountain,meadow-npc-researcher,meadow-npc-smith,meadow-enemy-golem
  board:
    title: TRAVEL
    items[4]{text}:
      ようこそ はじまりの村へ！
      🐱・🌿・🎁・👾に近づくとイベント発生
      📜冒険手帳と⚔️戦闘で強くなろう
      🛗で6つの土地をわたろう
```

## 🌱 草原（はじまりの村）

スタート地点。案内猫・村長・道具屋・研究員・回復の泉があり、やくそうや宝箱が落ちています。`land:` が地形（テーマと乱数の種）、`spots` がそこに置くものです。

```toon
floor:
  id: meadow
  land:
    theme: meadow
    seed: 1
  spots[18]:
    - id: meadow-town
      x: 400
      y: 272
      label: 🏘️ はじまりの村
      body: 家がならぶ、のどかな村です。
    - id: meadow-landmark
      x: 208
      y: 176
      label: 🌼 ひろば
      body: 見晴らしのよい広場です。
    - id: meadow-hirugaoka
      x: 592
      y: 176
      label: 🍠 昼ヶ丘（ヒルガオカ）
      category: landmark
      body: ヒルガオ科のサツマイモを育てている、日当たりのよい丘です。
      item:
        emoji: 🍠
        label: サツマイモ
        body: 昼ヶ丘で育てたヒルガオ科のいも。食べると経験値が20増えます。誰におすそ分けするか、村の道具屋に聞いてみよう。
    - id: meadow-npc-cat
      x: 432
      y: 432
      label: 🐱 案内猫ミョン
      category: npc
      body: はじまりの村の入口にいる案内猫。近づくと操作と冒険の基本を教えてくれます。
      mark: 🐱
    - id: meadow-npc-elder
      x: 368
      y: 272
      label: 👴 村長
      category: npc
      body: はじまりの村を見守る長老。ポートフォリオと冒険の目的を語ってくれます。
      mark: 👴
    - id: meadow-npc-smith
      x: 304
      y: 272
      label: ⚒️ 道具屋の店主
      category: npc
      body: 冒険に役立つ回復アイテムやだんごをゴールドで販売しています。
      mark: ⚒️
    - id: meadow-npc-researcher
      x: 496
      y: 272
      label: 🔬 研究員
      category: npc
      body: 草原の落とし物を調べている研究員です。
      mark: 🔬
    - id: meadow-npc-fountain
      x: 496
      y: 304
      label: ⛲ 回復の泉
      category: npc
      body: 清らかな水が湧く泉。触れると傷ついた体と魔力をやさしく癒してくれます。
      mark: ⛲
    - id: meadow-npc-monument
      x: 432
      y: 240
      label: 🗿 PSWB石碑
      category: npc
      body: PySaiyanWeBoo（PSWB）と共通UI設計の歴史が刻まれた村の記念碑。
      mark: 🗿
    - id: meadow-drop-herb
      x: 368
      y: 368
      label: 🌿 やくそう
      category: item
      body: 道ばたに落ちている香り高い薬草。戦闘中や冒険手帳から使えます。
      item:
        emoji: 🌿
        label: やくそう
        body: HPを15回復するみずみずしい薬草。
      mark: 🌿
    - id: meadow-drop-mana
      x: 208
      y: 240
      label: 💧 癒しの水
      category: item
      body: 人に使うとMPを10回復。パリでは目の前の火を一つ消せます。
      item:
        emoji: 💧
        label: 癒しの水
        body: MP回復か消火に一度だけ使える水。
      mark: 💧
    - id: meadow-drop-scroll
      x: 656
      y: 400
      label: 📜 探索の巻物
      category: item
      body: 近くのどうぐの在りかを照らす古い巻物。何度でも使えます。
      item:
        emoji: 📜
        label: 探索の巻物
        body: 移動中は同じ階の6マス以内にある未取得のどうぐが3秒間光ります。戦闘中は1ターン使い、30%の確率でやくそうを1個拾います。何度でも使えます。
      mark: 📜
    - id: meadow-chest-sword
      x: 304
      y: 304
      label: 🎁 はじまりの剣
      category: item
      body: 村の片隅に置かれた宝箱。装備すると攻撃力（ATK）が上がります。
      item:
        emoji: 🗡️
        label: はじまりの剣
        body: PySaiyanWeBooの剣。持っているだけで ATK +4。
      mark: 🎁
    - id: meadow-chest-shield
      x: 656
      y: 112
      label: 🎁 守りの盾
      category: item
      body: 北東の木立に隠された宝箱。防御力（DEF）と最大HPが上がります。
      item:
        emoji: 🛡️
        label: 守りの盾
        body: 堅牢なテストの盾。DEF +3、最大HP +6。
      mark: 🎁
    - id: meadow-chest-charm
      x: 112
      y: 400
      label: 🎁 PSWBの護符
      category: item
      body: ボス魔物が守る特別な宝箱。全ステータスを底上げします。
      item:
        emoji: 🔮
        label: PSWBの護符
        body: ATK +2、DEF +2、最大MP +5。ボス討伐で開く。
      mark: 🎁
    - id: meadow-enemy-slime
      x: 272
      y: 400
      label: 🟢 バグスライム
      category: battle
      body: 仕様のスキマから生まれたぷるぷるのスライム。『バグ』属性の技に弱い。
      mark: 🟢
    - id: meadow-enemy-bat
      x: 560
      y: 336
      label: 🦇 タイポコウモリ
      category: battle
      body: 夜な夜な識別子を綴り間違えるコウモリ。『パイプライン』技が効果的。
      mark: 🦇
    - id: meadow-enemy-golem
      x: 400
      y: 112
      label: 👾 スパゲッティゴーレム
      category: battle
      body: 北の空地に棲むこの地域のボス。3ターンごとの強攻撃は『ぼうぎょ』で防ごう。
      mark: 👾
  actors[3]{id,emoji,label,body,speed,seed}:
    meadow-cat,🐱,散歩猫,気まぐれに村をパトロールしている黒ぶち猫。,28,101
    meadow-dog,🦮,村の道案内犬,分かれ道で立ち止まり、魔物がいる方角を教えてくれる。,34,202
    meadow-bird,🐦,伝令バト,各リポジトリの更新を運ぶ小さな鳥。,42,303
```

## 🌲 森

🌲 森の土地。地形は `land:` から作られ、`spots` がそこに置くものです。

```toon
floor:
  id: forest
  land:
    theme: forest
    seed: 2
  spots[4]:
    - id: forest-town
      x: 400
      y: 272
      label: 🏡 森の家
      body: 木々にかこまれた小さな家です。
    - id: forest-landmark
      x: 48
      y: 80
      label: ⛩️ ほこら
      body: 森の奥にある古いほこらです。
    - id: forest-chest-cloak
      x: 48
      y: 176
      label: 🎁 森のマント
      category: item
      body: 森の奥の木陰に置かれた宝箱。
      item:
        emoji: 🧥
        label: 森のマント
        body: 自然の加護。DEF +3、最大HP +8。
      mark: 🎁
    - id: forest-enemy-ent
      x: 720
      y: 336
      label: 🌳 古樹トレント
      category: battle
      body: 古い依存関係が絡み合った森の番人。
      mark: 🌳
```

## ⛰️ 山

⛰️ 山の土地。地形は `land:` から作られ、`spots` がそこに置くものです。

```toon
floor:
  id: mountain
  land:
    theme: mountain
    seed: 3
  spots[4]:
    - id: mountain-town
      x: 400
      y: 272
      label: ⛺ 山のふもと
      body: 旅人が休むキャンプ地です。
    - id: mountain-landmark
      x: 80
      y: 48
      label: 🕳️ ほら穴
      body: 山の奥へ続くほら穴です。
    - id: mountain-chest-pick
      x: 48
      y: 144
      label: 🎁 岩砕きのツルハシ
      category: item
      body: 岩壁のそばに残された頑丈な道具。
      item:
        emoji: ⛏️
        label: 岩砕きのツルハシ
        body: 重い岩も一撃。ATK +5。
      mark: 🎁
    - id: mountain-enemy-gargoyle
      x: 720
      y: 400
      label: 🪨 岩ゴーレム
      category: battle
      body: 固いロックファイルのように手ごわい山の巨人。
      mark: 🪨
```

## 🏜️ 砂漠

🏜️ 砂漠の土地。地形は `land:` から作られ、`spots` がそこに置くものです。

```toon
floor:
  id: desert
  land:
    theme: desert
    seed: 4
  spots[4]:
    - id: desert-town
      x: 400
      y: 272
      label: 🏜️ 砂の町
      body: 日よけの屋根がならぶ町です。
    - id: desert-landmark
      x: 176
      y: 240
      label: 🌴 オアシス
      body: 水と木陰のある休み場です。
    - id: desert-drop-elixir
      x: 48
      y: 144
      label: 🏺 砂漠の秘薬
      category: item
      body: オアシスの旅人が落とした霊薬。
      item:
        emoji: 🏺
        label: 砂漠の秘薬
        body: HPを30・MPを10回復する秘薬。
      mark: 🏺
    - id: desert-enemy-scorpion
      x: 720
      y: 368
      label: 🦂 大サソリ
      category: battle
      body: 乾いたログから現れる素早い大サソリ。
      mark: 🦂
```

## 🌊 海辺

🌊 海辺の土地。地形は `land:` から作られ、`spots` がそこに置くものです。

```toon
floor:
  id: coast
  land:
    theme: coast
    seed: 5
  spots[4]:
    - id: coast-town
      x: 400
      y: 272
      label: ⚓ みなと町
      body: 船がとまる小さな港町です。
    - id: coast-landmark
      x: 400
      y: 144
      label: 🐚 砂浜
      body: 貝がらが落ちている浜辺です。
    - id: coast-chest-compass
      x: 48
      y: 240
      label: 🎁 航海の羅針盤
      category: item
      body: 潮風が運んできた正確な羅針盤。
      item:
        emoji: 🧭
        label: 航海の羅針盤
        body: 迷わず進む指針。ATK +3、DEF +2。
      mark: 🎁
    - id: coast-enemy-kraken
      x: 720
      y: 368
      label: 🦑 潮風クラーケン
      category: battle
      body: 海辺のタイムアウトを巻き起こす大イカ。
      mark: 🦑
```

## 🏰 城下町

🏰 城下町の土地。地形は `land:` から作られ、`spots` がそこに置くものです。

```toon
floor:
  id: castle
  land:
    theme: castle
    seed: 6
  spots[4]:
    - id: castle-town
      x: 400
      y: 272
      label: 🏰 お城
      body: 町を見まもる大きなお城です。
    - id: castle-landmark
      x: 80
      y: 48
      label: 🎪 広場
      body: 市が立つにぎやかな広場です。
    - id: castle-chest-crown
      x: 48
      y: 144
      label: 🎁 王冠バッジ
      category: item
      body: 城の一角に眠る開発者の勲章。
      item:
        emoji: 👑
        label: 王冠バッジ
        body: ATK +5、DEF +4、最大HP +12。
      mark: 🎁
    - id: castle-enemy-daemon
      x: 720
      y: 400
      label: 🐲 幻影ドラゴン
      category: battle
      body: 最終テストを守る伝説の竜。
      mark: 🐲
```

## 実空間×仮想

写真やカメラを背景にした実空間のフロアです。

```toon
floor:
  id: real
  label: 実空間×仮想
  width: 384
  height: 384
  tile: 32
  real: true
  spots[1]{id,label,x,y,body}:
    real-gate,入口,192,96,⁝ の 🖼️📷 で、写真かカメラをうしろに映せます（ページの中だけ。保存も送信もしません）。
  player:
    emoji: 🙂
    x: 192
    y: 288
    speed: 96
```

## 💬 話しかける人

スポットの id ごとに、あいさつ・セリフを書きます。`shop` はお店、`heal` は回復の泉です。

```toon
rpg:
  seed: 20261126
  hero:
    gold: 25
  npcs:
    "meadow-npc-cat":
      speaker: 案内猫ミョン
      emoji: 🐱
      on_contact: true
      greeting: にゃーん！ ようこそ『はじまりの村』へ！ まずは基本の歩き方をお伝えしますにゃ。
      lines[2]:
        - 矢印キー / WASD で歩けます。村人(🐱👴🔬)や落ちもの(🌿💧)、宝箱(🎁)、魔物(🟢🦇👾)はクリックでも近づけます。近づくとイベントが始まるにゃ！
        - 上の『📜』ボタンでクエスト・実績・図鑑・装備を確認できますにゃ。まずは道ばたの🌿やくそうや🎁はじまりの剣を探してみよう！
    "meadow-npc-elder":
      speaker: 村長
      emoji: 👴
      on_contact: true
      greeting: ほう、旅のエンジニアか！ この村は『myon-bioinformatics』の学びと実験が集うはじまりの場所じゃ。
      lines[2]:
        - PythonやFlutterの共通UI（PySaiyanWeBoo）から生まれ、バイオインフォマティクスやCLIツールへと枝分かれしていったのだ。
        - まずは研究員(🔬)に草原の話を聞いて、北にいる『👾 スパゲッティゴーレム』を鎮めてくれぬか？
    "meadow-npc-smith":
      speaker: 道具屋の店主
      emoji: ⚒️
      on_contact: true
      shop: true
      greeting: いらっしゃい！ 旅の支度はばっちりかい？ 魔物から得たゴールドで回復どうぐを買えるぞ。
      lines[1]:
        - 『おみせ』ボタンを押せば、昼ヶ丘名物のサツマイモだんごも並べてあるよ！
      topic:
        question: サツマイモは誰にあげるといい？
        answer: 昼ヶ丘のいもを焼くと、リバースロンドンの木の看板の陰から鼻先がのぞくんだって。ドラゴンもあの甘い匂いが好きみたいだよ。
    "meadow-npc-researcher":
      speaker: 研究員
      emoji: 🔬
      on_contact: true
      greeting: こんにちは！ 草原で見かけた薬草や水を記録しています。
      lines[1]:
        - 拾った薬草は戦闘に持っていけますよ。技術の練習問題はQuiz Schoolの黒板にあります。
    "meadow-npc-fountain":
      speaker: 回復の泉
      emoji: ⛲
      on_contact: true
      heal: true
      greeting: 澄みわたる泉の水面がきらきらと光っている……。『いやす』で何度でも全回復できます。
      lines[1]:
        - ピンチのときはいつでもこの泉にもどってきてくださいね。
    "meadow-npc-monument":
      speaker: PSWB石碑
      emoji: 🗿
      on_contact: true
      greeting: 【碑文】PySaiyanWeBoo（PSWB）：1ファイル完結の設計と決定的RNG・オーブ演出がここに息づく。
      lines[2]:
        - Ironmateの『見かけも中身も同じ』検証原則や、Aoiの軽量モジュール連携もこの世界と同じ思想で組み立てられています。
        - すべての計算はページ内のピュア関数だけで完結し、外部へ勝手に送信することはありません。
    "meadow-cat":
      speaker: 散歩猫
      emoji: 🐱
      greeting: ぐるる… 今日も昼ヶ丘のサツマイモが豊作だにゃ。
      lines[1]:
        - 北の方にはスパゲッティコードから生まれたゴーレムがいるから、🎁はじまりの剣を取ってから向かうのにゃ！
    "meadow-dog":
      speaker: 村の道案内犬
      emoji: 🦮
      greeting: ワン！ 村の西に🟢バグスライム、東に🦇タイポコウモリが出没しているぞ。
      lines[1]:
        - 戦闘の『✨ とくぎ』で弱点を突けば一気にカタがつくワン！
    "meadow-bird":
      speaker: 伝令バト
      emoji: 🐦
      greeting: クルックー！ フッターの🛗から森・山・砂漠・海辺・お城へも旅立てますよ！
      lines[1]:
        - 森や山の宝箱、砂漠の落とし物も探してみてください！
```

## 🎁 落とし物・宝箱・敵

`loot` は拾うと何が上がるか、`enemies` はスポットに立つ相手です。

```toon
rpg:
  loot:
    "meadow-drop-herb":
      kind: drop
      item_type: heal
      hp: 15
      exp: 5
    "meadow-drop-mana":
      kind: drop
      item_type: mana
      mp: 10
      exp: 5
    "meadow-drop-scroll":
      kind: drop
      item_type: scroll
      exp: 8
      consumable: false
    "meadow-chest-sword":
      kind: chest
      item_type: weapon
      atk: 4
      exp: 10
      gold: 15
      opened_mark: 📭
    "meadow-chest-shield":
      kind: chest
      item_type: armor
      def: 3
      hp: 6
      exp: 10
      gold: 15
      opened_mark: 📭
    "meadow-chest-charm":
      kind: chest
      item_type: charm
      atk: 2
      def: 2
      mp: 5
      exp: 25
      gold: 40
      opened_mark: 📭
      requires_enemy: meadow-enemy-golem
    "meadow-hirugaoka":
      kind: drop
      item_type: food
      exp: 5
    "forest-chest-cloak":
      kind: chest
      item_type: armor
      def: 3
      hp: 8
      exp: 15
      gold: 25
      opened_mark: 📭
    "mountain-chest-pick":
      kind: chest
      item_type: weapon
      atk: 5
      exp: 20
      gold: 30
      opened_mark: 📭
    "desert-drop-elixir":
      kind: drop
      item_type: heal
      hp: 30
      mp: 10
      exp: 15
    "coast-chest-compass":
      kind: chest
      item_type: charm
      atk: 3
      def: 2
      exp: 20
      gold: 35
      opened_mark: 📭
    "castle-chest-crown":
      kind: chest
      item_type: trophy
      atk: 5
      def: 4
      hp: 12
      exp: 40
      gold: 80
      opened_mark: 📭
  enemies:
    "meadow-enemy-slime":
      name: バグスライム
      emoji: 🟢
      level: 1
      hp: 18
      atk: 6
      def: 1
      exp: 18
      gold: 20
      weakness: バグ
      on_contact: true
      taunt: ぬるぬるしたバグスライムが飛び出してきた！
    "meadow-enemy-bat":
      name: タイポコウモリ
      emoji: 🦇
      level: 2
      hp: 24
      atk: 8
      def: 2
      exp: 25
      gold: 28
      weakness: パイプライン
      on_contact: true
      taunt: 識別子をかじるタイポコウモリが襲いかかってきた！
    "meadow-enemy-golem":
      name: スパゲッティゴーレム
      emoji: 👾
      level: 4
      hp: 44
      atk: 11
      def: 3
      exp: 60
      gold: 80
      weakness: パイプライン
      drop_spot: meadow-chest-charm
      boss: true
      on_contact: true
      taunt: 巨大ボス『スパゲッティゴーレム』が立ちはだかる！
    "forest-enemy-ent":
      name: 古樹トレント
      emoji: 🌳
      level: 3
      hp: 34
      atk: 9
      def: 3
      exp: 35
      gold: 40
      weakness: バグ
      on_contact: true
      taunt: 絡みつく枝の古樹トレントが現れた！
    "mountain-enemy-gargoyle":
      name: 岩ゴーレム
      emoji: 🪨
      level: 4
      hp: 42
      atk: 11
      def: 4
      exp: 45
      gold: 55
      weakness: パイプライン
      on_contact: true
      taunt: ロックファイルを背負った岩ゴーレムが目を覚ました！
    "desert-enemy-scorpion":
      name: 大サソリ
      emoji: 🦂
      level: 4
      hp: 40
      atk: 12
      def: 3
      exp: 48
      gold: 58
      weakness: バグ
      on_contact: true
      taunt: 砂塵の中から大サソリがハサミを鳴らした！
    "coast-enemy-kraken":
      name: 潮風クラーケン
      emoji: 🦑
      level: 5
      hp: 52
      atk: 13
      def: 4
      exp: 62
      gold: 75
      weakness: パイプライン
      on_contact: true
      taunt: 波しぶきと共に潮風クラーケンが現れた！
    "castle-enemy-daemon":
      name: 幻影ドラゴン
      emoji: 🐲
      level: 6
      hp: 68
      atk: 15
      def: 5
      exp: 100
      gold: 150
      weakness: パイプライン
      boss: true
      on_contact: true
      taunt: 最終試験を守る幻影ドラゴンが咆哮した！
```

## 📜 クエストとバッジ

```toon
rpg:
  quests[7]:
    - id: talk-cat
      title: 村の案内を聞こう
      desc: 案内猫ミョン（または村人）に話しかける
      kind: talk
      count: 1
      reward_exp: 15
      reward_gold: 20
    - id: find-drops
      title: 道ばたの落とし物
      desc: 村に落ちているどうぐを2つひろう
      kind: drop
      count: 2
      reward_exp: 20
      reward_gold: 25
    - id: open-chests
      title: 宝箱トレジャー
      desc: 宝箱(🎁)を2つ見つけて開ける
      kind: chest
      count: 2
      reward_exp: 30
      reward_gold: 40
    - id: first-battle
      title: バグ退治の一歩
      desc: バグスライムを1体たおす
      kind: battle
      target: meadow-enemy-slime
      count: 1
      reward_exp: 25
      reward_gold: 30
    - id: pass-quizzes
      title: 草原の調査報告
      desc: 草原の研究員に話を聞く
      kind: talk
      target: meadow-npc-researcher
      count: 1
      reward_exp: 30
      reward_gold: 50
    - id: defeat-golem
      title: 村の守護者討伐
      desc: ボス『スパゲッティゴーレム』をたおす
      kind: boss
      target: meadow-enemy-golem
      count: 1
      reward_exp: 80
      reward_gold: 100
    - id: visit-lands
      title: 扉をわたる旅人
      desc: 🛗から3つの土地をおとずれる
      kind: floor
      count: 3
      reward_exp: 40
      reward_gold: 60
  badges[10]{id,emoji,label,desc}:
    first-talk,💬,はじめの挨拶,村人に初めて話しかけた
    villager-friends,🤝,村の人気者,村の人々4人以上と話した
    item-finder,🌿,アイテム発見,落とし物か宝箱を手に入れた
    treasure-hunter,💎,トレジャーハンター,宝箱を3つ以上開けた
    first-win,⚔️,初勝利,バトルで初めて勝利した
    boss-slayer,🏆,コード浄化者,地域のボス魔物を撃破した
    quiz-ace,🎓,草原の調査員,草原の研究員に調査の話を聞いた
    world-walker,🧭,世界を巡る旅人,3つ以上の土地を訪れた
    level-up,🌟,成長のあかし,レベル2以上に到達した
    shopper,🛒,賢い買い物客,道具屋でアイテムを購入した
```

## 🛍️ お店・技・つながり

`quizzes` は 🏫 Quiz School の黒板の単元名です。`synergy` はほかのワールドの宝を持ってくると強くなる組み合わせです。

```toon
rpg:
  quizzes: 村の研究室
  shop[3]{id,spot_id,emoji,label,cost,item_type,hp,mp,desc}:
    pot,meadow-npc-smith,🧪,村特製ポーション,15,heal,22,0,HPを22回復する定番の薬
    ether,meadow-npc-smith,🔷,MPエーテル,20,mana,0,12,とくぎ用のMPを12回復する結晶
    dango,meadow-npc-smith,🍡,昼ヶ丘いもだんご,28,heal,30,6,甘くてほくほく！HP30・MP6を同時に回復
  skills[4]:
    - id: bug-buster
      min_wisdom: 8
      emoji: ⚡
      label: バグバスター
      mp: 4
      kind: attack
      mult_pct: 160
      power: 0
      desc: バグ系の敵に大ダメージ(160%)
    - id: pipeline-slash
      emoji: 🔬
      label: パイプライン斬り
      mp: 6
      kind: attack
      mult_pct: 210
      power: 0
      desc: パイプライン解析の一閃(210%)
    - id: pswb-heal
      min_wisdom: 10
      emoji: 💚
      label: PSWBヒーリング
      mp: 5
      kind: heal
      mult_pct: 100
      power: 14
      desc: 回復オーブでHPを大きく回復
    - id: guard-counter
      emoji: 🛡️
      label: 堅牢カウンター
      mp: 3
      kind: guard
      mult_pct: 125
      power: 0
      desc: 敵の攻撃を半減しつつ反撃(125%)
  synergy:
    "cities-spot-london-rl-chest-lance":
      emoji: 🔱
      label: 円卓の白銀聖槍
      atk: 25
      def: 10
      skill:
        emoji: 🔱
        label: 白銀聖槍連突
        mp: 6
        mult_pct: 260
        desc: 聖なる白銀の連撃(260%)
    "cities-spot-london-rl-chest-monocle":
      emoji: 🧐
      label: 名探偵の片眼鏡
      atk: 8
      def: 12
      hp: 20
    "cities-spot-london-rl-chest-boots":
      emoji: 👢
      label: 疾風のエルメスブーツ
      def: 8
      hp: 15
    "cities-spot-london-rl-drop-compass":
      emoji: 🧭
      label: 星盤の羅針盤
      atk: 10
      def: 8
      mp: 15
    "cities-spot-london-rl-dragon-pyth":
      emoji: 📐
      label: ピタゴラスの幾何結晶
      atk: 15
      mp: 20
      skill:
        emoji: 📐
        label: 幾何三角撃
        mp: 5
        mult_pct: 220
        desc: 幾何学の理で敵を貫く(220%)
    "cities-spot-london-rl-dragon-wing":
      emoji: 🪽
      label: ドラゴウィングの風翔翼
      atk: 20
      hp: 30
      skill:
        emoji: 🪽
        label: ドラゴウィング嵐
        mp: 6
        mult_pct: 240
        desc: 流体嵐の一撃(240%)
    "cities-spot-london-rl-dragon-queryu":
      emoji: 💎
      label: クエリの蒼深珠
      def: 16
      mp: 25
      skill:
        emoji: 💎
        label: 高速クエリ波
        mp: 6
        mult_pct: 210
        desc: 電脳潮流の知恵撃(210%)
    "cities-spot-london-rl-dragon-cachere":
      emoji: ♾️
      label: カシェールの無限環
      hp: 35
      def: 14
      skill:
        emoji: ♾️
        label: キャッシュ再生
        mp: 5
        mult_pct: 100
        kind: heal
        power: 25
        desc: キャッシュ再生でHP超回復
    "cities-spot-london-rl-dragon-nogard":
      emoji: 👑
      label: 始祖龍ノガードの逆鱗
      atk: 22
      def: 16
      hp: 40
      mp: 30
      skill:
        emoji: 🐉
        label: リバース・ドラグーン
        mp: 8
        mult_pct: 320
        desc: 始祖龍の神話的一撃(320%)
    "nagoya-spot-nagoya-chest-uniform":
      emoji: 🎽
      label: 青き魂の応援ユニフォーム
      def: 8
      hp: 30
      skill:
        emoji: 💙
        label: ドラ魂の加護
        mp: 4
        kind: guard
        mult_pct: 140
        desc: 青き魂の誇りで身を守り被ダメ半減(140%)
    "nagoya-spot-nagoya-chest-bat":
      emoji: 🏏
      label: 黄金の金シャチバット
      atk: 12
      skill:
        emoji: ⚡
        label: 金シャチフルスイング
        mp: 6
        mult_pct: 190
        desc: 黄金の鯱の如く唸る豪快な一振り(190%)
    "nagoya-spot-nagoya-chest-mitt":
      emoji: 🧤
      label: 守護のキャッチャーミット
      def: 8
      hp: 25
    "nagoya-spot-nagoya-chest-flag":
      emoji: 🚩
      label: 歓喜のビクトリーフラッグ
      atk: 6
      def: 6
      mp: 20
      skill:
        emoji: 🎺
        label: 勝利のファンファーレ
        mp: 8
        kind: heal
        power: 30
        desc: 歓喜のファンファーレで味方を回復
    "cities-spot-london-rl-dragon-dragoon":
      emoji: 🐲
      label: 蒼天竜のメガストーン
      atk: 18
      def: 14
      hp: 40
      mp: 25
      skill:
        emoji: 🐲
        label: ドラグーンスカイバースト
        mp: 8
        mult_pct: 220
        desc: 蒼き守護竜の咆哮が敵を一掃する！
```
