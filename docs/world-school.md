# 🏫 Quiz School

5つのエリアを歩いて、話しかけ、落ちているどうぐを拾い、宝箱のクイズに答える学校です。この原稿が 🪐 仮想・拡張エリアの Quiz School そのものです。最初の TOON がワールド全体（名前・🛗 の順・ツール・時間割）、`##` ごとの TOON が1フロア（床・家具・話しかける相手・宝箱）です。フロアを足すときは `##` を1つ足し、`education.floors` に id を加えます。

```toon
world:
  id: school
  title: Quiz School
  zoom_max: 4
  education:
    floors[5]: classroom,yard,lab,library,computer-lab
  avatars[18]: 🙂,😎,🤓,🐱,🐶,🐰,🦊,🐼,🐸,🦄,🐙,🌸,⭐,🍎,⚽,🚀,先生,A
  tools:
    "🗺️":
      label: 見どころ
      label_en: Highlights
      spots[5]: classroom-board,flowers,lab-scientist,lib-owl,comp-guide
    "🏫":
      label: Quiz School
      label_en: Quiz School
      body: 教室・校庭・理科室・図書室・情報実習室の5エリアがあります。歩くと会話が始まり、落ちているどうぐや宝箱のクイズで学びながら集められます（フッターの🛗で移動）。
    "🧰":
      label: 関連ツール
      label_en: Portfolio Tools
      links[4]{label,href}:
        💬 横断チャット,"https://myon-bioinformatics.github.io/tools/#chat"
        🗺️ 地図URL・ピン留め,"https://myon-bioinformatics.github.io/tools/#maps"
        🎬 動画・GIF工房,"https://myon-bioinformatics.github.io/tools/#motion"
        🏠 Tools 一覧,"https://myon-bioinformatics.github.io/tools/"
  board:
    title: Quiz School
    items[6]:
      - text: 朝の会
        at: "08:40"
      - text: 1時間目
        at: "09:00"
      - text: 給食
        at: "12:20"
      - text: 下校
        at: "15:30"
      - text: 今日の授業
        gauge:
          from: "09:00"
          to: "15:30"
      - text: 歩いて話しかけ、落ちているどうぐ＆宝箱クイズを集めよう！
```

## 教室

スタート地点。黒板・先生・クラスメイトの話を聞き、観察メモと理科室の鍵を拾います。宝箱は標準ライブラリのクイズ。

