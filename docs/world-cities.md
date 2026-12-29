# 🌆 パラレルな街（東京・大阪・ロンドン・パリ）

実在の街の、もうひとつの姿を4つ歩くエリアです。この原稿が 🪐 仮想・拡張エリアの 🗼 パラレル東京・🏮 せやかて大阪・🎡 Reverse London・🥖 Fake Paris そのものです。最初の TOON がワールド全体、`##` ごとの TOON が `floor:` なら1つの街、`education:`・`rpg:`・`rescue:`・`detective:` ならその街の遊びです。表の `""` は「その項目なし」です。

```toon
world:
  id: cities
  title: Parallel cities
  zoom_max: 4
  names: dots
  mark_scale[2]: 1.5,1.5
  avatars[12]: 🙂,🧳,🚶,🎒,🐱,🐶,🦊,🐼,🚃,☂️,🎩,🗼
  tools:
    "🗼":
      label: パラレル東京
      label_en: Parallel Tokyo
      floor: tokyo
    "🏮":
      label: せやかて大阪
      label_en: Seyakate Osaka
      floor: osaka
    "🎡":
      label: リバースロンドン
      label_en: Reverse London
      floor: london
    "🥖":
      label: フェイクパリ
      label_en: Fake Paris
      floor: paris
    "🚉":
      label: 東京駅
      label_en: Tokyo Station
      spots[6]: tokyo-marunouchi-n,tokyo-marunouchi-c,tokyo-marunouchi-s,tokyo-yaesu-n,tokyo-yaesu-c,tokyo-yaesu-s
  board:
    title: 🗼 パラレル
    items[3]{text}:
      実在の街の、もうひとつの姿
      🛗で街を行き来
      歩いて駅から駅へ
```

## 🗼 Parallel Tokyo

東京駅を中心に、実在の駅と出入口を歩く街です。駅（`points`）ごとに話しかける相手・拾うもの・宝箱のクイズを書きます。

