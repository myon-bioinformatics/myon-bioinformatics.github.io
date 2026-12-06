# 波形実験台の接続契約

科学計算は SSIS の ssislib.wave.sample_wave、図の構築は DRAgoWing の
series_figure、ブラウザの Worker・Plotly・操作部は PSWB の pylab。
実験定義、操作範囲、状態と単位換算は、mcp-toolcall-lab の
`src/mcp_toolcall_lab/wave_lab.py`（Tool Workbench、仮称）を使う。
Portfolio に同じ実装は置かず、既存の source bundle に正規ソースを渡す。

- SSIS: 音楽スタジオと同じ `vendor/ssislib`（`vendor.lock.json` の固定 commit・blob・SHA256 を照合）。別 checkout は作らない。
- 操作ツール: `tools/vendor/lab/wave_lab.py`（同じ lock で正規提供元の commit・blob・SHA256 を照合）。
- DRAgoWing: 既存 flow checkout b734877db5416a1889963015126945b14cebf119
- PSWB: 既存固定 pin。範囲スライダーは PSWB #360 の統合・検証と正規 pin 更新が前提。

1 秒間を 200 Hz で 201 点（両端込み）サンプリングする。周波数 0–10 Hz、
振幅 0–2、位相 0–360° は UI の例示用範囲であり SSIS の計算限界ではない。
不正値を拒否し、状態を保持する。reset は load 時の定義へ戻る。

project_pages.wave_python_sources は既存の provider Git 照合を共通化し、
既存の SSIS vendor、操作ツール、DRAgoWing checkout のソース・commit を返す。CPython の最小ソース束と
既存 flow Chromium テストで実際の SSIS/DRAgoWing/PSWB Worker の接続を検証する。
現時点ではテスト専用の一時 HTML のみで公開ページや第2 Workerの常時起動は追加しない。
PSWB #360 の承認済み版の asset/uv lock 更新後に既存画面内の配置と
範囲スライダー実描画を検証する。音声再生・独自描画・独自計算は追加しない。
