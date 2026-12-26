# 🏯 世界の尾張

青き魂が集う聖地ナゴヤを歩き、街の人を手伝って知名度を上げる RPG のエリアです。この原稿が 🪐 仮想・拡張エリアの 世界の尾張 そのものです。最初の TOON がワールド全体、`##` ごとの TOON が `floor:` なら1フロア、`rpg:` なら RPG の一部です。フロアを足すときは `##` を1つ足します。表の `""` は「その項目なし」です。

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
  spots[33]{id,x,y,label,category,body,mark,item{emoji,label,body}}:
    nagoya-station,160,384,JR名古屋駅・金時計,hub,聖地ナゴヤの玄関口。東海道新幹線や各線が集い、多くのドラゴンズファンが行き交う。,"","","",""
    nagoya-meieki-sky,192,320,名駅スカイプロムナード,view,名駅の高層ビル群から聖地ナゴヤの街並みとドーム方面を一望できる展望デッキ。,"","","",""
    nagoya-dome,864,256,バンテリンドーム ナゴヤ,stadium,ドラゴンズの一軍の本拠地。二軍の観戦イベントはナゴヤ球場へ。,🏟️,"","",""
    nagoya-farm-ballpark,160,576,ナゴヤ球場,stadium,ドラゴンズのファームの本拠地。スタンドで二軍の試合を観て、若手に声援を送ろう。,⚾,"","",""
    nagoya-aeon-mall,928,256,イオンモール ナゴヤドーム前,gourmet,ドーム直結の大型商業施設！メガホンやお弁当、応援グッズが勢ぞろいするファンの補給基地。,🏬,"","",""
    nagoya-castle,512,192,名古屋城・本丸御殿,landmark,名城の威容を誇る名古屋のシンボル。金シャチが天守に輝く。,"","","",""
    nagoya-kinshachi,544,160,天守閣の金シャチ,landmark,城の頂で黄金に煌めく守り神。職人たちの技と街の誇りが凝縮されている。,"","","",""
    nagoya-tv-tower,576,384,MIRAI TOWER,landmark,久屋大通の中心にそびえる日本最古の電波塔。夜には青きライトアップが灯る。,"","","",""
    nagoya-oasis21,640,384,オアシス21・水の宇宙船,landmark,空中に浮かぶガラスの大屋根。水面越しにテレビ塔とナゴヤの街を一望できる。,"","","",""
    nagoya-hisaya,576,448,久屋大通公園,park,栄の中心を南北に貫く緑豊かな憩いの空間。ファンイベントや物産展で賑わう。,"","","",""
    nagoya-osu-gate,480,544,大須商店街・ふれあい広場,town,巨大招き猫が見守る大須の名物広場。下町情緒と賑わいがあふれる。,"","","",""
    nagoya-osu-arcade,544,544,大須電気街アーケード,town,サブカルチャーと最新ガジェット、食べ歩きグルメが混ざり合う活気満点の通り。,"","","",""
    nagoya-shikemichi,416,288,四間道の蔵小路,town,江戸の風情を今に残す白壁の土蔵と石垣が美しい歴史の小径。,"","","",""
    nagoya-kinshachi-yokocho,480,224,金シャチ横丁・義直ゾーン,gourmet,名古屋城の麓に佇む伝統のなごやめし横丁。美味しい香りが立ち込める。,"","","",""
    nagoya-higashiyama,928,480,東山動植物園・緑の杜,park,広大な自然の中で動物たちが暮らす癒やしの森。シャバーニもここにいる。,"","","",""
    nagoya-port,448,672,名古屋港・シャチの入江,port,爽やかな潮風が吹き抜ける海辺の広場。大きな船やシャチの姿が見られる。,"","","",""
    nagoya-noritake,288,256,ノリタケの森・赤レンガ棟,landmark,緑豊かな敷地に明治の赤レンガ建築が並ぶクラフトと歴史の拠点。,"","","",""
    nagoya-atsuta-forest,512,640,熱田の杜・千年の森,nature,古より生い茂る大楠と静寂に包まれた緑の杜。旅の安全と必勝を祈願する。,"","","",""
    nagoya-npc-ouendan,800,288,応援団長リュウジ,npc,「来たなドラ魂を持つ者よ！俺たちの熱い声援でチームを勝利に導くぞ！」,"","","",""
    nagoya-npc-boy,896,320,熱烈野球少年コータ,npc,「ドームの周りにサインボールが落ちてなかったかな？見つけたら教えて！」,"","","",""
    nagoya-npc-cafe,224,416,喫茶モーニングのママ,npc,「いらっしゃい！名古屋の朝は小倉トーストと珈琲で決まりよ。仕込みも手伝ってね。」,"","","",""
    nagoya-npc-craftsman,448,192,金シャチ職人タツゾウ,npc,「街が綺麗なら金シャチもより輝く。ポイ捨てゴミを拾ってきてくれたら礼をするぞ。」,"","","",""
    nagoya-npc-grandpa,608,320,聖地の生き字引 爺さん,npc,「フォッフォッ、かつての優勝パレードやドームの熱戦なら何でも聞いておくれ。」,"","","",""
    nagoya-drop-megaphone,768,352,応援青メガホン,drop,熱烈なファンが大切にしている青きメガホン。声援を響かせよう。,"",📣,応援青メガホン,熱烈なファンが大切にしている青きメガホン。声援を響かせよう。
    nagoya-drop-toast,256,480,名物小倉トースト,drop,こんがりトーストにたっぷりの小倉餡とバター。元気百倍になる。,"",🍞,名物小倉トースト,こんがりトーストにたっぷりの小倉餡とバター。元気百倍になる。
    nagoya-drop-wings,512,480,秘伝の手羽先,drop,甘辛スパイシーな秘伝ダレが効いた名物手羽先。魔力がみなぎる。,"",🍗,秘伝の手羽先,甘辛スパイシーな秘伝ダレが効いた名物手羽先。魔力がみなぎる。
    nagoya-drop-ball,960,288,練習用サインボール,drop,熱い練習の跡が残る硬式ボール。少年に届けると喜ばれそうだ。,"",⚾,練習用サインボール,熱い練習の跡が残る硬式ボール。少年に届けると喜ばれそうだ。
    nagoya-drop-trash,608,480,街のポイ捨てゴミ,drop,道端に落ちていた空き缶やゴミ。拾って分別し職人タツゾウに届けよう。,"",🧽,街のポイ捨てゴミ,道端に落ちていた空き缶やゴミ。拾って分別し職人タツゾウに届けよう。
    nagoya-chest-uniform,832,224,青き魂の応援ユニフォーム,chest,背番号と青きプライドが縫い込まれた伝説の応援ユニフォーム。,🎁,🎽,青き魂の応援ユニフォーム,背番号と青きプライドが縫い込まれた伝説の応援ユニフォーム。
    nagoya-chest-bat,576,128,黄金の金シャチバット,chest,天守の金シャチの加護を宿した黄金に輝く特製バット。,🎁,🏏,黄金の金シャチバット,天守の金シャチの加護を宿した黄金に輝く特製バット。
    nagoya-chest-mitt,896,224,守護のキャッチャーミット,chest,どんな豪速球もしっかり受け止める堅牢な守護のミット。,🎁,🧤,守護のキャッチャーミット,どんな豪速球もしっかり受け止める堅牢な守護のミット。
    nagoya-chest-flag,736,192,歓喜のビクトリーフラッグ,chest,スタジアムを青く染め上げる勝利の歓喜の大旗。,🎁,🚩,歓喜のビクトリーフラッグ,スタジアムを青く染め上げる勝利の歓喜の大旗。
    nagoya-portal,160,448,異世界広域ポータル,portal,広大なる表層界や東京、ロンドン、パリ、Quiz Schoolへと繋がる転移門。,🌀,"","",""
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
      station: 🚉
      terminus: 🚆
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
  deeds[7]{id,title,desc,fame,npc_id,reward_label,on_purchase,cost}:
    clean-trash,街の美化活動（ゴミ拾い）,街にポイ捨てされたゴミを拾って分別し職人タツゾウに届ける,15,nagoya-npc-craftsman,知名度+15pt / 金シャチの木札,"",""
    cheer-call,熱血コール＆レスポンス,応援団長リュウジと熱きドラ魂コールを練習して気合を注入する,15,nagoya-npc-ouendan,知名度+15pt / 団長推薦状,"",""
    give-ball,少年へのサインボール譲渡,ドーム周辺で見つけた練習用サインボールを熱烈野球少年コータに譲る,20,nagoya-npc-boy,知名度+20pt / コータの宝物手袋,"",""
    morning-prep,喫茶モーニング仕込み手伝い,名物小倉トーストと美味しい珈琲の仕込みをママと一緒に行う,15,nagoya-npc-cafe,知名度+15pt / 特製ブレンド珈琲,"",""
    history-quiz,聖地の語り部,生き字引の爺さんからドラゴンズとナゴヤの栄光の歴史を学び継承する,20,nagoya-npc-grandpa,知名度+20pt / 栄光の記録簿,"",""
    dome-sponsor,ナゴヤ球場で二軍を応援,ナゴヤ球場で観戦チケット（30G）を購入し、二軍の試合を応援する,25,nagoya-farm-ballpark,知名度+25pt / 観戦チケット半券,"",30
    mall-shopping,ドーム前商業施設で応援準備,イオンモール ナゴヤドーム前でお買い物をして応援グッズを揃える,15,nagoya-aeon-mall,知名度+15pt / お買い物レシート,true,""