```toon
floor:
  id: tokyo
  label: Parallel Tokyo
  place:
    points[21]:
      - id: marunouchi-c
        label: 丸の内中央口
        lat: 35.68134
        lon: 139.7665
        category: exit
        body: 東京駅の丸の内側、ちょうど真ん中の出入口です。治安見守り隊の本部が置かれています。
        talk:
          speaker: 🛡️ 見守り隊長
          contact: false
          lines[2]: 治安見守り隊の本部へようこそ！今、パラレル東京はヤミ金・裏金政治・談合・特殊詐欺の危機にある。,まずはこの『📓 見守り隊の捜査手帳』を受け取り、街を歩いて証拠と情報を集めてくれ！
          if_item: tokyo-nihombashi
          has_lines[2]: 日本橋の資金庫の証拠を確保できたな。よくやった！,残る証拠や金庫も調べよう。🏆 治安レポートで、街全体の達成状況を確かめられるぞ。
        item:
          emoji: 📓
          label: 見守り隊の捜査手帳
          body: 治安見守り隊員必携の手帳。街にはびこる悪人の情報と成敗の記録が記される。
          kind: take
          xp: 20
        link:
          label: 🚨 治安見守り指令書 (詳細)
          href: "#cities-spot-tokyo-marunouchi-c"
      - id: marunouchi-n
        label: 丸の内北口
        lat: 35.6824
        lon: 139.7664
        category: exit
        body: 東京駅の丸の内側、北の出入口です。大手町の官庁・ビジネス街方面を見守っています。
        talk:
          speaker: 🧑‍✈️ 丸の内北口警備員
          contact: false
          lines[2]: 大手町方面で公共事業の入札に関する怪しい密談が行われているとの通報がありました。,竹橋のほうに内部告発者がいるとの噂です。調査をお願いします！
      - id: marunouchi-s
        label: 丸の内南口
        lat: 35.68025
        lon: 139.76625
        category: exit
        body: 東京駅の丸の内側、南の出入口です。二重橋前や有楽町方面を見守っています。
        talk:
          speaker: 🧑‍💼 丸の内南口案内人
          contact: false
          lines[2]: 二重橋前の方面に、高級外車で乗り付ける政治家とブローカーが頻繁に出入りしています。,有楽町の記者が何か掴んでいるようです。気をつけてください！
      - id: yaesu-c
        label: 八重洲中央口
        lat: 35.6813
        lon: 139.7686
        category: exit
        body: 東京駅の八重洲側、ちょうど真ん中の出入口です。駅前広場で防犯啓発が行われています。
        talk:
          speaker: 👮 駅前防犯指導員
          contact: false
          lines[2]: 八重洲中央口から防犯啓発放送を行っています。,メガホンで呼びかけるだけでも、ATMでの還付金詐欺やヤミ金の声かけを未然に防げます！
        item:
          emoji: 📢
          label: 防犯パトロールメガホン
          body: 駅前広場で不審者への警戒と特殊詐欺防止を呼びかける大音量メガホン。
          kind: drop
          xp: 20
      - id: yaesu-n
        label: 八重洲北口
        lat: 35.6825
        lon: 139.7685
        category: exit
        body: 東京駅の八重洲側、北の出入口です。人通りの多い通路で不審なビラが配られていました。
        talk:
          speaker: 🧑‍💼 八重洲北口の見守りボランティア
          contact: false
          lines[2]: 八重洲北口の通路で不審な人物が怪しいチラシを配っていました。,これは特殊詐欺の受け子を募集する『📱 闇バイト勧誘ビラ』です！銀座のアジト追及に使ってください！
        item:
          emoji: 📱
          label: 闇バイト勧誘ビラ
          body: 「即日入金・荷物を受け取るだけ・リスクなし」と虚偽で若者を罠にかける危険な募集用紙。
          kind: drop
          xp: 30
      - id: yaesu-s
        label: 八重洲南口
        lat: 35.6801
        lon: 139.7684
        category: exit
        body: 東京駅の八重洲側、南の出入口です。高速バス乗り場近くのロッカーが並んでいます。
        talk:
          speaker: 🧳 八重洲旅行者
          contact: false
          lines[2]: 八重洲のロッカーに荷物を預けたら、怪しい男たちが暗号メモをやり取りしていました。,街の安全を守る見守り隊の皆さん、応援しています！
      - id: otemachi
        label: 大手町
        lat: 35.6867
        lon: 139.7631
        category: station
        body: 東京駅の北西、歩いて行ける駅です。巨大ビル地下で談合カルテルが暗躍しています。
        talk:
          speaker: 🏗️ 官製談合カルテル元締め
          lines[2]: 大手町のオフィスビル街を牛耳る公共事業カルテルだ。落札業者と金額はすでに談合で決定済み！,競争入札など形式だけ。税金をみんなで山分けするのが業界の知恵というものさ！
          if_item: tokyo-takebashi
          has_lines[2]: ま、まさか…！竹橋の官庁街から流出した『📜 官製談合の暗号表』と予定価格漏洩メモだと…！？,公正取引委員会の調査が入れば課徴金と入札停止で全社倒産だ…金庫を開けるから見逃してくれ！
          after_quiz[1]: 独占禁止法の不当な取引制限とリーニエンシー（減免制度）で談合が完全崩壊した…成敗だ〜！
        item:
          emoji: 💼
          label: 談合カルテルの秘密金庫
          body: 大手町地下の不正入札台帳とキックバック契約書が収められたアタッシュケース。
          kind: chest
          need: tokyo-takebashi
          xp: 60
        quiz:
          question: 調査開始日前に最初に申請し、要件を満たした事業者の課徴金が免除される、カルテル・入札談合の自主申告制度は？
          choices[3]: 課徴金減免制度（リーニエンシー制度）,予定価格事前協議制度,随意契約促進制度
          answer: 0
          hint: 違反内容を公正取引委員会へ自主的に報告し、申請順や調査への協力に応じて課徴金の減免を受ける制度です。
          explain: 課徴金減免制度（リーニエンシー）は、カルテル・入札談合の違反内容を自主的に報告する制度です。調査開始日前の最初の申請者は、要件を満たせば課徴金が免除されます。
          xp: 30
        link:
          label: ⚡ 自動化ツール (OneLaunchNumerousModules)
          href: "https://github.com/myon-bioinformatics/OneLaunchNumerousModules"
      - id: nijubashimae
        label: 二重橋前
        lat: 35.6804
        lon: 139.7612
        category: station
        body: 東京駅の西、丸の内の駅です。お堀端の高級料亭で腐敗代議士が裏金をプールしています。
        talk:
          speaker: 🎩 腐敗代議士・利権フィクサー
          lines[2]: 永田町の裏口たるこの二重橋前で、ワシの政治資金集めに口を出す者は許さんぞ。,パーティー券のキックバックを裏帳簿に隠すのは、政界の慣例というものだ！
          if_item: tokyo-yurakucho
          has_lines[2]: な、何だと！？有楽町の調査記者が嗅ぎ回っていた『💾 裏金のフロッピー』だと…！？,政治資金収支報告書の不記載と裏金プールの全記録が残っていたのか…観念するしかない…！
          after_quiz[1]: 政治資金規正法の透明性原則と収支報告書の虚偽記載罪を突きつけられた…成敗だ〜！
        item:
          emoji: 🗄️
          label: 政治資金の隠し金庫
          body: 使途不明の裏金と虚偽記載の収支報告書原本が封印された重厚な金庫。
          kind: chest
          need: tokyo-yurakucho
          xp: 60
        quiz:
          question: 政治資金規正法において、民主政治の健全な発展のために最も基本とされている基本理念はどれ？
          choices[3]: 政治資金の収支を国民の前に公表し、透明性を確保すること,政治資金の出所や使途は機密として永久非公開にすること,議員個人が自由な裁量で領収書なしに現金を使うこと
          answer: 0
          hint: 国民の不断の監視と批判の下に置くため、収支の公開と透明化が法律の基本理念（第2条）です。
          explain: 政治資金規正法は、政治資金の収支を公開し、国民による監視と批判の下に置くことを基本とします。収支報告書の記載すべき事項の不記載や虚偽記入には、5年以下の拘禁刑又は100万円以下の罰金が定められています。
          xp: 30
        link:
          label: 🕸️ 分類と構造分析 (OnTautoLogy)
          href: "https://github.com/myon-bioinformatics/OnTautoLogy"
      - id: yurakucho
        label: 有楽町
        lat: 35.6751
        lon: 139.7631
        category: station
        body: 東京駅の南、ひと駅となりです。夜のガード下で政治資金パーティーの調査が行われています。
        talk:
          speaker: 📰 調査報道ジャーナリスト
          contact: false
          lines[2]: 有楽町ガード下で政治資金パーティーの取材を続けています。巨額の裏金が動いています。,この『💾 裏金のフロッピー』に決定的な裏金リストがあります！二重橋前のフィクサーに突きつけてください！
        item:
          emoji: 💾
          label: 裏金のフロッピー
          body: 政界ルートへの違法キックバックとプール資金が詳細に記された秘密データ。
          kind: drop
          xp: 30
      - id: hibiya
        label: 日比谷
        lat: 35.674
        lon: 139.7598
        category: station
        body: 有楽町の西にある駅です。法律事務所が集まり、被害者無料相談窓口が開設されています。
        talk:
          speaker: ⚖️ 街頭無料法律相談員
          contact: false
          lines[2]: 日比谷の相談窓口です。ヤミ金や法外な利息に悩む市民からの相談が急増しています。,足元に落ちている『🧾 違法金利の領収書』を拾って、神田のヤミ金アジトを追及してください！
        item:
          emoji: 🧾
          label: 違法金利の領収書
          body: 出資法の上限年20%をはるかに超える暴利（トイチ）が記された証拠書類。
          kind: drop
          xp: 30
        link:
          label: 💬 PortfolIO Chat (相談AI)
          href: "https://myon-bioinformatics.github.io/tools/#chat"
      - id: ginza
        label: 銀座
        lat: 35.6719
        lon: 139.7639
        category: station
        body: 有楽町の南にある駅です。高級繁華街の裏で特殊詐欺グループが暗号通信を行っています。
        talk:
          speaker: 🕶️ 特殊詐欺グループ幹部
          lines[2]: 銀座の雑居ビルから全国へ架空請求と還付金詐欺の電話をかけまくっているのさ。,SNSで『高額闇バイト』と釣れば、捨て駒の受け子や出し子がいくらでも集まるんだよ！
          if_item: tokyo-yaesu-n
          has_lines[2]: ひっ…！八重洲北口でばら撒いていた『📱 闇バイト勧誘ビラ』と暗号チャット履歴を押収されたのか！？,受け子だけ逮捕させて逃げ切るはずが…アジトの場所まで特定されるとは…！
          after_quiz[1]: 受け子や出し子も、犯罪に加担した責任を問われる。これ以上、人を巻き込むわけにはいかない…！
        item:
          emoji: 💻
          label: 詐欺グループの暗号PC
          body: 架空請求先の名簿と海外送金指示が記録されたアジトのメイン端末。
          kind: chest
          need: tokyo-yaesu-n
          xp: 60
        quiz:
          question: 「簡単に稼げる」とSNS等で募集されるいわゆる『闇バイト』に応募し、特殊詐欺の受け子・出し子や強盗に加担した場合の法的責任について正しいのは？
          choices[3]: 指示に従っただけでも、詐欺・強盗などに加担すれば刑事責任を問われることがある,学生や未成年であれば注意だけで釈放され、前科もつかない,アルバイト代を返還すれば罪に問われることはない
          answer: 0
          hint: 犯罪の実行を担う行為については、指示役だけでなく実行役も刑事責任を問われることがあります。
          explain: 闇バイトは犯罪実行者の募集です。受け子・出し子などの役割でも、詐欺や強盗などに加担すれば厳しい刑罰の対象になり得ます。応募してしまったり、抜け出せなくなったりしたときは警察へ相談してください。
          xp: 30
        link:
          label: 📜 不審テキスト分析 (AttentionToJapaneseBeginners)
          href: "https://github.com/myon-bioinformatics/AttentionToJapaneseBeginners"
      - id: ginza-itchome
        label: 銀座一丁目
        lat: 35.6745
        lon: 139.7672
        category: station
        body: 銀座の北東にある駅です。消費者ホットラインや消費生活センターの案内が掲示されています。
        talk:
          speaker: 👩‍⚖️ 消費者被害救済アドバイザー
          contact: false
          lines[2]: 銀座一丁目の相談室です。マルチ商法や投資詐欺の手口も巧妙化しています。,おかしいと思ったら契約前に公的窓口（消費者ホットライン188）へ相談することが大切です！
      - id: kyobashi
        label: 京橋
        lat: 35.6768
        lon: 139.7702
        category: station
        body: 東京駅の南東、八重洲のむこうの駅です。サイバーセキュリティ調査班が拠点としています。
        talk:
          speaker: 💻 サイバー防犯ボランティア
          contact: false
          lines[2]: 京橋のオフィスからサイバーパトロールを行っています。,削除された詐欺グループの通信記録をフォレンジック復元しました！証拠として活用してください！
        item:
          emoji: 🔍
          label: デジタルフォレンジック証拠品
          body: 消去された通信記録と防犯カメラ映像を復元したサイバー捜査データ。
          kind: drop
          xp: 20
        link:
          label: 🎬 動画・GIF工房
          href: "https://myon-bioinformatics.github.io/tools/#motion"
      - id: nihombashi
        label: 日本橋
        lat: 35.682
        lon: 139.7743
        category: station
        body: 東京駅の東、八重洲のむこうの駅です。金融街の地下で巨額のマネーロンダリングが行われています。
        talk:
          speaker: 🏦 組織犯罪マネーロンダリング統括
          lines[2]: 日本橋の老舗問屋街の地下に、不正資金をマネーロンダリングする秘密拠点を築いた。,ヤミ金、裏金、談合、詐欺の全収益を架空名義口座と暗号資産で洗い流してやる！
          if_item: tokyo-shin-nihombashi
          has_lines[2]: バカな…！新日本橋の地下通路に隠した『🔑 地下金庫のマスターキー』を破られたというのか！？,世界中に分散送金した口座情報がすべて差し押さえられてしまう…！
          after_quiz[1]: 犯罪収益移転防止法とKYC（本人確認）の壁に阻まれ、資金洗浄ルート完全壊滅！成敗だ〜！
        item:
          emoji: 🏆
          label: 治安回復のマスター黄金宝箱
          body: 日本橋の地下資金庫を調査し、資金洗浄の証拠を保全した証。ほかの事件の達成状況は治安レポートで確認しよう。
          kind: chest
          need: tokyo-shin-nihombashi
          xp: 100
        quiz:
          question: 金融機関や暗号資産交換業者に「疑わしい取引の届出」や「取引時確認（本人確認・KYC）」を義務付けている日本の法律はどれ？
          choices[3]: 犯罪による収益の移転防止に関する法律（犯罪収益移転防止法）,道路交通法,著作権法
          answer: 0
          hint: マネー・ローンダリング（資金洗浄）やテロ資金供与を防ぐための国際基準（FATF）に対応した法律です。
          explain: 犯罪収益移転防止法により、金融機関・暗号資産交換業者・宅建業者等は厳格な本人確認（KYC）と疑わしい取引の行政への届出が義務付けられており、犯罪組織の資金遮断の要となっています。
          xp: 40
        link:
          label: 🔬 検証プローブ (BlueProbe)
          href: "https://github.com/myon-bioinformatics/BlueProbe"
      - id: mitsukoshimae
        label: 三越前
        lat: 35.6868
        lon: 139.7737
        category: station
        body: 日本橋の北にある駅です。老舗商店街が地域ぐるみで防犯ネットワークを構築しています。
        talk:
          speaker: 🏬 日本橋三越前商店街会長
          contact: false
          lines[2]: 地域の商店街防犯カメラを総動員して見守りを強化しています。,不審者の行動記録を録画テープにまとめました。治安維持に役立ててください！
        item:
          emoji: 📹
          label: 防犯カメラ録画テープ
          body: 闇バイトの出し子やヤミ金の取り立て屋の顔を鮮明に記録した商店街の監視データ。
          kind: drop
          xp: 20
      - id: shin-nihombashi
        label: 新日本橋
        lat: 35.6898
        lon: 139.7741
        category: station
        body: 三越前の北にある駅です。深い地下通路で組織犯罪の地下金庫の鍵が発見されました。
        talk:
          speaker: 🚇 地下道見守りパトロール員
          contact: false
          lines[2]: 新日本橋の地下通路を巡回中です。怪しい黒塗りの車から何かが落とされました。,これは日本橋の地下金庫につながる『🔑 地下金庫のマスターキー』です！最後の巨悪を成敗してください！
        item:
          emoji: 🔑
          label: 地下金庫のマスターキー
          body: 日本橋の地下に隠された組織犯罪の最終資金庫を開ける精密なキー。
          kind: drop
          xp: 30
      - id: kanda
        label: 神田
        lat: 35.6918
        lon: 139.7709
        category: station
        body: 東京駅の北、ひと駅となりです。雑居ビル街に違法金融「トイチ・ローン」が潜伏しています。
        talk:
          speaker: 💸 闇金融「トイチ・ローン」幹部
          lines[2]: へへっ、金に困ったらウチに来な！10日で1割（トイチ）なんて良心的だろ？,返せねえなら職場にも実家にも昼夜問わず取り立てに行ってやるよ！
          if_item: tokyo-hibiya
          has_lines[2]: な、なんだその領収書は…！出資法の上限を大きく超える利息の記録だと…！？,金庫の鍵を渡すから勘弁してくれ…！貸金業法違反で警察に突き出すのは待ってくれ〜！
          after_quiz[1]: 高金利と違法な取り立ての記録を押さえられた…観念するしかない…！
        item:
          emoji: 💰
          label: ヤミ金の裏金庫
          body: 被害者から巻き上げた違法利息の帳簿と現金が収められた金庫。解錠して被害金を保全しよう！
          kind: chest
          need: tokyo-hibiya
          xp: 60
        quiz:
          question: 業として金銭を貸し付ける際、出資法で刑事罰の基準となる上限金利（年利）は何%？
          choices[4]: 年20%,年100%,年50%,上限なし（契約自由）
          answer: 0
          hint: 民事上の上限は貸付額に応じて年15〜20%です。業としての貸付けで出資法の年20%を超える利息は、刑事罰の対象です。
          explain: 利息制限法の上限（貸付額に応じ年15〜20%）を超える部分は無効です。業としての貸付けで出資法の年20%を超える利息は刑事罰の対象です。年109.5%を超える利息を定めた貸金業者の貸付契約は、契約自体が無効になります。
          xp: 30
        link:
          label: 🛡️ 脆弱性DB (nvd_nist_known_vulns)
          href: "https://github.com/myon-bioinformatics/nvd_nist_known_vulns"
      - id: takebashi
        label: 竹橋
        lat: 35.6906
        lon: 139.7586
        category: station
        body: 大手町の北西にある駅です。官公庁に近く、公共工事の入札情報が集まります。
        talk:
          speaker: 🕵️ 公共調達の内部告発者
          contact: false
          lines[2]: 官庁街に近い竹橋から告発します。インフラ工事の入札が特定の談合グループに牛耳られています。,足元にある『📜 官製談合の暗号表』を回収し、大手町のカルテル元締めを摘発してください！
        item:
          emoji: 📜
          label: 官製談合の暗号表
          body: 発注側の予定価格を事前に漏洩させ、持ち回り落札を定めたカルテルの暗号表。
          kind: drop
          xp: 30
      - id: shimbashi
        label: 新橋
        lat: 35.6663
        lon: 139.7583
        category: station
        body: 有楽町の南、ふた駅となりです。烏森口やSL広場周辺をボランティアが見守っています。
        talk:
          speaker: 🏮 新橋SL広場のサラリーマン
          contact: false
          lines[2]: 仕事帰りに『審査なしで即日融資』という甘い言葉でヤミ金に誘われそうになったよ。,絶対に手を出してはダメだ。見守り隊が巡回してくれて心強いよ！
      - id: concourse
        label: ◀ 丸の内 | 八重洲 ▶
        lat: 35.68075
        lon: 139.76755
        category: sign
        body: 東京駅の、丸の内口と八重洲口のあいだです。防犯電光掲示板が注意を呼びかけています。
        sign: led
        talk:
          speaker: 🚨 防犯電光掲示板
          contact: false
          lines[2]: 【東京駅構内防犯警戒中】不審な電話や甘い融資話にご注意ください。,街頭の落とし物や証拠品を見つけたら、治安見守り隊へお届けください。
      - id: north-south
        label: ▲ 神田 | 有楽町 ▼
        lat: 35.6838
        lon: 139.7676
        category: sign
        body: 東京駅の北と南、となりの駅の方向です。治安警報電光掲示板が最新情報を流しています。
        sign: led
        talk:
          speaker: 🚨 治安情報電光掲示板
          contact: false
          lines[2]: 【警戒速報】神田方面でヤミ金、銀座方面で特殊詐欺アジトの潜伏情報あり。,証拠を確保し、🏆 治安レポート から成敗状況をご確認ください。
    meters: 32
    links[18]:
      - [2]: marunouchi-n,marunouchi-c
      - [2]: marunouchi-c,marunouchi-s
      - [2]: yaesu-n,yaesu-c
      - [2]: yaesu-c,yaesu-s
      - [2]: marunouchi-c,yaesu-c
      - [2]: otemachi,marunouchi-n
      - [2]: takebashi,otemachi
      - [2]: nijubashimae,marunouchi-s
      - [2]: yurakucho,marunouchi-s
      - [2]: hibiya,yurakucho
      - [2]: ginza,yurakucho
      - [2]: shimbashi,ginza
      - [2]: ginza-itchome,yaesu-s
      - [2]: kyobashi,yaesu-s
      - [2]: nihombashi,yaesu-c
      - [2]: mitsukoshimae,nihombashi
      - [2]: shin-nihombashi,mitsukoshimae
      - [2]: kanda,shin-nihombashi
    marks:
      exit: 🎫
      station: 🚉
    always_named[1]: exit
    actors[3]:
      - id: patrol-car
        emoji: 🚗
        label: 防犯パトロールカー
        body: 街頭を巡回し犯罪を未然に防ぐ青色回転灯パトロール車両。
        speed: 64
        talk:
          speaker: 🚗 青色防犯パトロールカー
          lines[2]: ウ〜〜！パラレル東京の街頭を巡回パトロール中！,見守り隊員、お疲れ様です！街の犯罪抑止のため、怪しい兆候を見つけたら成敗してください！
      - id: patrol-dog
        emoji: 🐕
        label: 見守り犬ポチ
        body: 違法マネーの怪しいにおいを嗅ぎ分ける頼もしい見守り犬。
        speed: 48
        talk:
          speaker: 🐕 見守り犬「ポチ」
          lines[2]: ワンワン！（神田や日本橋のほうから、違法マネーの怪しいにおいがするワン！）,クンクン…！落ちている証拠品を見つけたら、ぜんぶ拾ってバッグ 🎒 に集めるワン！
      - id: city-train
        emoji: 🚃
        label: 東京の電車
        body: 街の方角を車内放送で案内する電車。
        speed: 32
        talk:
          speaker: 🚃 車内放送
          lines[2]: 東京駅から北は神田、南は有楽町です。丸の内側と八重洲側は駅の案内板でご確認ください。,🏆 治安レポート を開くと、まだ成敗していない悪人や未回収の証拠への方位矢印が表示されます！
```

