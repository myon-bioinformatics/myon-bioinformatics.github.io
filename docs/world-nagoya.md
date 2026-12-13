# 🏯 世界の尾張

青き魂が集う聖地ナゴヤを歩き、街の人を手伝って知名度を上げる RPG のエリアです。この原稿が 🪐 仮想・拡張エリアの 世界の尾張 そのものです。最初の TOON がワールド全体、`##` ごとの TOON が `floor:` なら1フロア、`rpg:` なら RPG の一部です。フロアを足すときは `##` を1つ足します。

```toon
world:
  id: nagoya
  title: 世界の尾張 (World of Owari)
  zoom_max: 4
  names: dots
  mark_scale[2]: 1.5,1.5
  avatars[12]: 🧢,🙂,🧳,🚶,🎒,🐱,🐶,🦊,🐼,🐲,⚾,📣
  tools:
    "🏯":
      label: 世界の尾張
      label_en: World of Owari
      spots[3]: nagoya-dome,nagoya-castle,nagoya-station
    "⚾":
      label: 応援スポット
      label_en: Cheer Spots
      spots[4]: nagoya-farm-ballpark,nagoya-aeon-mall,nagoya-npc-ouendan,nagoya-npc-boy
  board:
    title: NAGOYA
    items[3]{text}:
      青き魂が集う聖地ナゴヤ
      街の美化と応援でお手伝い
      目指せ！世界一のファンの鑑
```

## 聖地ナゴヤ

名駅から栄・大須・名古屋城・ドームまでを1枚にしたマップ。川（堀川）と橋、通り、話しかける人・落とし物・宝箱が並びます。

