# PDF文字層の再利用可能な合成検査資産

`pdf-text-replay.toon.zlib` は自作の7文字列、文字座標、枠、破線、空の記入欄を含む既存PDF工房座標スキーマの検査データである。東京都の原本・実文字層・フォント・学習済みモデルは含めない。実帳票の観測値は [Aoi #680](https://github.com/myon-bioinformatics/Aoi/pull/680) に分離した。

- TOON 907 B → zlib/DEFLATE 475 B（gzip比較487 B）。復元後SHA256: c31d6b74858bef698fdc27acc675e9a69b1a3e5d19818a7945c413d75fb734b0。
- 圧縮済みSHA256: c16a0d9823a56355044e30d18a8992ef13e580c80ce9b0a99114d34b25c9b352。
- BTKなどの利用元では固定SHAのこのファイルだけをvendor配置し、標準ライブラリ `zlib.decompress`（ブラウザなら標準 `DecompressionStream("deflate")`）と既存Ironmate TOONを利用する。試験ではSHA256・文字列・座標を独立に照合する。本番の全PDFを解析できるという意味ではない。
- Portfolioの回帰検査では既存 `pdf_geometry_svg` を通す。実原本の精度・OCRと可逆バイト列の回帰は別々に扱う。
