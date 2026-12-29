# 🏫 黒板の問題

Quiz School の黒板と、各ワールドの `quizzes: <単元名>` が読む問題集です。単元ごとに、問題文（`prompt`）・選択肢（`choices`）・正解の番号（`correct`、0から）・解説（`explanation`）を書きます。`repo` は関係するリポジトリ名で、無い問題もあります。同じ問題文を別の単元にも書くと、経験値は1回だけ入ります。

```toon
lessons:
  "村の研究室"[8]:
    - repo: "PySaiyanWeBoo"
      prompt: "PySaiyanWeBoo（PSWB）が戦闘や回復ゲージ表現に採用している最大6個のモチーフは何？"
      choices[3]: "Puzzle & Dragons風の属性・回復オーブ","サイコロ6面の数値表","トランプのスート絵柄"
      correct: 0
      explanation: "PySaiyanWeBooの counter_effect は 🔥💧🌳💡🔮 や ❤️💚✨ のオーブ最大6個でダメージと回復を可視化します。"
    - repo: "Ironmate"
      prompt: "Ironmate が受け持つ仕事はどれ？"
      choices[3]: "PowerPoint・Excel・Word などの中身を調べて書き換える","ファイルをいつもクラウドへ自動で送る","画面の配置を乱数で毎回変える"
      correct: 0
      explanation: "PPTX・XLSX・DOCX のほか、HTML・XML・MathML・SVG の読み書きと構造の検査も受け持ちます。"
    - repo: "SciSeqInfSuites"
      prompt: "バイオインフォマティクスツール SciSeqInfSuites が解決する課題は？"
      choices[3]: "前後が決まっていて、間の長さが変わる配列を探す","PNG画像の圧縮率を上げる","動画に字幕を付ける"
      correct: 0
      explanation: "DNA・RNA・タンパク質の配列から、前と後ろの目印にはさまれた並びを探し、結果を CSV などに書き出します。"
    - repo: "Aoi"
      prompt: "ポートフォリオやツール群における Aoi / myon-bioinformatics の連携方針は？"
      choices[3]: "共通部品を明確にピン留めして各成果物を単体完結させる","1つの巨大モノリスに全て混ぜる","依存をバージョン未指定にする"
      correct: 0
      explanation: "PySaiyanWeBoo などの共通基盤は commit SHA でピン留めし、ビルド後は自己完結した単一HTML/静的ページを生成します。"
    - repo: "xprobe"
      prompt: "xprobe が対象とする開発・解析ワークフローのテーマは？"
      choices[3]: "軽量な探索・診断プローブとデータ確認","3Dゲームエンジンの物理演算","決済ゲートウェイの暗号化"
      correct: 0
      explanation: "xprobe は対象の状態や出力を素早く調べ・検証できるプローブ指向のツールとして作られています。"
    - repo: "gh_identity / cli_args"
      prompt: "gh_identity や cli_args が支えている開発基盤の特徴は？"
      choices[3]: "GitHub の操作と CLI の引数の確かめを、小さな部品として使い回す","ブラウザ拡張の広告ブロック","OSカーネルのスケジューラ改造"
      correct: 0
      explanation: "gh_identity はリポジトリ・PR・コミットなどを取り違えないように扱い、cli_args は引数の定義と打ち間違いの案内を受け持ちます。"
    - repo: "MAKIMONO"
      prompt: "MAKIMONO が目指していることはどれ？"
      choices[3]: "実行環境をまたぐ機能統合：必要な道具を呼び出して使う","WebGLのシェーダー最適化","ブロックチェーンのマイニング"
      correct: 0
      explanation: "MAKIMONO はクロスランタイムの機能統合を扱います。必要な道具（ツール）をその場で呼び出して使えるようにするのがコンセプトです。"
    - repo: "FluidFullSpeedSimulation"
      prompt: "ポートフォリオの『推定・推移工房』が、どの題材でも1組で見せるものは？"
      choices[3]: "図（推移）と計算（式・途中の値・結果）","株式チャートのローソク足","星座の年周視差"
      correct: 0
      explanation: "条件を動かすと、図と式の途中の値・結果が一緒に変わります。薬・熱・化学反応・生態系から資格試験の計算まで同じ組み方です。"
  "ロンドンの研究室"[6]:
    - repo: "PythDRagoras"
      prompt: "PythDRagorasが、説明の正しさを調べる時のやり方は？"
      choices[3]: "説明を命題として書き、反例を探して確かめる","都合のよい例だけを集める","多数決で決める"
      correct: 0
      explanation: "合い言葉は『命題・先例・反論』です。条件を変えて調べ、説明が崩れる場合が無いかを確かめます。"
    - repo: "DRAgoWing"
      prompt: "DRAgoWingが受け持つ仕事はどれ？"
      choices[3]: "渡された数値や関係を、判定し直さずに図にする","株価の値動きを予測する","SNSのハッシュタグを広める"
      correct: 0
      explanation: "数値・点・線を渡すと、折れ線・棒・関係図・立体などの図になります。元の記録の値は変えません。"
    - repo: "QueRyu"
      prompt: "QueRyu（クエリ龍）が提供するアーキテクチャの強みは？"
      choices[3]: "いつ・どこから取ったかを残し、同じデータを再現できる","毎回かならず全部を取り直す","取得元を記録に残さない"
      correct: 0
      explanation: "ウェブから取ったものを手元に置き、変わっていなければ取り直しません。取得の記録も毎回残します。"
    - repo: "CaChereCyCle"
      prompt: "CaChereCyCle（カシェールサイクル）の設計思想として正しいものは？"
      choices[3]: "アイコンなどの小さな素材を1か所に集め、使う分だけ手元に戻す","使った素材をその場で捨てる","同じ素材を使う場所ごとに作り直す"
      correct: 0
      explanation: "素材を Base64 という文字の形で1つのファイルに集め、必要な分だけ手元に取り出します。"
    - repo: "OnTautoLogy"
      prompt: "OnTautoLogyが探求する数理・論理学的なテーマはどれ？"
      choices[3]: "主張を、候補から証明まで段階で確かめること","絵画の色彩心理学","料理のレシピ自動生成"
      correct: 0
      explanation: "候補、規則で導いたもの、観測、証明の順に段を上ります。最上段は、どんな場合も成り立つトートロジー（恒真）です。"
    - repo: "FluidFullSpeedSimulation"
      prompt: "FluidFullSpeedSimulationとポートフォリオの連携における見どころは？"
      choices[3]: "水流やエネルギーの動的な遅延・流れの可視化","音声コーデックの変換","ブロック崩しゲーム"
      correct: 0
      explanation: "流体の動的な振る舞いやタイムラグを直感的なアニメーションとダイアグラムで直感体験できます。"
  "名古屋の文化"[3]:
    - prompt: "中日ドラゴンズの本拠地スタジアムは？"
      choices[3]: "バンテリンドーム ナゴヤ","東京ドーム","甲子園球場"
      correct: 0
      explanation: "正解！バンテリンドーム ナゴヤがドラゴンズの一軍の本拠地球場です。"
    - prompt: "名古屋城の天守閣の頂で燦然と輝く、街の象徴的な装飾は？"
      choices[3]: "銀の鯱","黄金の金シャチ","青銅の鯱"
      correct: 1
      explanation: "正解！天守閣の金シャチは城の守り神にして名古屋のシンボルです。"
    - prompt: "当ポートフォリオの画面を支える PySaiyanWeBoo（PSWB）が提供する代表的な機能は？"
      choices[3]: "色や形のテーマと、ボタンやカードなどの画面の部品","スタジアムの座席の予約","機械学習モデルの訓練"
      correct: 0
      explanation: "正解！ページの見た目と部品を1か所で作り、いくつものサイトで使い回します。"
  "パリの技術"[6]:
    - repo: "PySaiyanWeBoo"
      prompt: "PySaiyanWeBooの counter_garden で、火災鎮火ごとに街に花を咲かせる緑化グリッドは何マスで構成されている？"
      choices[3]: "64マス (8×8)","16マス (4×4)","100マス (10×10)"
      correct: 0
      explanation: "counter_garden は xorshift32 乱数で 64マス (8×8) のグリッドに花や樹木を咲かせ、8セルごとに記念スタンプ報酬を解放します。"
    - repo: "FluidFullSpeedSimulation"
      prompt: "セーヌ川のような水の流れを、FluidFullSpeedSimulation はどう計算する？"
      choices[3]: "量を整数で持ち、移した分だけ足し引きして総量を変えない","流れを1コマずつ手で描く","乱数で水の量を決める"
      correct: 0
      explanation: "水槽・管・堰などの部品を組み合わせて流れを作ります。手本は、水が流れ落ちる1949年の機械 MONIAC です。"
    - repo: "TalkCompress"
      prompt: "司令室との高速通信で活躍する TalkCompress の主な目的はどれ？"
      choices[3]: "共有の知識や規則をもとに、意味を保つ短い表現を探す","音声を録音してMP3に変換する","画像をドット絵にモザイク処理する"
      correct: 0
      explanation: "文字数・バイト数・トークン数を測り、だれがどの規則を知っていれば短い表現が伝わるかを調べます。"
    - repo: "OnTautoLogy"
      prompt: "OnTautoLogy のツール群が検証する命題論理の性質はどれ？"
      choices[3]: "書き換えた規則が、真偽のどの組み合わせでも元と同じか","画像のアスペクト比の自動補正","CSSグリッドの折り返し計算"
      correct: 0
      explanation: "真偽の組み合わせを全部試し、2つの規則が同じ意味かを確かめます。"
    - repo: "BrowserTestKit"
      prompt: "本ポートフォリオのブラウザテスト自動化を支える BrowserTestKit の役割はどれ？"
      choices[3]: "実ブラウザ環境での操作再現と画面乱れ・回帰テストの堅牢化","動画のストリーミング配信サーバー","3Dポリゴンモデルのテクスチャベイク"
      correct: 0
      explanation: "BrowserTestKit は Headless Chrome / Playwright 等を統合し、実画面でのレイアウト・キー操作・回帰テストを決定論的に検証します。"
    - repo: "CaChereCyCle"
      prompt: "消火リソースや街の状態を無駄なく循環利用する発想に通じる CaChereCyCle の特徴は？"
      choices[3]: "アイコンなどの小さな素材を1か所に集め、使う分だけ手元に戻す","自転車の走行ルート記録","ゴミ分別のスケジュール通知"
      correct: 0
      explanation: "素材を Base64 という文字の形で1つのファイルに集め、必要な分だけ手元に取り出します。"
  "大阪の技術"[6]:
    - repo: "PySaiyanWeBoo"
      prompt: "PySaiyanWeBooの counter_garden で、事件解決ごとに街に花を咲かせる緑化グリッドは何マスで構成されている？"
      choices[3]: "64マス (8×8)","16マス (4×4)","100マス (10×10)"
      correct: 0
      explanation: "counter_garden は xorshift32 乱数で 64マス (8×8) のグリッドに花や樹木を咲かせ、8セルごとに記念スタンプ報酬を解放します。"
    - repo: "FluidFullSpeedSimulation"
      prompt: "大川のような水の流れを、FluidFullSpeedSimulation はどう計算する？"
      choices[3]: "量を整数で持ち、移した分だけ足し引きして総量を変えない","流れを1コマずつ手で描く","乱数で水の量を決める"
      correct: 0
      explanation: "水槽・管・堰などの部品を組み合わせて流れを作ります。手本は、水が流れ落ちる1949年の機械 MONIAC です。"
    - repo: "TalkCompress"
      prompt: "探偵無線との超高速通信で活躍する TalkCompress の主な目的はどれ？"
      choices[3]: "共有の知識や規則をもとに、意味を保つ短い表現を探す","音声を録音してMP3に変換する","画像をドット絵にモザイク処理する"
      correct: 0
      explanation: "文字数・バイト数・トークン数を測り、だれがどの規則を知っていれば短い表現が伝わるかを調べます。"
    - repo: "OnTautoLogy"
      prompt: "OnTautoLogy のツール群が検証する命題論理の性質はどれ？"
      choices[3]: "書き換えた規則が、真偽のどの組み合わせでも元と同じか","画像のアスペクト比の自動補正","CSSグリッドの折り返し計算"
      correct: 0
      explanation: "真偽の組み合わせを全部試し、2つの規則が同じ意味かを確かめます。"
    - repo: "BrowserTestKit"
      prompt: "本ポートフォリオのブラウザテスト自動化を支える BrowserTestKit の役割はどれ？"
      choices[3]: "実ブラウザ環境での操作再現と画面乱れ・回帰テストの堅牢化","動画のストリーミング配信サーバー","3Dポリゴンモデルのテクスチャベイク"
      correct: 0
      explanation: "BrowserTestKit は Headless Chrome / Playwright 等を統合し、実画面でのレイアウト・キー操作・回帰テストを決定論的に検証します。"
    - repo: "CaChereCyCle"
      prompt: "捜査リソースや街の状態を無駄なく循環利用する発想に通じる CaChereCyCle の特徴は？"
      choices[3]: "アイコンなどの小さな素材を1か所に集め、使う分だけ手元に戻す","自転車の走行ルート記録","ゴミ分別のスケジュール通知"
      correct: 0
      explanation: "素材を Base64 という文字の形で1つのファイルに集め、必要な分だけ手元に取り出します。"
```
