# Skills バーの決め方

ポートフォリオ先頭の Skills は `docs/site.md` の 🧑‍💻 Profile の TOON 表が正本です（`profile.json` はそこから生成）。バーの幅は `level`（0–100 %）で、合計 100% の円グラフではありません。

Domain と Tools & Infra は自己評価です（経験に基づく）。Languages だけ、公開リポジトリの実データで現行の比重を整えます。

## Languages の規則（2026-11-25 JST 時点の観測）

証拠の範囲:

- 公開・非アーカイブ・非フォークのリポジトリ（30 件）
- GitHub Linguist の言語バイト（取り直すときは REST `GET /repos/{owner}/{repo}/languages`）
- JavaScript（`.js` / `.cjs` / `.mjs` を含む）は **Node.js** として数える
- アーカイブ・フォークは入れない（TypeScript / Go / JavaScript を押し上げるため）
- 非公開リポジトリは入れない

使わないもの:

- アーカイブ済みの `flutter_navigation_basic`（TypeScript 約 164 KB、JavaScript 約 288 KB、Dart 約 3.8 MB）
- アーカイブ済みの `HelpYouBuildServer`（多言語の入門テンプレート。Go はここだけ、2.5 KB の `main.go`）
- Linguist が既に除外している vendor / generated。子リポジトリの `vendor/py_launch.cjs` なども Linguist 上は多く除外済み

公開・現行 30 件の Linguist バイト（2026-11-25）:

| 言語 | バイト | リポジトリ数 |
| --- | ---: | ---: |
| Python | 26,235,991 | 30 |
| Node.js (JavaScript) | 500,501 | 8 |
| TypeScript | 79,007 | 2（MAKIMONO の deploy、BrowserTestKit の Playwright 試験） |
| Bash (Shell) | 12,707 | 2 |
| Go | 0 | 0 |
| HTML（数えるだけ） | 5,151,974 | 7（96% は Aoi の 44 ファイル） |
| CSS（数えるだけ） | 1,755 | 2（MAKIMONO、OnTautoLogy） |

HTML と CSS は Skills のバーに入れません。画面は PySaiyanWeBoo を通して Python から組むので、HTML・CSS・JS は「書いた量」より「ファイルが増えていないか」を見ます（下のファイル数）。

### 🧮 JS・CSS・HTML のファイル数（現行 30 件）

| 種類 | git のファイル（vendor 抜き、2026-12-31） | リポジトリ数（vendor 抜き） | Pages で公開（2026-11-25） | 公開リポジトリ数 |
| --- | ---: | ---: | ---: | ---: |
| JS（`.js` / `.mjs` / `.cjs`） | 122（101） | 21（12） | 51 | 4 |
| TS（`.ts`） | 14 | 2 | 0 | 0 |
| CSS | 74 | 5 | 19 | 3 |
| HTML | 98 | 8 | 91 | 30 |

- git: 既定ブランチのファイル一覧。vendor 抜きは `vendor/`・`node_modules/`・`third_party/` を除いた数（子リポジトリの `vendor/py_launch.cjs` などで JS が 21 件に見える）。JS 58・CSS 67 は PySaiyanWeBoo のもの。
- 公開: 各リポジトリの最新の github-pages デプロイで、`upload-pages-artifact` が固めたファイルの一覧。ほとんどは生成物で、git には入っていない（ポートフォリオは git の HTML が 0）。
- HTML の git 側は Aoi 44・BrowserTestKit 32・BlueProbe 9・MAKIMONO 5・OnTautoLogy 4・TalkCompress 2・PySaiyanWeBoo 1・markdown 1、公開側はポートフォリオ 41・親 11・OnTautoLogy 6・ascii_artist 5、残りは利用ガイドの 1 ページずつ。

換算（Python を現行どおり 90 に固定）:

1. `score = 90 * log10(1 + bytes) / log10(1 + bytes_Python)`
2. 現行リポジトリが 1 件または 2 件だけの言語は、狭い足跡として `score × 0.75`
3. 現行バイトが 0 でも、経歴に残る言語（Go）は残差 35 を下限にする（消さない）
4. Bash は `.sh` の分量だけでは日常の CLI 作業を表せないので、70 を維持する（Tools の Linux / CLI とは別項目）
5. 5 の倍数に丸める

| 言語 | 以前 | 規則による値 | 採用 |
| --- | ---: | ---: | ---: |
| Python | 90 | 90 | 90 |
| Node.js | （項目なし） | 69.1 → 70 | 70 |
| Bash | 70 | （例外） | 70 |
| TypeScript | 60 | 59.4 × 0.75 → 45 | 45 |
| Go | 65 | 残差 | 35 |

TypeScript の現行 79 KB のうち約 52 KB は MAKIMONO の deploy、約 27 KB は BrowserTestKit の試験です。主言語として触っている分量ではない、という自己評価と一致します。Go の公開現行バイトは 0 です。

Tools の Flutter / Dart は、この Languages の再計算対象ではありません。Dart の Linguist バイトはほぼアーカイブ済みリポジトリにあります。

数値が古くなったら、同じ範囲で Linguist を取り直し、この規則で `docs/site.md` の Profile 表を更新し、`scripts/project_pages.py --refresh-content` で `profile.json` を書き直します。親 README の Skills ブロックは生成結果なので、手では直しません（親リポジトリの `scripts/sync_readme.py` が `profile.json` を読みます）。
