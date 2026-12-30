# 制度・申請支援：令和8年分の医療費控除（通常方式）

全国共通の判断と自治体ごとの差分を分ける最初の検証。個人名・識別番号は概算には不要。必要な項目だけを聞き、値の範囲が分かれば厳密な範囲を返す。書類作成に進むときはその書式の必要項目だけを追加する。制度固有の判断は公式資料の適用年と版に限り、自治体独自の条件・実申告・還付金・公式受理は未判定。全国共通の原稿を複写して自治体別計算器を作らない。手続候補から明らかな対象外を除き、未確認の事実を明示し、次の質問は候補を絞る効果と答えやすさで選ぶ。

正規の出典・パラメータ・必要情報・明細書への対応を同一のTOONに記述する。Aoi unitcalcの厳密な円の次元と有理数演算を再利用し、ONTOの表グラフへの投影も同じ原稿から得る。給付金は対応する支出ごとに上限があり、余剰を別の支出に流用しない。額だけから対象医療費・生計・支払年を推測しない。受け取り見込値は概算であり確定後の訂正が必要。端数処理の根拠をこの検証では確定できていないため、1円未満を含む結果は勝手に丸めず上下の整数境界を示す。

```toon
schema: application-assistance/1
procedure: jp-medical-expense-deduction-ordinary
title: 医療費控除（通常方式）
jurisdiction: JP
tax_year: 2026
source_state: verified
verified_at: "2026-12-30"
keywords[7]: 医療費,医療費控除,医療保険,高額療養費,所得控除,確定申告,領収書
parameters[3]{id,label,value,unit}:
  threshold_cap,閾値上限,100000,JPY
  income_rate,総所得金額等への割合,"1/20","1"
  deduction_cap,控除上限,2000000,JPY
sources[3]{id,label,url,revision,region,sha256}:
  rule,国税庁No.1120,https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1120.htm,令和8年4月1日現在法令等,contents,49eff0c0e807dbd45872b2b02bb3533bd8081757e8a1acbe0f2b2810e0db1785
  worksheet,令和8年分の計算欄,https://www.nta.go.jp/taxes/shiraberu/shinkoku/tebiki/2026/03/order3/3-3_24.htm,令和8年分,contents,17477e2071d171cdff69fa9a0fd96e78bc7f5c56919ec1402e5f6860bc61b3c4
  guide,令和8年分の明細書記載要領,https://www.nta.go.jp/taxes/shiraberu/shinkoku/tebiki/2026/06/6_01.htm,令和8年分,contents,c6ab3631759db2d9b42f61a160bfa1eadb85ff860feba690dd417a7d56e19aa2
inputs[8]{id,label,stage,source,ask_order,help}:
  tax_year,支払った年,calculation,rule,10,申告する年ではなく実際に払った年
  method,控除の方式,calculation,rule,20,通常方式とセルフメディケーション方式は選択
  expense_groups,医療費のまとまり,calculation,guide,30,対応する補填の目的ごとに整理。全額不明でも範囲が分かれば入力
  eligible,申告者負担・対象医療費・生計・支払年,calculation,rule,40,対象要件を個別確認する
  paid_yen,実際に払った対象医療費,calculation,rule,50,給付原因が対応するまとまりごとに入力
  reimbursement_yen,対応する補填額,calculation,guide,60,補填なしなら明示して0円。他の支出から余剰を引かない
  reimbursement_status,補填の確定状況,calculation,worksheet,65,未確定なら見込額と確認後の訂正を区別
  total_income_yen,総所得金額等,calculation,worksheet,70,給与収入の額とは異なる。第一表12欄等と分離課税の所得を確認
outputs[7]{id,label,form_cell,source,input_refs,quantity_refs,parameter_refs}:
  A,対象支払額,A,worksheet,paid_yen,,
  B,対応する補填額,B,worksheet,reimbursement_yen, A,
  C,差引額,C,worksheet,,A|B,
  D,総所得金額等,D,worksheet,total_income_yen,,
  E,所得割合額,E,worksheet,,D,income_rate
  F,差し引く金額,F,worksheet,,E,threshold_cap
  G,所得控除額,第一表28欄,worksheet,,C|F,deduction_cap
forms[3]{id,label,stage,source,help}:
  statement,医療費控除の明細書,document,guide,領収書等に基づいて作成する書類。概算に不要な記名等はこの段階で必要項目だけ聞く
  tax_return,所得税の確定申告書,document,worksheet,通常方式の計算結果は第一表28欄へ。申告可否や還付額は別判定
  receipts,領収書等の保存,preparation,rule,原則5年間保管。医療費通知で省略できる条件は公式案内を確認
submission_url: https://www.keisan.nta.go.jp/
graph:
  type: Procedure
  name: title
  nodes[5]{table,id,type,name}:
    inputs,id,Information,label
    parameters,id,Constant,label
    outputs,id,Quantity,label
    sources,id,Source,label
    forms,id,Document,label
  edges[6]{table,column,relation,type,split}:
    inputs,source,derivedFrom,Source,
    outputs,source,derivedFrom,Source,
    outputs,input_refs,uses,Information,|
    outputs,quantity_refs,uses,Quantity,|
    outputs,parameter_refs,uses,Constant,|
    forms,source,derivedFrom,Source,
```

公式資料の内容領域を正規化し、文字・リンク・画像代替ラベルの指紋を記録。変更や取得不能は未確認のままにし、現行の版に適合した計算と断定しない。監視では出典を再取得するだけで、個人の入力は扱わない。本人が必要な様式の作成に進んだ場合だけ、当該書類固有の必要項目を端末内に求める。一時キャッシュと明示的なファイル保存を分離し、外部送信や無関係な履歴への記録はしない。
