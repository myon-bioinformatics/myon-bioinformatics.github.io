# ⚛️ 分子ビューア

PDB・mmCIF・SDF・XYZ のファイルか PDB ID の原子を 3Dmol で回し、📏 SSIS が原子の距離を数えて DRAgoWing が図にします。ファイルは端末の中だけで読みます。

```toon
app: molecule
```

## ❓ 使い方

| 操作 | できること |
| --- | --- |
| 📂 開く | PDB・mmCIF・SDF・MOL2・XYZ のファイルを読む（端末の外へ出ない） |
| 🔎 PDB ID → ⬇️ RCSB | PDB ID から構造を取り寄せる |
| 表示・色 | 🍡 球棒・🦯 棒・⚪ 球・〰️ 線、⚛️ 元素色・🧬 鎖色 |
| 🔄 📷 | 回し続ける・PNG で保存 |
| 📏 計測 | SSIS が原子の距離を数え、DRAgoWing が図にする |
| 🔗 | 候補線（推定した相互作用）を出す・消す |

候補線と原子間の関係は座標から計算した候補で、結合の確定ではありません。

## 💡 ヒント

```toon
hints[3]{target,title,text}:
  "#molecule-id",PDB ID,PDB ID を入れて ⬇️ RCSB を押すと、構造を取り寄せます。
  "#molecule-measure",📏 計測,原子どうしの距離を数えて、近い組を図と表にします。
  "#molecule-links",🔗 候補線,推定した相互作用の線を出し入れします。確定した結合ではありません。
```