```toon
floor:
  id: nagoya-map
  label: 聖地ナゴヤ
  width: 1216
  height: 768
  tile: 32
  props[10]{kind,x,y,w,h}:
    water,384,0,32,768
    bridge,384,384,32,64
    bridge,384,288,32,64
    bridge,384,544,32,64
    road,128,384,896,64
    road,576,96,64,608
    road,768,224,224,128
    road,480,160,96,96
    water,320,672,320,96
    bridge,448,672,64,32
  spots[33]:
    - id: nagoya-station
      x: 160
      y: 384
      label: JR名古屋駅・金時計
      category: hub
      body: 聖地ナゴヤの玄関口。東海道新幹線や各線が集い、多くのドラゴンズファンが行き交う。
    - id: nagoya-meieki-sky
      x: 192
      y: 320
      label: 名駅スカイプロムナード
      category: view
      body: 名駅の高層ビル群から聖地ナゴヤの街並みとドーム方面を一望できる展望デッキ。
    - id: nagoya-dome
      x: 864
      y: 256
      label: バンテリンドーム ナゴヤ
      category: stadium
      mark: 🏟️
      body: ドラゴンズの一軍の本拠地。二軍の観戦イベントはナゴヤ球場へ。
    - id: nagoya-farm-ballpark
      x: 160
      y: 576
      label: ナゴヤ球場
      category: stadium
      mark: ⚾
      body: ドラゴンズのファームの本拠地。スタンドで二軍の試合を観て、若手に声援を送ろう。
    - id: nagoya-aeon-mall
      x: 928
      y: 256
      label: イオンモール ナゴヤドーム前
      category: gourmet
      mark: 🏬
      body: ドーム直結の大型商業施設！メガホンやお弁当、応援グッズが勢ぞろいするファンの補給基地。
    - id: nagoya-castle
      x: 512
      y: 192
      label: 名古屋城・本丸御殿
      category: landmark
      body: 名城の威容を誇る名古屋のシンボル。金シャチが天守に輝く。
    - id: nagoya-kinshachi
      x: 544
      y: 160
      label: 天守閣の金シャチ
      category: landmark
      body: 城の頂で黄金に煌めく守り神。職人たちの技と街の誇りが凝縮されている。
    - id: nagoya-tv-tower
      x: 576
      y: 384
      label: MIRAI TOWER
      category: landmark
      body: 久屋大通の中心にそびえる日本最古の電波塔。夜には青きライトアップが灯る。
    - id: nagoya-oasis21
      x: 640
      y: 384
      label: オアシス21・水の宇宙船
      category: landmark
      body: 空中に浮かぶガラスの大屋根。水面越しにテレビ塔とナゴヤの街を一望できる。
    - id: nagoya-hisaya
      x: 576
      y: 448
      label: 久屋大通公園
      category: park
      body: 栄の中心を南北に貫く緑豊かな憩いの空間。ファンイベントや物産展で賑わう。
    - id: nagoya-osu-gate
      x: 480
      y: 544
      label: 大須商店街・ふれあい広場
      category: town
      body: 巨大招き猫が見守る大須の名物広場。下町情緒と賑わいがあふれる。
    - id: nagoya-osu-arcade
      x: 544
      y: 544
      label: 大須電気街アーケード
      category: town
      body: サブカルチャーと最新ガジェット、食べ歩きグルメが混ざり合う活気満点の通り。
    - id: nagoya-shikemichi
      x: 416
      y: 288
      label: 四間道の蔵小路
      category: town
      body: 江戸の風情を今に残す白壁の土蔵と石垣が美しい歴史の小径。
    - id: nagoya-kinshachi-yokocho
      x: 480
      y: 224
      label: 金シャチ横丁・義直ゾーン
      category: gourmet
      body: 名古屋城の麓に佇む伝統のなごやめし横丁。美味しい香りが立ち込める。
    - id: nagoya-higashiyama
      x: 928
      y: 480
      label: 東山動植物園・緑の杜
      category: park
      body: 広大な自然の中で動物たちが暮らす癒やしの森。シャバーニもここにいる。
    - id: nagoya-port
      x: 448
      y: 672
      label: 名古屋港・シャチの入江
      category: port
      body: 爽やかな潮風が吹き抜ける海辺の広場。大きな船やシャチの姿が見られる。
    - id: nagoya-noritake
      x: 288
      y: 256
      label: ノリタケの森・赤レンガ棟
      category: landmark
      body: 緑豊かな敷地に明治の赤レンガ建築が並ぶクラフトと歴史の拠点。
    - id: nagoya-atsuta-forest
      x: 512
      y: 640
      label: 熱田の杜・千年の森
      category: nature
      body: 古より生い茂る大楠と静寂に包まれた緑の杜。旅の安全と必勝を祈願する。
    - id: nagoya-npc-ouendan
      x: 800
      y: 288
      label: 応援団長リュウジ
      category: npc
      body: 「来たなドラ魂を持つ者よ！俺たちの熱い声援でチームを勝利に導くぞ！」
    - id: nagoya-npc-boy
      x: 896
      y: 320
      label: 熱烈野球少年コータ
      category: npc
      body: 「ドームの周りにサインボールが落ちてなかったかな？見つけたら教えて！」
    - id: nagoya-npc-cafe
      x: 224
      y: 416
      label: 喫茶モーニングのママ
      category: npc
      body: 「いらっしゃい！名古屋の朝は小倉トーストと珈琲で決まりよ。仕込みも手伝ってね。」
    - id: nagoya-npc-craftsman
      x: 448
      y: 192
      label: 金シャチ職人タツゾウ
      category: npc
      body: 「街が綺麗なら金シャチもより輝く。ポイ捨てゴミを拾ってきてくれたら礼をするぞ。」
    - id: nagoya-npc-grandpa
      x: 608
      y: 320
      label: 聖地の生き字引 爺さん
      category: npc
      body: 「フォッフォッ、かつての優勝パレードやドームの熱戦なら何でも聞いておくれ。」
    - id: nagoya-drop-megaphone
      x: 768
      y: 352
      label: 応援青メガホン
      category: drop
      item:
        emoji: 📣
        label: 応援青メガホン
        body: 熱烈なファンが大切にしている青きメガホン。声援を響かせよう。
      body: 熱烈なファンが大切にしている青きメガホン。声援を響かせよう。
    - id: nagoya-drop-toast
      x: 256
      y: 480
      label: 名物小倉トースト
      category: drop
      item:
        emoji: 🍞
        label: 名物小倉トースト
        body: こんがりトーストにたっぷりの小倉餡とバター。元気百倍になる。
      body: こんがりトーストにたっぷりの小倉餡とバター。元気百倍になる。
    - id: nagoya-drop-wings
      x: 512
      y: 480
      label: 秘伝の手羽先
      category: drop
      item:
        emoji: 🍗
        label: 秘伝の手羽先
        body: 甘辛スパイシーな秘伝ダレが効いた名物手羽先。魔力がみなぎる。
      body: 甘辛スパイシーな秘伝ダレが効いた名物手羽先。魔力がみなぎる。
    - id: nagoya-drop-ball
      x: 960
      y: 288
      label: 練習用サインボール
      category: drop
      item:
        emoji: ⚾
        label: 練習用サインボール
        body: 熱い練習の跡が残る硬式ボール。少年に届けると喜ばれそうだ。
      body: 熱い練習の跡が残る硬式ボール。少年に届けると喜ばれそうだ。
    - id: nagoya-drop-trash
      x: 608
      y: 480
      label: 街のポイ捨てゴミ
      category: drop
      item:
        emoji: 🧽
        label: 街のポイ捨てゴミ
        body: 道端に落ちていた空き缶やゴミ。拾って分別し職人タツゾウに届けよう。
      body: 道端に落ちていた空き缶やゴミ。拾って分別し職人タツゾウに届けよう。
    - id: nagoya-chest-uniform
      x: 832
      y: 224
      label: 青き魂の応援ユニフォーム
      category: chest
      mark: 🎁
      item:
        emoji: 🎽
        label: 青き魂の応援ユニフォーム
        body: 背番号と青きプライドが縫い込まれた伝説の応援ユニフォーム。
      body: 背番号と青きプライドが縫い込まれた伝説の応援ユニフォーム。
    - id: nagoya-chest-bat
      x: 576
      y: 128
      label: 黄金の金シャチバット
      category: chest
      mark: 🎁
      item:
        emoji: 🏏
        label: 黄金の金シャチバット
        body: 天守の金シャチの加護を宿した黄金に輝く特製バット。
      body: 天守の金シャチの加護を宿した黄金に輝く特製バット。
    - id: nagoya-chest-mitt
      x: 896
      y: 224
      label: 守護のキャッチャーミット
      category: chest
      mark: 🎁
      item:
        emoji: 🧤
        label: 守護のキャッチャーミット
        body: どんな豪速球もしっかり受け止める堅牢な守護のミット。
      body: どんな豪速球もしっかり受け止める堅牢な守護のミット。
    - id: nagoya-chest-flag
      x: 736
      y: 192
      label: 歓喜のビクトリーフラッグ
      category: chest
      mark: 🎁
      item:
        emoji: 🚩
        label: 歓喜のビクトリーフラッグ
        body: スタジアムを青く染め上げる勝利の歓喜の大旗。
      body: スタジアムを青く染め上げる勝利の歓喜の大旗。
    - id: nagoya-portal
      x: 160
      y: 448
      label: 異世界広域ポータル
      category: portal
      mark: 🌀
      body: 広大なる表層界や東京、ロンドン、パリ、Quiz Schoolへと繋がる転移門。
  player:
    emoji: 🧢
    x: 160
    y: 384
    speed: 120
```