## 🚨 治安レポート

パラレル東京の学習の進み具合です。`floors` の街でだけ数えます。

```toon
education:
  floors[1]: tokyo
  title: 治安レポート
  ranks[6]: 🌱 見回り見習い,🚶 見守り開始,📋 パトロール隊員,🔍 治安捜査班員,⚖️ 不正摘発官,🛡️ パラレル東京治安防衛隊長
```

## 🏮 Seyakate Osaka

淀川の流れる大阪。`scatter` が街に影（事件の現場）を置きます。

```toon
floor:
  id: osaka
  label: Seyakate Osaka
  place:
    points[18]{id,label,lat,lon,category,body,sign}:
      shin-osaka,新大阪駅,34.7335,135.5003,terminus,新幹線が発着する大阪の北の玄関口です。,""
      osaka-umeda,大阪駅・梅田,34.7025,135.4959,terminus,巨大な地下街と百貨店が広がるキタの中心駅です。,""
      namba,なんば,34.6629,135.5022,terminus,道頓堀や千日前が広がるミナミの中心駅です。,""
      abeno,あべの橋,34.6458,135.5142,terminus,南大阪へ向かう列車が発着する南のターミナルです。,""
      kyobashi,京橋,34.6969,135.5342,terminus,下町の活気があふれる東の交通結節点です。,""
      nishikujo,西九条,34.6828,135.4667,terminus,ベイエリアへ線路が分岐する西の結節点です。,""
      nakatsu,中津,34.711,135.498,station,梅田のすぐ北に位置する下町の駅です。,""
      minamimorimachi,南森町,34.6985,135.5115,station,日本一長い商店街の入口に近い駅です。,""
      yodoyabashi,淀屋橋,34.692,135.502,station,大阪市役所と中之島へ続くビジネス街の駅です。,""
      honmachi,本町,34.682,135.5015,station,繊維街・船場商人の歴史が息づく商業の中心です。,""
      shinsaibashi,心斎橋,34.672,135.501,station,華やかなブティックやアーケードが連なる駅です。,""
      daikokucho,大国町,34.654,135.4985,station,木津卸売市場に近く庶民的な活気のある駅です。,""
      morinomiya,森ノ宮,34.6815,135.534,station,大きな公園と歴史的な城跡が広がる駅です。,""
      osakajo-koen,大阪城公園,34.6888,135.5335,station,緑豊かな本丸の堀と木々を望む駅です。,""
      tenmabashi,天満橋,34.6905,135.518,station,大川の舟運と水辺の景色が美しい駅です。,""
      tamatsukuri,玉造,34.6735,135.5325,station,古代の勾玉作りの歴史が伝わる駅です。,""
      dotonbori-sign,▶ Dotonbori,34.6687,135.5015,sign,道頓堀の看板と賑わいがすぐそこに見えます。,led
      semba-sign,Semba 商い ▼,34.685,135.503,sign,船場の商人と知恵が息づく街筋角です。,wood
    start: osaka-umeda
    meters: 220
    links[20]:
      - [2]: shin-osaka,nakatsu
      - [2]: nakatsu,osaka-umeda
      - [2]: osaka-umeda,yodoyabashi
      - [2]: osaka-umeda,minamimorimachi
      - [2]: osaka-umeda,nishikujo
      - [2]: yodoyabashi,honmachi
      - [2]: yodoyabashi,tenmabashi
      - [2]: honmachi,shinsaibashi
      - [2]: shinsaibashi,namba
      - [2]: namba,daikokucho
      - [2]: daikokucho,abeno
      - [2]: minamimorimachi,tenmabashi
      - [2]: tenmabashi,osakajo-koen
      - [2]: osakajo-koen,kyobashi
      - [2]: osakajo-koen,morinomiya
      - [2]: morinomiya,tamatsukuri
      - [2]: tamatsukuri,abeno
      - [2]: nishikujo,namba
      - [2]: kyobashi,minamimorimachi
      - [2]: honmachi,morinomiya
    rivers[1]:
      - line[6]:
          - [2]: 34.735,135.45
          - [2]: 34.73,135.47
          - [2]: 34.723,135.49
          - [2]: 34.717,135.51
          - [2]: 34.71,135.535
          - [2]: 34.7,135.56
        width: 2
    scatter:
      kind: shadow
      every: 8
      seed: 7
    marks:
      station: 🚉
      terminus: 🚆
```

## 🕵️ 大阪の探偵

西の名探偵の調査です。`nodes` が人・手がかり・現場で、`tactics` が推理の技です。