```toon
floor:
  id: classroom
  label: 教室
  classroom:
  spots[7]:
    - id: classroom-board
      label: 黒板
      category: lesson
      mark: 📋
      x: 192
      y: 16
      body: 今日の連絡と探検目標が書かれています。5つのエリアを巡って、落ちているどうぐと宝箱の知識を集めよう！
      talk:
        speaker: 📋 黒板
        lines[2]:
          - 【今日のめあて】歩いて話しかけ、落ちているどうぐを拾い、宝箱のクイズに挑戦しよう！
          - フッターの 🛗 から 🌿 校庭・🔬 理科室・📚 図書室・💻 情報実習室 へ移動できるよ。
    - id: classroom-teacher
      label: 先生の机
      category: npc
      mark: 👩‍🏫
      x: 192
      y: 112
      body: 担任の先生の席。学園探検のヒントを教えてくれます。
      talk:
        speaker: 👩‍🏫 担任の先生
        lines[2]:
          - おはよう！Quiz Schoolへようこそ。実験と観察で学ぶ仮想の学校だよ。
          - まずは教室の右後ろで『📝 観察メモ』、左前で『🔑 理科室の鍵』を拾ってみよう！
        if_item: classroom-note
        has_lines[2]:
          - おっ、『📝 観察メモ』を拾えたね！事実をそのまま記録するのが研究の第一歩だよ。
          - 右前の宝箱クイズに挑戦したら、🛗 から 🌿 校庭 や 🔬 理科室 も探検してみて！
    - id: classroom-door
      label: 出入口
      category: guide
      x: 192
      y: 432
      body: 廊下や特別教室へつながる出入口です。画面下の 🛗 プルダウンからフロアを移動できます。
    - id: classroom-mate
      label: クラスメイト
      category: npc
      mark: 🧑‍🎓
      x: 48
      y: 368
      body: ノートを広げているクラスメイト。学園のヒミツを知っています。
      talk:
        speaker: 🧑‍🎓 クラスメイト
        lines[2]:
          - ねえ知ってる？この学校は外部サーバーなしで、1枚の静的HTMLだけで動いてるんだって！
          - 左前の通路に『🔑 理科室の鍵』が落ちてたよ。理科室の鍵付き宝箱に使えるらしい！
        if_item: classroom-key
        has_lines[1]:
          - あ、その『🔑 理科室の鍵』！さっそく 🛗 で 🔬 理科室 に行って、鍵付きの宝箱をあけてみよう！
    - id: classroom-note
      label: 観察メモ
      category: drop
      mark: ✨
      x: 336
      y: 432
      body: 後ろの棚のそばに落ちていた観察メモ。「まず観測し、あとから解釈する」と書かれています。
      item:
        emoji: 📝
        label: 観察メモ
        body: 気づいたことをそのまま記録するメモ（BlueProbe / DRAgoWing の基本姿勢）。
        kind: drop
        xp: 15
      link:
        label: 🔍 BlueProbe (GitHub)
        href: "https://github.com/myon-bioinformatics/BlueProbe"
    - id: classroom-key
      label: 理科室の鍵
      category: drop
      mark: 🔑
      x: 48
      y: 112
      body: 教壇の左側に落ちていた金属の鍵。「🔬 理科室 流体実験箱」のタグがついています。
      item:
        emoji: 🔑
        label: 理科室の鍵
        body: 理科室の鍵付き宝箱をあけるための鍵。
        kind: drop
        xp: 15
    - id: classroom-chest
      label: オリエンテーション宝箱
      category: chest
      mark: 🎁
      x: 336
      y: 80
      body: 教室のすみにある知識の宝箱。クイズに正解すると『🧭 探検コンパス』が手に入ります！
      talk:
        speaker: 🎁 オリエンテーション宝箱
        lines[1]:
          - 『標準ライブラリ中心・再現可能な検証』のクイズに答えて宝箱をあけよう！
        after_quiz[1]:
          - 宝箱はあいている！『🧭 探検コンパス』は 💻 情報実習室 の最終宝箱にも役立つよ。
      quiz:
        question: Pythonの標準ライブラリだけで道具を作る大きな利点はどれ？
        choices[3]:
          - 追加インストールなしで動く環境が多く、再現しやすい
          - 必ずC言語より100倍速く動く
          - インターネット接続が常に必須になる
        answer: 0
        hint: 依存パッケージが少ないほど、別のPCやCIでも同じように動かしやすくなります。
        explain: 標準ライブラリ中心なら依存の衝突や取得失敗が減り、CIや閉域環境でも確実に再現できます（PySaiyanWeBoo / xprobe / yourself / cli_args）。
        xp: 25
      item:
        emoji: 🧭
        label: 探検コンパス
        body: 学園のすべての教室とポートフォリオの道具を指し示すコンパス。
        kind: chest
        xp: 20
      link:
        label: 🧰 ポートフォリオの Tools 一覧へ
        href: "https://myon-bioinformatics.github.io/tools/"
```

## 校庭

屋外のエリア。鉄棒と花だんで運動と分類を観察し、こども・いぬ・とりが歩き回ります。宝箱はデータ分析のクイズ。