## 名古屋の街歩き

実際の駅を地図の上で歩く街歩き。`links` が歩ける道です。

```toon
floor:
  id: nagoya-city
  label: 名古屋の街歩き
  place:
    points[5]{id,label,lat,lon,category,body}:
      meieki,名古屋駅,35.1709,136.8815,terminus,名駅から街歩きを始めよう。東へ向かうと柳橋に出る。
      yanagibashi,柳橋,35.1682,136.889,landmark,橋のたもとから西に名駅、東に伏見の街並みを望める。
      fushimi,伏見駅,35.1689,136.8971,station,栄へ続く道と、南の大須へ向かう道が分かれる。
      sakae,栄駅,35.1701,136.9084,station,にぎやかな街角。西へ歩くと伏見に戻れる。
      osu,大須観音駅,35.1618,136.8988,station,商店街の入口。北に向かうと伏見に戻れる。
    start: meieki
    meters: 120
    links[4]:
      - [2]: meieki,yanagibashi
      - [2]: yanagibashi,fushimi
      - [2]: fushimi,sakae
      - [2]: fushimi,osu
    marks:
      exit: 🎫
      station: 🚉
      terminus: 🚆
      npc: 💬
      item: ✨
      dragon: 🐲
      battle: ⚔️
```

## 📈 知名度とお手伝い

街の人のお手伝い（deeds）で知名度を上げ、95pt で世界一のファンの鑑になります。`npc_id` はお手伝いを受ける相手のスポットです。

