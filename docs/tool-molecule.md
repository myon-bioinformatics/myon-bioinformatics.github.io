# ⚛️ 分子ビューア

PDB・mmCIF・SDF・XYZ のファイルか PDB ID の原子を 3Dmol で回し、📏 SSIS が原子の距離を数えて DRAgoWing が図にします。ファイルは端末の中だけで読みます。

```toon
app: molecule
words[80]{name,text}:
  geometry-contact,📏 すべて
  hydrogen-bond-candidate,🔗 水素結合
  salt-bridge-candidate,⚡ 塩橋
  disulfide-candidate,🟡 S–S
  phosphate-contact-candidate,⚡ リン酸基
  ionic-contact-candidate,⚡ イオン性
  metal-coordination-candidate,🧲 金属配位
  metal-contact,🧲 金属
  rna-wc-edge-candidate,🧬 WC型接触
  rna-wobble-edge-candidate,🧬 G–U型接触
  water-contact,💧 水
  hetero-contact,🧪 HETATM
  interface-contact,🤝 鎖間
  open,📂 開く
  structure,⚛️ 分子構造
  fetch,⬇️ RCSB
  style,表示
  ballstick,🍡 球棒
  stick,🦯 棒
  sphere,⚪ 球
  line,〰️ 線
  color,色
  element,⚛️ 元素
  chain,🧬 鎖
  spin,回転
  measure,📏 計測
  links,候補線（推定相互作用）の表示切替
  status,📂 PDB・mmCIF・SDF・MOL2・XYZ か 🔎 PDB ID（📂 は端末の外へ出ない）
  view,分子の 3D 表示
  summary,原本・構成情報
  composition,構成元素
  composition_title,⚛️ 構成元素
  composition_note,表示モデルの原子数による割合（未表示・未記録の原子は含まない）。鎖色の場合も凡例は元素色。
  sources,公式原本の出典
  sources_title,📖 原本と公式情報
  no_source,原本未選択
  rcsb,RCSB公式情報
  deposited,登録された接続注釈（全文）
  deposited_note,注釈は原本に記録された値をSSISが転記します。原本にない結合は補完せず、記録がなくても結合の不在を意味せず、登録された接続種別も実験による結合の確定を意味しません。
  deposited_list,原本の接続注釈全件
  sources_note,RCSBの公式記録と、SSISが座標から計算した候補は別情報です。ローカルファイルの公式登録や結合種は推定しません。
  measuring,📏 計測（SSIS · DRAgoWing）
  relationships,原子間の関係（候補）
  relationships_note,SSIS の原本座標・候補の最短300件まで。表示モデルに限らず、結合の証明ではない。
  kinds,接触の分類
  candidates,種類別の推定候補
  candidates_note,各分類はSSISの座標・部位等による候補で、確定した結合ではありません。RNAのWC型・G–U型は原子部位の近接候補で、塩基対の確定ではありません。同じ原子対は複数の分類に属することがあります。グラフで種類を選ぶと、その分類の原子対を再取得します。座標と距離の単位はÅです。
  others,その他の接触
  noscript,3D 表示には JavaScript が必要です。
  atoms_share,"{count} 原子 · {share}%"
  element_total,"表示モデル · {count} 原子（Jmol 元素色）"
  official,"RCSB PDB ID {id} · 公式の原本mmCIFと構造注釈（SSISの推定接触とは別）"
  local,"端末から読み込んだ原本: {name} · PDB公式登録由来とは未確認"
  rcsb_structure,RCSB PDB 構造と公式注釈
  rcsb_mmcif,RCSB 原本mmCIF
  conn_type,"型 {type}"
  conn_distance,"登録距離 {distance} Å"
  conn_line,"原文行 {line}"
  counted,"{title} · {count} 件"
  atom,"モデル {model} / {chain}鎖 {residue}{residue_id} / {element} {name}{altloc} #{id} · ({xyz}) Å"
  relation,"{ends} ｜ {distance} Å ｜ {kinds}（未確定）"
  other_candidate,📏 その他の接触候補
  shown,"{title}（表示中 {count} 件）"
  contacts,"{count} 接触"
  nearest,"（最短 {count}）"
  atoms,"⚛️ {count} 原子"
  no_atoms,原子がありません
  loaded,"⚛️ {name} · {atoms} 原子 · 🧬 {chains} 鎖"
  measure_ready,📏 で SSIS が距離を数える（🐍 初回は Python を読み込む）
  measure_formats,📏 SSIS の計測は PDB / mmCIF
  unsupported,"未対応の形式: {name}"
  pdb_id_rule,PDB ID は 4 文字（例 1CRN）
  preparing,⏳ 🐍 Python（Pyodide）と SSIS を準備中…
  sha_mismatch,原本SHA-256が一致しません
  source_elements,"SSIS 原本 · {count} 原子（全モデル・代替位置を含む）: {elements}"
  element_share,"{symbol} {count}（{share}%）"
  pick_hint,🎯 📏 の棒で距離、🏷️ の棒で種類を選ぶと、その原子が光る（両方なら両方に当てはまるもの）
  measured,"📏 {contacts} 接触（≤ {cutoff} Å）· ⚛️ {atoms} 原子 · 🧬 {chains} 鎖{interfaces} · 🔗 {lines} · 幾何だけの候補（結合の証明ではない）"
  lines_all,"{count} 本"
  lines_some,"{count}／{listed} 本（最短から）"
abbr[6]{name,text}:
  PDB,Protein Data Bank
  mmCIF,macromolecular Crystallographic Information File
  SDF,Structure-Data File
  MOL2,Tripos Mol2
  XYZ,Cartesian coordinate format
  RCSB,Research Collaboratory for Structural Bioinformatics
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