```toon
detective:
  floor: osaka
  seed: 20261127
  boss_cell[2]: 32,33
  hero:
    hp: 40
    stamina: 48
    wisdom: 8
    medals: 20
  composure: 2
  nodes[20]:
    - id: npc-heita
      kind: npc
      tx: 14
      ty: 18
      emoji: 🕵️‍♂️
      label: 熱血探偵ヘイタ
      greeting: 新人探偵はん、よう来たな！オオサカの街に怪しい影や暗号トリックがうごめいとるんや！
      lines[3]: 現場検証では体力⚡を消費して閃きロジックをぶつけるんや。息切れしたら街の喫茶店🍵でひと息入れや！,街角にはたこ焼き🐙やルーペ🔍、それに名探偵装備の宝箱🎁が落ちとる。見つけたら手帳に収めて身なりを固めるんや！,影の謎を解くと街に緑🌱が咲いて浪速手帳📋に記録される。すべての影を解き明かして、西の名探偵の座を掴むんやで！
    - id: npc-trail-dog
      kind: npc
      tx: 15
      ty: 18
      emoji: 🐕‍🦺
      label: 浪速の捜索犬
      greeting: 捜索犬が地面に鼻をつけ、西の喫茶店の方を向いた。
      lines[1]: ハーネスには浪速署の札。顔を上げ、すぐ北に立つ署長を振り返った。
    - id: npc-ayaka
      kind: npc
      tx: 15
      ty: 14
      emoji: 🧢
      label: 助手アヤカ
      greeting: ヘイタ先輩の助手をやってますアヤカです！右上のコンパス🧭を見れば、一番近い未解明の影の方向と距離が一発で分かりますよ！
      lines[2]: 聞き込みの記録には、誰がどこで見たことかを添えてくださいね。,現場へ急行するときは、コンパスボタンを直接クリック・タップすれば自動で一番近い影へ歩いて誘導してくれますよ！
    - id: npc-semba
      kind: npc
      tx: 17
      ty: 28
      emoji: 📰
      label: 船場情報屋センバ
      shop: true
      greeting: まいど！捜査ご苦労さんなこってす！現場解決で貯めた調査メダル🪙で、船場名物のおやつや捜査アイテム仕入れていきまへんか！
      lines[2]: ウチのアツアツたこ焼き🐙は特製で、捜査体力⚡と精神力がいっぺんにみなぎりまっせ！,奥の鑑識班から融通してもらった鑑識試験紙🧪も置いてまっせ。手強い暗号にぶつけてみなはれ！
    - id: npc-hakase
      kind: npc
      tx: 23
      ty: 22
      emoji: 🧤
      label: 科学捜査官ハカセ
      refill: true
      greeting: 科学捜査研究所へようこそ！鑑識結果を待つ間、ここの椅子で休んでいってくれ。
      lines[2]: 川沿いの足跡は雨で消えやすい。見つけたら手帳に場所と向きを控えておくんじゃ。,理路整然とした論理のメスを入れれば、どんな難解な暗号トリックも必ず綻びを見せるはずじゃよ！
    - id: npc-archivist
      kind: npc
      tx: 29
      ty: 27
      emoji: 🧩
      label: 暗号解読士
      quiz: true
      greeting: この紙片を見てくれ。「城東」と書いてある。署長が受けた目撃通報と突き合わせよう。
      lines[1]: 同じ場所の話なのに、違う地名が混じっている。どの供述か分かるか？
    - id: npc-chief
      kind: npc
      tx: 15
      ty: 17
      emoji: 👮
      label: 浪速署長
      greeting: 浪速署の署長や。城東から怪盗黒幕シャドウの目撃情報が入った。駅前の聞き込みはヘイタに任せてある。あんたは現場の痕跡と照らし合わせてくれるか。
      lines[2]: 黒幕シャドウに挑む前に、街角の宝箱から浪速の調査靴⚡や撥水トレンチコート🧥を揃えておくことをお勧めします。,さらに東の区画には3箇所以上の謎解きで封印が解ける黄金の名探偵ハット⛑️の宝箱が眠っているそうです！
    - id: stand-shin-osaka
      kind: stand
      tx: 16
      ty: 2
      emoji: 🍵
      label: 新大阪茶房
      greeting: 新大阪駅前の茶房スタンドや。淹れたての宇治茶でひと息ついていき。
    - id: stand-umeda
      kind: stand
      tx: 13
      ty: 17
      emoji: ☕
      label: 梅田の喫茶店
      greeting: 地下街の喫茶店や。奥の席で手帳を広げて、ひと息ついていき。
    - id: stand-semba
      kind: stand
      tx: 16
      ty: 27
      emoji: 🍵
      label: 船場茶房
      greeting: 船場商人の路地裏茶房や。捜査の合間に、ほうじ茶はいかが？
    - id: stand-namba
      kind: stand
      tx: 17
      ty: 37
      emoji: 🐙
      label: 難波茶房処
      greeting: 道頓堀近くの茶房処や。歩き疲れたら、ここで一服していき。
    - id: drop-takoyaki
      kind: drop
      tx: 15
      ty: 4
      emoji: 🐙
      label: アツアツたこ焼き
      desc: 出汁の効いた浪速名物たこ焼き。
      item_type: heal
      hp: 20
      stamina: 14
      exp: 8
      medals: 5
    - id: drop-loupe
      kind: drop
      tx: 14
      ty: 16
      emoji: 🔍
      label: 探偵ルーペ
      desc: 微細な痕跡も見逃さない精密ルーペ。
      usage: equipment
      item_type: logic
      logic: 5
      exp: 18
      medals: 15
    - id: drop-notebook
      kind: drop
      tx: 17
      ty: 29
      emoji: 📓
      label: 捜査手帳
      desc: 証言と矛盾を整理する黒革手帳。
      usage: equipment
      item_type: logic
      pokerface: 4
      hp: 14
      exp: 20
      medals: 18
    - id: drop-senbei
      kind: drop
      tx: 22
      ty: 24
      emoji: 🍘
      label: 船場せんべい
      desc: パリッと香ばしい伝統の醤油せんべい。
      item_type: heal
      hp: 24
      stamina: 16
      exp: 10
      medals: 6
    - id: drop-blacklight
      kind: drop
      tx: 28
      ty: 28
      emoji: 🧪
      label: 鑑識試験紙
      desc: 使い切りの試験紙。
      item_type: logic
      logic: 10
      exp: 12
      medals: 8
    - id: chest-shoes
      kind: chest
      tx: 15
      ty: 1
      emoji: 🎁
      label: 浪速の調査靴
      item_emoji: ⚡
      desc: 水辺の石畳でも足元がぶれず、痕跡を追いやすい調査靴。
      item_type: shoes
      logic: 6
      stamina: 20
      exp: 25
      medals: 20
    - id: chest-coat
      kind: chest
      tx: 13
      ty: 18
      emoji: 🎁
      label: 撥水トレンチコート
      item_emoji: 🧥
      desc: 水都の小雨を弾く仕立てのトレンチコート。
      item_type: coat
      pokerface: 5
      hp: 16
      exp: 22
      medals: 20
    - id: chest-canteen
      kind: chest
      tx: 24
      ty: 23
      emoji: 🎁
      label: 船場大容量水筒
      item_emoji: 🛢️
      desc: 保温性に優れた船場特製の大容量水筒。
      item_type: canteen
      stamina: 36
      exp: 22
      medals: 20
    - id: chest-hat
      kind: chest
      tx: 29
      ty: 31
      emoji: 🎁
      label: 黄金の名探偵ハット
      item_emoji: ⛑️
      desc: 東西の名探偵に受け継がれる栄誉のハット。
      item_type: hat
      logic: 8
      pokerface: 6
      hp: 15
      stamina: 25
      exp: 45
      medals: 50
      requires_clues: 3
  tactics[3]{id,emoji,label,stamina,kind,mult_pct,desc,heal_hp}:
    tac-standard,🔍,現場検証,4,inspect,100,慎重な痕跡調査。確実に影の矛盾を解明する。,""
    tac-burst,💡,閃きロジックバースト,8,logic_burst,180,蓄えたポーカーフェイスをすべて使い、その分だけかしこさを上乗せして推理する。,""
    tac-poker,🛡️,ポーカーフェイス,3,pokerface,60,影の揺さぶりを半減し、ポーカーフェイスを1蓄える。,6
  shop[3]{id,emoji,label,cost,item_type,hp,stamina,logic,pokerface,desc}:
    shop-takoyaki,🐙,アツアツたこ焼き,10,heal,20,14,0,0,出汁の効いたたこ焼き。
    shop-stamina,🍵,船場の補給茶,12,stamina,0,32,0,0,急速回復ドリンク。
    shop-light,🧪,高感度鑑識試験紙,18,logic,0,0,14,0,微量の痕跡を検出する使い切りの試験紙。
  quests[8]{id,title,desc,kind,count,reward_exp,reward_medals,target}:
    q-talk-heita,熱血探偵ヘイタへ着任挨拶,大阪駅前で熱血探偵ヘイタに話しかけてオオサカ調査の基本を教わる。,talk,1,15,10,npc-heita
    q-first-clue,初めての現場解決,オオサカの不審な影を1箇所解明して街に緑を咲かせる。,clue,1,25,15,""
    q-three-clues,街角の謎解きラッシュ,影を3箇所以上解明して黄金ハット宝箱の封印を解く。,clue,3,40,25,""
    q-find-drop,捜査どうぐの発見,路上に落ちているたこ焼きやルーペを拾って道具箱に収める。,drop,1,15,10,""
    q-open-chest,名探偵装備の獲得,街の宝箱を開けて調査靴やトレンチコートを装備する。,chest,1,25,20,""
    q-stand-refill,捜査の合間にひと休み,捜査の合間に茶房や研究所で休憩する。,refill,1,15,10,""
    q-solve-quiz,城東の目撃証言,暗号解読士の紙片と目撃通報を照合し、矛盾する供述を特定する。,quiz,1,20,15,""
    q-boss-shadow,怪盗黒幕シャドウ完全解決,"城東奥地の怪盗黒幕シャドウ(32, 33)のトリックを完全看破する！",boss_clue,1,80,60,""
  badges[7]{id,kind,count,emoji,label,desc}:
    b-first-clue,clue,1,🌱,初動解決,最初の影を解明し街に花を咲かせた
    b-clue-five,clue,5,🌷,名推理エキスパート,5箇所以上の影を解明した
    b-boss-down,boss_clue,1,🎩,黒幕撃破,最大規模の怪盗黒幕シャドウを看破した
    b-geared-up,chest,4,⛑️,一級探偵フル装備,宝箱からシューズ・コート・水筒・ハットを揃えた
    b-stand-master,refill,3,🍵,茶房マイスター,捜査の合間に3回以上休憩した
    b-testimony,quiz,1,📝,証言の裏取り,通報と供述の矛盾を突き止めた
    b-green-osaka,garden,8,🌳,緑化の名探偵,ガーデン緑化セルが8マス以上に達した
  quizzes[1]:
    - witness: npc-chief
      prompt: 現場の紙片には「城東」とある。署長の通報記録と食い違う供述は？
      choices[3]: 紙片には城東とある,目撃通報は梅田だった,署長が通報を受けた
      correct: 1
      explanation: 署長への通報と紙片はどちらも城東を指す。梅田だったという供述だけが一致しない。
```

## 🎡 Reverse London