```toon
rpg:
  seed: 20261127
  hero:
    gold: 50
  fame:
    initial: 0
    target: 95
    label: 知名度
  deeds[7]:
    - id: clean-trash
      title: 街の美化活動（ゴミ拾い）
      desc: 街にポイ捨てされたゴミを拾って分別し職人タツゾウに届ける
      fame: 15
      npc_id: nagoya-npc-craftsman
      reward_label: 知名度+15pt / 金シャチの木札
    - id: cheer-call
      title: 熱血コール＆レスポンス
      desc: 応援団長リュウジと熱きドラ魂コールを練習して気合を注入する
      fame: 15
      npc_id: nagoya-npc-ouendan
      reward_label: 知名度+15pt / 団長推薦状
    - id: give-ball
      title: 少年へのサインボール譲渡
      desc: ドーム周辺で見つけた練習用サインボールを熱烈野球少年コータに譲る
      fame: 20
      npc_id: nagoya-npc-boy
      reward_label: 知名度+20pt / コータの宝物手袋
    - id: morning-prep
      title: 喫茶モーニング仕込み手伝い
      desc: 名物小倉トーストと美味しい珈琲の仕込みをママと一緒に行う
      fame: 15
      npc_id: nagoya-npc-cafe
      reward_label: 知名度+15pt / 特製ブレンド珈琲
    - id: history-quiz
      title: 聖地の語り部
      desc: 生き字引の爺さんからドラゴンズとナゴヤの栄光の歴史を学び継承する
      fame: 20
      npc_id: nagoya-npc-grandpa
      reward_label: 知名度+20pt / 栄光の記録簿
    - id: dome-sponsor
      title: ナゴヤ球場で二軍を応援
      desc: ナゴヤ球場で観戦チケット（30G）を購入し、二軍の試合を応援する
      fame: 25
      cost: 30
      npc_id: nagoya-farm-ballpark
      reward_label: 知名度+25pt / 観戦チケット半券
    - id: mall-shopping
      title: ドーム前商業施設で応援準備
      desc: イオンモール ナゴヤドーム前でお買い物をして応援グッズを揃える
      fame: 15
      npc_id: nagoya-aeon-mall
      on_purchase: true
      reward_label: 知名度+15pt / お買い物レシート
```

## 💬 話しかける人

スポットの id ごとに、あいさつ・セリフ・お手伝いを書きます。`shop` はお店、`heal` は休憩所、`on_contact` は近づくと話しかけてきます。

