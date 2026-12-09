## データと証跡

統合運用の各タブは親リポジトリの公開済み観測を表示します。ブラウザから GitHub API を呼んだり、PR の状態・CI の成否・依存順を再判定したりしません。観測時刻と SHA-256 は取得した原本のものです。現在時刻や最新 GitHub 状態を保証するものではありません。未取得と観測済み 0 件、現 main SHA と旧 SHA は別々に扱います。依存順序・ブロック対象・公開Artifact・リンク検証、前回との差分・週次スナップショットも同じ観測から表示します。依存順序は統合許可を意味せず、一覧からの消失をクローズとみなしません。CIのjob・PRイベント・失敗コーパスは観測済みの証跡だけを表示し、現行実行との一致は提供元の corpus_ref / exact_cases をそのまま使用します。JUnit・トリアージは固定SHAのリンクだけを示し、原文やログを再収集しません。表のJSONは同じビルドで作成した投影データです。優先確認は親が公開する queue の判定を表示し、作業状態・次アクションの手入力にはPSWBの既存キーとJSON入出力を使います。研究監査と開発タスクは各保存時点の記録であり、最新mainの独立検証や自動化APIのライブ状態ではありません。

## 優先確認

[優先確認を開く](https://myon-bioinformatics.github.io/myon-bioinformatics/#queue)。CI 失敗・競合・未解決レビューから、先に確認する PR を選びます。CI が失敗していたら、対象コミットの実行ログを開きます。

## 依存と実行手順

複数のリポジトリに変更がまたがるときは、[監査・依存](https://myon-bioinformatics.github.io/myon-bioinformatics/#audit)で更新順を確認します。[実行手順](https://myon-bioinformatics.github.io/myon-bioinformatics/#ops)には各ツールのコマンド、入力、期待する出力があります。

## 公開後の差分

[記録・差分を開く](https://myon-bioinformatics.github.io/myon-bioinformatics/#records)。前回公開から増えた項目、状態が変わった項目、一覧から消えた項目を確認します。PR が一覧から消えた場合は、GitHub でマージ・クローズの結果を確認します。
