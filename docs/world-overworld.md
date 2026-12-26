# 🌍 村

はじまりの村から6つの土地を渡り歩き、話しかけ、拾い、戦って強くなる RPG のエリアです。この原稿が 🪐 仮想・拡張エリアの 村 そのものです。最初の TOON がワールド全体、`##` ごとの TOON が `floor:` なら1フロア、`rpg:` なら RPG の一部です。土地を足すときは `##` を1つ足し、`land:` にテーマと種を書きます。表の `""` は「その項目なし」です。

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
    title: TOOLS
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
  spots[18]{id,x,y,label,category,body,mark,item{emoji,label,body}}:
    meadow-town,400,272,🏘️ はじまりの村,"",家がならぶ、のどかな村です。,"","","",""
    meadow-landmark,208,176,🌼 ひろば,"",見晴らしのよい広場です。,"","","",""
    meadow-hirugaoka,592,176,🍠 昼ヶ丘（ヒルガオカ）,landmark,ヒルガオ科のサツマイモを育てている、日当たりのよい丘です。,"",🍠,サツマイモ,昼ヶ丘で育てたヒルガオ科のいも。食べると経験値が20増えます。誰におすそ分けするか、村の道具屋に聞いてみよう。
    meadow-npc-cat,432,432,🐱 案内猫ミョン,npc,はじまりの村の入口にいる案内猫。近づくと操作と冒険の基本を教えてくれます。,🐱,"","",""
    meadow-npc-elder,368,272,👴 村長,npc,はじまりの村を見守る長老。ポートフォリオと冒険の目的を語ってくれます。,👴,"","",""
    meadow-npc-smith,304,272,⚒️ 道具屋の店主,npc,冒険に役立つ回復アイテムやだんごをゴールドで販売しています。,⚒️,"","",""
    meadow-npc-researcher,496,272,🔬 研究員,npc,草原の落とし物を調べている研究員です。,🔬,"","",""
    meadow-npc-fountain,496,304,⛲ 回復の泉,npc,清らかな水が湧く泉。触れると傷ついた体と魔力をやさしく癒してくれます。,⛲,"","",""
    meadow-npc-monument,432,240,🗿 PSWB石碑,npc,PySaiyanWeBoo（PSWB）と共通UI設計の歴史が刻まれた村の記念碑。,🗿,"","",""
    meadow-drop-herb,368,368,🌿 やくそう,item,道ばたに落ちている香り高い薬草。戦闘中や冒険手帳から使えます。,🌿,🌿,やくそう,HPを15回復するみずみずしい薬草。
    meadow-drop-mana,208,240,💧 癒しの水,item,人に使うとMPを10回復。パリでは目の前の火を一つ消せます。,💧,💧,癒しの水,MP回復か消火に一度だけ使える水。
    meadow-drop-scroll,656,400,📜 探索の巻物,item,近くのどうぐの在りかを照らす古い巻物。何度でも使えます。,📜,📜,探索の巻物,移動中は同じ階の6マス以内にある未取得のどうぐが3秒間光ります。戦闘中は1ターン使い、30%の確率でやくそうを1個拾います。何度でも使えます。
    meadow-chest-sword,304,304,🎁 はじまりの剣,item,村の片隅に置かれた宝箱。装備すると攻撃力（ATK）が上がります。,🎁,🗡️,はじまりの剣,PySaiyanWeBooの剣。持っているだけで ATK +4。
    meadow-chest-shield,656,112,🎁 守りの盾,item,北東の木立に隠された宝箱。防御力（DEF）と最大HPが上がります。,🎁,🛡️,守りの盾,堅牢なテストの盾。DEF +3、最大HP +6。
    meadow-chest-charm,112,400,🎁 PSWBの護符,item,ボス魔物が守る特別な宝箱。全ステータスを底上げします。,🎁,🔮,PSWBの護符,ATK +2、DEF +2、最大MP +5。ボス討伐で開く。
    meadow-enemy-slime,272,400,🟢 バグスライム,battle,仕様のスキマから生まれたぷるぷるのスライム。『バグ』属性の技に弱い。,🟢,"","",""
    meadow-enemy-bat,560,336,🦇 タイポコウモリ,battle,夜な夜な識別子を綴り間違えるコウモリ。『パイプライン』技が効果的。,🦇,"","",""
    meadow-enemy-golem,400,112,👾 スパゲッティゴーレム,battle,北の空地に棲むこの地域のボス。3ターンごとの強攻撃は『ぼうぎょ』で防ごう。,👾,"","",""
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
  spots[4]{id,x,y,label,body,category,mark,item{emoji,label,body}}:
    forest-town,400,272,🏡 森の家,木々にかこまれた小さな家です。,"","","","",""
    forest-landmark,48,80,⛩️ ほこら,森の奥にある古いほこらです。,"","","","",""
    forest-chest-cloak,48,176,🎁 森のマント,森の奥の木陰に置かれた宝箱。,item,🎁,🧥,森のマント,自然の加護。DEF +3、最大HP +8。
    forest-enemy-ent,720,336,🌳 古樹トレント,古い依存関係が絡み合った森の番人。,battle,🌳,"","",""