```toon
rpg:
  npcs:
    "nagoya-npc-ouendan":
      speaker: 応援団長リュウジ
      emoji: 📣
      on_contact: true
      greeting: ようこそ聖地ナゴヤへ！俺は私設応援団長のリュウジだ！ドラ魂を熱く燃やしてるか！？
      lines[3]:
        - ドームでの熱い声援は選手たちに最大の力を与える！
        - メガホンを片手に、スタンドと街全体が青く染まる瞬間が最高なんだ！
        - コール＆レスポンスを合わせて、俺たちと一緒に声を出してみるか！？
      help:
        deed_id: cheer-call
        stamina_cost: 1
        heal_hp: 6
        title: 熱血コール＆レスポンス
        fame: 15
        action_label: 熱血コールを練習する
        done_text: 「いーい声出てるぞ！そのドラ魂があればどこに行っても立派なサポーターだ！」知名度が 15pt 上昇した！
    "nagoya-npc-boy":
      speaker: 野球少年コータ
      emoji: 🧢
      on_contact: true
      greeting: こんにちは！ぼく将来ドラゴンズのエースになるのが夢なんだ！
      lines[3]:
        - 今日もドームの前で選手の練習を見てたんだ！
        - でも…大事な練習用ボールを落としちゃったみたいで探してるんだ。
        - もし見つけたら、ぼくに教えてくれると嬉しいな！
      help:
        deed_id: give-ball
        title: 少年へのサインボール譲渡
        fame: 20
        action_label: サインボールを渡す
        req_item: nagoya-drop-ball
        done_text: 「わぁっ！ぼくの探してたボールだ！ありがとう！一生大切にするよ！」知名度が 20pt 上昇した！
    "nagoya-npc-cafe":
      speaker: モーニングのママ
      emoji: ☕
      shop: true
      greeting: いらっしゃい！ナゴヤの朝は喫茶店のモーニングから始まるのよ。ゆっくりしていってね。
      lines[3]:
        - 焼きたての小倉トーストに、ゆで卵と深煎り珈琲。これが活力の源よ！
        - ドームに応援へ行く前にも、みんなここに寄って腹ごしらえしていくの。
        - 朝の仕込みを手伝ってくれたら、自慢のモーニングをごちそうするわよ。
      help:
        deed_id: morning-prep
        title: 喫茶モーニング仕込み手伝い
        fame: 15
        action_label: 小倉餡の仕込みを手伝う
        done_text: 「手際がいいわね！おかげで今日も美味しい小倉トーストが焼けたわ。ありがとう！」知名度が 15pt 上昇した！
    "nagoya-npc-craftsman":
      speaker: 金シャチ職人タツゾウ
      emoji: 🔨
      greeting: おう！ワシは城の金シャチや飾りを手入れしている職人のタツゾウだ。
      lines[3]:
        - 天守閣の金シャチは名古屋の誇り。街が綺麗であってこそ、その黄金も曇りなく輝く。
        - だが最近、ポイ捨てされたゴミを見かけることがあって嘆かわしいんじゃ。
        - 街のゴミを拾って分別して届けてくれたら、ワシからも礼をさせてもらうぞ。
      help:
        deed_id: clean-trash
        title: 街の美化活動（ゴミ拾い）
        fame: 15
        action_label: 拾ったゴミを分別して渡す
        req_item: nagoya-drop-trash
        done_text: 「おお、綺麗に分別して持ってきてくれたか！街を愛する心こそ真のファンの鑑じゃ！」知名度が 15pt 上昇した！
    "nagoya-npc-grandpa":
      speaker: 生き字引 爺さん
      emoji: 👴
      greeting: フォッフォッフォ…ようこそ。ワシはこの地で何十年もドラゴンズとナゴヤを見守ってきた老兵じゃ。
      lines[3]:
        - ナゴヤ球場時代の猛打爆発からドームの堅守まで、数々の名勝負が胸に刻まれとる。
        - 歴史を知れば、今の一球一打が何倍も熱く、深く味わえるようになるぞ。
        - 話の続きはナゴヤ球場のスタンドで、君の目で見届けておくれ。
      help:
        deed_id: history-quiz
        title: 聖地の語り部
        fame: 20
        action_label: 歴史講話に深く聞き入る
        done_text: 「熱心に聞いてくれて嬉しいのう。青き伝統はこうして次の世代へ受け継がれるのじゃ。」知名度が 20pt 上昇した！
    "nagoya-farm-ballpark":
      speaker: ナゴヤ球場
      emoji: ⚾
      on_contact: true
      greeting: ナゴヤ球場ではまもなく二軍の試合が始まる。グラウンドから選手たちの声が聞こえる。
      lines[3]:
        - 守備練習が終わり、今日の先発選手の名前が読み上げられた。
        - 観戦チケット（30G）を購入して入場すれば、スタンドから熱い現地応援に参加できるぞ。
        - 青き魂をひとつにして、スタンドから勝利の歓喜を分かち合おう！
      help:
        deed_id: dome-sponsor
        stamina_cost: 3
        heal_hp: 16
        title: ナゴヤ球場で二軍を応援
        fame: 25
        cost: 30
        repeatable: true
        action_label: ナゴヤ球場で二軍の試合を観る
        done_text: 「スタンドで二軍の試合を観戦した！若手選手に声援を送り、知名度が 25pt 上昇した！」
    "nagoya-aeon-mall":
      speaker: モール店員ナミ
      emoji: 🛍️
      shop: true
      on_contact: true
      greeting: いらっしゃいませ！イオンモール ナゴヤドーム前へようこそ！応援グッズや名物お弁当を豊富に取り揃えています。
      lines[3]:
        - ドーム観戦の前後に多くのお客様にお立ち寄りいただいています！
        - 応援青メガホンや選手名タオル、観戦用のお弁当など、準備万端でドームへ向かいましょう！
        - 当店でお買い物をして応援気分を高めていってくださいね。
    "nagoya-oasis21":
      speaker: オアシス21・水の宇宙船
      emoji: 🛸
      heal: true
      greeting: 地上14メートルの空中水面から、心地よい風と光が降り注いでいる。
      lines[2]:
        - 澄んだ水底を透かして広場を見下ろせる、ナゴヤの近未来的な憩いの空間。
        - 吹き抜ける風が冒険の疲れを優しく癒やしてくれる。
```

