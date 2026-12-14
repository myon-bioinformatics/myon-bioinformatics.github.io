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
      prompt: "Ironmate（テスト・検査系プロジェクト）が大切にする設計原則として正しいものは？"
      choices[3]: "表示用UIと計算結果が常に一致（見かけも中身も同じ）","常にクラウドへ自動アップロード","乱数で毎回UIレイアウトを変える"
      correct: 0
      explanation: "画面に見えている数値・文字とバックエンドや検証オラクルの計算がズレない設計を重視しています。"
    - repo: "SciSeqInfSuites"
      prompt: "バイオインフォマティクスツール SciSeqInfSuites が解決する課題は？"
      choices[3]: "空白や改行を含む塩基配列テキストの検索","PNG画像の圧縮率向上","音声ファイルのノイズ除去"
      correct: 0
      explanation: "論文やコピー＆ペースト由来の空白入り配列文字列から、柔軟に部分配列を検索できるよう設計されたツールです。"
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
      choices[3]: "再利用可能な認証・CLI引数パーサの安全で明快な扱い","ブラウザ拡張の広告ブロック","OSカーネルのスケジューラ改造"
      correct: 0
      explanation: "CLIツール間で共通する引数検証やGitHubアイデンティティ判定を小さな責務で安全に共有しています。"
    - repo: "MAKIMONO"
      prompt: "MAKIMONO が目指していることはどれ？"
      choices[3]: "実行環境をまたぐ機能統合：必要な道具を呼び出して使う","WebGLのシェーダー最適化","ブロックチェーンのマイニング"
      correct: 0
      explanation: "MAKIMONO はクロスランタイムの機能統合を扱います。必要な道具（ツール）をその場で呼び出して使えるようにするのがコンセプトです。"
    - repo: "FluidFullSpeedSimulation"
      prompt: "ポートフォリオ内の『4次元ポケットシミュレーション』（FluidFullSpeedSimulation / DRAgoWing）の可視化テーマは？"
      choices[3]: "連続的な流れ・遅延（🌊動く像）と内訳フロー図（📊静止図）","株式チャートのローソク足","星座の年周視差"
      correct: 0
      explanation: "水回り・血流・エネルギーなどの『流れと遅れ』を動的シミュレーションとサンキー風静止図の両面で学べます。"
  "ロンドンの研究室"[6]:
    - repo: "PythDRagoras"
      prompt: "PythDRagorasが幾何学計算とアルゴリズム設計で重視している基本原理は？"
      choices[3]: "直角三角形の斜辺と三平方の定理の美しい調和","未定義動作の積極的活用","乱数による近似のみに頼る計算"
      correct: 0
      explanation: "PythDRagorasは直角三角形や幾何構造の厳密なアルゴリズムを美しく体系化したライブラリです。"
    - repo: "DRAgoWing"
      prompt: "DRAgoWingが扱うシミュレーション技術の主眼は何？"
      choices[3]: "翼周りの大気流動と揚力・抗力の流体シミュレーション","株式市場のローソク足予測","SNSのハッシュタグ拡散"
      correct: 0
      explanation: "DRAgoWingは航空力学・流体力学に基づく翼形状や気流の挙動を高速に解析・可視化します。"
    - repo: "QueRyu"
      prompt: "QueRyu（クエリ龍）が提供するアーキテクチャの強みは？"
      choices[3]: "キュー構造とストリーム検索の高速・効率的なパイプライン処理","手動での全件スキャン強制","同期ブロッキングによる処理待ち"
      correct: 0
      explanation: "QueRyuはキューイングとクエリ探索を巧みに組み合わせ、大量データの円滑なストリーム処理を実現します。"
    - repo: "CaChereCyCle"
      prompt: "CaChereCyCle（カシェールサイクル）の設計思想として正しいものは？"
      choices[3]: "計算結果の再利用とメモリサイクルの効率的循環・パージ","一度計算したデータを即座に破棄","メモリリークを許容する設計"
      correct: 0
      explanation: "CaChereCyCleは再計算の無駄を省くスマートなキャッシュ管理とライフサイクル循環を提供します。"
    - repo: "OnTautoLogy"
      prompt: "OnTautoLogyが探求する数理・論理学的なテーマはどれ？"
      choices[3]: "トートロジー（恒真式）の形式的検証と論理整合性の探求","絵画の色彩心理学","料理のレシピ自動生成"
      correct: 0
      explanation: "OnTautoLogyは論理学における恒真性や命題論理の構造をプログラミング的に探究するプロジェクトです。"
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
    - prompt: "当ポートフォリオ『PySaiyanWeBoo』(PSWB)の共通モジュールが提供する代表的機能は？"
      choices[3]: "仮想世界の歩行経路・状態管理","動画編集エフェクト","機械学習モデル訓練"
      correct: 0
      explanation: "正解！PSWBの共通ユーティリティやワールド連携機能により、豊かな仮想空間が実現しています。"
  "パリの技術"[6]:
    - repo: "PySaiyanWeBoo"
      prompt: "PySaiyanWeBooの counter_garden で、火災鎮火ごとに街に花を咲かせる緑化グリッドは何マスで構成されている？"
      choices[3]: "64マス (8×8)","16マス (4×4)","100マス (10×10)"
      correct: 0
      explanation: "counter_garden は xorshift32 乱数で 64マス (8×8) のグリッドに花や樹木を咲かせ、8セルごとに記念スタンプ報酬を解放します。"
    - repo: "FluidFullSpeedSimulation"
      prompt: "FluidFullSpeedSimulation で追求されているセーヌ川の水流・消火ノズル計算の中核方針はどれ？"
      choices[3]: "格子ボルツマン法による高速並列シミュレーション","手動でのセル単位ペイント","外部GPUクラウドへの全フレーム依存"
      correct: 0
      explanation: "FluidFullSpeedSimulation は格子ボルツマン法 (LBM) 等の流体物理計算を極限まで軽量・高速化し、リアルタイムでの水流再現を可能にしています。"
    - repo: "TalkCompress"
      prompt: "司令室との高速通信で活躍する TalkCompress の主な目的はどれ？"
      choices[3]: "テキスト文脈の意味を保ちつつトークン数を大幅に圧縮する","音声を録音してMP3に変換する","画像をドット絵にモザイク処理する"
      correct: 0
      explanation: "TalkCompress は大規模言語モデルのコンテキストウィンドウを効率活用するため、意味を損なわずにトークン表現を凝縮します。"
    - repo: "OnTautoLogy"
      prompt: "OnTautoLogy のツール群が検証する命題論理の性質はどれ？"
      choices[3]: "常に真となる恒真式（トートロジー）の自動判定と簡約","画像のアスペクト比の自動補正","CSSグリッドの折り返し計算"
      correct: 0
      explanation: "OnTautoLogy は論理式の真理値表生成や構文解析を通じて、恒真式（トートロジー）の厳密な判定と教育的可視化を行います。"
    - repo: "BrowserTestKit"
      prompt: "本ポートフォリオのブラウザテスト自動化を支える BrowserTestKit の役割はどれ？"
      choices[3]: "実ブラウザ環境での操作再現と画面乱れ・回帰テストの堅牢化","動画のストリーミング配信サーバー","3Dポリゴンモデルのテクスチャベイク"
      correct: 0
      explanation: "BrowserTestKit は Headless Chrome / Playwright 等を統合し、実画面でのレイアウト・キー操作・回帰テストを決定論的に検証します。"
    - repo: "CaChereCyCle"
      prompt: "消火リソースや街の状態を無駄なく循環利用する発想に通じる CaChereCyCle の特徴は？"
      choices[3]: "計算結果やメモリキャッシュの効率的なライフサイクル管理","自転車の走行ルート記録","ゴミ分別のスケジュール通知"
      correct: 0
      explanation: "CaChereCyCle はキャッシュの生存期間と再利用サイクルを最適化し、低オーバーヘッドで高スループットを実現します。"
  "大阪の技術"[6]:
    - repo: "PySaiyanWeBoo"
      prompt: "PySaiyanWeBooの counter_garden で、事件解決ごとに街に花を咲かせる緑化グリッドは何マスで構成されている？"
      choices[3]: "64マス (8×8)","16マス (4×4)","100マス (10×10)"
      correct: 0
      explanation: "counter_garden は xorshift32 乱数で 64マス (8×8) のグリッドに花や樹木を咲かせ、8セルごとに記念スタンプ報酬を解放します。"
    - repo: "FluidFullSpeedSimulation"
      prompt: "FluidFullSpeedSimulation で追求されている大川・水都大阪の流体シミュレーションの中核方針はどれ？"
      choices[3]: "格子ボルツマン法による高速並列シミュレーション","手動でのセル単位ペイント","外部GPUクラウドへの全フレーム依存"
      correct: 0
      explanation: "FluidFullSpeedSimulation は格子ボルツマン法 (LBM) 等の流体物理計算を極限まで軽量・高速化し、リアルタイムでの水流再現を可能にしています。"
    - repo: "TalkCompress"
      prompt: "探偵無線との超高速通信で活躍する TalkCompress の主な目的はどれ？"
      choices[3]: "テキスト文脈の意味を保ちつつトークン数を大幅に圧縮する","音声を録音してMP3に変換する","画像をドット絵にモザイク処理する"
      correct: 0
      explanation: "TalkCompress は大規模言語モデルのコンテキストウィンドウを効率活用するため、意味を損なわずにトークン表現を凝縮します。"
    - repo: "OnTautoLogy"
      prompt: "OnTautoLogy のツール群が検証する命題論理の性質はどれ？"
      choices[3]: "常に真となる恒真式（トートロジー）の自動判定と簡約","画像のアスペクト比の自動補正","CSSグリッドの折り返し計算"
      correct: 0
      explanation: "OnTautoLogy は論理式の真理値表生成や構文解析を通じて、恒真式（トートロジー）の厳密な判定と教育的可視化を行います。"
    - repo: "BrowserTestKit"
      prompt: "本ポートフォリオのブラウザテスト自動化を支える BrowserTestKit の役割はどれ？"
      choices[3]: "実ブラウザ環境での操作再現と画面乱れ・回帰テストの堅牢化","動画のストリーミング配信サーバー","3Dポリゴンモデルのテクスチャベイク"
      correct: 0
      explanation: "BrowserTestKit は Headless Chrome / Playwright 等を統合し、実画面でのレイアウト・キー操作・回帰テストを決定論的に検証します。"
    - repo: "CaChereCyCle"
      prompt: "捜査リソースや街の状態を無駄なく循環利用する発想に通じる CaChereCyCle の特徴は？"
      choices[3]: "計算結果やメモリキャッシュの効率的なライフサイクル管理","自転車の走行ルート記録","ゴミ分別のスケジュール通知"
      correct: 0
      explanation: "CaChereCyCle はキャッシュの生存期間と再利用サイクルを最適化し、低オーバーヘッドで高スループットを実現します。"
```