```

## ⛰️ 山

⛰️ 山の土地。地形は `land:` から作られ、`spots` がそこに置くものです。

```toon
floor:
  id: mountain
  land:
    theme: mountain
    seed: 3
  spots[4]{id,x,y,label,body,category,mark,item{emoji,label,body}}:
    mountain-town,400,272,⛺ 山のふもと,旅人が休むキャンプ地です。,"","","","",""
    mountain-landmark,80,48,🕳️ ほら穴,山の奥へ続くほら穴です。,"","","","",""
    mountain-chest-pick,48,144,🎁 岩砕きのツルハシ,岩壁のそばに残された頑丈な道具。,item,🎁,⛏️,岩砕きのツルハシ,重い岩も一撃。ATK +5。
    mountain-enemy-gargoyle,720,400,🪨 岩ゴーレム,固いロックファイルのように手ごわい山の巨人。,battle,🪨,"","",""
```

## 🏜️ 砂漠

🏜️ 砂漠の土地。地形は `land:` から作られ、`spots` がそこに置くものです。

```toon
floor:
  id: desert
  land:
    theme: desert
    seed: 4
  spots[4]{id,x,y,label,body,category,mark,item{emoji,label,body}}:
    desert-town,400,272,🏜️ 砂の町,日よけの屋根がならぶ町です。,"","","","",""
    desert-landmark,176,240,🌴 オアシス,水と木陰のある休み場です。,"","","","",""
    desert-drop-elixir,48,144,🏺 砂漠の秘薬,オアシスの旅人が落とした霊薬。,item,🏺,🏺,砂漠の秘薬,HPを30・MPを10回復する秘薬。
    desert-enemy-scorpion,720,368,🦂 大サソリ,乾いたログから現れる素早い大サソリ。,battle,🦂,"","",""
```

## 🌊 海辺

🌊 海辺の土地。地形は `land:` から作られ、`spots` がそこに置くものです。

```toon
floor:
  id: coast
  land:
    theme: coast
    seed: 5
  spots[4]{id,x,y,label,body,category,mark,item{emoji,label,body}}:
    coast-town,400,272,⚓ みなと町,船がとまる小さな港町です。,"","","","",""
    coast-landmark,400,144,🐚 砂浜,貝がらが落ちている浜辺です。,"","","","",""
    coast-chest-compass,48,240,🎁 航海の羅針盤,潮風が運んできた正確な羅針盤。,item,🎁,🧭,航海の羅針盤,迷わず進む指針。ATK +3、DEF +2。
    coast-enemy-kraken,720,368,🦑 潮風クラーケン,海辺のタイムアウトを巻き起こす大イカ。,battle,🦑,"","",""