## 🎁 落とし物・宝箱・敵

`loot` は拾うと何が上がるか、`enemies` はスポットに立つ相手です。

```toon
rpg:
  loot:
    "nagoya-drop-megaphone":
      kind: drop
      item_type: charm
      atk: 2
      def: 1
      exp: 15
      gold: 20
    "nagoya-drop-toast":
      kind: drop
      item_type: heal
      hp: 40
      exp: 10
      gold: 15
    "nagoya-drop-wings":
      kind: drop
      item_type: mana
      mp: 25
      exp: 12
      gold: 25
    "nagoya-drop-ball":
      kind: drop
      item_type: charm
      atk: 3
      exp: 20
      gold: 30
    "nagoya-drop-trash":
      kind: drop
      item_type: scroll
      exp: 10
      gold: 5
    "nagoya-chest-uniform":
      kind: chest
      item_type: armor
      def: 8
      hp: 30
      exp: 50
      gold: 100
      opened_mark: 🎽
    "nagoya-chest-bat":
      kind: chest
      item_type: weapon
      atk: 10
      exp: 60
      gold: 120
      opened_mark: 🏏
    "nagoya-chest-mitt":
      kind: chest
      item_type: armor
      def: 6
      hp: 20
      exp: 40
      gold: 80
      opened_mark: 🧤
    "nagoya-chest-flag":
      kind: chest
      item_type: relic
      atk: 5
      def: 5
      mp: 20
      exp: 80
      gold: 200
      opened_mark: 🚩
  enemies:
    "nagoya-station":
      name: 熱血ビジターサポーター
      emoji: 🤼
      level: 2
      hp: 35
      atk: 9
      def: 3
      exp: 25
      gold: 30
      weakness: 熱血応援コール
      taunt: アウェイの意地を見せてやる！応援合戦だ！
    "nagoya-tv-tower":
      name: スタジアムの魔球使い
      emoji: ⚾
      level: 4
      hp: 60
      atk: 14
      def: 6
      exp: 50
      gold: 60
      weakness: 金シャチフルスイング
      taunt: この七色の変化球を打ち返せるかな！？
    "nagoya-hisaya":
      name: 覇王ドラゴントレーナー
      emoji: 👑
      level: 6
      hp: 110
      atk: 20
      def: 10
      exp: 120
      gold: 180
      boss: true
      weakness: ドラ魂の加護
      taunt: 鍛え上げたファンの力…我が全力のノックで試させてもらおう！
```

## 📜 クエストとバッジ

`kind` は talk（話す）・chest（宝箱）・fame（知名度）・deed（お手伝い）。

```toon
rpg:
  quests[7]:
    - id: q-talk-ryuji
      title: 熱血団長への挨拶
      desc: 応援団長リュウジと話してドラ魂の極意を教わろう
      kind: talk
      target: nagoya-npc-ouendan
      reward_exp: 25
      reward_gold: 30
    - id: q-get-uniform
      title: 青き誇りを身に纏え
      desc: 聖地に眠る「青き魂の応援ユニフォーム」を見つけ出す
      kind: chest
      target: nagoya-chest-uniform
      reward_exp: 40
      reward_gold: 50
    - id: q-fame-starter
      title: 名物ファンへの第一歩
      desc: 街のお手伝いを重ねて知名度を20pt以上に高める
      kind: fame
      count: 20
      reward_exp: 50
      reward_gold: 60
    - id: q-dome-sponsor
      title: 二軍の試合を観に行こう
      desc: ナゴヤ球場でチケットを購入し、二軍の試合を観戦しよう
      kind: deed
      target: dome-sponsor
      reward_exp: 35
      reward_gold: 40
    - id: q-mall-shopping
      title: ドーム前で応援準備
      desc: イオンモール ナゴヤドーム前でお買い物をして応援気分を高める
      kind: deed
      target: mall-shopping
      reward_exp: 30
      reward_gold: 30
    - id: q-deed-helper
      title: 街の頼れるサポーター
      desc: ゴミ拾いやサインボール返却など3つ以上のお手伝いを完了する
      kind: deed
      count: 3
      reward_exp: 60
      reward_gold: 80
    - id: q-fame-master
      title: 世界一のファンの鑑へ
      desc: あらゆるお手伝いを極め、知名度95pt（世界一のファンの鑑）に到達する！
      kind: fame
      count: 95
      reward_exp: 150
      reward_gold: 300
  badges[7]{id,emoji,label,desc}:
    first-talk,💬,初声援,ナゴヤの人々と初めて会話した
    clean-supporter,🧽,街の美化リーダー,ポイ捨てゴミを拾って街を綺麗にした
    blue-pride,💙,青き誇り,ユニフォームとメガホンを両方手に入れた
    model-fan,🥇,ファンの鑑,知名度45ptを達成し名物ファンとして認知された
    world-greatest-fan,👑,世界一のファンの鑑,知名度95ptに達し、世界一のサポーターの称号を得た！
    dome-patron,🏟️,熱血現地サポーター,ナゴヤ球場で二軍の試合を観戦した
    aeon-shopper,🛍️,応援準備マスター,イオンモールでお買い物をして応援体制を整えた
```