名前が逆さまのロンドン。テムズ川（`rivers`）と、竜や敵の立つ冒険の地点があります。

```toon
floor:
  id: london
  label: Reverse London
  place:
    points[58]{id,label,lat,lon,category,body,flip,sign,item{emoji,label,body}}:
      kings-cross,キングス・クロス,51.5309,-0.1233,terminus,北へ向かう列車が出る大きな駅です。,"","","","",""
      st-pancras,セント・パンクラス,51.5322,-0.1269,terminus,海をわたる列車も出る、赤れんがの駅です。,"","","","",""
      euston,ユーストン,51.5282,-0.1337,terminus,北西へ向かう列車の駅です。,"","","","",""
      paddington,パディントン,51.5154,-0.1755,terminus,西へ向かう列車の駅です。,"","","","",""
      marylebone,マリルボーン,51.5225,-0.1631,terminus,こぢんまりとした北西の駅です。,"","","","",""
      liverpool-street,リバプール・ストリート,51.5178,-0.0823,terminus,東へ向かう列車の駅です。,"","","","",""
      fenchurch-street,フェンチャーチ・ストリート,51.5115,-0.0789,terminus,東の海辺へ向かう列車の駅です。,"","","","",""
      cannon-street,キャノン・ストリート,51.5113,-0.0904,terminus,川の北岸にある、南東へ向かう駅です。,"","","","",""
      london-bridge,ロンドン・ブリッジ,51.5052,-0.0864,terminus,川の南岸にある、南へ向かう駅です。,"","","","",""
      blackfriars,ブラックフライアーズ,51.512,-0.103,terminus,橋の上に駅がある、川をまたぐ駅です。,"","","","",""
      waterloo,ウォータールー,51.5031,-0.1132,terminus,川の南岸にある、いちばん大きな駅です。,"","","","",""
      charing-cross,チャリング・クロス,51.508,-0.1247,terminus,川の北岸にある、南東へ向かう駅です。,"","","","",""
      victoria,ヴィクトリア,51.4952,-0.1441,terminus,南へ向かう列車の駅です。,"","","","",""
      edgware-road,エッジウェア・ロード,51.5199,-0.1679,station,パディントンとマリルボーンの間の駅です。,"","","","",""
      baker-street,ベイカー・ストリート,51.5226,-0.1571,station,マリルボーンのとなりの駅です。,"","","","",""
      warren-street,ウォーレン・ストリート,51.5247,-0.1384,station,ユーストンのとなりの駅です。,"","","","",""
      angel,エンジェル,51.5322,-0.1058,station,キングス・クロスの東のとなりの駅です。,"","","","",""
      russell-square,ラッセル・スクエア,51.523,-0.1244,station,キングス・クロスの南のとなりの駅です。,"","","","",""
      farringdon,ファリンドン,51.5203,-0.1053,station,キングス・クロスの南東のとなりの駅です。,"","","","",""
      moorgate,ムーアゲート,51.5186,-0.0886,station,リバプール・ストリートの西のとなりの駅です。,"","","","",""
      aldgate,オールドゲート,51.5143,-0.0755,station,リバプール・ストリートの南東のとなりの駅です。,"","","","",""
      tower-hill,タワー・ヒル,51.5098,-0.0766,station,フェンチャーチ・ストリートのとなりの駅です。,"","","","",""
      bank,バンク,51.5133,-0.0886,station,キャノン・ストリートのとなりの駅です。,"","","","",""
      monument,モニュメント,51.5108,-0.0863,station,キャノン・ストリートの東のとなりの駅です。,"","","","",""
      borough,ボロー,51.5011,-0.0943,station,ロンドン・ブリッジの南西のとなりの駅です。,"","","","",""
      st-pauls,セント・ポールズ,51.5146,-0.0973,station,ブラックフライアーズの北東のとなりの駅です。,"","","","",""
      temple,テンプル,51.5111,-0.1141,station,ブラックフライアーズの西のとなりの駅です。,"","","","",""
      southwark,サザーク,51.504,-0.1052,station,川の南、ウォータールーの東のとなりの駅です。,"","","","",""
      lambeth-north,ランベス・ノース,51.4991,-0.1115,station,ウォータールーの南のとなりの駅です。,"","","","",""
      embankment,エンバンクメント,51.5074,-0.1223,station,チャリング・クロスのとなりの駅です。,"","","","",""
      westminster,ウェストミンスター,51.501,-0.1254,station,チャリング・クロスの南のとなりの駅です。,"","","","",""
      green-park,グリーン・パーク,51.5067,-0.1428,station,ヴィクトリアの北のとなりの駅です。,"","","","",""
      pimlico,ピムリコ,51.4893,-0.1334,station,ヴィクトリアの南東のとなりの駅です。,"","","","",""
      nogard,nogard,51.5024,-0.1118,sign,うしろから読んでみて。,🐉,wood,"","",""
      mind-the-gap,mind the gap,51.4958,-0.1445,sign,駅のホームでよく聞く言葉です。,"",led,"","",""
      platform,◀ 北 | 南 ▶,51.529,-0.127,sign,キングス・クロスとセント・パンクラスの前です。,"",led,"","",""
      rl-npc-arthur,霧の探偵アーサー,51.53153,-0.11806,npc,ロンドンの霧を調査している敏腕探偵。,"","","","",""
      rl-npc-cecil,学者セシル,51.52613,-0.08555,npc,ロンドンの守護龍の伝承に詳しい若き研究者。,"","","","",""
      rl-npc-belle,給仕ベラ,51.52343,-0.14841,npc,温かい紅茶とスコーンをふるまう喫茶の看板娘。,"","","","",""
      rl-npc-fountain,記憶の古泉,51.51534,-0.12456,npc,清らかな水が湧き出る古泉。触れると癒される。,"","","","",""
      rl-npc-merlin,時計師マーリン,51.50724,-0.10722,npc,リバースロンドンの時空歯車を管理する老人。,"","","","",""
      rl-drop-feather,風切りの銀羽,51.52613,-0.13323,item,リバースロンドンの夜風を切り裂く軽やかな銀の羽。,"","",🪶,風切りの銀羽,リバースロンドンの夜風を切り裂く軽やかな銀の羽。身軽になり素早さが高まる。
      rl-drop-tea,高級アールグレイ茶葉,51.52208,-0.15057,item,ベルモント産の極上茶葉。芳醇な香りで心身を落ち着かせる。,"","",🍃,高級アールグレイ茶葉,ベルモント産の極上茶葉。芳醇な香りで心身を落ち着かせる。竜の大好物。
      rl-drop-gear,歯車のかけら,51.52343,-0.08121,item,時空時計の精巧な真鍮歯車。ドラゴンの育成や機械の強化に役立つ。,"","",⚙️,歯車のかけら,時空時計の精巧な真鍮歯車。ドラゴンの育成や機械の強化に役立つ。
      rl-drop-scone,焼きたてスコーン,51.51938,-0.11373,item,英国伝統の香ばしい焼き菓子。竜の大好物。,"","",🥐,焼きたてスコーン,英国伝統の香ばしい焼き菓子。竜の絆を深める極上のおやつ。
      rl-drop-compass,星盤の羅針盤,51.5005,-0.12673,item,霧の向こうにある隠された駅や未知の空間を指す神秘のコンパス。,"","",🧭,星盤の羅針盤,霧の向こうにある隠された駅や未知の空間を指す神秘のコンパス。マップツールとも共鳴する。
      rl-chest-potion,霊薬の宝箱,51.52883,-0.1289,item,頑丈な真鍮の宝箱。中に秘薬が眠っている。,"","",🧪,女王の万能エリクサー,ロイヤル調合師が精製した秘薬。HPとMPを大きく回復する。
      rl-chest-monocle,名探偵の片眼鏡,51.52748,-0.09205,item,宝箱に眠る片眼鏡。異界共鳴で防御力と知性を高める。,"","",🧐,名探偵の片眼鏡,真実を見抜く単眼鏡。異界共鳴で防御力と知性を大幅に高める秘宝。
      rl-chest-boots,疾風のブーツ,51.52478,-0.14407,item,宝箱に眠る俊足の革靴。足取りを軽やかにする。,"","",👢,疾風のエルメスブーツ,履く者に風の加護を与える革靴。身軽さと耐久力を高める。
      rl-chest-lance,騎士の白銀槍,51.51129,-0.10289,item,旧時計塔の番兵が守る伝説の宝箱に眠る白銀の名槍。,"","",🔱,円卓の白銀聖槍,純白の輝きを放つ名槍。他の場所で装備するとATK+25という凄まじい力を発揮する！
      rl-dragon-pyth,ピタゴラス龍,51.52883,-0.1354,dragon,幾何学の理を司る緑の角龍。論理的な思考を好む。,"","","","",""
      rl-dragon-wing,ドラゴウィング,51.52478,-0.15491,dragon,流体力学の揚力を翼に受けて舞う蒼穹の飛龍。,"","","","",""
      rl-dragon-queryu,クエリ龍,51.52478,-0.08338,dragon,電脳潮流から生まれた知恵の水龍。検索と選別の知恵を司る。,"","","","",""
      rl-dragon-cachere,カシェール龍,51.50994,-0.10506,dragon,循環再利用の円環を背負う緋色の輪龍。,"","","","",""
      rl-dragon-dragoon,碧天守護竜ドラグーン,51.508,-0.0973,dragon,テムズにかかる橋の上を青い翼が旋回している。,"","","","",""
      rl-dragon-nogard,古龍ノガード,51.5032,-0.12023,dragon,ロンドンの地下深くに眠る伝説の始祖巨龍。,"","","","",""
      rl-enemy-fog-wolf,夜霧の群れ狼,51.52748,-0.13107,battle,夜霧に潜む凶暴な魔狼。幾何の光に弱い。,"","","","",""
      rl-enemy-clock-golem,時計塔の番兵,51.51264,-0.10072,battle,旧時計台の秘宝を守る機械の番兵。流体に弱い。,"","","","",""
    meters: 150
    links[28]:
      - [2]: paddington,edgware-road
      - [2]: marylebone,edgware-road
      - [2]: marylebone,baker-street
      - [2]: euston,warren-street
      - [2]: kings-cross,euston
      - [2]: kings-cross,st-pancras
      - [2]: kings-cross,russell-square
      - [2]: kings-cross,angel
      - [2]: farringdon,kings-cross
      - [2]: liverpool-street,moorgate
      - [2]: liverpool-street,aldgate
      - [2]: fenchurch-street,tower-hill
      - [2]: fenchurch-street,aldgate
      - [2]: cannon-street,bank
      - [2]: cannon-street,monument
      - [2]: london-bridge,borough
      - [2]: london-bridge,monument
      - [2]: blackfriars,temple
      - [2]: blackfriars,st-pauls
      - [2]: blackfriars,southwark
      - [2]: waterloo,lambeth-north
      - [2]: waterloo,southwark
      - [2]: waterloo,charing-cross
      - [2]: charing-cross,embankment
      - [2]: charing-cross,westminster
      - [2]: victoria,green-park
      - [2]: victoria,pimlico
      - [2]: moorgate,bank
    rivers[1]:
      - line[12]:
          - [2]: 51.4852,-0.1495
          - [2]: 51.4875,-0.127
          - [2]: 51.4945,-0.123
          - [2]: 51.5008,-0.1219
          - [2]: 51.5062,-0.1198
          - [2]: 51.5086,-0.1169
          - [2]: 51.5099,-0.1043
          - [2]: 51.5095,-0.0985
          - [2]: 51.5088,-0.0937
          - [2]: 51.5079,-0.0877
          - [2]: 51.5055,-0.0754
          - [2]: 51.504,-0.06
        width: 2
    marks:
      station: 🚉
      terminus: 🚆
      npc: 💬
      item: ✨
      dragon: 🐲
      battle: ⚔️
    actors[1]{id,emoji,label,body,speed}:
      owl,🦉,霧フクロウ,ロンドンの夜霧を静かに見守っている。,36
```