```

## 💬 話しかける人

スポットの id ごとに、あいさつ・セリフ・お手伝いを書きます。`shop` はお店、`heal` は休憩所、`on_contact` は近づくと話しかけてきます。

```toon
rpg:
  npcs:
    nagoya-npc-ouendan:
      speaker: 応援団長リュウジ
      emoji: 📣
      on_contact: true
      greeting: ようこそ聖地ナゴヤへ！俺は私設応援団長のリュウジだ！ドラ魂を熱く燃やしてるか！？
      lines[3]: ドームでの熱い声援は選手たちに最大の力を与える！,メガホンを片手に、スタンドと街全体が青く染まる瞬間が最高なんだ！,コール＆レスポンスを合わせて、俺たちと一緒に声を出してみるか！？
      help:
        deed_id: cheer-call
        stamina_cost: 1
        heal_hp: 6
        title: 熱血コール＆レスポンス
        fame: 15
        action_label: 熱血コールを練習する
        done_text: 「いーい声出てるぞ！そのドラ魂があればどこに行っても立派なサポーターだ！」知名度が 15pt 上昇した！
    nagoya-npc-boy:
      speaker: 野球少年コータ
      emoji: 🧢
      on_contact: true
      greeting: こんにちは！ぼく将来ドラゴンズのエースになるのが夢なんだ！
      lines[3]: 今日もドームの前で選手の練習を見てたんだ！,でも…大事な練習用ボールを落としちゃったみたいで探してるんだ。,もし見つけたら、ぼくに教えてくれると嬉しいな！
      help:
        deed_id: give-ball
        title: 少年へのサインボール譲渡
        fame: 20
        action_label: サインボールを渡す
        req_item: nagoya-drop-ball
        done_text: 「わぁっ！ぼくの探してたボールだ！ありがとう！一生大切にするよ！」知名度が 20pt 上昇した！
    nagoya-npc-cafe:
      speaker: モーニングのママ
      emoji: ☕
      shop: true
      greeting: いらっしゃい！ナゴヤの朝は喫茶店のモーニングから始まるのよ。ゆっくりしていってね。
      lines[3]: 焼きたての小倉トーストに、ゆで卵と深煎り珈琲。これが活力の源よ！,ドームに応援へ行く前にも、みんなここに寄って腹ごしらえしていくの。,朝の仕込みを手伝ってくれたら、自慢のモーニングをごちそうするわよ。
      help:
        deed_id: morning-prep
        title: 喫茶モーニング仕込み手伝い
        fame: 15
        action_label: 小倉餡の仕込みを手伝う
        done_text: 「手際がいいわね！おかげで今日も美味しい小倉トーストが焼けたわ。ありがとう！」知名度が 15pt 上昇した！
    nagoya-npc-craftsman:
      speaker: 金シャチ職人タツゾウ
      emoji: 🔨
      greeting: おう！ワシは城の金シャチや飾りを手入れしている職人のタツゾウだ。
      lines[3]: 天守閣の金シャチは名古屋の誇り。街が綺麗であってこそ、その黄金も曇りなく輝く。,だが最近、ポイ捨てされたゴミを見かけることがあって嘆かわしいんじゃ。,街のゴミを拾って分別して届けてくれたら、ワシからも礼をさせてもらうぞ。
      help:
        deed_id: clean-trash
        title: 街の美化活動（ゴミ拾い）
        fame: 15
        action_label: 拾ったゴミを分別して渡す
        req_item: nagoya-drop-trash
        done_text: 「おお、綺麗に分別して持ってきてくれたか！街を愛する心こそ真のファンの鑑じゃ！」知名度が 15pt 上昇した！
    nagoya-npc-grandpa:
      speaker: 生き字引 爺さん
      emoji: 👴
      greeting: フォッフォッフォ…ようこそ。ワシはこの地で何十年もドラゴンズとナゴヤを見守ってきた老兵じゃ。
      lines[3]: ナゴヤ球場時代の猛打爆発からドームの堅守まで、数々の名勝負が胸に刻まれとる。,歴史を知れば、今の一球一打が何倍も熱く、深く味わえるようになるぞ。,話の続きはナゴヤ球場のスタンドで、君の目で見届けておくれ。
      help:
        deed_id: history-quiz
        title: 聖地の語り部
        fame: 20
        action_label: 歴史講話に深く聞き入る
        done_text: 「熱心に聞いてくれて嬉しいのう。青き伝統はこうして次の世代へ受け継がれるのじゃ。」知名度が 20pt 上昇した！
    nagoya-farm-ballpark:
      speaker: ナゴヤ球場
      emoji: ⚾
      on_contact: true
      greeting: ナゴヤ球場ではまもなく二軍の試合が始まる。グラウンドから選手たちの声が聞こえる。
      lines[3]: 守備練習が終わり、今日の先発選手の名前が読み上げられた。,観戦チケット（30G）を購入して入場すれば、スタンドから熱い現地応援に参加できるぞ。,青き魂をひとつにして、スタンドから勝利の歓喜を分かち合おう！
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
    nagoya-aeon-mall:
      speaker: モール店員ナミ
      emoji: 🛍️
      shop: true
      on_contact: true
      greeting: いらっしゃいませ！イオンモール ナゴヤドーム前へようこそ！応援グッズや名物お弁当を豊富に取り揃えています。
      lines[3]: ドーム観戦の前後に多くのお客様にお立ち寄りいただいています！,応援青メガホンや選手名タオル、観戦用のお弁当など、準備万端でドームへ向かいましょう！,当店でお買い物をして応援気分を高めていってくださいね。
    nagoya-oasis21:
      speaker: オアシス21・水の宇宙船
      emoji: 🛸
      heal: true
      greeting: 地上14メートルの空中水面から、心地よい風と光が降り注いでいる。
      lines[2]: 澄んだ水底を透かして広場を見下ろせる、ナゴヤの近未来的な憩いの空間。,吹き抜ける風が冒険の疲れを優しく癒やしてくれる。