## 🛍️ お店・技・つながり

`quizzes` は 🏫 Quiz School の黒板の単元名です。`synergy` はほかのワールドの宝を持ってくると強くなる組み合わせです。

```toon
rpg:
  quizzes: 名古屋の文化
  shop[8]:
    - id: toast
      spot_id: nagoya-npc-cafe
      emoji: 🍞
      label: 名物小倉トースト
      cost: 20
      item_type: heal
      hp: 40
      desc: サクサクあんバター。HPを40回復する
    - id: coffee
      spot_id: nagoya-npc-cafe
      emoji: ☕
      label: 深煎りブレンド珈琲
      cost: 18
      item_type: mana
      mp: 20
      desc: 香り高いナゴヤの珈琲。MPを20回復する
    - id: wings
      spot_id: nagoya-npc-cafe
      emoji: 🍗
      label: 特製手羽先パック
      cost: 30
      item_type: care
      hp: 30
      mp: 15
      desc: 観戦のおともに。HPを30、MPを15回復する
    - id: aeon-bento
      spot_id: nagoya-aeon-mall
      emoji: 🍱
      label: ドーム観戦必勝弁当
      cost: 25
      item_type: heal
      hp: 55
      desc: みそかつやエビフライが入ったボリューム満点の応援弁当。HPを55回復する
    - id: aeon-towel
      spot_id: nagoya-aeon-mall
      emoji: 🧣
      label: 応援マフラータオル
      cost: 20
      item_type: care
      hp: 15
      mp: 15
      desc: 掲げて選手を鼓舞する青きタオル。心身を整えHPとMPを15回復する
    - id: aeon-drink
      spot_id: nagoya-aeon-mall
      emoji: 🥤
      label: ナゴヤエナジースカッシュ
      cost: 15
      item_type: mana
      mp: 25
      desc: 爽快感あふれる炭酸エナジードリンク。MPを25回復する
    - id: aeon-plush
      spot_id: nagoya-aeon-mall
      emoji: 🧸
      label: ドラ竜マスコットぬいぐるみ
      cost: 35
      item_type: care
      hp: 25
      mp: 25
      desc: ふわふわ可愛い守護竜のマスコット。癒やしでHPとMPを25回復する
    - id: aeon-tenmusu
      spot_id: nagoya-aeon-mall
      emoji: 🍙
      label: 一口名物天むすパック
      cost: 18
      item_type: heal
      hp: 35
      desc: ぷりぷり海老天のひとくちおむすび。手軽にHPを35回復する
  skills[3]{id,emoji,label,mp,kind,mult_pct,power,desc}:
    cheer-call,📣,ドラ魂コール,3,attack,140,0,熱き声援で気合を込めた一撃(140%)
    shachi-swing,⚡,金シャチスイング,6,attack,185,0,豪快なフルスイングで大ダメージ(185%)
    victory-song,🎺,歓喜の応援歌,5,heal,100,25,スタジアムの応援歌で気力を充実させHP回復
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
    "overworld-spot-meadow-chest-sword":
      emoji: 🗡️
      label: 村の宝剣
      atk: 10
      def: 4
    "overworld-spot-meadow-chest-shield":
      emoji: 🛡️
      label: 英雄の盾
      def: 10
      hp: 15
```