## 🐉 ロンドンの冒険: 竜・人・宝

RPG は `floors` の街（ロンドン）だけで遊びます。

```toon
rpg:
  floors[1]: london
  hero:
    gold: 0
  dragons:
    "london-rl-dragon-pyth":
      name: ピタゴラス龍
      emoji: 🐲
      title: 幾何と理の角龍
      repo: PythDRagoras
      desc: 三平方の定理と幾何学のアルゴリズムを司る深緑の角龍。論理的思考と精密な計算を好む。
      lore: 直角三角形の斜辺に宿る幾何学の力…汝のコードに揺るぎなき調和をもたらさん。
      bond_max: 30
      favorite_item: アールグレイ
      relic_label: ピタゴラスの三角錐
      relic_emoji: 📐
      relic_desc: 三平方の定理の叡智が凝縮された幾何学結晶。異界で最大MPと魔法攻撃を強化する。
      cross_effect:
        atk: 12
        mp: 15
        skill_label: 📐 幾何三角撃
        skill_emoji: 📐
        skill_mp: 5
        skill_mult_pct: 220
        skill_desc: 幾何学の理で敵を貫く(220%)
    "london-rl-dragon-wing":
      name: ドラゴウィング
      emoji: 🐲
      title: 蒼穹翔ける風翔龍
      repo: DRAgoWing
      desc: 流体力学と大気の揚力を翼に受けて舞う蒼天の飛龍。疾風を操り、高速の巡航を誇る。
      lore: 流れを制する者は空を制す。停滞を吹き飛ばし、光の如き速度で進むが良い。
      bond_max: 30
      favorite_item: 風切りの銀羽
      relic_label: ドラゴウィングの風翔翼
      relic_emoji: 🪽
      relic_desc: 蒼穹の疾風を宿す翼片。異界で奥義『ドラゴウィング嵐』を解き放つ！
      cross_effect:
        atk: 18
        hp: 25
        skill_label: 🪽 ドラゴウィング嵐
        skill_emoji: 🪽
        skill_mp: 6
        skill_mult_pct: 240
        skill_desc: 流体嵐の一撃(240%)
    "london-rl-dragon-queryu":
      name: クエリ龍
      emoji: 🐲
      title: 情報潮流の知恵水龍
      repo: QueRyu
      desc: 無数のデータキューと検索クエリが交錯する電脳潮流から生まれた瑠璃色の水龍。検索と選別の知恵を司る。
      lore: 混沌のデータより真実の解を瞬時に掬い上げる。汝の問いに常に最善の答えを。
      bond_max: 30
      favorite_item: 歯車のかけら
      relic_label: クエリの蒼深珠
      relic_emoji: 💎
      relic_desc: 検索と選別の思考速度を宿す宝珠。異界で知力とDEFを高める。
      cross_effect:
        def: 14
        mp: 20
        skill_label: 💎 高速クエリ波
        skill_emoji: 💎
        skill_mp: 6
        skill_mult_pct: 210
        skill_desc: 電脳潮流の知恵撃(210%)
    "london-rl-dragon-cachere":
      name: カシェール龍
      emoji: 🐲
      title: 輪廻と循環の緋輪龍
      repo: CaChereCyCle
      desc: キャッシュサイクルと循環再利用の円環を背負う深紅の龍。不要なものを再構成し、新たな生命を与える。
      lore: 終わりは始まり、始まりは終わり。無限に巡るサイクルの循環こそ不滅の証。
      bond_max: 30
      favorite_item: 焼きたてスコーン
      relic_label: カシェールの無限環
      relic_emoji: ♾️
      relic_desc: 循環再生を司る輪。異界で耐久力と再生能力を授ける。
      cross_effect:
        hp: 30
        def: 12
        skill_label: ♾️ キャッシュ再生
        skill_emoji: ♾️
        skill_mp: 5
        skill_mult_pct: 100
        skill_desc: 大回復とシールド展開
    "london-rl-dragon-dragoon":
      name: ドラグーン
      emoji: 🐉
      title: 碧天守護竜
      repo: myon-bioinformatics
      desc: テムズの川霧が晴れると、青い翼を橋の上に広げる守護竜。
      lore: 橋を渡る旅人の足音を聞き分け、顔なじみを見つけると翼を振る。
      bond_max: 30
      favorite_item: スコーン
      relic_label: 蒼天竜のメガストーン
      relic_emoji: 💎
      relic_desc: ドラグーンの魂が宿る蒼き宝珠。
      cross_effect:
        atk: 18
        def: 14
        hp: 40
        mp: 25
        skill_label: ドラグーンスカイバースト
        skill_emoji: 🐲
        skill_mp: 8
        skill_mult_pct: 220
        skill_desc: 蒼き守護竜の咆哮(220%)
    "london-rl-dragon-nogard":
      name: 古龍ノガード
      emoji: 🐉
      title: ロンドンの始祖守護龍
      repo: myon-bioinformatics
      desc: 逆さ文字『nogard』の看板に封印されていた最古の巨龍。悠久の時を超えてリバースロンドンを見守る。
      lore: 我の名を逆さより読み解き者よ…我が咆哮は時空を揺るがし、万象の道を拓く！
      bond_max: 30
      favorite_item: サツマイモ
      relic_label: 始祖龍ノガードの逆鱗
      relic_emoji: 👑
      relic_desc: 最古の守護龍ノガードの神聖なる逆鱗。異界で最大HP+40、ATK+20、究極奥義『リバース・ドラグーン』を解放する！
      cross_effect:
        atk: 20
        def: 15
        hp: 40
        mp: 25
        skill_label: 🐉 リバース・ドラグーン
        skill_emoji: 🐉
        skill_mp: 8
        skill_mult_pct: 320
        skill_desc: 始祖龍の神話的一撃(320%)
  npcs:
    "london-rl-npc-arthur":
      speaker: 探偵アーサー
      emoji: 🕵️
      greeting: ようこそ、リバースロンドンへ！霧深きこの街には、古代より守護龍が眠る伝承があるんだ。
      lines[3]: 街の駅や路地をよく観察してみてほしい。落ちている素材やおやつを龍にあげると、絆を深めることができるよ。,絆が深まりパートナーになると、龍から伝説の秘宝を授かる。その秘宝は、他の世界（村や空間）へ行っても絶大な力を発揮するそうだ！,南のウォータールー近くにある『nogard』という案内板…あれも実は龍の伝承と深い関わりがあるらしいね。
      on_contact: true
    "london-rl-npc-cecil":
      speaker: 学者セシル
      emoji: 📜
      greeting: やあ！私はリバースロンドンの歴史と、守護龍の伝承を研究しているセシルだ。
      lines[3]: 守護龍はそれぞれ違う場所に姿を見せる。,最初の一頭を見つけたら、別の駅にも足を延ばしてごらん。,二頭見つければ、君の観察記録もずいぶんにぎやかになるね。
    "london-rl-npc-belle":
      speaker: 給仕ベラ
      emoji: ☕
      greeting: いらっしゃいませ！霧の街のティールームへようこそ。温かい紅茶とスコーンはいかがですか？
      lines[3]: 旅の疲れを癒やす特製ブレンドティーをご用意しています。一口飲めば心も体もぽかぽかですよ！,龍たちはお茶やお菓子が大好きなんです。特にアールグレイの香りに惹かれて姿を現す龍もいるとか…,道具屋でお買い物もできますし、ここでゆっくり休憩していってくださいね！
      heal: true
      shop: true
    "london-rl-npc-fountain":
      speaker: 記憶の古泉
      emoji: ⛲
      greeting: （清らかな水が湧き出る大理石の泉だ。水面に澄んだ青空と古いロンドンの風景が映し出されている…）
      lines[2]: （水にそっと触れると、心洗われるような清涼感が全身を満たしていく…）,"（古い碑文に文字が刻まれている: 『歩みを止めず、世界を巡る者に風の加護あれ』）"
      heal: true
    "london-rl-npc-merlin":
      speaker: 時計師マーリン
      emoji: 🕰️
      greeting: カチ、コチ…おや、旅の若者か。わしは旧時計台の歯車と時空の歪みを調律しておるマーリンじゃ。
      lines[3]: 時空の歯車が乱れると、夜霧の狼や機械の番兵が暴れ出してしまうのじゃ。,もし戦いになるなら、敵の弱点を突くのじゃ！霧の狼は幾何学の光に弱く、機械のゴーレムは流体の水圧に弱いぞ。,宝箱の鍵が開かないときは、近くにいる番兵を倒すと封印が解けるはずじゃ。
  loot[9:]{kind,consumable,item_type,exp,gold,opened_mark,atk,def,hp,mp,requires_enemy}:
    "london-rl-drop-feather": drop,true,care,15,10,"","","","","",""
    "london-rl-drop-tea": drop,true,care,15,10,"","","","","",""
    "london-rl-drop-gear": drop,true,care,15,10,"","","","","",""
    "london-rl-drop-scone": drop,true,care,15,10,"","","","","",""
    "london-rl-drop-compass": drop,false,charm,25,20,"",4,4,"","",""
    "london-rl-chest-potion": chest,true,heal,30,35,📭,"","",30,15,""
    "london-rl-chest-monocle": chest,false,relic,40,50,📭,6,8,15,"",""
    "london-rl-chest-boots": chest,false,armor,30,30,📭,"",6,10,"",""
    "london-rl-chest-lance": chest,false,relic,50,60,📭,14,6,"","",london-rl-enemy-clock-golem
  enemies[2:]{name,emoji,level,atk,def,hp,exp,gold,weakness,on_contact,taunt,boss}:
    "london-rl-enemy-fog-wolf": 夜霧の群れ狼,🐺,3,11,3,36,42,45,幾何,true,冷たい夜霧の中から、青白い瞳の群れ狼が唸り声をあげた！,""
    "london-rl-enemy-clock-golem": 時計塔の番兵,🤖,5,14,6,58,85,110,流体,true,ギギギ…！ 時計塔の秘宝を守る機械の番兵が稼働した！,true
```