```

## 🏰 城下町

🏰 城下町の土地。地形は `land:` から作られ、`spots` がそこに置くものです。

```toon
floor:
  id: castle
  land:
    theme: castle
    seed: 6
  spots[4]{id,x,y,label,body,category,mark,item{emoji,label,body}}:
    castle-town,400,272,🏰 お城,町を見まもる大きなお城です。,"","","","",""
    castle-landmark,80,48,🎪 広場,市が立つにぎやかな広場です。,"","","","",""
    castle-chest-crown,48,144,🎁 王冠バッジ,城の一角に眠る開発者の勲章。,item,🎁,👑,王冠バッジ,ATK +5、DEF +4、最大HP +12。
    castle-enemy-daemon,720,400,🐲 幻影ドラゴン,最終テストを守る伝説の竜。,battle,🐲,"","",""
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
```

## 💬 話しかける人

スポットの id ごとに、あいさつ・セリフを書きます。`shop` はお店、`heal` は回復の泉です。

```toon
rpg:
  seed: 20261126
  hero:
    gold: 25
  npcs:
    meadow-npc-cat:
      speaker: 案内猫ミョン
      emoji: 🐱
      on_contact: true
      greeting: にゃーん！ ようこそ『はじまりの村』へ！ まずは基本の歩き方をお伝えしますにゃ。
      lines[2]: 矢印キー / WASD で歩けます。村人(🐱👴🔬)や落ちもの(🌿💧)、宝箱(🎁)、魔物(🟢🦇👾)はクリックでも近づけます。近づくとイベントが始まるにゃ！,上の『📜』ボタンでクエスト・実績・図鑑・装備を確認できますにゃ。まずは道ばたの🌿やくそうや🎁はじまりの剣を探してみよう！
    meadow-npc-elder:
      speaker: 村長
      emoji: 👴
      on_contact: true
      greeting: ほう、旅のエンジニアか！ この村は『myon-bioinformatics』の学びと実験が集うはじまりの場所じゃ。
      lines[2]: PythonやFlutterの共通UI（PySaiyanWeBoo）から生まれ、バイオインフォマティクスやCLIツールへと枝分かれしていったのだ。,まずは研究員(🔬)に草原の話を聞いて、北にいる『👾 スパゲッティゴーレム』を鎮めてくれぬか？
    meadow-npc-smith:
      speaker: 道具屋の店主
      emoji: ⚒️
      on_contact: true
      shop: true
      greeting: いらっしゃい！ 旅の支度はばっちりかい？ 魔物から得たゴールドで回復どうぐを買えるぞ。
      lines[1]: 『おみせ』ボタンを押せば、昼ヶ丘名物のサツマイモだんごも並べてあるよ！
      topic:
        question: サツマイモは誰にあげるといい？
        answer: 昼ヶ丘のいもを焼くと、リバースロンドンの木の看板の陰から鼻先がのぞくんだって。ドラゴンもあの甘い匂いが好きみたいだよ。
    meadow-npc-researcher:
      speaker: 研究員
      emoji: 🔬
      on_contact: true
      greeting: こんにちは！ 草原で見かけた薬草や水を記録しています。
      lines[1]: 拾った薬草は戦闘に持っていけますよ。技術の練習問題はQuiz Schoolの黒板にあります。
    meadow-npc-fountain:
      speaker: 回復の泉
      emoji: ⛲
      on_contact: true
      heal: true
      greeting: 澄みわたる泉の水面がきらきらと光っている……。『いやす』で何度でも全回復できます。
      lines[1]: ピンチのときはいつでもこの泉にもどってきてくださいね。
    meadow-npc-monument:
      speaker: PSWB石碑
      emoji: 🗿
      on_contact: true
      greeting: 【碑文】PySaiyanWeBoo（PSWB）：1ファイル完結の設計と決定的RNG・オーブ演出がここに息づく。
      lines[2]: Ironmateの『見かけも中身も同じ』検証原則や、Aoiの軽量モジュール連携もこの世界と同じ思想で組み立てられています。,すべての計算はページ内のピュア関数だけで完結し、外部へ勝手に送信することはありません。
    meadow-cat:
      speaker: 散歩猫
      emoji: 🐱
      greeting: ぐるる… 今日も昼ヶ丘のサツマイモが豊作だにゃ。
      lines[1]: 北の方にはスパゲッティコードから生まれたゴーレムがいるから、🎁はじまりの剣を取ってから向かうのにゃ！
    meadow-dog:
      speaker: 村の道案内犬
      emoji: 🦮
      greeting: ワン！ 村の西に🟢バグスライム、東に🦇タイポコウモリが出没しているぞ。
      lines[1]: 戦闘の『✨ とくぎ』で弱点を突けば一気にカタがつくワン！
    meadow-bird:
      speaker: 伝令バト
      emoji: 🐦
      greeting: クルックー！ フッターの🛗から森・山・砂漠・海辺・お城へも旅立てますよ！
      lines[1]: 森や山の宝箱、砂漠の落とし物も探してみてください！