```toon
floor:
  id: yard
  label: 校庭
  width: 640
  height: 448
  player:
    emoji: 🙂
    x: 320
    y: 320
    speed: 96
  spots[4]:
    - id: bar
      label: 鉄棒
      category: lesson
      mark: 🤸
      x: 160
      y: 128
      body: ここで体を動かします。振り子のように回る動きは、エネルギー保存や運動の観察にもつながります。
      talk:
        speaker: 🤸 鉄棒
        lines[2]:
          - 鉄棒の近くで『⏱️ ストップウォッチ』が光っているよ！
          - スポーツの動きを正確に測ると、データ分析のタネが見つかるんだ。
    - id: flowers
      label: 花だん
      category: lesson
      mark: 🌼
      x: 480
      y: 96
      body: 季節の花が咲いています。サツマイモの仲間（ヒルガオ科）や植物の分類を観察できます。
      talk:
        speaker: 🌼 花だん
        lines[2]:
          - 花びらの数や葉の形を見比べてみよう！
          - 共通点（属）とちがい（種差）で分けると、分類とオントロジー（TaxOntOy）がよくわかるよ。
    - id: yard-stopwatch
      label: ストップウォッチ
      category: drop
      mark: ⏱️
      x: 128
      y: 224
      body: 校庭のすみで光っていたストップウォッチ。試合や実験の記録を残せます。
      item:
        emoji: ⏱️
        label: ストップウォッチ
        body: 時間や試行回数を記録する計測器（SakAnalytics / QueRyu）。
        kind: drop
        xp: 15
    - id: yard-chest
      label: データ観察の宝箱
      category: chest
      mark: 🎁
      x: 512
      y: 320
      body: 校庭のベンチわきにある宝箱。野球データ分析フレームワーク Aoi からの出題です！
      talk:
        speaker: 🎁 データ観察の宝箱
        lines[1]:
          - 仮説をたしかめる科学的な考え方についてのクイズだよ！
        after_quiz[1]:
          - ナイス観察！『⚾ 観測スコアブック』を手に入れたよ。
      quiz:
        question: データ分析で『ある仮説が本当に正しいか』を確かめるのに特に大切なのはどれ？
        choices[3]:
          - 当てはまらない反例や境界条件がないかも検証する
          - 都合の良い1試合だけを選んで結論にする
          - 元データの記録を残さずに上書きする
        answer: 0
        hint: PythDRagoras のテーマは『命題・先例・反論』です。
        explain: 良い問いを見つけるには、都合の良い例だけでなく反例や感度分析で仮説の限界を確かめることが大切です（Aoi / PythDRagoras / SakAnalytics）。
        xp: 25
      item:
        emoji: ⚾
        label: 観測スコアブック
        body: 事実と仮説を分けて記録するスコアブック（Aoi プロジェクト）。
        kind: chest
        xp: 20
      link:
        label: ⚾ Aoi (GitHub)
        href: "https://github.com/myon-bioinformatics/Aoi"
  actors[3]:
    - id: kid
      emoji: 🧒
      label: こども
      body: 走り回っています。校庭のおとしものの場所を知っています。
      speed: 48
      talk:
        speaker: 🧒 こども
        lines[2]:
          - わーい！校庭でかけっこしてるんだ！
          - 鉄棒の近くでピカピカ光る『⏱️ ストップウォッチ』を見つけたよ！
        if_item: yard-stopwatch
        has_lines[1]:
          - あ！『⏱️ ストップウォッチ』拾ってくれたんだ！右下の『🎁 データ観察の宝箱』にも挑戦してみて！
    - id: dog
      emoji: 🐩
      label: 校庭のプードル
      body: 鉄棒のそばで振り返る。鼻先が向いた右手の花だんには、季節の花が咲いている。
      speed: 64
      talk:
        speaker: 🐕 いぬ
        lines[2]:
          - ワンワン！（いっしょに歩こう！）
          - クンクン…花だんのほうからいいにおいがするワン！
    - id: bird
      emoji: 🐦
      label: とり
      body: 校庭の上をゆっくり見渡しています。
      speed: 32
      talk:
        speaker: 🐦 とり
        lines[2]:
          - チュン！空から見ると、教室・理科室・図書室・情報実習室が全部つながって見えるよ。
          - 右上の 🏆 学習手帳 を開くと、まだ見つけていない宝箱への矢印が出るんだって！
```

## 🔬 理科室

実験台の並ぶ理科室。DNA の塩基対と、教室の鍵で開く流体実験の宝箱があります。