## 📜 ロンドンの冒険: クエスト・お店・技

`quizzes` は 🏫 Quiz School の黒板の単元名です。

```toon
rpg:
  quests[8]{id,title,desc,kind,count,reward_exp,reward_gold,target}:
    talk-arthur,名探偵のオリエンテーション,探偵アーサーに話を聞く,talk,1,20,30,london-rl-npc-arthur
    q-dragon-dragoon,蒼き守護竜との出会い,テムズの橋にいるドラグーンと心を通わせる,dragon,"",45,50,london-rl-dragon-dragoon
    care-dragon,龍とのふれあい,龍を1頭見つけてお世話する,care,1,30,40,""
    master-bond,心を通わせし者,いずれかの龍との絆を最大にする,bond,1,60,80,""
    all-dragons,すべての守護龍の発見,ロンドンの守護龍をすべて見つける,dragon,6,100,150,""
    collect-drops,ロンドンの落とし物拾い,道具を3つ拾う,drop,3,25,30,""
    defeat-clock,時計塔の番兵討伐,番兵を倒す,boss,1,80,120,london-rl-enemy-clock-golem
    cecil-quiz,守護龍の観察記録,異なる守護龍を2頭見つける,dragon,2,40,50,""
  badges[10]{id,emoji,label,desc}:
    first-talk,💬,はじめの挨拶,人に初めて話しかけた
    villager-friends,🤝,街の人気者,街の人々4人以上と話した
    item-finder,🌿,アイテム発見,落とし物か宝箱を手に入れた
    treasure-hunter,💎,トレジャーハンター,宝箱を3つ以上開けた
    first-win,⚔️,初勝利,バトルで初めて勝利した
    boss-slayer,🏆,番兵の突破者,時計塔の番兵を撃破した
    quiz-ace,🎓,守護龍の観察者,守護龍を2頭見つけた
    dragon-friend,🐣,龍の友愛,守護龍を初めてお世話した
    dragon-master,🐉,龍の盟友,すべての守護龍と心を通わせた
    shopper,🛒,賢い買い物客,道具屋でアイテムを購入した
  quizzes: ロンドンの研究室
  shop[3]{id,spot_id,emoji,label,cost,item_type,hp,mp,desc}:
    tea,london-rl-npc-belle,🫖,ベルモント・ロイヤルティー,18,care,24,8,心安らぐ英国紅茶。龍のおやつにも最適
    scone,london-rl-npc-belle,🥐,自家製焼きたてスコーン,22,care,28,10,外サクサク中ふわふわ。龍の絆を深める
    potion,london-rl-npc-belle,🧪,ロンドン薬草酒,25,heal,35,5,伝統的なハーブ酒。HPを35回復する
  skills[3]{id,emoji,label,mp,kind,mult_pct,power,desc}:
    flash-slice,⚡,電光フラッシュ,4,attack,160,0,素早い一閃で敵を突く(160%)
    fog-shield,🌫️,霧のベール,3,guard,120,0,夜霧で被ダメ半減＆反撃(120%)
    royal-cure,💚,ロイヤルキュア,5,heal,100,16,気品ある癒やしの光でHP回復
  synergy[6:]{emoji,label,def,atk,hp,mp,skill{emoji,label,mp,kind,power,mult_pct,desc}}:
    "overworld-spot-meadow-chest-sword": 🗡️,村の宝剣,4,10,"","","","","","","","",""
    "overworld-spot-meadow-chest-shield": 🛡️,英雄の盾,10,"",15,"","","","","","","",""
    "nagoya-spot-nagoya-chest-uniform": 🎽,青き魂の応援ユニフォーム,8,"",30,"",💙,ドラ魂の加護,4,guard,"",140,青き魂の誇りで身を守り被ダメ半減(140%)
    "nagoya-spot-nagoya-chest-bat": 🏏,黄金の金シャチバット,"",12,"","",⚡,金シャチフルスイング,6,"","",190,黄金の鯱の如く唸る豪快な一振り(190%)
    "nagoya-spot-nagoya-chest-mitt": 🧤,守護のキャッチャーミット,8,"",25,"","","","","","","",""
    "nagoya-spot-nagoya-chest-flag": 🚩,歓喜のビクトリーフラッグ,6,6,"",20,🎺,勝利のファンファーレ,8,heal,30,"",歓喜のファンファーレで味方を回復
```

## 🥖 Fake Paris

セーヌ川の流れるパリ。`scatter` が街に火を置きます。

```toon
floor:
  id: paris
  label: Fake Paris
  place:
    points[21]{id,label,lat,lon,category,body,sign}:
      gare-du-nord,パリ北駅,48.8809,2.3553,terminus,北へ向かう列車の大きな駅です。,""
      gare-de-lest,パリ東駅,48.8768,2.3592,terminus,東へ向かう列車の駅です。,""
      saint-lazare,サン・ラザール駅,48.8763,2.3258,terminus,西へ向かう列車の駅です。,""
      gare-de-lyon,リヨン駅,48.8443,2.3736,terminus,南東へ向かう列車の駅です。,""
      austerlitz,オステルリッツ駅,48.8421,2.3652,terminus,川の南岸にある、南西へ向かう駅です。,""
      montparnasse,モンパルナス駅,48.8412,2.3203,terminus,川の南にある、西へ向かう駅です。,""
      poissonniere,ポワソニエール,48.8772,2.3492,station,北駅の西のとなりの駅です。,""
      barbes,バルベス・ロシュシュアール,48.8838,2.3498,station,北駅の北西のとなりの駅です。,""
      chateau-deau,シャトー・ドー,48.8737,2.3552,station,東駅の南のとなりの駅です。,""
      louis-blanc,ルイ・ブラン,48.8812,2.3649,station,東駅の北東のとなりの駅です。,""
      havre-caumartin,アーヴル・コーマルタン,48.8737,2.3282,station,サン・ラザール駅の南のとなりの駅です。,""
      europe,ヨーロッパ,48.8788,2.3225,station,サン・ラザール駅の北西のとなりの駅です。,""
      bastille,バスティーユ,48.8531,2.3692,station,リヨン駅の北西のとなりの駅です。,""
      quai-de-la-rapee,ケ・ド・ラ・ラペ,48.8465,2.366,station,リヨン駅とオステルリッツ駅のあいだの駅です。,""
      saint-marcel,サン・マルセル,48.8383,2.3603,station,オステルリッツ駅の南のとなりの駅です。,""
      jussieu,ジュシュー,48.8463,2.3548,station,オステルリッツ駅の北西のとなりの駅です。,""
      edgar-quinet,エドガー・キネ,48.8409,2.3252,station,モンパルナス駅の東のとなりの駅です。,""
      vavin,ヴァヴァン,48.8421,2.3282,station,モンパルナス駅の北東のとなりの駅です。,""
      falguiere,ファルギエール,48.8444,2.3098,station,モンパルナス駅の西のとなりの駅です。,""
      to-lyon,▶ Lyon,48.8449,2.3728,sign,リヨン駅から、リヨンへ向かう列車が出ます。,led
      rive-gauche,rive gauche ▼,48.853,2.344,sign,川の南がわ、左岸という意味です。,wood
    meters: 150
    links[15]:
      - [2]: gare-du-nord,poissonniere
      - [2]: gare-du-nord,barbes
      - [2]: gare-de-lest,chateau-deau
      - [2]: gare-de-lest,louis-blanc
      - [2]: gare-du-nord,gare-de-lest
      - [2]: saint-lazare,havre-caumartin
      - [2]: saint-lazare,europe
      - [2]: gare-de-lyon,bastille
      - [2]: gare-de-lyon,quai-de-la-rapee
      - [2]: quai-de-la-rapee,austerlitz
      - [2]: austerlitz,saint-marcel
      - [2]: austerlitz,jussieu
      - [2]: montparnasse,edgar-quinet
      - [2]: montparnasse,vavin
      - [2]: montparnasse,falguiere
    rivers[1]:
      - line[15]:
          - [2]: 48.833,2.38
          - [2]: 48.8372,2.3737
          - [2]: 48.845,2.3668
          - [2]: 48.8506,2.3622
          - [2]: 48.8545,2.354
          - [2]: 48.856,2.349
          - [2]: 48.8573,2.3413
          - [2]: 48.8585,2.3377
          - [2]: 48.8609,2.3306
          - [2]: 48.8637,2.3203
          - [2]: 48.864,2.3135
          - [2]: 48.8638,2.3012
          - [2]: 48.8613,2.2935
          - [2]: 48.855,2.2877
          - [2]: 48.848,2.276
        width: 1
    scatter:
      kind: fire
      every: 8
      seed: 5
    marks:
      station: 🚉
      terminus: 🚆
```

## 🚒 パリの消火

消防ヒーローの活動です。`nodes` が人・給水栓・落とし物・宝箱・火で、`tx`/`ty` がマスです。