```

## 🎁 落とし物・宝箱・敵

`loot` は拾うと何が上がるか、`enemies` はスポットに立つ相手です。

```toon
rpg:
  loot[9:]{kind,item_type,exp,gold,atk,def,hp,mp,opened_mark}:
    "nagoya-drop-megaphone": drop,charm,15,20,2,1,"","",""
    "nagoya-drop-toast": drop,heal,10,15,"","",40,"",""
    "nagoya-drop-wings": drop,mana,12,25,"","","",25,""
    "nagoya-drop-ball": drop,charm,20,30,3,"","","",""
    "nagoya-drop-trash": drop,scroll,10,5,"","","","",""
    "nagoya-chest-uniform": chest,armor,50,100,"",8,30,"",🎽
    "nagoya-chest-bat": chest,weapon,60,120,10,"","","",🏏
    "nagoya-chest-mitt": chest,armor,40,80,"",6,20,"",🧤
    "nagoya-chest-flag": chest,relic,80,200,5,5,"",20,🚩
  enemies[3:]{name,emoji,level,atk,def,hp,exp,gold,weakness,taunt,boss}:
    "nagoya-station": 熱血ビジターサポーター,🤼,2,9,3,35,25,30,熱血応援コール,アウェイの意地を見せてやる！応援合戦だ！,""
    "nagoya-tv-tower": スタジアムの魔球使い,⚾,4,14,6,60,50,60,金シャチフルスイング,この七色の変化球を打ち返せるかな！？,""
    "nagoya-hisaya": 覇王ドラゴントレーナー,👑,6,20,10,110,120,180,ドラ魂の加護,鍛え上げたファンの力…我が全力のノックで試させてもらおう！,true
