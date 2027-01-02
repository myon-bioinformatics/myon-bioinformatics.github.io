# Brand assets and concept-review notes

## Installed assets (2026-10-23)

The user assigned the bottom-right cat/code/plant pair from the new project sheet
to this portfolio, even though the sheet labels that pair `yourself`.
The parent profile and Yourself repository retain their existing icons.
No new design, masking, invented transparency or upscaling was applied.
GitHub account-avatar settings are unchanged. No PWA/installability claim is added (home screen: see below).

- `assets/brand/myon-profile-icon.png`: exact 170×170 px RGB crop, used in README and site header.
- `assets/brand/myon-favicon-source.png`: exact 77×77 px RGB crop.
- `assets/brand/favicon-{16,32,48}x{16,32,48}.png`: Pillow LANCZOS downscales of the supplied favicon crop.
- `/favicon.ico`: the same PNG bytes embedded as 16×16, 32×32 and 48×48 px frames.
- `assets/brand/repository-concept.jpg`: earlier supplied 1536×1024 px JPEG preserved without any change, SHA-256 `4b5f4673e1eabe737913828fa54ec101c12d7fb1e4883581b9e8cd96a3f00964`.

The new source sheet is 1536×1024 pixels, SHA-256
`5b01ec2dcf793ffc28335e2da1ce6842b8767aa6c1727ceec4a72f983ae98c50`.
Crop boxes `(left, top, right, bottom)` in pixels, exclusive right/bottom:
profile `(1232, 633, 1402, 803)`, favicon `(1423, 721, 1500, 798)`.
The JPEG's light background and colors are retained. Surrounding labels and
neighboring projects are excluded. Crop coordinates and asset hashes are also
recorded in `assets/brand/portfolio-brand-manifest.toon`.

## 📱 Home screen and shortcuts (2026-11-13)

- `manifest.webmanifest` gives the label `🧬 myon` and the existing 48×48 and 170×170 px PNGs. It sets `start_url`/`scope` `./`, so the shortcut opens `index.html`, and `display: browser`, so the portfolio opens in the browser and the other repositories' Pages keep their back button. Chromium reports nothing missing, only that this is a shortcut rather than an app window. A one-word change (`minimal-ui`) would make it an installable app.
- iOS reads the same 170×170 px icon (`apple-touch-icon`) and label (`apple-mobile-web-app-title`) from `index.html`; nothing is upscaled.
- The one tool screen (`tools/index.html`) links no manifest, so its shortcut opens the screen itself. `render_shell()` in `scripts/project_pages.py` gives it the label `🧰 道具` (it fits under the icon) and the portfolio icons. The framed HTML import's CSP has `img-src 'self'`, so its images load.
- `tests/test_site.py` (📱 home screen) checks all of this, and also that every local link and asset resolves. The Chromium part records `test-results/home-screen/home-screen-shortcut-<UTC>.gif`.

## 概念図の確認メモ（2026-10-22）

今回指定された新しい概念図を、そのまま README に掲載しました。
CI・再利用、テスト／レンダリング／記録、GitHub Pages での公開が明記され、
README と [site.md](site.md) の Profile・Projects の内容と対応しています。
そのうえで、残る確認点だけを記録します。図や本文は勝手に修正していません。

- **主な言語**：新しい図も Python / Go / TypeScript の表記です。いまの Languages は Python / Node.js / Bash / TypeScript / Go で、Flutter / Dart は Tools & Infra にあります。Languages のバーは公開・非アーカイブの Linguist バイトに基づく正規化（[skills.md](skills.md)）で、Go / TypeScript は現行の分量より経歴の残差として低めに残しています。Domain・Tools、職歴の本文はリポジトリの比率だけでは変えません。
- **扱う対象**：図は生命科学を起点にしていますが、現在の活動には Aoi 系の野球データ研究、開発者向けの単一ファイルツール、LLM / MCP の実験も含まれます。詳しい現状は [site.md](site.md) の 🧑‍💻 Profile の `currentFocus` と 📦 Projects を参照してください。
- **成果と目標**：「医療・創薬への貢献」などの Impact は、確認済みの実装実績と同一視せず、目指す方向として読むのが安全です。

親プロフィール README の自動生成部分と公開用 `profile.json`・`projects.json` は、
共通の正本 [front-profile-projects.toon](front-profile-projects.toon) から作ります。今後図の文言を見直す場合は、マージ済みの正本を
改めて確認してください（[SSOT](ssot.md)）。