```toon
rescue:
  floor: paris
  seed: 20261127
  boss_cell[2]: 21,31
  hero:
    hp: 40
    medals: 20
  kit:
    water: 48
    power: 8
    shield: 2
  nodes[19]:
    - id: npc-captain
      kind: npc
      tx: 24
      ty: 5
      emoji: 👩‍🚒
      label: マルゴ隊長
      greeting: よくぞ来てくれた新人レスキュー！フェイクパリの街で火災が発生している。街角の小火からセーヌ川の向こうまで、消火活動をお願いするよ！
      lines[3]: 消防活動では水タンクの水💧を消費して放水する。水が切れたら街の給水栓🚰やセーヌ水路で補給しよう。,街角には消火カプセル🧯や美味しいパン🥐、そして消防装備の宝箱🎁が眠っている。見つけたら回収して装備を整えよう！,火を消すと街に緑🌱が戻り、手帳📋に記録される。全25箇所の火災を鎮圧し、フェイクパリの英雄を目指すのだ！
    - id: npc-dispatcher
      kind: npc
      tx: 28
      ty: 7
      emoji: 📡
      label: 通信士エミール
      greeting: 司令室からの情報電波をキャッチしています！右上のコンパス🧭を見れば、最も近い火災への方向と距離が一目で分かりますよ。
      lines[2]: この情報通信ネットワークは、会話を短く圧縮して送る高速通信プロトコル設計を応用しているんです。,火災現場へ急行するときは、コンパスボタンを直接クリック・タップするだけでも自動誘導してくれます！
    - id: npc-baker
      kind: npc
      tx: 12
      ty: 7
      emoji: 🥐
      label: パン職人コレット
      shop: true
      greeting: いらっしゃい！消防活動ご苦労さま！消火活動で手に入れたレスキューメダル🪙で、焼きたてパンや冷却アイテムを補給していってね！
      lines[2]: うちのクロワッサン🥐はバターたっぷりで、スタミナと水路圧力が一気に回復するのよ！,奥の実験室で分けてもらった瞬間冷却弾🧊も置いてあるわ。手強い炎に使ってみて！
    - id: npc-engineer
      kind: npc
      tx: 27
      ty: 24
      emoji: 🧑‍🔧
      label: 水路技師クロード
      refill: true
      greeting: セーヌ川の水路管理はお任せあれ！装備の点検と高圧水タンクの満タン給水💧を今すぐ行おう！
      lines[2]: セーヌ川の流体シミュレーションには、水の流れを計算して描くアルゴリズムを取り入れているんだ。,水力圧力を最大まで上げれば、大火災の激しい炎も一気に冷却できるはずだ！
    - id: npc-archivist
      kind: npc
      tx: 21
      ty: 29
      emoji: 📚
      label: 記録官ルネ
      greeting: 私は記録官ルネ。消防隊の出動記録をつけている。タンクの残量は確かめた？
      lines[1]: 火勢が強い現場に向かう前に、消火栓で水を補給しておくといいよ。
    - id: npc-conductor
      kind: npc
      tx: 5
      ty: 33
      emoji: 🧑‍✈️
      label: 駅長ベルナール
      greeting: モンパルナス方面の警備を担当しているベルナールだ。左岸の奥地に最大級の大火災インフェルノ🌋が発生しているとの報告がある！
      lines[2]: 大火災に挑む前に、街角の宝箱から耐熱スーツ🦺やセーヌ大容量タンク𛠢を手に入れておくと安全だ。,さらに東の区画には3箇所以上の消火で封印が解ける黄金の消防ヘルメット⛑️の宝箱があるらしい！
    - id: hydrant-nord
      kind: hydrant
      tx: 22
      ty: 5
      emoji: 🚰
      label: 北駅給水栓
      greeting: 北駅前の高圧消火栓だ。タンクの水路弁を開いて満タンまで急速補給した！
    - id: hydrant-ouest
      kind: hydrant
      tx: 12
      ty: 9
      emoji: 🚰
      label: 西区給水栓
      greeting: サン・ラザール西区の消火栓だ。清涼な水でタンクを満タンまで補給した！
    - id: hydrant-seine
      kind: hydrant
      tx: 28
      ty: 30
      emoji: 🚰
      label: セーヌ給水ポンプ
      greeting: セーヌ川の直接吸水ポンプだ。豊かな水流でタンクと活力を満タンまで補給した！
    - id: hydrant-sud
      kind: hydrant
      tx: 15
      ty: 33
      emoji: 🚰
      label: 左岸給水栓
      greeting: 左岸南部の消火栓だ。長距離遠征に備えて水タンクを満タンまで補給した！
    - id: drop-capsule
      kind: drop
      tx: 24
      ty: 6
      emoji: 🧯
      label: 消火カプセル
      desc: 携帯用の高圧水カプセル。水タンクを28回復する。
      item_type: water
      water: 28
      exp: 8
      medals: 5
    - id: drop-croissant
      kind: drop
      tx: 16
      ty: 6
      emoji: 🥐
      label: 焼きたてクロワッサン
      desc: 香ばしいクロワッサン。HPを20、水タンクを12回復する。
      item_type: heal
      hp: 20
      water: 12
      exp: 8
      medals: 5
    - id: drop-cryo
      kind: drop
      tx: 30
      ty: 9
      emoji: 🧊
      label: 瞬間冷却ジェル弾
      desc: 急速冷凍ジェル。消火活動で炎に大ダメージを与える。
      item_type: bomb
      power: 28
      exp: 12
      medals: 8
    - id: drop-baguette
      kind: drop
      tx: 25
      ty: 29
      emoji: 🥖
      label: パリジャン・バゲット
      desc: パリ伝統の堅焼きバゲット。HPを24、水タンクを16回復する。
      item_type: heal
      hp: 24
      water: 16
      exp: 10
      medals: 6
    - id: drop-thermal
      kind: drop
      tx: 13
      ty: 31
      emoji: 🌡️
      label: サーマル冷却アンプル
      desc: 医療用サーマルアンプル。HPを10、水タンクを36回復する。
      item_type: water
      hp: 10
      water: 36
      exp: 10
      medals: 8
    - id: chest-nozzle
      kind: chest
      tx: 23
      ty: 2
      emoji: 🎁
      label: 流体ターボノズル
      opened_emoji: 📭
      item_emoji: 🚿
      desc: 放水水流を加速する特製ノズル。放水威力+5。
      item_type: nozzle
      power: 5
      exp: 18
      medals: 15
    - id: chest-suit
      kind: chest
      tx: 6
      ty: 8
      emoji: 🎁
      label: 耐熱ヒーロースーツ
      opened_emoji: 📭
      item_emoji: 🦺
      desc: 高熱を反射するアラミド繊維スーツ。耐熱シールド+4、最大HP+14。
      item_type: suit
      shield: 4
      hp: 14
      exp: 20
      medals: 18
    - id: chest-tank
      kind: chest
      tx: 32
      ty: 24
      emoji: 🎁
      label: セーヌ大容量タンク
      opened_emoji: 📭
      item_emoji: 🛢️
      desc: 大容量の加圧水タンク。最大水容量+32。
      item_type: tank
      water: 32
      exp: 22
      medals: 20
    - id: chest-helm
      kind: chest
      tx: 25
      ty: 33
      emoji: 🎁
      label: 黄金の消防ヘルメット
      opened_emoji: 📭
      item_emoji: ⛑️
      desc: 名誉消防士の黄金ヘルメット。威力+6、シールド+4、HP+12、水+20。
      item_type: helm
      power: 6
      shield: 4
      hp: 12
      water: 20
      exp: 45
      medals: 50
      requires_fires: 3
  jets[3]{id,emoji,label,water,kind,mult_pct,desc,heal_hp}:
    jet-standard,🚿,放水ジェット,4,splash,100,標準的な集中放水。確実に炎を冷却する。,""
    jet-burst,🌊,高圧スプラッシュ,8,splash,180,セーヌ水流を高圧噴射。大威力の水流で急冷却する。,""
    jet-mist,❄️,冷却ミストバリア,3,guard,60,微細ミストを周囲に展開。炎の熱波を半減しつつ自己冷却する。,6
  shop[3]{id,emoji,label,cost,item_type,hp,water,power,desc}:
    shop-croissant,🥐,焼きたてクロワッサン,10,heal,22,14,0,"香ばしいクロワッサン。HP+22, 水+14。"
    shop-water,🧯,高圧消火ボンベ,12,water,0,32,0,加圧消火ボンベ。水タンク+32。
    shop-cryo,🧊,液体窒素クール弾,18,bomb,0,0,30,瞬時に大熱を奪う冷却弾。炎に30ダメージ。
  quests[8]{id,title,desc,kind,count,reward_exp,reward_medals,target}:
    q-talk-captain,マルゴ隊長へ着任報告,"マルゴ隊長(24, 5)に話しかけて消火任務の説明を受ける。",talk,1,15,10,npc-captain
    q-first-fire,初めての消火活動,フェイクパリの火災を1箇所鎮火する。村で手に入る癒しの水で消しても達成。,fire,1,25,15,""
    q-three-fires,街角の火災鎮圧,火災を3箇所以上消火してヘルメット宝箱の封印を解く。,fire,3,40,25,""
    q-find-drop,消火道具の拾得,路上に落ちている消火カプセルやパンを拾って道具箱に入れる。,drop,1,15,10,""
    q-open-chest,消防装備の獲得,街の宝箱を開けて放水ノズルや耐熱スーツを装備する。,chest,1,25,20,""
    q-hydrant-refill,消火栓で急速補給,街の給水栓やセーヌ水路で水タンクを満タンにする。,refill,1,15,10,""
    q-solve-quiz,巡回隊の補給,消火で水を使ったあと、消火栓か給水所でタンクを補充する。,replenish,1,20,15,""
    q-boss-inferno,大火災インフェルノ鎮火,"左岸奥地の大火災インフェルノ(21, 31)を完全鎮圧する！",boss_fire,1,80,60,""
  badges[7]{id,kind,count,emoji,label,desc}:
    b-first-fire,fire,1,🌱,初動消火,最初の火災を消火し街に花を咲かせた
    b-fire-five,fire,5,🌷,消火エキスパート,5箇所以上の火災を消火した
    b-boss-down,boss_fire,1,🌋,インフェルノ制覇,最大規模の大火災インフェルノを鎮圧した
    b-geared-up,chest,4,⛑️,フル装備ヒーロー,宝箱からノズル・スーツ・タンク・ヘルメットを揃えた
    b-hydrant-master,refill,3,🚰,水脈マイスター,消火栓やセーヌ川で3回以上給水した
    b-long-watch,fire,10,🚒,街の消防隊,10箇所の火災を鎮火した
    b-green-paris,garden,8,🌳,緑化のグラン・エロー,ガーデン緑化セルが8マス以上に達した
```