```

## 🎁 落とし物・宝箱・敵

`loot` は拾うと何が上がるか、`enemies` はスポットに立つ相手です。

```toon
rpg:
  loot[12:]{kind,item_type,exp,gold,opened_mark,consumable,atk,def,hp,mp,requires_enemy}:
    "meadow-drop-herb": drop,heal,5,"","","","","",15,"",""
    "meadow-drop-mana": drop,mana,5,"","","","","","",10,""
    "meadow-drop-scroll": drop,scroll,8,"","",false,"","","","",""
    "meadow-chest-sword": chest,weapon,10,15,📭,"",4,"","","",""
    "meadow-chest-shield": chest,armor,10,15,📭,"","",3,6,"",""
    "meadow-chest-charm": chest,charm,25,40,📭,"",2,2,"",5,meadow-enemy-golem
    "meadow-hirugaoka": drop,food,5,"","","","","","","",""
    "forest-chest-cloak": chest,armor,15,25,📭,"","",3,8,"",""
    "mountain-chest-pick": chest,weapon,20,30,📭,"",5,"","","",""
    "desert-drop-elixir": drop,heal,15,"","","","","",30,10,""
    "coast-chest-compass": chest,charm,20,35,📭,"",3,2,"","",""
    "castle-chest-crown": chest,trophy,40,80,📭,"",5,4,12,"",""
  enemies[8:]{name,emoji,level,atk,def,hp,exp,gold,weakness,on_contact,taunt,drop_spot,boss}:
    "meadow-enemy-slime": バグスライム,🟢,1,6,1,18,18,20,バグ,true,ぬるぬるしたバグスライムが飛び出してきた！,"",""
    "meadow-enemy-bat": タイポコウモリ,🦇,2,8,2,24,25,28,パイプライン,true,識別子をかじるタイポコウモリが襲いかかってきた！,"",""
    "meadow-enemy-golem": スパゲッティゴーレム,👾,4,11,3,44,60,80,パイプライン,true,巨大ボス『スパゲッティゴーレム』が立ちはだかる！,meadow-chest-charm,true
    "forest-enemy-ent": 古樹トレント,🌳,3,9,3,34,35,40,バグ,true,絡みつく枝の古樹トレントが現れた！,"",""
    "mountain-enemy-gargoyle": 岩ゴーレム,🪨,4,11,4,42,45,55,パイプライン,true,ロックファイルを背負った岩ゴーレムが目を覚ました！,"",""
    "desert-enemy-scorpion": 大サソリ,🦂,4,12,3,40,48,58,バグ,true,砂塵の中から大サソリがハサミを鳴らした！,"",""
    "coast-enemy-kraken": 潮風クラーケン,🦑,5,13,4,52,62,75,パイプライン,true,波しぶきと共に潮風クラーケンが現れた！,"",""
    "castle-enemy-daemon": 幻影ドラゴン,🐲,6,15,5,68,100,150,パイプライン,true,最終試験を守る幻影ドラゴンが咆哮した！,"",true