```

## 📜 クエストとバッジ

`kind` は talk（話す）・chest（宝箱）・fame（知名度）・deed（お手伝い）。

```toon
rpg:
  quests[7]{id,title,desc,kind,target,reward_exp,reward_gold,count}:
    q-talk-ryuji,熱血団長への挨拶,応援団長リュウジと話してドラ魂の極意を教わろう,talk,nagoya-npc-ouendan,25,30,""
    q-get-uniform,青き誇りを身に纏え,聖地に眠る「青き魂の応援ユニフォーム」を見つけ出す,chest,nagoya-chest-uniform,40,50,""
    q-fame-starter,名物ファンへの第一歩,街のお手伝いを重ねて知名度を20pt以上に高める,fame,"",50,60,20
    q-dome-sponsor,二軍の試合を観に行こう,ナゴヤ球場でチケットを購入し、二軍の試合を観戦しよう,deed,dome-sponsor,35,40,""
    q-mall-shopping,ドーム前で応援準備,イオンモール ナゴヤドーム前でお買い物をして応援気分を高める,deed,mall-shopping,30,30,""
    q-deed-helper,街の頼れるサポーター,ゴミ拾いやサインボール返却など3つ以上のお手伝いを完了する,deed,"",60,80,3
    q-fame-master,世界一のファンの鑑へ,あらゆるお手伝いを極め、知名度95pt（世界一のファンの鑑）に到達する！,fame,"",150,300,95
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
  shop[8]{id,spot_id,emoji,label,cost,item_type,hp,mp,desc}:
    toast,nagoya-npc-cafe,🍞,名物小倉トースト,20,heal,40,"",サクサクあんバター。HPを40回復する
    coffee,nagoya-npc-cafe,☕,深煎りブレンド珈琲,18,mana,"",20,香り高いナゴヤの珈琲。MPを20回復する
    wings,nagoya-npc-cafe,🍗,特製手羽先パック,30,care,30,15,観戦のおともに。HPを30、MPを15回復する
    aeon-bento,nagoya-aeon-mall,🍱,ドーム観戦必勝弁当,25,heal,55,"",みそかつやエビフライが入ったボリューム満点の応援弁当。HPを55回復する
    aeon-towel,nagoya-aeon-mall,🧣,応援マフラータオル,20,care,15,15,掲げて選手を鼓舞する青きタオル。心身を整えHPとMPを15回復する
    aeon-drink,nagoya-aeon-mall,🥤,ナゴヤエナジースカッシュ,15,mana,"",25,爽快感あふれる炭酸エナジードリンク。MPを25回復する
    aeon-plush,nagoya-aeon-mall,🧸,ドラ竜マスコットぬいぐるみ,35,care,25,25,ふわふわ可愛い守護竜のマスコット。癒やしでHPとMPを25回復する
    aeon-tenmusu,nagoya-aeon-mall,🍙,一口名物天むすパック,18,heal,35,"",ぷりぷり海老天のひとくちおむすび。手軽にHPを35回復する
  skills[3]{id,emoji,label,mp,kind,mult_pct,power,desc}:
    cheer-call,📣,ドラ魂コール,3,attack,140,0,熱き声援で気合を込めた一撃(140%)
    shachi-swing,⚡,金シャチスイング,6,attack,185,0,豪快なフルスイングで大ダメージ(185%)
    victory-song,🎺,歓喜の応援歌,5,heal,100,25,スタジアムの応援歌で気力を充実させHP回復
  synergy[5:]{emoji,label,atk,def,hp,mp,skill{emoji,label,mp,mult_pct,desc}}:
    "cities-spot-london-rl-chest-lance": 🔱,円卓の白銀聖槍,25,10,"","",🔱,白銀聖槍連突,6,260,聖なる白銀の連撃(260%)
    "cities-spot-london-rl-dragon-dragoon": 🐲,蒼天竜のメガストーン,18,14,40,25,🐲,ドラグーンスカイバースト,8,220,蒼き守護竜の咆哮が敵を一掃する！
    "cities-spot-london-rl-dragon-nogard": 👑,始祖龍ノガードの逆鱗,22,16,40,30,🐉,リバース・ドラグーン,8,320,始祖龍の神話的一撃(320%)
    "overworld-spot-meadow-chest-sword": 🗡️,村の宝剣,10,4,"","","","","","",""
    "overworld-spot-meadow-chest-shield": 🛡️,英雄の盾,"",10,15,"","","","","",""
```