```toon
floor:
  id: lab
  label: 🔬 理科室
  width: 448
  height: 384
  tile: 32
  player:
    emoji: 🙂
    x: 208
    y: 368
    speed: 96
  props[21]{kind,x,y,w,h}:
    board,96,0,256,32
    plant,32,32,32,32
    plant,384,32,32,32
    lab,64,96,96,32
    chair,64,128,32,32
    chair,96,128,32,32
    chair,128,128,32,32
    lab,288,96,96,32
    chair,288,128,32,32
    chair,320,128,32,32
    chair,352,128,32,32
    lab,64,192,96,32
    chair,64,224,32,32
    chair,96,224,32,32
    chair,128,224,32,32
    lab,288,192,96,32
    chair,288,224,32,32
    chair,320,224,32,32
    chair,352,224,32,32
    shelf,0,352,192,32
    shelf,256,352,192,32
  spots[4]:
    - id: lab-scientist
      label: バイオ研究員
      category: npc
      mark: 🧪
      x: 224
      y: 80
      body: DNA・タンパク質配列解析と流体シミュレーションを研究している先生。
      talk:
        speaker: 🧪 バイオ研究員
        lines[2]:
          - ようこそ理科室へ！ここではバイオインフォマティクスと流体実験を学べるよ。
          - 左の実験台のそばに『🧬 DNA塩基カード』が落ちているから拾ってみて！
        if_item: lab-dna-card
        has_lines[1]:
          - 『🧬 DNA塩基カード』を見つけたね！教室の『🔑 理科室の鍵』があれば、右奥の鍵付き流体宝箱もあけられるよ！
    - id: lab-dna-card
      label: DNA塩基カード
      category: drop
      mark: 🧬
      x: 48
      y: 144
      body: 実験台のわきに落ちていたDNA配列カード。「A↔T、G↔C が相補的に対をつくる」とメモがあります。
      item:
        emoji: 🧬
        label: DNA塩基カード
        body: 塩基対 A-T / G-C と可変スペーサー探索のメモ（SciSeqInfSuites）。
        kind: drop
        xp: 15
      link:
        label: 🧬 SciSeqInfSuites (GitHub)
        href: "https://github.com/myon-bioinformatics/SciSeqInfSuites"
    - id: lab-bio-chest
      label: 配列探索の宝箱
      category: chest
      mark: 🎁
      x: 48
      y: 272
      body: バイオインフォマティクスの宝箱。DNA塩基対のクイズに答えてあけよう！
      talk:
        speaker: 🎁 配列探索の宝箱
        lines[1]:
          - DNAの相補塩基対クイズだよ！『🧬 DNA塩基カード』がヒントになるかも。
        after_quiz[1]:
          - 正解済み！『🔬 配列ルーペ』で配列パターンを観察しよう。
      quiz:
        question: DNAの二重らせんで、塩基 A（アデニン）と対をつくるのはどれ？
        choices[3]:
          - T（チミン）
          - G（グアニン）
          - C（シトシン）
        answer: 0
        hint: DNAの4塩基は A-T と G-C の2組でペアを作ります。
        explain: DNAでは A と T、G と C が相補的に結合します。SciSeqInfSuites では前後が固定で間（スペーサー）の長さが変わるDNA/タンパク質パターンを標準ライブラリのみで検索できます。
        xp: 30
      item:
        emoji: 🔬
        label: 配列ルーペ
        body: FASTA/FASTQ 配列のパターンを見つける拡大鏡。
        kind: chest
        xp: 20
      link:
        label: 🧬 SciSeqInfSuites (GitHub)
        href: "https://github.com/myon-bioinformatics/SciSeqInfSuites"
    - id: lab-flow-chest
      label: 鍵付き流体実験の宝箱
      category: chest
      mark: 🔐
      x: 400
      y: 272
      body: 頑丈な鍵がかかった流体シミュレーションの宝箱。教室の『🔑 理科室の鍵』が必要です！
      talk:
        speaker: 🔐 鍵付き流体実験の宝箱
        lines[1]:
          - 鍵がかかっている！教室の左前に落ちている『🔑 理科室の鍵』を持ってこよう。
        if_item: classroom-key
        has_lines[1]:
          - 『🔑 理科室の鍵』がカチッと合った！流体クイズに答えて宝箱をあけよう！
        after_quiz[1]:
          - 流体実験の宝箱は開放済み！流れと遅れ・収支は FluidFullSpeedSimulation で確かめられるよ。
      quiz:
        question: ピタゴラスの杯（欲張りカップ）で、液体を一定以上注ぐと全部流れ出てしまう仕組みは？
        choices[3]:
          - 内部のサイフォン管が満たされ、水位差で一気に吸い出される
          - コップの底が温度で溶ける
          - 液体が重力に逆らって蒸発する
        answer: 0
        hint: ストローで低い位置へ水を流し続ける『サイフォン効果』を思い出してみよう！
        explain: 一定水位を超えると内部のサイフォン管が満水になり、低い出口へ一気に流出します。FluidFullSpeedSimulation × DRAgoWing で動きと内訳図を見られます！
        xp: 35
      item:
        emoji: 🌊
        label: 流体チャート
        body: 流れと遅れ・収支を可視化する実験記録（FFSS × DRAgoWing）。
        kind: chest
        need: classroom-key
        xp: 25
      link:
        label: 🌊 FluidFullSpeedSimulation (GitHub)
        href: "https://github.com/myon-bioinformatics/FluidFullSpeedSimulation"
  actors: []
```