```

## 📜 クエストとバッジ

```toon
rpg:
  quests[7]{id,title,desc,kind,count,reward_exp,reward_gold,target}:
    talk-cat,村の案内を聞こう,案内猫ミョン（または村人）に話しかける,talk,1,15,20,""
    find-drops,道ばたの落とし物,村に落ちているどうぐを2つひろう,drop,2,20,25,""
    open-chests,宝箱トレジャー,宝箱(🎁)を2つ見つけて開ける,chest,2,30,40,""
    first-battle,バグ退治の一歩,バグスライムを1体たおす,battle,1,25,30,meadow-enemy-slime
    pass-quizzes,草原の調査報告,草原の研究員に話を聞く,talk,1,30,50,meadow-npc-researcher
    defeat-golem,村の守護者討伐,ボス『スパゲッティゴーレム』をたおす,boss,1,80,100,meadow-enemy-golem
    visit-lands,扉をわたる旅人,🛗から3つの土地をおとずれる,floor,3,40,60,""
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
  skills[4]{id,emoji,label,mp,kind,mult_pct,power,desc,min_wisdom}:
    bug-buster,⚡,バグバスター,4,attack,160,0,バグ系の敵に大ダメージ(160%),8
    pipeline-slash,🔬,パイプライン斬り,6,attack,210,0,パイプライン解析の一閃(210%),""
    pswb-heal,💚,PSWBヒーリング,5,heal,100,14,回復オーブでHPを大きく回復,10
    guard-counter,🛡️,堅牢カウンター,3,guard,125,0,敵の攻撃を半減しつつ反撃(125%),""
  synergy[14:]{emoji,label,atk,def,hp,mp,skill{emoji,label,mp,mult_pct,kind,power,desc}}:
    "cities-spot-london-rl-chest-lance": 🔱,円卓の白銀聖槍,25,10,"","",🔱,白銀聖槍連突,6,260,"","",聖なる白銀の連撃(260%)
    "cities-spot-london-rl-chest-monocle": 🧐,名探偵の片眼鏡,8,12,20,"","","","","","","",""
    "cities-spot-london-rl-chest-boots": 👢,疾風のエルメスブーツ,"",8,15,"","","","","","","",""
    "cities-spot-london-rl-drop-compass": 🧭,星盤の羅針盤,10,8,"",15,"","","","","","",""
    "cities-spot-london-rl-dragon-pyth": 📐,ピタゴラスの幾何結晶,15,"","",20,📐,幾何三角撃,5,220,"","",幾何学の理で敵を貫く(220%)
    "cities-spot-london-rl-dragon-wing": 🪽,ドラゴウィングの風翔翼,20,"",30,"",🪽,ドラゴウィング嵐,6,240,"","",流体嵐の一撃(240%)
    "cities-spot-london-rl-dragon-queryu": 💎,クエリの蒼深珠,"",16,"",25,💎,高速クエリ波,6,210,"","",電脳潮流の知恵撃(210%)
    "cities-spot-london-rl-dragon-cachere": ♾️,カシェールの無限環,"",14,35,"",♾️,キャッシュ再生,5,100,heal,25,キャッシュ再生でHP超回復
    "cities-spot-london-rl-dragon-nogard": 👑,始祖龍ノガードの逆鱗,22,16,40,30,🐉,リバース・ドラグーン,8,320,"","",始祖龍の神話的一撃(320%)
    "nagoya-spot-nagoya-chest-uniform": 🎽,青き魂の応援ユニフォーム,"",8,30,"",💙,ドラ魂の加護,4,140,guard,"",青き魂の誇りで身を守り被ダメ半減(140%)
    "nagoya-spot-nagoya-chest-bat": 🏏,黄金の金シャチバット,12,"","","",⚡,金シャチフルスイング,6,190,"","",黄金の鯱の如く唸る豪快な一振り(190%)
    "nagoya-spot-nagoya-chest-mitt": 🧤,守護のキャッチャーミット,"",8,25,"","","","","","","",""
    "nagoya-spot-nagoya-chest-flag": 🚩,歓喜のビクトリーフラッグ,6,6,"",20,🎺,勝利のファンファーレ,8,"",heal,30,歓喜のファンファーレで味方を回復
    "cities-spot-london-rl-dragon-dragoon": 🐲,蒼天竜のメガストーン,18,14,40,25,🐲,ドラグーンスカイバースト,8,220,"","",蒼き守護竜の咆哮が敵を一掃する！
```