## 📚 図書室

本棚とラグの図書室。分類と循環（オントロジー）、文字化けのクイズがあります。

```toon
floor:
  id: library
  label: 📚 図書室
  width: 448
  height: 384
  tile: 32
  player:
    emoji: 🙂
    x: 208
    y: 368
    speed: 96
  props[14]{kind,x,y,w,h}:
    book,32,32,96,32
    book,320,32,96,32
    book,32,160,64,32
    book,352,160,64,32
    desk,160,96,128,32
    chair,160,128,32,32
    chair,192,128,32,32
    chair,224,128,32,32
    chair,256,128,32,32
    rug,160,224,128,64
    plant,32,288,32,32
    plant,384,288,32,32
    shelf,0,352,192,32
    shelf,256,352,192,32
  spots[4]:
    - id: lib-owl
      label: 図書委員
      category: npc
      mark: 🦉
      x: 224
      y: 80
      body: 知識グラフとオントロジー、文字コードの本を守っている図書委員。
      talk:
        speaker: 🦉 図書委員
        lines[2]:
          - しーっ、図書室へようこそ！ここでは『言葉の定義』と『文字コード』のしくみを学べるよ。
          - ラグのそばに落ちている『🔖 オントロジーのしおり』を拾ってから、2つの宝箱に挑んでみて！
        if_item: lib-bookmark
        has_lines[1]:
          - 『🔖 オントロジーのしおり』を手に入れたね！『属＋種差』は 💬 横断チャット の /onto でも試せるよ！
    - id: lib-bookmark
      label: オントロジーのしおり
      category: drop
      mark: 🔖
      x: 208
      y: 240
      body: 閲覧スペースのラグの上に落ちていたしおり。根拠（hypothesis / derived / observed / proof）が書かれています。
      item:
        emoji: 🔖
        label: オントロジーのしおり
        body: 概念を『属（共通点）＋種差（決め手）』で定義するしおり（OnTautoLogy）。
        kind: drop
        xp: 15
      link:
        label: 💬 横断チャットで /onto を試す
        href: "https://myon-bioinformatics.github.io/tools/#chat"
    - id: lib-onto-chest
      label: 分類と循環の宝箱
      category: chest
      mark: 🎁
      x: 48
      y: 240
      body: 知識グラフの棚にある宝箱。有向非巡回グラフ（DAG）と循環検出のクイズです！
      talk:
        speaker: 🎁 分類と循環の宝箱
        lines[1]:
          - 『定義がぐるぐる回る循環参照』を見抜くクイズだよ！
        after_quiz[1]:
          - グラフ理論クリア！『🕸️ 知識グラフの地図』を手に入れたよ。
      quiz:
        question: 用語Aの定義にBを使い、Bの定義にAを使うような『循環』があるとき、トポロジカルソートはどうなる？
        choices[3]:
          - 循環が検出され、依存順には並べられない（エラーになる）
          - 必ずアルファベット順に並ぶ
          - 循環している用語だけが自動で2倍に増える
        answer: 0
        hint: Python 標準ライブラリの graphlib.TopologicalSorter は循環（CycleError）を検出します。
        explain: 循環定義があると『どちらを先に定義すべきか』が決まらないため、トポロジカルソートは CycleError で循環を検出します（OnTautoLogy / TopOntoLogy / TaxOntOy）。
        xp: 30
      item:
        emoji: 🕸️
        label: 知識グラフの地図
        body: 概念どうしの依存と循環を見通す知識グラフ図（OnTautoLogy）。
        kind: chest
        xp: 20
      link:
        label: 🧬 OnTautoLogy (GitHub)
        href: "https://github.com/myon-bioinformatics/OnTautoLogy"
    - id: lib-sjis-chest
      label: 文字化けの謎宝箱
      category: chest
      mark: 🎁
      x: 400
      y: 240
      body: 古い文字コード資料の宝箱。Shift_JIS の有名な罠「ダメ文字」に関するクイズです！
      talk:
        speaker: 🎁 文字化けの謎宝箱
        lines[1]:
          - 日本語エンジニアがハマりやすい Shift_JIS の『ダメ文字』クイズだよ！
        after_quiz[1]:
          - 文字コードの達人！『📜 UTF-8の巻物』を手に入れたよ。
      quiz:
        question: Shift_JISの『表』『能』『十』などがプログラムで誤動作しやすい（ダメ文字と呼ばれる）理由は？
        choices[3]:
          - 2バイト目がバックスラッシュ（0x5C）と同じ値で、エスケープ文字と誤認されるため
          - 文字数が3バイト固定で長すぎるため
          - 英数字とまったく同じ1バイト文字だから
        answer: 0
        hint: "文字列の中の \\\" や改行エスケープを思い出してみよう！"
        explain: "Shift_JISの一部漢字は2バイト目が 0x5C（\\）と一致し、ASCII前提のパーサがエスケープと誤解釈します。UTF-8では多バイト文字にASCIIバイトが現れないため安全です（AttentionToJapaneseBeginners）。"
        xp: 30
      item:
        emoji: 📜
        label: UTF-8の巻物
        body: 文字コード事故を防ぐ知恵の巻物（AttentionToJapaneseBeginners）。
        kind: chest
        xp: 20
      link:
        label: 📜 AttentionToJapaneseBeginners (GitHub)
        href: "https://github.com/myon-bioinformatics/AttentionToJapaneseBeginners"
  actors: []
```

## 💻 情報実習室

パソコンの並ぶ情報実習室。セキュリティのクイズと、探検コンパスで開く卒業認定の宝箱があります。

```toon
floor:
  id: computer-lab
  label: 💻 情報実習室
  width: 448
  height: 384
  tile: 32
  player:
    emoji: 🙂
    x: 208
    y: 368
    speed: 96
  props[24]{kind,x,y,w,h}:
    board,96,0,256,32
    mat,192,64,64,288
    pc,64,96,128,32
    chair,64,128,32,32
    chair,96,128,32,32
    chair,128,128,32,32
    chair,160,128,32,32
    pc,256,96,128,32
    chair,256,128,32,32
    chair,288,128,32,32
    chair,320,128,32,32
    chair,352,128,32,32
    pc,64,192,128,32
    chair,64,224,32,32
    chair,96,224,32,32
    chair,128,224,32,32
    chair,160,224,32,32
    pc,256,192,128,32
    chair,256,224,32,32
    chair,288,224,32,32
    chair,320,224,32,32
    chair,352,224,32,32
    shelf,0,352,192,32
    shelf,256,352,192,32
  spots[4]:
    - id: comp-guide
      label: システム案内人
      category: npc
      mark: 🤖
      x: 224
      y: 80
      body: CLI・セキュリティ・MCP・ブラウザ自動テストを案内するロボット。
      talk:
        speaker: 🤖 システム案内人
        lines[2]:
          - ピポッ！情報実習室へようこそ。CLI・セキュリティ・MCP・静的WebUIの工房だよ。
          - 落ちている『🧷 ワンライナー辞典』を拾って、右奥の『👑 卒業認定の宝箱』をめざそう！
        if_item: comp-grad-chest
        has_lines[1]:
          - おめでとう！Quiz Schoolの卒業認定をクリアしたね！右上の 🏆 学習手帳 で全コンプリートも確認してみよう！
    - id: comp-oneliner
      label: ワンライナー辞典
      category: drop
      mark: 🧷
      x: 48
      y: 272
      body: PC端末のわきに置かれたポケット辞典。よく使う bash/zsh ワンライナーや標準ライブラリ起動コマンドがまとまっています。
      item:
        emoji: 🧷
        label: ワンライナー辞典
        body: 閉域環境でも使えるコマンド辞典（OneLaunchNumerousModules / cli_args）。
        kind: drop
        xp: 15
      link:
        label: 🧷 OneLaunchNumerousModules (GitHub)
        href: "https://github.com/myon-bioinformatics/OneLaunchNumerousModules"
    - id: comp-sec-chest
      label: セキュリティの宝箱
      category: chest
      mark: 🎁
      x: 48
      y: 112
      body: 脆弱性評価と境界テストの宝箱。セキュリティ基礎クイズに答えよう！
      talk:
        speaker: 🎁 セキュリティの宝箱
        lines[1]:
          - 脆弱性情報（CVE / CVSS）と安全なテストの基本クイズだよ！
        after_quiz[1]:
          - セキュリティ知識を習得！『🛡️ セキュリティ盾』を手に入れたよ。
      quiz:
        question: 既知の脆弱性に付けられる世界共通の識別番号と、深刻度スコアの仕組みはどれ？
        choices[3]:
          - CVE と CVSS（NVD API などで公開）
          - HTML と CSS
          - FPS と DPI
        answer: 0
        hint: nvd_nist_known_vulns は NVD の CVE API 2.0 から脆弱性とスコアを取得します。
        explain: CVE は個別の脆弱性ID、CVSS はその深刻度（0.0〜10.0）を表す共通指標です。nvd_nist_known_vulns は標準ライブラリだけで NVD API 2.0 から決定的に JSONL 出力します。
        xp: 30
      item:
        emoji: 🛡️
        label: セキュリティ盾
        body: 脆弱性トリアージと境界テストの盾（nvd_nist_known_vulns / xprobe）。
        kind: chest
        xp: 20
      link:
        label: 🛡️ nvd_nist_known_vulns (GitHub)
        href: "https://github.com/myon-bioinformatics/nvd_nist_known_vulns"
    - id: comp-grad-chest
      label: 卒業認定の宝箱
      category: chest
      mark: 👑
      x: 400
      y: 112
      body: Quiz Schoolの最終宝箱！教室の『🧭 探検コンパス』を持っていると開くことができます。
      talk:
        speaker: 👑 卒業認定の宝箱
        lines[1]:
          - 教室のオリエンテーション宝箱から『🧭 探検コンパス』を手に入れてから挑戦しよう！
        if_item: classroom-chest
        has_lines[1]:
          - 『🧭 探検コンパス』が光っている！最後の総合クイズに答えて修了証を手に入れよう！
        after_quiz[1]:
          - 🎓 Quiz School 修了おめでとう！ポートフォリオの各種ツールでも冒険をつづけよう！
      quiz:
        question: LLMが外部ツールを呼ぶ MCP やブラウザ実行で、安全・確実に運用する基本はどれ？
        choices[3]:
          - 入力と権限を明示的に検証・制限し、結果をテストで記録する
          - どんな引数でも確認せずそのままシェルに渡す
          - 失敗したログはすべて見ずに消す
        answer: 0
        hint: MAKIMONO や PySaiyanWeBoo の設計（検証・エスケープ・CI証拠）を思い出してみよう！
        explain: 道具の入力スキーマや許可範囲を検証し、失敗や境界もテスト証拠として残すことで、LLM連携も静的ツールも安全に運用できます（MAKIMONO / BrowserTestKit / PySaiyanWeBoo）。
        xp: 40
      item:
        emoji: 🎓
        label: Quiz School 修了証
        body: 5つのエリアを巡り、観察・配列・知識グラフ・セキュリティを学んだ証！
        kind: chest
        need: classroom-chest
        xp: 30
      link:
        label: 🔌 チャットの MCP 実験を開く
        href: "https://myon-bioinformatics.github.io/tools/#chat"
  actors: []
```
