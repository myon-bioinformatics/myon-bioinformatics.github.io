# 🧭 行政手続き候補ナビの原稿

🧰 の候補ナビが読む表です。制度を足す・直すときは、この原稿だけを直します（Python には制度の条件も金額も書きません）。

- `needs` が全部そろうと「見込みあり」、1つでも外れると対象外、まだ分からない物があると「要確認」です。`any` は、どれか1つでよい条件です。
- `else` のある `any` は、どれも当たらなくても対象外にしません。「要確認」に残し、`else` の文（例外で対象になる場合）を見せます。
- 概算の `when` は「全部そろったときだけ見せる」、`unless` は「どれか1つでも当たれば見せない」です（` & ` で並べます）。
- `quotes` は、公式ページの本文にそのままある句です。改正を機械で見つけるために突き合わせるので、言い換えません。
- `tests` は、条件と概算の見本です。`amount` は `amounts` の最初の式の値です。
- 全国共通の制度だけを書き、自治体で違うところは `check` に書きます。

## 🗂️ 出来事

```toon
events[16]{id,emoji,label}:
  ev_medical,🏥,病院代・薬代がかかった
  ev_sick,🤒,病気やけがで休んだ
  ev_birth,👶,妊娠・出産
  ev_child,🧒,子どもを育てている
  ev_study,🎓,学費がかかる
  ev_left_job,💼,仕事を辞めた・失った
  ev_care,🧓,介護が要る
  ev_disability,♿,障害・長く続く病気
  ev_death,🕊️,家族が亡くなった
  ev_pension,📮,年金が近い・受けている
  ev_home,🏠,家を買った・直した・売った
  ev_disaster,🌪️,災害・盗難
  ev_money,💸,生活費・家賃・保険料が苦しい
  ev_donation,🎁,寄附・ふるさと納税
  ev_support,👪,離れた家族を養っている
  ev_move,📦,引っ越し・結婚・離婚
```

## ❓ 聞くこと

`cuts` は、数を正確に知らない人に見せる範囲の切れ目、`cost` は答える手間（1 はすぐ、5 は書類を集める）です。

```toon
facts[159]{id,kind,ask,note,unit,choices,cuts,cost}:
  age,number,あなたは何歳ですか,"",歳,"",15|20|30|40|45|60|65|70|75,1
  insurance,choice,いまの健康保険はどれですか,資格確認書かマイナポータルで分かる,"","kenpo:会社の健康保険（本人）|family:家族の扶養|kokuho:国民健康保険|kouki:後期高齢者医療（75歳以上など）|none:入っていない","",1
  work,choice,いまの働き方はどれですか,"","","employee:雇われている|self:自営・フリー|none:仕事をしていない|student:学生","",1
  koyou,yesno,雇用保険に入っていますか（いましたか）,給与明細に雇用保険料があれば入っている,"","","",2
  salary,number,給料の年収はいくらですか,源泉徴収票の「支払金額」,円,"",1000000|2000000|2971428|3700000|5000000|7700000|11600000,2
  taxed,yesno,その年に所得税を納めていますか,源泉徴収票の「源泉徴収税額」が0円でなければ、はい,"","","",2
  nontax,yesno,世帯の全員が住民税非課税ですか,住民税の通知書か課税証明書,"","","",2
  single_parent,yesno,ひとり親ですか,"","","","",1
  parent_shogai,yesno,父か母のどちらかに重い障害がありますか,ひとり親でなくても、児童扶養手当の対象になり得る。等級は市区町村で確かめる,"","","",2
  yoikusha,yesno,親に代わって子を育てていますか,祖父母やおじ・おばなどが、親のいない子や親と暮らせない子を育てている場合,"","","",1
  medical_paid,number,1年間に払った医療費は、家族の分も合わせていくらですか,領収書か医療費通知の合計,円,"",1|50000|100001|200000|300000|500000|1000000,3
  medical_month,number,一番多かった月の病院代（保険がきく分）はいくらですか,"領収書の「保険分」の負担額。同じ健康保険の家族と全部の病院の分を足す（70歳未満は1か所21,000円以上の分だけ）。食事代・差額ベッド代は入れない",円,"",22001|36901|44401|61501|85801|180000|300000,3
  kogaku_many,yesno,この12か月で、高額療養費に当たった月が前に3回以上？,今月より前の11か月で数える。健康保険からの支給決定通知書やマイナポータルで分かる,"","","",2
  reimbursed,number,保険金や高額療養費で戻った額はいくらですか,医療費に対して受け取った額,円,"",1|50000|100000|300000,3
  otc_paid,number,対象の市販薬に1年でいくら払いましたか,レシートに「セルフメディケーション税制対象」の表示がある薬の合計,円,"",12001|30000|60000|100000,4
  health_check,yesno,その年に健診か予防接種を受けましたか,勤め先の健診・市区町村のがん検診・インフルエンザの予防接種など。申告する本人が受けたもの,"","","",1
  high_cost_plan,yesno,入院や手術など高い医療費の予定がありますか,これから、または今月中に窓口で払う分,"","","",1
  myna_card,yesno,病院でマイナ保険証を使っていますか,マイナンバーカードを健康保険証として使っているか,"","","",1
  care_paid,number,介護サービスに1年でいくら払いましたか,毎年8月から翌年7月まで。介護保険の1〜3割負担の分で、同じ医療保険の世帯の合計,円,"",1|95001|340000|670000,4
  work_injury,yesno,仕事中か通勤中のけが・病気ですか,仕事が原因の病気も含む,"","","",1
  tokubetsu_kanyu,yesno,労災保険に特別加入していますか,自営・フリーランス・役員などが、団体を通して自分で入る労災保険,"","","",2
  sick_days,number,仕事を何日休みましたか,最初の連続3日間（土日・有給を含む）を入れた日数,日,"",4|14|30|90,2
  pay_stopped,yesno,休んだ日の給料が出ない、または減りましたか,給与明細で確認。減っただけの場合も「はい」,"","","",2
  shobyo_keizoku,yesno,会社の健康保険に1年以上入り、退職日も病気で休んでいた？,退職日までに、病気やけがで続けて3日休んだ後だった場合。辞めた後の保険は問わない,"","","",2
  brace_made,yesno,医師の指示で装具や治療用眼鏡を買いましたか,コルセット・足底装具・弾性ストッキング・子どもの弱視用眼鏡など,"","","",1
  paid_full,yesno,保険を使えず医療費を全額払いましたか,保険の切り替え中に自費で受診したときなど,"","","",1
  full_paid,number,全額自分で払った金額はいくらですか,装具代や、保険を使わずに払った医療費の領収書の合計,円,"",10000|30000|100000|300000,3
  within_2y,yesno,払った日の翌日から2年以内ですか,領収書の日付で確認,"","","",2
  abroad_care,yesno,海外で急な病気やけがの治療を受けましたか,旅行中や赴任中のやむを得ない受診。治療が目的の渡航は「いいえ」,"","","",1
  nanbyo_dx,yesno,指定難病と診断されていますか,病名が指定難病の一覧にあるか、医師に確認,"","","",1
  nanbyo_severe,yesno,医師から重症度の基準を満たすと言われましたか,病気ごとの重症度分類。難病指定医に確認,"","","",3
  nanbyo_high,yesno,"医療費の総額が月33,330円を超えた月が3回以上ですか",この12か月で、3割負担なら窓口で約1万円の月。その難病の治療分,"","","",3
  mental_visit,yesno,心の病気やてんかんで通院を続けていますか,うつ病・統合失調症・依存症・発達障害・認知症など。入院は含まない,"","","",1
  mental_severe,yesno,「重度かつ継続」に当たりそうですか,統合失調症・うつ病などの気分障害・てんかん・依存症・認知症など、または高額療養費に多く該当する人。医師に確認,"","","",3
  shotokuwari_over,yesno,市町村民税の所得割は、合わせて年23万5千円以上？,同じ健康保険に入る家族の合計。課税証明書で分かる。3人世帯で年収約833万円が目安,"","","",3
  babies,number,生まれる（生まれた）赤ちゃんは何人？,双子なら2。母子健康手帳の冊数でも分かる,人,"",1|2|3,1
  preg85,yesno,妊娠4か月（85日）以降の出産？,これからの出産予定も「はい」。死産・流産も85日以降なら含む,"","","",1
  birth_leave,yesno,出産のために仕事を休む（休んだ）？,産前産後の休み。その間の給料が出ない・減る場合に「はい」,"","","",1
  sankyu_taishoku,yesno,健康保険に1年以上続けて入り、産休に入ってから辞めた？,会社の健康保険の本人だった場合。退職日に出勤していないことも要る,"","","",2
  pay_month,number,休む・短くする・辞める前の月給（額面）はいくらですか,給与明細の総支給額（税・保険料を引く前、賞与は除く）,円,"",150000|200000|250000|300000|400000|500000,3
  ikukyu,yesno,育児休業を取る（取った）？,1歳前後までの子のための休み。父母どちらでも,"","","",1
  youngest_age,number,一番下の子はいま何歳？,これから生まれるなら0,歳,"",1|2|3|7|13|16|19,1
  tanshuku,yesno,育児で勤務時間を短くして給料が減った？,週の所定労働時間を短くする時短勤務。残業が減っただけは含まない,"","","",1
  pay_short,number,時短中の月給はいくら？,時短をしている月の給与明細の総支給額,円,"",100000|150000|200000|250000|300000|400000,3
  heartbeat,yesno,病院で赤ちゃんの心拍を確認した？,妊娠の届出や母子健康手帳を受け取るころの健診。過去に確認済みでも「はい」,"","","",1
  kids,number,高校生年代までの子は何人？,18歳になって最初の3月31日まで。妊娠中なら生まれてくる子も数える,人,"",1|2|3|4,1
  kids_u3,number,そのうち3歳未満の子は何人？,妊娠中なら生まれてくる子も数える,人,"",0|1|2,1
  kids_19to22,number,大学生年代で養っている子は何人？,高校生年代の後、22歳になって最初の3月31日まで。生活費などを親が負担している子,人,"",0|1|2,1
  shotoku,number,ひとり親本人の前年の所得は？,給与なら源泉徴収票の給与所得控除後の金額から18万円（10万円＋8万円）を引き、受け取った養育費の8割を足す,円,"",1070000|1450000|1830000|2460000|2840000|3220000,4
  kokunen1,yesno,国民年金を自分で納めている？,自営・フリー・無職・学生など（第1号）。会社の厚生年金や、会社員の配偶者の扶養なら「いいえ」,"","","",1
  stu_elem,yesno,小学校か中学校に通う子がいる？,春に小学校へ入る子がいる場合も「はい」,"","","",1
  stu_high,yesno,高校などに通う（入る）人がいる？,高校、高専の1〜3年、専修学校の高等課程、特別支援学校の高等部など,"","","",1
  hs_done,yesno,その人は前に高校を卒業している？,別の高校を卒業済みなら「はい」,"","","",1
  hs_fee,number,高校の授業料は年にいくら？,入学金・教材費・施設費は除く。学校の案内か納付書,円,"",118800|337200|457200,3
  stu_univ,yesno,大学・短大・専門学校に通う人がいる？,高専の4・5年、これから進学する高校生も「はい」,"","","",1
  kids_support,number,親が扶養している子は何人？,税金の扶養に入っている子の数（年齢は問わない）。学生本人も数える,人,"",1|2|3,1
  house_income,number,学生の父母の年収は合わせていくら？,税・保険料を引く前。源泉徴収票の支払金額,円,"",2950001|3950001|4610001|8240001,3
  univ_fee,number,大学などの授業料は年にいくら？,入学金は除く。学校の案内か納付書,円,"",540000|700000|1000000,3
  todoke_done,yesno,出生届をもう出した？,まだ生まれていないなら「いいえ」,"","","",1
  left_days,number,辞めた日から何日たちましたか,退職日の翌日を1日目と数える。離職票や退職証明書の退職日,日,"",14|21|30|180|366|1462|2192,1
  left_age,number,仕事を辞めた日は何歳でしたか,65歳の誕生日の前々日までに辞めた人は、64歳として扱われる,歳,"",30|45|60|65,1
  leave_reason,choice,辞めた理由はどれに近いですか,離職票-2の離職理由の欄。最後はハローワークが判断する,"","company:倒産・解雇・雇い止めなど会社の都合|reasoned:病気・妊娠・介護・転居などやむを得ない事情|own:自分の都合（転職など）|retire:定年・自分から望んだ契約満了","",1
  koyou_months,number,辞める前2年間の雇用保険は何か月,給与明細で雇用保険料が引かれていた月を数える。離職票-2にも働いた日数が載る,か月,"",6|12,2
  koyou_years,number,雇用保険に通算何年入っていましたか,前の会社の分も足せることがある。正確な期間はハローワークの支給要件照会で分かる,年,"",1|2|3,2
  unable30,yesno,30日以上続けて働けない状態ですか,病気・けが・妊娠・出産・3歳未満の育児・親族の介護などのとき,"","","",1
  encho_done,yesno,失業手当の受給期間を延ばす手続きをしましたか,病気・妊娠・出産・育児・介護・定年などで、ハローワークに受給期間の延長を申請した場合,"","","",2
  new_job,yesno,1年を超えて働く次の仕事が決まった,雇用契約書や採用通知の契約期間。自分で事業を始めた場合も含む,"","","",1
  left_third,yesno,失業手当の日数が3分の1以上残る,雇用保険受給資格者証の所定給付日数と残日数,"","","",3
  daily_benefit,number,失業手当の1日分はいくらですか,雇用保険受給資格者証の基本手当日額,円,"",3000|4000|5000|6000|6745,3
  days_total,number,失業手当は全部で何日分ですか,雇用保険受給資格者証の所定給付日数,日,"",90|120|150|180|240|330,3
  days_left,number,失業手当はあと何日分残っていますか,雇用保険受給資格者証の残日数（就職する前の日で見る）,日,"",30|60|90|120|180|240,3
  want_training,yesno,資格や仕事の講座を受けたいですか,受講中・修了したばかりも含む,"","","",1
  course_designated,yesno,国の指定を受けた講座ですか,学校の案内か、厚生労働省の講座検索で『教育訓練給付』の指定を確かめる,"","","",3
  encho_kunren,yesno,辞めた後、30日以上受講を始められない時期がありましたか,妊娠・出産・育児・病気などのとき。期間を延ばす申請がハローワークで要る,"","","",2
  course_fee,number,受講料はいくらですか,入学料と受講料。領収書か学校の案内,円,"",20000|100000|300000|500000|800000,2
  jobless_benefit,yesno,失業手当をもらえる資格がありますか,ハローワークで受給資格があると言われた、または今もらっている,"","","",2
  income_month,number,あなたの今の月収はいくらですか,アルバイトや年金なども含む。無ければ0,円,"",80000|150000|250000,1
  household_income_month,number,家族全員の月収の合計はいくら,同居や生計を同じくする家族の分も足す,円,"",300000|400000,2
  household_assets,number,家族全員の預貯金などの合計はいくら,預貯金・株などの合計。通帳で確かめる,円,"",1000000|3000001,2
  kenpo2m,yesno,会社の健康保険に2か月以上入っていた,辞める日まで途切れずに。前の会社の分も1日も空いていなければ足せる,"","","",1
  next_insurance,choice,辞めた後の健康保険はどうしますか,まだ決めていなければ『決まっていない』,"","new_company:次の会社の健康保険に入る|family:家族の扶養に入る|nini:前の健康保険を続ける|undecided:決まっていない・国民健康保険","",1
  pension1,yesno,国民年金の保険料を自分で払う立場？,会社の厚生年金にも、配偶者の扶養（第3号）にも入っていない人,"","","",1
  kokunen_minou,yesno,この2年ほどに、払っていない国民年金の月がありますか,ねんきんネットか、年金機構からの納付書・催告状で分かる,"","","",2
  dependents,number,税の扶養に入れている家族は何人,前年分の源泉徴収票か確定申告書。いなければ0,人,"",0|1|2|3,2
  income_net,number,前年の所得（控除後）はいくらですか,給与だけの人は給与所得控除後の金額から、社会保険料控除と扶養の控除を引いた額。源泉徴収票,円,"",670000|880000|1280001|1680000,4
  company_bankrupt,yesno,会社が倒産したか、動いていませんか,破産などの手続に入った、または事業が止まり再開の見込みも払う力もない,"","","",2
  unpaid_pay,number,未払いの給料と退職金はいくらですか,辞める6か月前から後に支払日が来た分。賞与は除く,円,"",20000|500000|1100000|2200000|3700000,3
  year_adjusted,yesno,辞めた年の年末調整は済みましたか,同じ年に再就職した会社で済ませたか。源泉徴収票の年調年税額の欄,"","","",2
  withheld_tax,number,辞めた年に引かれた所得税はいくら,源泉徴収票の源泉徴収税額,円,"",0|10000|50000|100000|200000,3
  care_age,number,介護が要る人は何歳ですか,本人か家族、介護を受ける人の年齢,歳,"",40|65|75,1
  care_tokutei,yesno,介護の原因は老化に伴う病気ですか,末期がん・脳卒中・関節リウマチ・若年性認知症・パーキンソン病など、国が決めた16の病気。40〜64歳だけ関係,"","","",2
  care_level,choice,要介護認定の結果は？,介護保険の保険証（被保険者証）に書いてある,"","none:まだ申請していない|denied:非該当だった|shien:要支援1・2|kaigo:要介護1〜5","",1
  care_home,yesno,介護を受ける人は自宅で暮らしていますか,施設に入所中なら「いいえ」。入院・入所中でも、家に戻る予定なら「はい」,"","","",1
  care_reform,yesno,手すりや段差の工事をこれからしますか,もう終わった工事は「いいえ」。滑りにくい床・引き戸・洋式便器への取り替えも含む,"","","",1
  reform_cost,number,その工事はいくらかかりそうですか,工事の見積書を見る,円,"",50000|100000|200000,3
  care_month,number,同じ月に払った介護サービス代は？,領収書の自己負担額を世帯で合計。食費・部屋代・福祉用具の購入費・住宅改修費は入れない,円,"",15001|24601|44401|93000,4
  care_low,yesno,世帯全員が非課税で、本人の年金などは年82.65万円以下？,年金収入とその他の所得の合計。生活保護を受けている場合も「はい」,"","","",3
  care_leave,yesno,家族の介護で会社を休む（休んだ）？,2週間以上つきっきりの介護が要る家族のために、介護休業を取る場合,"","","",1
  koyou_12m,yesno,この2年で12か月以上働いていますか,雇用保険に入って、給料の出た日が11日以上ある月を数える。11日無くても80時間以上働いた月は数える,"","","",2
  wage_month,number,休む前の1か月の給料は？（税引き前）,給与明細を見る。ボーナスは入れない,円,"",150000|250000|350000|546600,3
  shoshin_pension,choice,初めて病院に行った日の年金は？,その障害の原因の病気やけがで、最初に医師にかかった日に入っていた年金,"","kousei:厚生年金（会社員・公務員）|kokumin:国民年金（自営・学生・扶養の配偶者など）|under20:20歳になる前だった|over60:60〜64歳で年金に入っていなかった|other:どれでもない","",3
  shoshin_months,number,初めて病院に行ってから何か月ですか,その障害の原因の病気やけがで、最初に医師にかかった日から数える,か月,"",6|18,2
  shogai_fixed,yesno,透析・人工関節・ペースメーカーなどですか,人工弁、人工肛門、手足の切断、在宅酸素、症状が固定した場合も「はい」,"","","",1
  nenkin_paid,yesno,その日より前の年金保険料は納めていた？,免除・猶予も「はい」。初診日の前々月までの1年に未納がなければ「はい」,"","","",3
  shogai_kyu,number,障害の重さは次のどれに近いですか,1=ほぼ寝たきりで介助が要る、2=日常生活が大きく制限され働けない、3=働くのに大きな制限がある。手帳の等級とは別,級,"",2|3,2
  kids18,number,高校3年の年度末までの子は何人？,18歳になった年度の3月31日まで。障害のある子は20歳未満まで。亡くなった方の遺族年金では、その方の子,人,"",1|2|3,1
  shogai_kind,choice,どんな障害・病気ですか,一番困っているもの,"","body:体（手足・目・耳・内臓など）|intellect:知的障害|mental:心の病気・発達障害・てんかんなど|other:それ以外","",1
  techo_have,yesno,障害者手帳を持っていますか,介護・障害のある本人の、身体・療育・精神の手帳のどれか,"","","",1
  shogai_family,yesno,障害や介護の人は、あなたか扶養の家族？,扶養＝生計が同じで所得の少ない配偶者や親族。16歳未満の子も含む,"","","",2
  shogai_age65,yesno,障害や介護の人は65歳以上ですか,手帳がなくても市区町村の認定書で税の控除を受けられる場合がある,"","","",1
  nenkin_years,number,年金に入っていた年数は？,20〜60歳の間で、会社員・扶養の配偶者・免除の期間も足す。ねんきん定期便で分かる。海外在住などの期間も足せることがある,年,"",10|20|30|40,3
  nenkin_claimed,yesno,老齢年金の請求はもう済みましたか,65歳からの分の請求が済んでいれば「はい」。65歳前から特別支給を受けている人は、65歳で出すはがきの請求書がまだなら「いいえ」,"","","",1
  nenkin_early,yesno,減っても65歳前から年金を受け取りたい？,60歳から請求できるが、年金額は減る,"","","",1
  tokubetsu,yesno,昭和41年4月1日以前生まれの女性で、厚生年金に1年以上？,生年月日と会社勤めの期間で決まる「特別支給」の年金。ねんきん定期便に受け取り始める年齢が載る,"","","",2
  kiso_kind,choice,いま受けている基礎年金は？,年金証書を見る,"","rorei:老齢基礎年金|shogai:障害基礎年金|izoku:遺族基礎年金|none:受けていない","",2
  nenkin_income,number,去年の年金とその他の所得の合計は？,障害年金・遺族年金は入れない。源泉徴収票や確定申告書を見る,円,"",826500|926501|4918001,4
  death_months,number,亡くなってから何か月たちましたか,相続の手続きは、亡くなったことを知った日から数える,か月,"",3|4|25|61,1
  dead_relation,choice,亡くなった方は、あなたの何にあたる？,内縁の夫・妻は年金では配偶者に含まれることがある,"","spouse:夫・妻|parent:父母|child:子|grand:祖父母・孫|sibling:兄弟姉妹|kin3:おじ・おば・おい・めい・子の配偶者など|other:それ以外","",1
  dead_living,yesno,亡くなった方と家計が一緒でしたか,同居や仕送りなど、生活費を共にしていた場合。亡くなった方の子が残されたときは、その子と家計が一緒（養育費を含む）でも「はい」,"","","",1
  dead_kousei,yesno,亡くなった方は会社員・公務員でしたか,"次のどれかなら「はい」: 亡くなった時に厚生年金に加入／加入中に初めて受診した病気やけがで、初診から5年以内／1・2級の障害厚生年金を受けていた／年金の期間が合わせて25年以上で会社勤めの時期がある","","","",2
  dead_pension,yesno,亡くなった方は年金を受けていましたか,老齢・障害・遺族のどれか,"","","",1
  dead_insurance,choice,亡くなった方の健康保険は？,保険証・資格確認書・マイナポータルで分かる,"","kenpo:会社の健康保険・共済（本人）|family:会社の健康保険・共済（家族の扶養）|kokuho:国民健康保険|kouki:後期高齢者医療（75歳以上など）|other:その他","",2
  dead_left3m,yesno,会社の健康保険をやめて3か月以内でしたか,亡くなった方が会社を辞めた後のとき。辞めた後も傷病手当金を受けていた場合も「はい」,"","","",2
  dead_filing,yesno,亡くなった方は確定申告が要る人でしたか,"自営・不動産収入、給与2,000万円超、年金400万円超、年金以外の所得20万円超など","","","",3
  debt_refuse,yesno,借金など、相続したくない物がありますか,借入・保証人・税の滞納など。財産も借金も全部受け継がない手続き,"","","",2
  income,number,1年間の所得の合計はいくらですか,源泉徴収票の「給与所得控除後の金額」や確定申告書の「所得金額等」の合計。給与の年収そのものではない,円,"",5000001|7500000|10000001|20000001,3
  home_buy,yesno,家を買う・建てる・大きく直すなどして住み始めましたか,新築でも中古でも「はい」。ローンでの増改築は、工事費が100万円を超えれば「はい」,"","","",1
  loan_10y,yesno,返済期間が10年以上の住宅ローンですか,ローンの契約書・返済予定表。親族や知人からの借入れは入らない,"","","",2
  loan_balance,number,年末の住宅ローン残高はいくらですか,金融機関の年末残高等証明書。家の取得価額の方が少なければその額,円,"",10000000|20000000|35000000|45000000,4
  floor_area,number,家の床面積はどれくらいですか,登記事項証明書の床面積。マンションは専有部分,㎡,"",40|50,3
  home_sell,yesno,住んでいた家を売りましたか,一緒に売った敷地も含む,"","","",1
  sell_lived,yesno,今の住まいか引っ越して3年目の年末前ですか,住まなくなってから3年を経過する日の属する年の12月31日までに売ったか,"","","",1
  sell_family,yesno,売った相手は親子・夫婦か、家計や住まいを共にする親族？,内縁の人や、自分が関係する会社も「はい」。別に暮らすきょうだい・親戚は「いいえ」,"","","",1
  sell_gain,number,家を売ったもうけはいくらですか,売った値段から、買った値段と売買の費用を引いた額（譲渡所得）,円,"",10000000|30000000|60000000,4
  donation_paid,number,1年間の寄附の合計はいくらですか,受領証明書、または寄附サイトの年間の証明書,円,"",2001|30000|100000,3
  donation_town,yesno,寄附先に市区町村や都道府県がありますか,ふるさと納税なら「はい」,"","","",1
  donation_places,number,寄附した自治体はいくつですか,同じ自治体に何回寄附しても1つと数える,か所,"","6",2
  tax_return,yesno,その年分の確定申告をしますか,医療費控除・住宅ローン控除の1年目・自営業の所得などで申告するなら「はい」,"","","",1
  loss_cause,choice,何で被害にあいましたか,詐欺・恐喝は雑損控除の対象外,"","nature:地震・台風・大雨など|fire:火災など|theft:盗難|embezzle:横領|pest:害虫など（シロアリなど）|fraud:詐欺・恐喝","",1
  loss,number,壊れた・盗られた物の損害はいくらですか,被害直前の時価で計算。住宅・家財・車は国税庁の「合理的な計算方法」も使える,円,"",100000|500000|1000000|5000000,5
  disaster_cost,number,取壊しや片付けにいくら払いましたか,災害で壊れた家・家財の取壊しや除去の領収書,円,"",50000|300000|1000000,4
  loss_half,yesno,家や家財の損害は価値の半分以上ですか,保険金などで補てんされる額を引いた損害額で比べる,"","","",3
  income_tax,number,その年の所得税はいくらですか,源泉徴収票の「源泉徴収税額」、または確定申告書の税額,円,"",50000|200000|500000,3
  home_damaged,yesno,住んでいる家に被害が出ましたか,壊れた・浸水したなど。持ち家でも借家でも,"","","",1
  home_damage,choice,り災証明書の被害の程度はどれですか,り災証明書の「住家の被害の程度」。まだなら「わからない」,"","zenkai:全壊|kaitai:半壊や敷地被害でやむなく全部解体|choki:長期避難世帯の認定|daikibo:大規模半壊|chukibo:中規模半壊|hankai:半壊|ichibu:準半壊・一部損壊","",3
  household,number,一緒に暮らす人は自分を入れて何人ですか,世帯の人数,人,"","2",1
  rent_trouble,yesno,家賃が払えない、住まいを失いそうですか,すでに住まいを失った場合も「はい」,"","","",1
  job_lost_2y,yesno,仕事や事業をやめて2年以内ですか,離職票、廃業届の日付など,"","","",1
  income_drop,yesno,休業などで自分のせいでなく減収しましたか,シフト減・休業など、自分の責任や都合でない減収,"","","",1
  savings,number,世帯の預貯金と手持ち金はいくらですか,通帳の残高と現金の合計,円,"",500000|1000001,2
  cant_borrow,yesno,必要なお金を他から借りにくいですか,銀行などから借りるのが難しいか,"","","",1
  can_repay,yesno,少しずつなら返していけそうですか,貸付けなので、返す見込みがあるかを見られる,"","","",1
  living_short,yesno,収入だけでは最低限の生活費に足りませんか,給料・年金・手当・仕送りを全部足しても足りないか,"","","",1
  assets_left,yesno,すぐ生活費に使える貯金や資産はありますか,ほとんど残っていなければ「いいえ」。住んでいる家や通勤の車は事情により認められる場合がある,"","","",1
  support_money,yesno,生活費や療養費をいつも送っていますか,銀行振込や現金書留の控えで示せるとよい,"","","",2
  support_age,number,養っている家族は何歳ですか,その年の12月31日の年齢,歳,"",16|19|23|70,1
  support_income,number,養っている家族の年間の所得はいくらですか,給与だけなら年収136万円以下で所得62万円以下、年収197万円以下で所得123万円以下。遺族年金は数えない,円,"",620001|850001|1230001,3
  address_change,yesno,住む場所（住所）が変わりますか,すでに変わった場合も「はい」,"","","",1
  move_filed,yesno,転入届か転居届をもう出しましたか,新しい住所の市区町村に出す届,"","","",1
```

## 💬 日常語

`pattern` に当たる言葉があると、`sets` の事実を受け取ります。`$1`・`$10000` は、拾った数に掛ける倍率です。

```toon
says[39]{sets,pattern}:
  ev_medical=yes,病院|入院|手術|医療費|治療|薬代|通院|歯医者|歯科|診察|検査代
  medical_paid=$10000,"(?:病院|入院|手術|医療費|治療|薬|歯)[^。、\\d]{0,12}([\\d.]+)万円?"
  medical_paid=$1,"(?:病院|入院|手術|医療費|治療|薬|歯)[^。、\\d]{0,12}([\\d.]+)円"
  ev_sick=yes,"休職|(?:病気|けが|ケガ|怪我|うつ|体調)[^。]{0,16}(?:休|働けな)"
  ev_sick=yes|work_injury=yes,"(?:仕事中|通勤中|勤務中)[^。]{0,16}(?:けが|ケガ|怪我|事故|骨折|転)"
  ev_birth=yes,妊娠|出産|お産|産休|生まれ|産ま|つわり
  ev_birth=yes|ikukyu=yes,育休|育児休業
  ev_child=yes,子ども|子供|こども|赤ちゃん|娘|息子|保育|児童|子育て
  ev_child=yes|single_parent=yes,"ひとり親|一人親|シングル(?:マザー|ファザー)|母子家庭|父子家庭"
  ev_study=yes,学費|授業料|奨学金|進学|大学|専門学校|高校|給食費
  ev_left_job=yes,"退職|離職|失業|無職|(?:仕事|会社|勤め|バイト|パート)[^。]{0,8}(?:辞め|やめ|失|なくな|無くな)|クビ|解雇|雇い止め|リストラ|倒産|転職"
  leave_reason=company,クビ|解雇|雇い止め|リストラ|倒産|会社都合
  leave_reason=own,自己都合
  ev_care=yes,介護|認知症|寝たきり|ヘルパー|デイサービス|老人ホーム|要支援
  ev_disability=yes,障害|障がい|難病|透析|人工関節|ペースメーカー|手帳|てんかん|うつ病
  ev_death=yes,亡くな|死亡|死ん|葬|相続|遺産|他界
  ev_pension=yes,年金(?!保険料)|定年
  ev_home=yes,"住宅ローン|マイホーム|(?:家|マンション|住宅|自宅)[^。]{0,8}(?:買|建て|購入|売|リフォーム|直し|改修)"
  ev_home=yes|home_buy=yes,"住宅ローン|(?:家|マンション|住宅|マイホーム)[^。]{0,8}(?:買|建て|購入)"
  ev_home=yes|home_sell=yes,"(?:家|マンション|住宅|マイホーム|自宅)[^。]{0,8}売"
  ev_disaster=yes,地震|台風|大雨|洪水|浸水|災害|火事|火災|盗ま|盗難|泥棒|空き巣|被災
  loss_cause=theft,盗ま|盗難|泥棒|空き巣
  loss_cause=fire,火事|火災
  loss_cause=nature,地震|台風|大雨|洪水|浸水
  ev_money=yes,"お金[^。]{0,6}(?:な|足り|困)|生活[^。]{0,6}(?:苦し|できな|困)|家賃[^。]{0,8}(?:払え|滞納|苦し)|(?:保険料|年金保険料)[^。]{0,8}(?:払え|高|滞納|苦し)|貧|収入[^。]{0,6}減"
  ev_donation=yes,寄附|寄付|ふるさと納税
  ev_support=yes,仕送り
  ev_move=yes,引っ越|引越|転居|転入|転出|結婚|離婚
  address_change=yes,引っ越|引越|転居|転入|転出
  age=$1,"(?:私|わたし|自分|僕|俺|本人)[^。、\\d]{0,4}(\\d{2})(?:歳|才)"
  salary=$10000,"年収[^。、\\d]{0,6}([\\d.]+)万"
  pay_month=$10000,"(?:月給|月収)[^。、\\d]{0,6}([\\d.]+)万"
  insurance=kokuho,国保|国民健康保険
  insurance=kenpo,"協会けんぽ|会社の(?:健康)?保険|社保|健保"
  insurance=kouki,後期高齢
  work=employee,会社員|サラリーマン|パート|バイト|派遣|契約社員|正社員
  work=self,自営|フリーランス|個人事業
  work=student,"(?:私|わたし|自分|僕|俺)[^。]{0,4}(?:学生|大学生)"
  nontax=yes,非課税世帯|住民税非課税
```

## 🏥 医療費と、病気・けがの休み

```toon
programs[11]:
  - id: iryohi-kojo
    emoji: 🧾
    name: 医療費控除
    plain: 医療費が多かった年の税金が戻る・減る
    kind: tax
    needs[4]:
      - ev_medical = yes
      - any[2]: taxed = yes,nontax = no
      - medical_paid > 0
      - any[2]: medical_paid > 100000,salary < 2971428
    check[5]: 保険金や高額療養費で戻った分を引いた後の額で決まる。概算が0円なら対象外と見てよい,年収だけで計算している。自営・年金・副業のある人は総所得金額等で計算し直す（200万円未満ならその5%を差し引く）,対象になる医療費かどうか（国税庁 No.1122）は領収書ごとに確認が要る,確定申告の義務がある人は、確定申告の期限までに申告する,所得税が0円でも、住民税（所得割）がかかっていれば、市区町村への申告で住民税が減ることがある
    amounts[1]{label,expr,unit,note}:
      控除額の目安,"max(0, min(2000000, medical_paid - reimbursed - min(100000, max(0, salary - max(740000, salary * 0.3 + 80000)) * 0.05)))",円,所得から引かれる額で、戻る税額ではない。10万円か総所得金額等の5%の低い方を差し引く。所得は給与だけとし、令和8・9年分の給与所得控除（No.1410）で計算
    deadline: 税金が戻る人は、その年の翌年1月1日から5年間
    where: 住所地の税務署（所轄税務署）
    online:
      label: 国税庁 確定申告書等作成コーナー
      url: "https://www.keisan.nta.go.jp/kyoutu/ky/sm/top#bsctrl"
    docs[5]: 確定申告書,医療費控除の明細書,医療費通知（あれば明細書を簡略化）,源泉徴収票（作成時に使う）,医療費の領収書（5年間保管）
    form:
      label: 医療費控除の明細書（国税庁）
      url: "https://www.nta.go.jp/taxes/tetsuzuki/shinsei/annai/shinkoku/annai/1557_2.htm#a31"
    sources[3]:
      - url: "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1120.htm"
        title: No.1120 医療費を支払ったとき（医療費控除）｜国税庁
        as_of: 令和8年4月1日現在法令等
        checked: 2026-12-30
        quotes[4]: 次の式で計算した金額（最高で200万円）です。,その年の1月1日から12月31日までの間に支払った医療費であること,が200万円未満の人は、,確定申告期限等から5年を経過する日までの間
      - url: "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/2030.htm"
        title: No.2030 還付申告｜国税庁
        as_of: 令和8年4月1日現在法令等
        checked: 2026-12-30
        quotes[2]: その年の翌年1月1日から5年間提出することができます。,還付申告書は、確定申告期間とは関係なく
      - url: "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1410.htm"
        title: No.1410 給与所得控除｜国税庁
        as_of: 令和8年4月1日現在法令等
        checked: 2026-12-30
        quotes[1]: 給与所得の金額は、給与等の収入金額から給与所得控除額を差し引いて算出しますが
    relations[3]{with,kind,note}:
      self-medication,either,同じ年はどちらか一方。選んだ後の変更はできない
      kogaku-ryoyohi,first,高額療養費で戻る額を医療費から差し引く
      ryoyohi,first,療養費で戻る額を医療費から差し引く
    words[8]: 病院代,薬代,歯医者,入院費,手術代,領収書がたまった,通院が多かった,家族の医療費
    tests[4]:
      - facts:
          ev_medical: yes
          taxed: yes
          medical_paid: 300000
          reimbursed: 50000
          salary: 5000000
        truth: "true"
        amount: 150000
      - facts:
          ev_medical: yes
          taxed: yes
          medical_paid: 100000
          reimbursed: 0
          salary: 2000000
        truth: "true"
        amount: 37000
      - facts:
          ev_medical: yes
          taxed: yes
          medical_paid: 80000
          reimbursed: 0
          salary: 4000000
        truth: "false"
        amount: 0
      - facts:
          ev_medical: yes
          taxed: yes
        truth: unknown
        amount: null
  - id: self-medication
    emoji: 💊
    name: セルフメディケーション税制（医療費控除の特例）
    plain: 市販薬を多く買った年の税金が戻る・減る
    kind: tax
    needs[4]:
      - ev_medical = yes
      - any[2]: taxed = yes,nontax = no
      - health_check = yes
      - otc_paid > 12000
    check[5]: 対象の市販薬だけ。レシートに対象商品である旨の表示が要る,令和9年分から対象の薬が広がる（胃腸薬・痔の薬・一部の検査薬など。令和9年1月1日以降に払った分）,健診や人間ドックの費用そのものは対象外,保険金などで補填された分は購入額から引く,所得税が0円でも、住民税（所得割）がかかっていれば、市区町村への申告で住民税が減ることがある
    amounts[1]{label,expr,unit,note}:
      控除額の目安,"max(0, min(88000, otc_paid - 12000))",円,"12,000円を超えた分、最高88,000円。所得から引かれる額で、戻る税額ではない"
    deadline: 税金が戻る人は、その年の翌年1月1日から5年間
    where: 住所地の税務署（所轄税務署）
    online:
      label: 国税庁 確定申告書等作成コーナー
      url: "https://www.keisan.nta.go.jp/kyoutu/ky/sm/top#bsctrl"
    docs[4]: 確定申告書,セルフメディケーション税制の明細書,対象の薬の領収書（5年間保管）,健診や予防接種を受けた証明（5年間保管）
    form:
      label: セルフメディケーション税制の明細書（国税庁）
      url: "https://www.nta.go.jp/taxes/tetsuzuki/shinsei/annai/shinkoku/annai/1557_2.htm#a31_1"
    sources[4]:
      - url: "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1129.htm"
        title: No.1129 特定一般用医薬品等購入費を支払ったとき（セルフメディケーション税制）｜国税庁
        as_of: 令和8年4月1日現在法令等
        checked: 2026-12-30
        quotes[4]: "から12,000円を差し引いた金額（最高88,000円）です。",を併せて受けることはできません。,更正の請求や修正申告によりこの選択を変更することはできません。,予防接種＜定期予防接種、インフルエンザワクチンの予防接種＞
      - url: "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/2030.htm"
        title: No.2030 還付申告｜国税庁
        as_of: 令和8年4月1日現在法令等
        checked: 2026-12-30
        quotes[2]: その年の翌年1月1日から5年間提出することができます。,還付申告書は、確定申告期間とは関係なく
      - url: "https://www.mhlw.go.jp/content/10800000/001771303.pdf"
        title: セルフメディケーション推進のための医療費控除の特例措置の拡充（厚生労働省）
        as_of: ""
        checked: 2026-12-30
        quotes[2]: 令和9年以降の所得から適用,スイッチOTC医薬品は撤廃し、それ以外の医薬品は５年延長する。
      - url: "https://www.mhlw.go.jp/content/10800000/001461529.pdf"
        title: セルフメディケーション税制に関するQ&A（厚生労働省）
        as_of: 令和8年8月7日現在
        checked: 2026-12-30
        quotes[1]: 令和９年１月１日以降に支払ったものが対象となります
    relations[1]{with,kind,note}:
      iryohi-kojo,either,同じ年はどちらか一方。控除額が大きい方を選ぶ
    words[8]: 市販薬,風邪薬,ドラッグストア,湿布,花粉症の薬,痛み止め,レシートに対象マーク,健康診断を受けた
    tests[4]:
      - facts:
          ev_medical: yes
          taxed: yes
          health_check: yes
          otc_paid: 50000
        truth: "true"
        amount: 38000
      - facts:
          ev_medical: yes
          taxed: yes
          health_check: yes
          otc_paid: 150000
        truth: "true"
        amount: 88000
      - facts:
          ev_medical: yes
          taxed: yes
          health_check: no
          otc_paid: 50000
        truth: "false"
        amount: 38000
      - facts:
          ev_medical: yes
          otc_paid: 20000
        truth: unknown
        amount: 8000
  - id: kogaku-ryoyohi
    estimate_review: 診療月・自己負担割合・所得区分・多数回該当を公式資料で確かめてから計算します。現行の概算式は対象条件の確認が未完了です。
    emoji: 🏥
    name: 高額療養費
    plain: 同じ月に払いすぎた医療費が戻る
    kind: money
    needs[8]:
      - ev_medical = yes
      - insurance in kenpo|family|kokuho|kouki
      - any[2]: medical_month > 22000,nontax = yes
      - any[5]: medical_month > 61500,nontax = yes,age >= 70,insurance = kouki,kogaku_many = yes
        else: 令和8年8月から、月の上限を超えなくても、1年（8月〜翌年7月）の合計で戻ることがある
      - any[5]: medical_month > 44400,nontax = yes,age >= 70,insurance = kouki,salary < 2000000
      - any[4]: medical_month > 36900,age >= 70,insurance = kouki,kogaku_many = yes
        else: 令和8年8月から、月の上限を超えなくても、1年（8月〜翌年7月）の合計で戻ることがある
      - any[3]: medical_month > 24600,age >= 70,insurance = kouki
      - any[5]: medical_month > 85800,salary < 3700000,age >= 70,insurance = kouki,kogaku_many = yes
        else: 会社の健康保険は年収でなく標準報酬月額で決まる。26万円以下なら、年収が高めでも戻ることがある
    check[4]: 概算が0円でも、70歳以上の通院だけの月、1年に3か月以上当たった人、家族の分を足せる人は戻ることがある。食事代・差額ベッド代は対象外,"70歳未満で複数の病院や家族の分を足せるのは、1か所で月21,000円以上の分だけ","70歳以上は通院だけの月に個人ごとの上限がある（一般22,000円、非課税世帯11,000円か8,000円）。所得が少ない非課税世帯は世帯の上限が15,700円",令和8年8月から、月の上限を超えなくても1年（8月〜翌年7月）の合計が53万円（住民税非課税は29万円、年収約200万円未満は41万円）を超えれば戻る。令和9年8月から所得区分が細かくなり額も変わる
    amounts[4]{label,expr,unit,note,when,unless}:
      戻る額の目安（住民税がかかる世帯）,"max(0, medical_month - ((270300 + max(0, medical_month * 10 / 3 - 901000) / 100) if salary >= 11600000 else ((179100 + max(0, medical_month * 10 / 3 - 597000) / 100) if salary >= 7700000 else ((85800 + max(0, medical_month * 10 / 3 - 286000) / 100) if salary >= 3700000 else 61500))))",円,"令和8年8月〜令和9年7月診療分。窓口で3割払ったとして総医療費を逆算。標準報酬月額の区分は厚労省の年収の目安（約370万・770万・1,160万円）で近似。家族の扶養なら被保険者の年収、国保は所得で決まるので目安。年収約370万円未満は一律61,500円","",nontax = yes
      戻る額の目安（住民税非課税の世帯）,"max(0, medical_month - (25700 if age >= 70 else 36900))",円,"70歳未満36,900円、70歳以上は世帯で25,700円（所得が一定以下は15,700円）が上限","",nontax = no
      戻る額の目安（4か月目から。年収約770万円未満）,"max(0, medical_month - 44400)",円,"直近12か月に3か月以上当たった人は、4か月目から上限が44,400円に下がる（多数回該当）",kogaku_many = yes & nontax = no & salary < 7700000,""
      戻る額の目安（70歳以上・一般・通院だけの1人分）,"max(0, medical_month - 22000)",円,"1人ごとの外来の上限22,000円。非課税の世帯は11,000円か8,000円",age >= 70 & nontax = no & salary < 3700000,""
    deadline: 診療月の翌月1日から2年
    where: 加入している健康保険（協会けんぽ支部・健保組合・市区町村の国保・後期高齢者医療広域連合）
    online:
      label: 協会けんぽの電子申請
      url: "https://www.kyoukaikenpo.or.jp/electronic_application/"
    docs[3]: 高額療養費支給申請書,本人確認書類（マイナンバーを書くとき）,所得を示す（非）課税証明書（非課税世帯で必要なとき）
    form:
      label: 健康保険高額療養費支給申請書（協会けんぽ）
      url: "https://www.kyoukaikenpo.or.jp/application_form/benefit/006/index.html"
    sources[5]:
      - url: "https://www.kyoukaikenpo.or.jp/benefit/high_cost_medical_expenses/002/index.html"
        title: 高額療養費｜協会けんぽ
        as_of: 令和8年8月～令和9年7月診療分の表
        checked: 2026-12-30
        quotes[5]: "85,800円＋(総医療費－286,000円)×1％","270,300円＋(総医療費※2－901,000円)×1％","自己負担額が21,000円以上の場合のみ合算できます。",70歳以上の方は自己負担額をすべて合算できます。,年間上限41万円を適用し、令和9年8月以降に償還払いします。
      - url: "https://www.mhlw.go.jp/stf/seisakunitsuite/bunya/kenkou_iryou/iryouhoken/juuyou/kougakuiryou/index.html"
        title: 高額療養費制度を利用される皆さまへ｜厚生労働省
        as_of: ""
        checked: 2026-12-30
        quotes[2]: 自己負担は約9.3万円まで抑えられます。,年間とは、８月から翌年７月までを指します。
      - url: "https://www.mhlw.go.jp/content/001726232.pdf"
        title: 高額療養費制度の見直しについて（厚生労働省）
        as_of: 令和8年8月・令和9年8月からの見直し
        checked: 2026-12-30
        quotes[2]: 患者負担に年間上限（年単位の上限額）を導入,住民税非課税区分（②）に対して、新たに年間上限を導入
      - url: "https://www.kyoukaikenpo.or.jp/application_form/benefit/006/index.html"
        title: 健康保険高額療養費支給申請書｜協会けんぽ
        as_of: ""
        checked: 2026-12-30
        quotes[1]: 高額療養費の消滅時効の起算日は、診療月の翌月1日です。
      - url: "https://www.kyoukaikenpo.or.jp/faq/benefit/001/index.html"
        title: 健康保険給付について｜よくあるご質問｜協会けんぽ
        as_of: ""
        checked: 2026-12-30
        quotes[2]: 受けることができるようになった日の翌日から2年で時効になります。,仕事中や通勤途中に被ったケガは、労災保険の給付対象となりますので
    relations[1]{with,kind,note}:
      gendogaku-nintei,either,窓口で上限までに抑えていれば、その分は後から戻らない
    words[8]: 入院した,手術を受けた,病院代が高い,抗がん剤,窓口で10万円以上払った,医療費が払えない,月の医療費,薬代が高い
    tests[5]:
      - facts:
          ev_medical: yes
          insurance: kenpo
          age: 45
          nontax: no
          salary: 5000000
          medical_month: 300000
        truth: "true"
        amount: 207060
      - facts:
          ev_medical: yes
          insurance: kokuho
          age: 40
          nontax: no
          salary: 3000000
          medical_month: 90000
        truth: "true"
        amount: 28500
      - facts:
          ev_medical: yes
          insurance: kenpo
          age: 40
          nontax: no
          salary: 5000000
          medical_month: 40000
        truth: "false"
        amount: 0
      - facts:
          ev_medical: yes
          insurance: family
          medical_month: 80000
        truth: unknown
        amount: null
      - facts:
          ev_medical: yes
          insurance: kenpo
          age: 40
          nontax: no
          salary: 5000000
          medical_month: 50000
          kogaku_many: yes
        truth: "true"
        amount: 0
  - id: gendogaku-nintei
    emoji: 🪪
    name: 限度額適用認定証（マイナ保険証なら申請不要）
    plain: 病院の窓口で払う額を上限までに抑える
    kind: relief
    needs[4]:
      - ev_medical = yes
      - high_cost_plan = yes
      - insurance in kenpo|family|kokuho|kouki
      - any[2]: myna_card = no,nontax = yes
    check[4]: マイナ保険証を使える病院では、この証がなくても窓口の支払いが上限までになる。協会けんぽの非課税の人はマイナ保険証でも申請が要る,70〜74歳で一般の区分と現役並みⅢの人は、高齢受給者証を見せればこの証は不要（協会けんぽ）,国保・後期高齢者医療・健保組合の非課税世帯の扱いは要確認,令和9年8月に所得区分が変わるため、今出る証の期限は最長で令和9年7月31日
    amounts: []
    deadline: 医療費を払う前。申請を受け付けた月より前の分は出ない
    where: 加入している健康保険（協会けんぽ支部・健保組合・市区町村の国保など）
    docs[2]: 限度額適用認定申請書,非課税の人は限度額適用・標準負担額減額認定申請書
    form:
      label: 限度額適用認定申請書（協会けんぽ）
      url: "https://www.kyoukaikenpo.or.jp/application_form/benefit/004/"
    sources[1]:
      - url: "https://www.kyoukaikenpo.or.jp/benefit/high_cost_medical_expenses/001/index.html"
        title: 限度額適用認定証｜協会けんぽ
        as_of: ""
        checked: 2026-12-30
        quotes[4]: マイナ保険証を利用される場合は申請不要です。,申請書受付月より前の月の限度額適用認定証の交付はできません。,最長で令和9年7月31日までとなります。,最長で1年間の範囲となります。
    relations[1]{with,kind,note}:
      kogaku-ryoyohi,either,先に窓口で抑えるか、払った後に申請して戻してもらうか
    words[7]: これから入院,手術の予定,窓口で払えるか不安,まとまったお金がない,病院代の前払い,高い治療が始まる,マイナ保険証がない
    tests[3]:
      - facts:
          ev_medical: yes
          high_cost_plan: yes
          insurance: kenpo
          myna_card: no
        truth: "true"
        amount: null
      - facts:
          ev_medical: yes
          high_cost_plan: yes
          insurance: kenpo
          myna_card: yes
          nontax: no
        truth: "false"
        amount: null
      - facts:
          ev_medical: yes
          high_cost_plan: yes
          insurance: kenpo
        truth: unknown
        amount: null
  - id: gassan
    emoji: 👵
    name: 高額介護合算療養費（高額医療・高額介護合算療養費制度）
    plain: 医療と介護の両方が重い世帯にお金が戻る
    kind: money
    needs[5]:
      - ev_care = yes
      - insurance in kenpo|family|kokuho|kouki
      - care_paid > 0
      - medical_paid > 0
      - any[2]: medical_paid > 95000,care_paid > 95000
    check[4]: 超えた額が501円未満なら支給されない。概算が0円でも、70歳以上で世帯に所得がない人（基準額19万円）や、70歳以上と70歳未満が一緒の世帯は出ることがある。高額療養費・高額介護サービス費で戻る分は先に引く,"計算は毎年8月から翌年7月まで、同じ医療保険に入る世帯の合計。70歳未満の医療費は1か所で月21,000円以上の分だけ足せる",国保・後期高齢者医療は所得で区分が決まり、額が違うことがある（要確認）,介護保険の窓口（市区町村）での証明や申請の簡素化は自治体で違う
    amounts[2]{label,expr,unit,note,when,unless}:
      戻る額の目安（住民税がかかる世帯）,"max(0, medical_paid - reimbursed + care_paid - (2120000 if salary >= 11600000 else (1410000 if salary >= 7700000 else (670000 if salary >= 3700000 else (560000 if age >= 70 else 600000)))))",円,"協会けんぽの基準額（212万・141万・67万・60万円、70〜74歳の一般は56万円）。標準報酬月額の区分は年収の目安（約370万・770万・1,160万円）で近似。1月〜12月の医療費で代用し、保険外の費用が混じると多めに出る","",nontax = yes
      戻る額の目安（住民税非課税の世帯）,"max(0, medical_paid - reimbursed + care_paid - (310000 if age >= 70 else 340000))",円,基準額は70歳未満34万円、70〜74歳31万円（所得がない世帯は19万円）,"",nontax = no
    deadline: 基準日（ふつう7月31日）の翌日から2年
    where: 7月31日時点で加入している健康保険と、介護保険の市区町村
    online:
      label: 協会けんぽの電子申請
      url: "https://www.kyoukaikenpo.or.jp/electronic_application/"
    docs[4]: 高額介護合算療養費支給申請書,介護保険の自己負担額証明書（要確認）,ほかの医療保険の自己負担額証明書（途中で変わったとき）,非課税証明書（非課税の人）
    form:
      label: 高額介護合算療養費支給申請書兼自己負担額証明書交付申請書（協会けんぽ）
      url: "https://www.kyoukaikenpo.or.jp/application_form/benefit/007"
    sources[2]:
      - url: "https://www.kyoukaikenpo.or.jp/benefit/high_cost_medical_expenses/003/index.html"
        title: 高額介護合算｜協会けんぽ
        as_of: ""
        checked: 2026-12-30
        quotes[3]: 毎年8月から1年間にかかった医療保険と介護保険の自己負担額,その超えた金額が501円以上の場合に限ります。,医療保険・介護保険の自己負担額のいずれかが0円である場合は支給しません。
      - url: "https://www.mhlw.go.jp/web/t_doc?dataId=00tb5461&dataType=1&pageNo=2"
        title: 健康保険における高額介護合算療養費の支給等の事務の取扱いについて（厚生労働省）
        as_of: ""
        checked: 2026-12-30
        quotes[2]: の翌日を起算日とすること。,第193条の規定により2年であること。
    relations[1]{with,kind,note}:
      kogaku-ryoyohi,first,高額療養費で戻る額を先に差し引く
    words[8]: 介護サービス,デイサービス,老人ホーム,親の介護,介護と病院の両方,ヘルパー代,特養,介護費用が高い
    tests[4]:
      - facts:
          ev_care: yes
          insurance: kenpo
          age: 60
          nontax: no
          salary: 5000000
          medical_paid: 500000
          reimbursed: 0
          care_paid: 300000
        truth: "true"
        amount: 130000
      - facts:
          ev_care: yes
          insurance: kokuho
          age: 72
          nontax: no
          salary: 2000000
          medical_paid: 300000
          reimbursed: 0
          care_paid: 400000
        truth: "true"
        amount: 140000
      - facts:
          ev_care: yes
          insurance: kenpo
          age: 60
          salary: 5000000
          medical_paid: 50000
          reimbursed: 0
          care_paid: 40000
        truth: "false"
        amount: 0
      - facts:
          ev_care: yes
          insurance: kenpo
        truth: unknown
        amount: null
  - id: shobyo-teate
    emoji: 🛌
    name: 傷病手当金
    plain: 病気やけがで休んだ間の生活費が出る
    kind: money
    needs[5]:
      - ev_sick = yes
      - any[2]: insurance = kenpo,shobyo_keizoku = yes
      - work_injury = no
      - sick_days >= 4
      - pay_stopped = yes
    check[4]: 仕事に就けないことは医師の意見などをもとに判断される。最初の連続3日間は支給されない,辞めた後も、1年以上続けて加入し退職時に受けられる状態だったなどの条件で続けて受けられる。任意継続の間に始まった病気は対象外,国民健康保険の人にも同じような給付があるかは、市区町村・国保組合に要確認,令和9年1月から、療養などで労働時間を減らした人の標準報酬月額を早く下げる特例が始まる。使うと手当の額に影響する
    amounts[2]{label,expr,unit,note}:
      1日あたりの目安,((salary / 360 + 5) // 10 * 10 * 2 / 3 + 0.5) // 1,円,標準報酬月額の12か月平均÷30（10円未満四捨五入）×2/3。平均を年収÷12で近似しているので、賞与がある人は多めに出る。加入12か月未満は計算が違う
      今までに休んだ分の合計の目安,"max(0, sick_days - 3) * (((salary / 360 + 5) // 10 * 10 * 2 / 3 + 0.5) // 1)",円,4日目から。通算1年6か月まで。給料が一部出た日は差額だけ
    deadline: 休んだ日ごとに、その翌日から2年
    where: 加入している健康保険（協会けんぽ支部・健保組合・共済組合）
    online:
      label: 協会けんぽの電子申請
      url: "https://www.kyoukaikenpo.or.jp/electronic_application/"
    docs[3]: 傷病手当金支給申請書（会社と医師が書く欄がある）,年金額がわかる書類（障害厚生年金などを受けているとき）,休業補償給付の決定通知（労災も受けているとき）
    form:
      label: 健康保険傷病手当金支給申請書（協会けんぽ）
      url: "https://www.kyoukaikenpo.or.jp/application_form/benefit/001/index.html"
    sources[2]:
      - url: "https://www.kyoukaikenpo.or.jp/benefit/injury_and_sickness_allowance/index.html"
        title: 傷病手当金｜協会けんぽ
        as_of: ""
        checked: 2026-12-30
        quotes[4]: 支給を開始した日から通算して1年6か月です。,(3)連続する3日間を含み4日以上仕事に就けなかったこと,"5,670円×2/3＝3,780円（１円未満四捨五入）",傷病手当金の額よりも少ない場合は、その差額が支給されます。
      - url: "https://www.kyoukaikenpo.or.jp/application_form/benefit/001/index.html"
        title: 健康保険傷病手当金支給申請書｜協会けんぽ
        as_of: ""
        checked: 2026-12-30
        quotes[1]: 消滅時効の起算日は、労務不能であった日ごとにその翌日となります。
    relations[1]{with,kind,note}:
      rosai,either,仕事や通勤が原因なら労災、それ以外なら傷病手当金
    words[8]: 休職,会社を休んだ,うつで休んでいる,入院で働けない,給料が出ない,欠勤,骨折して休み,診断書
    tests[4]:
      - facts:
          ev_sick: yes
          insurance: kenpo
          work_injury: no
          sick_days: 33
          pay_stopped: yes
          salary: 2040000
        truth: "true"
        amount: 3780
      - facts:
          ev_sick: yes
          insurance: kokuho
          work_injury: no
          sick_days: 33
          pay_stopped: yes
          salary: 3600000
          shobyo_keizoku: no
        truth: "false"
        amount: 6667
      - facts:
          ev_sick: yes
          insurance: kenpo
          work_injury: no
          sick_days: 3
          pay_stopped: yes
        truth: "false"
        amount: null
      - facts:
          ev_sick: yes
          insurance: kenpo
        truth: unknown
        amount: null
  - id: rosai
    emoji: 🦺
    name: 労災保険の療養（補償）等給付・休業（補償）等給付
    plain: 仕事や通勤のけがの治療費と休業分が出る
    kind: money
    needs[3]:
      - any[2]: ev_sick = yes,ev_medical = yes
      - work_injury = yes
      - any[2]: work in employee|none|student,tokubetsu_kanyu = yes
    check[4]: 仕事や通勤が原因かどうかは労働基準監督署が判断する。会社の証明が得られなくても請求できる,健康保険は使えない。使ってしまったときの切り替えは病院・労基署に相談,退職した後も、学生のアルバイト中のけがも対象。自営・フリー・役員は特別加入しているときだけ,休業分は休んで賃金が出ないとき、4日目から。休まず治療だけでも治療費は対象
    amounts[2]{label,expr,unit,note}:
      休業1日あたりの目安,salary * 60 // 36500 + salary * 20 // 36500,円,給付基礎日額の60%＋特別支給金20%。給付基礎日額は直前3か月の賃金総額÷暦日数だが、年収÷365で近似しており、賞与がある人は多めに出る
      今までに休んだ分の合計の目安,"max(0, sick_days - 3) * (salary * 60 // 36500 + salary * 20 // 36500)",円,休業4日目から。治療費は別に全額給付（労災の指定医療機関なら窓口払いなし）が基本
    deadline: 休業分は賃金を受けない日ごとに翌日から2年。立て替えた治療費は払った日の翌日から2年
    where: 労働基準監督署（指定医療機関での治療は病院・薬局を経由）
    docs[4]: 療養の給付請求書（業務中は様式第5号、通勤は第16号の3）,療養の費用請求書（様式第7号・第16号の5、立て替えたとき）,休業の請求書（様式第8号、通勤は第16号の6）,領収書（立て替えたとき）
    form:
      label: 労災保険給付関係主要様式（厚生労働省）
      url: "https://www.mhlw.go.jp/stf/seisakunitsuite/bunya/koyou_roudou/roudoukijun/rousaihoken.html"
    sources[3]:
      - url: "https://www.mhlw.go.jp/stf/seisakunitsuite/bunya/0000166858.html"
        title: 各労災保険給付の支給事由と内容｜厚生労働省
        as_of: 令和8年4月1日現在
        checked: 2026-12-30
        quotes[4]: 休業４日目から、休業１日につき給付基礎日額の60％相当額,休業４日目から、休業１日につき給付基礎日額の20％相当額,表中の金額等は令和８年４月１日現在です。,被災直前３か月間の賃金総額をその期間の暦日数で除した額です。
      - url: "https://www.mhlw.go.jp/stf/seisakunitsuite/bunya/0000154480.html"
        title: 労災保険の各種給付の請求はいつまでできますか｜厚生労働省
        as_of: ""
        checked: 2026-12-30
        quotes[2]: 賃金を受けない日ごとに請求権が発生し、その翌日から２年,療養の費用を支出した日ごとに請求権が発生し、その翌日から２年
      - url: "https://www.kyoukaikenpo.or.jp/faq/benefit/001/index.html"
        title: 健康保険給付について｜よくあるご質問｜協会けんぽ
        as_of: ""
        checked: 2026-12-30
        quotes[2]: 受けることができるようになった日の翌日から2年で時効になります。,仕事中や通勤途中に被ったケガは、労災保険の給付対象となりますので
    relations[1]{with,kind,note}:
      shobyo-teate,either,仕事や通勤が原因なら労災。傷病手当金は業務外の病気やけがが対象
    words[8]: 仕事中のけが,通勤中の事故,工場でけが,腰を痛めた,過労,職場で転んだ,会社が労災にしてくれない,仕事を休んだ
    tests[4]:
      - facts:
          ev_sick: yes
          work_injury: yes
          work: employee
          salary: 3650000
          sick_days: 13
        truth: "true"
        amount: 8000
      - facts:
          ev_sick: yes
          work_injury: no
          work: employee
          salary: 3650000
        truth: "false"
        amount: 8000
      - facts:
          ev_sick: yes
          work: employee
        truth: unknown
        amount: null
      - facts:
          ev_sick: yes
          work_injury: yes
          work: self
          tokubetsu_kanyu: no
        truth: "false"
        amount: null
  - id: ryoyohi
    emoji: 🦿
    name: 療養費（治療用装具・立替払い）
    plain: 全額払った装具代や医療費の一部が戻る
    kind: money
    needs[4]:
      - ev_medical = yes
      - insurance in kenpo|family|kokuho|kouki
      - any[2]: brace_made = yes,paid_full = yes
      - within_2y = yes
    check[4]: 保険の基準で計算した額と実際に払った額の低い方から自己負担分を引く。全額は戻らない,装具は医師の指示と証明が要る。どの装具が対象になるかは要確認,子どもの弱視用眼鏡・弾性着衣は年齢・回数・上限額の決まりがある（要確認）,仕事や通勤が原因なら労災へ請求する
    amounts[1]{label,expr,unit,note}:
      戻る額の目安（3割負担の人・最大）,full_paid * 7 // 10,円,払った額が保険の基準額以内だったときの上限。基準額が低ければ減る。2割・1割負担の人は増える
    deadline: お金を払った日の翌日から2年
    where: 加入している健康保険（協会けんぽ支部・健保組合・市区町村の国保など）
    online:
      label: 協会けんぽの電子申請
      url: "https://www.kyoukaikenpo.or.jp/electronic_application/"
    docs[6]: 療養費支給申請書,領収書（装具は名称・内訳入り）,医師の治療用装具製作指示装着証明書（装具）,眼鏡等作成指示書のコピー（子どもの治療用眼鏡）,診療明細書（立て替えたとき）,装具の写真（靴型装具）
    form:
      label: 健康保険療養費支給申請書（協会けんぽ）
      url: "https://www.kyoukaikenpo.or.jp/application_form/benefit/002"
    sources[3]:
      - url: "https://www.kyoukaikenpo.or.jp/benefit/medical_expenses/002/"
        title: 治療用装具・治療用眼鏡等｜協会けんぽ
        as_of: ""
        checked: 2026-12-30
        quotes[3]: （実際に支払った額の方が低いときはその額）,加入者が負担すべき額を差し引いた額を療養費として支給します。,医師が記入・証明した「治療用装具製作指示装着証明書」
      - url: "https://www.kyoukaikenpo.or.jp/application_form/benefit/002"
        title: 健康保険療養費支給申請書｜協会けんぽ
        as_of: ""
        checked: 2026-12-30
        quotes[1]: 受けることができるようになった日の翌日（消滅時効の起算日）から2年で時効になります。
      - url: "https://www.kyoukaikenpo.or.jp/benefit/medical_expenses"
        title: 療養費｜協会けんぽ
        as_of: ""
        checked: 2026-12-30
        quotes[1]: 療養費は、支払った医療費が全額払い戻されるわけではありません。
    relations[1]{with,kind,note}:
      rosai,either,仕事や通勤が原因の装具・治療は労災へ
    words[9]: コルセット,サポーター,装具,足底板,弾性ストッキング,子どもの眼鏡,保険証がなかった,10割払った,転職の間の受診
    tests[3]:
      - facts:
          ev_medical: yes
          insurance: kenpo
          brace_made: yes
          paid_full: no
          within_2y: yes
          full_paid: 40000
        truth: "true"
        amount: 28000
      - facts:
          ev_medical: yes
          insurance: kenpo
          brace_made: no
          paid_full: no
          within_2y: yes
        truth: "false"
        amount: null
      - facts:
          ev_medical: yes
          insurance: kokuho
          paid_full: yes
          full_paid: 10000
        truth: unknown
        amount: 7000
  - id: kaigai-ryoyohi
    emoji: ✈️
    name: 海外療養費
    plain: 海外で払った急な治療費の一部が戻る
    kind: money
    needs[4]: ev_medical = yes,insurance in kenpo|family|kokuho|kouki,abroad_care = yes,within_2y = yes
    check[4]: 日本の保険で認められた治療だけ。治療を目的に渡航した場合は対象外,日本で同じ治療をした場合の費用で計算するので、払った額より大幅に少ないことがある,審査に数か月かかる。海外の口座へは振り込まれない,海外旅行保険と両方使えるか、国保の提出先・書類は要確認
    amounts: []
    deadline: 海外で治療費を払った日の翌日から2年
    where: 加入している健康保険（協会けんぽは神奈川支部 海外療養費グループ）
    online:
      label: 協会けんぽの電子申請
      url: "https://www.kyoukaikenpo.or.jp/electronic_application/"
    docs[6]: 海外療養費支給申請書,様式A（歯科は様式C）・様式Bと日本語訳,領収書の原本と日本語訳,渡航期間がわかる書類（パスポートのコピーなど）,同意書,負傷原因届（けがのとき）
    form:
      label: 海外療養費支給申請書（協会けんぽ）
      url: "https://www.kyoukaikenpo.or.jp/application_form/benefit/003"
    sources[1]:
      - url: "https://www.kyoukaikenpo.or.jp/benefit/overseas_medical_expenses/index.html"
        title: 海外療養費｜協会けんぽ
        as_of: ""
        checked: 2026-12-30
        quotes[4]: 海外で治療費の支払いをした翌日から2年を経過すると、時効により申請できなくなります。,療養（治療）を目的で海外へ渡航し診療を受けた場合は、支給対象となりません。,支給決定日の外国為替換算率（売レート）を用いて円に換算して,海外への直接送金はできません。
    relations: []
    words[7]: 海外旅行,海外赴任,留学中の病気,旅先で病院,外国の病院,出張先でけが,現地で全額払った
    tests[3]:
      - facts:
          ev_medical: yes
          insurance: family
          abroad_care: yes
          within_2y: yes
        truth: "true"
        amount: null
      - facts:
          ev_medical: yes
          insurance: kenpo
          abroad_care: no
          within_2y: yes
        truth: "false"
        amount: null
      - facts:
          ev_medical: yes
          insurance: kenpo
          abroad_care: yes
        truth: unknown
        amount: null
  - id: nanbyo
    emoji: 🎗️
    name: 指定難病の医療費助成（特定医療費）
    plain: 指定難病の医療費に月の上限がつく
    kind: relief
    needs[3]:
      - ev_disability = yes
      - nanbyo_dx = yes
      - any[2]: nanbyo_severe = yes,nanbyo_high = yes
    check[4]: 新規の診断書（臨床調査個人票）を書けるのは難病指定医だけ。助成は原則、指定医療機関での医療に限る,重症度の判定と認定は都道府県・指定都市が行う。審査は2〜3か月ほど,"長く高額な治療が続く人、人工呼吸器などを着ける人（月1,000円）は上限がさらに下がる",18歳未満は小児慢性特定疾病の助成も要確認
    amounts[2]{label,expr,unit,note,when,unless}:
      月の自己負担の上限の目安（住民税がかかる世帯）,10000 if salary < 3700000 else (20000 if salary < 8100000 else 30000),円,もらえる額ではなく、月に払う上限。正しくは市町村民税額（7.1万円・25.1万円）で決まり、夫婦2人世帯の年収の目安（約370万・810万円）で近似。難病情報センターの表（画像、2026年7月版）による,"",nontax = yes
      月の自己負担の上限の目安（住民税非課税の世帯）,2500 if salary <= 826500 else 5000,円,"もらえる額ではなく、月に払う上限。本人の年収826,500円以下は2,500円。生活保護は0円。本人の収入には障害年金なども入るので、給料だけで計算したこの額より高い5,000円のことがある","",nontax = no
    deadline: 早めに。助成は診断日などまで遡れるが、原則は申請日から1か月前まで（やむを得ない理由で最長3か月）
    where: 住んでいる都道府県・指定都市の窓口
    docs[4]: 支給認定申請書,臨床調査個人票（難病指定医の診断書）,住民票・所得・健康保険の確認書類（マイナンバーで省略できる場合あり）,医療費の領収書など（軽症で高額のとき）
    form:
      label: 指定難病患者への医療費助成制度のご案内（難病情報センター）
      url: "https://www.nanbyou.or.jp/entry/5460"
    sources[1]:
      - url: "https://www.nanbyou.or.jp/entry/5460"
        title: 指定難病患者への医療費助成制度のご案内｜難病情報センター
        as_of: ""
        checked: 2026-12-30
        quotes[5]: "33,330円を超える月が年間３月以上ある場合",遡りの期間は原則として申請日から1か月です。,支給認定の有効期間は、原則１年以内で,認定審査期間は２～３か月程度です。,"負担上限月額は所得階層にかかわらず月額1,000円です。"
    relations: []
    words[8]: 難病,治らない病気,パーキンソン病,潰瘍性大腸炎,膠原病,ずっと薬を飲む,通院が一生続く,特定疾患
    tests[4]:
      - facts:
          ev_disability: yes
          nanbyo_dx: yes
          nanbyo_severe: yes
          salary: 3000000
        truth: "true"
        amount: 10000
      - facts:
          ev_disability: yes
          nanbyo_dx: yes
          nanbyo_severe: no
          nanbyo_high: yes
          salary: 9000000
        truth: "true"
        amount: 30000
      - facts:
          ev_disability: yes
          nanbyo_dx: no
          salary: 5000000
        truth: "false"
        amount: 20000
      - facts:
          ev_disability: yes
          nanbyo_dx: yes
        truth: unknown
        amount: null
  - id: jiritsu-shien
    emoji: 🧠
    name: 自立支援医療（精神通院医療）
    plain: 心の病気の通院代が1割負担になる
    kind: relief
    needs[3]:
      - any[2]: ev_disability = yes,ev_medical = yes
      - mental_visit = yes
      - any[2]: shotokuwari_over = no,mental_severe = yes
    check[4]: 通院だけが対象（入院は対象外）。指定された病院・薬局に限る,市町村民税の所得割が23万5千円以上の世帯は「重度かつ継続」の人だけ。その特例は令和9年3月31日までで、令和12年3月末まで延ばす案が審議中,課税世帯で「重度かつ継続」でない人は、月の上限が医療保険と同じ,必要書類や自治体独自の上乗せは市町村で違う
    amounts[2]{label,expr,unit,note,when,unless}:
      月に軽くなる額の目安（3割負担の人）,medical_month * 2 // 3,円,3割が1割になる差。その月の支払いが全部、対象の精神科の通院・薬だった場合,"",""
      月の自己負担の上限の目安（重度かつ継続・課税世帯）,5000 if salary < 4000000 else (10000 if salary < 8330000 else 20000),円,"もらえる額ではなく、月に払う上限。正しくは市町村民税額（3万3千円・23万5千円）で決まり、3人世帯の年収の目安（約400万・833万円）で近似。非課税世帯は2,500円か5,000円。世帯は同じ健康保険に入る人","",nontax = yes
    deadline: 決まった期限はない。受給者証は1年以内で、更新は終了のおおむね3か月前から
    where: 住んでいる市町村の担当窓口
    docs[5]: 自立支援医療支給認定申請書,医師の診断書,世帯の所得を確認できる資料（課税証明書など）,健康保険の資格がわかるもの,マイナンバーの確認書類
    form:
      label: 自立支援医療制度の概要（厚生労働省）
      url: "https://www.mhlw.go.jp/stf/seisakunitsuite/bunya/hukushi_kaigo/shougaishahukushi/jiritsu/gaiyo.html"
    sources[3]:
      - url: "https://www.mhlw.go.jp/content/001507767.pdf"
        title: 自立支援医療（精神通院医療）について（厚生労働省）
        as_of: ""
        checked: 2026-12-30
        quotes[3]: 公的医療保険で３割の医療費を負担しているところが１割に軽減されます。,受給者証の有効期間は１年以内です。,おおむね有効期間終了３ヶ月前から受付が始まります。
      - url: "https://www.mhlw.go.jp/bunya/shougaihoken/jiritsu/dl/03.pdf"
        title: 自立支援医療（精神通院医療）について・負担上限の表（厚生労働省）
        as_of: ""
        checked: 2026-12-30
        quotes[1]: 1 か月当たりの負担には上限を設けています。
      - url: "https://www.mhlw.go.jp/content/12201000/001760768.pdf"
        title: 自立支援医療の経過的特例措置について（社会保障審議会障害者部会 第160回）
        as_of: 令和8年10月20日
        checked: 2026-12-30
        quotes[2]: 現在の経過的特例措置の期限は、令和９年３月31日までとなっている。,令和１２年３月末まで延長することとしてはどうか。
    relations: []
    words[9]: うつ病,心療内科,精神科,メンタルクリニック,てんかん,発達障害,通院代がかさむ,眠れない,依存症
    tests[4]:
      - facts:
          ev_disability: yes
          mental_visit: yes
          salary: 3000000
          medical_month: 6000
          shotokuwari_over: no
        truth: "true"
        amount: 4000
      - facts:
          ev_medical: yes
          mental_visit: yes
          salary: 9000000
          mental_severe: no
          medical_month: 6000
          shotokuwari_over: yes
        truth: "false"
        amount: 4000
      - facts:
          ev_medical: yes
          mental_visit: no
        truth: "false"
        amount: null
      - facts:
          ev_disability: yes
          mental_visit: yes
        truth: unknown
        amount: null
```

## 👶 妊娠・子育て・学費

```toon
programs[12]:
  - id: shussan-ichijikin
    emoji: 👶
    name: 出産育児一時金
    plain: 出産費用として子1人につき原則50万円が出る
    kind: money
    needs[3]:
      - ev_birth = yes
      - any[1]: insurance in kenpo|family|kokuho|kouki
        else: 会社を辞めて6か月以内の出産なら、1年以上入っていた前の健康保険から受けられることがある
      - preg85 = yes
    check[4]: 産科医療補償制度に入っていない施設での出産や、妊娠22週未満の出産は1児48.8万円,会社を辞めて6か月以内の出産なら、前の健康保険（1年以上加入）から受ける道もある。受け取れるのは1回だけ,多くは健康保険から病院へ直接支払われる。費用が一時金より少なければ差額を請求する,令和8年6月公布の法改正で、公布後2年以内に出産の基本費用を保険から施設へ直接払う形に変わる予定（開始日は未定）
    amounts[1]{label,expr,unit,note}:
      支給額の目安,500000 * babies,円,1児につき50万円（産科医療補償制度の対象外は48.8万円）
    deadline: 出産日の翌日から2年以内
    where: 加入している健康保険（協会けんぽ・健保組合・共済）、国民健康保険は市区町村
    online:
      label: 協会けんぽの電子申請
      url: "https://www.kyoukaikenpo.or.jp/electronic_application/"
    docs[4]: 出産育児一時金支給申請書,出産費用の領収・明細書のコピー,直接支払制度を使っていないと分かる書類のコピー,医師・助産師か市区町村長の証明（申請書の欄）
    form:
      label: 出産育児一時金支給申請書（協会けんぽ）
      url: "https://www.kyoukaikenpo.or.jp/application_form/benefit/010/index.html"
    sources[3]:
      - url: "https://www.mhlw.go.jp/stf/seisakunitsuite/bunya/kenkou_iryou/iryouhoken/shussan/index.html"
        title: 出産育児一時金等について（厚生労働省）
        as_of: ""
        checked: 2026-12-30
        quotes[3]: お子さん１人につき原則50万円,申請期限は出産日の翌日から2年以内です,出産した時点で日本の公的医療保険に加入していること
      - url: "https://www.kyoukaikenpo.or.jp/benefit/childbirth/002/index.html"
        title: 出産育児一時金（協会けんぽ）
        as_of: ""
        checked: 2026-12-30
        quotes[3]: 1児につき50万円,1児につき48.8万円,資格喪失後6か月以内に出産したこと
      - url: "https://www.mhlw.go.jp/content/12401000/001754832.pdf"
        title: これまでの議論の経緯と検討会の開催について（令和8年10月1日）
        as_of: 令和8年10月1日
        checked: 2026-12-30
        quotes[2]: 公布後２年以内に政令で定める日,保険者から施設に直接支給（現物給付化）
    relations: []
    words[8]: 出産費用,お産,分娩費,入院,赤ちゃんが生まれる,帝王切開,産院の支払い,流産・死産
    tests[4]:
      - facts:
          ev_birth: yes
          insurance: kenpo
          preg85: yes
          babies: 1
        truth: "true"
        amount: 500000
      - facts:
          ev_birth: yes
          insurance: kokuho
          preg85: yes
          babies: 2
        truth: "true"
        amount: 1000000
      - facts:
          ev_birth: yes
          insurance: kenpo
          preg85: no
        truth: "false"
        amount: null
      - facts:
          ev_birth: yes
          insurance: family
        truth: unknown
        amount: null
  - id: shussan-teate
    emoji: 🤰
    name: 出産手当金
    plain: 産休で給料が出ない間、給料の約3分の2が出る
    kind: money
    needs[4]:
      - ev_birth = yes
      - any[2]: insurance = kenpo,sankyu_taishoku = yes
      - birth_leave = yes
      - preg85 = yes
    check[4]: 休んだ間に給料が出ると、手当金との差額だけになる,辞めた後も続けて受けるには、退職日までに1年以上続けて健康保険に加入し、退職日に出勤していないことなどが要る,勤め始めて12か月未満だと計算の基になる額が変わる。国民健康保険はこのページの対象外で要確認,傷病手当金と重ねては受けられない（傷病手当金の方が多ければ差額が出る）
    amounts[2]{label,expr,unit,note}:
      1日あたりの目安,"((min(pay_month, 1390000) / 30 + 5) // 10 * 10 * 2 / 3 + 0.5) // 1",円,直近12か月の標準報酬月額の平均÷30×2/3。月給を標準報酬月額とみなした概算
      産前産後を全部休んだ合計の目安,"((min(pay_month, 1390000) / 30 + 5) // 10 * 10 * 2 / 3 + 0.5) // 1 * (154 if babies >= 2 else 98)",円,予定日どおりの出産で産前42日（多胎98日）＋産後56日を休んだ場合
    deadline: 休んだ日ごとに、その翌日から2年以内
    where: 加入している会社の健康保険（協会けんぽ・健保組合など）
    online:
      label: 協会けんぽの電子申請
      url: "https://www.kyoukaikenpo.or.jp/electronic_application/"
    docs[1]: 出産手当金支給申請書
    form:
      label: 出産手当金支給申請書（協会けんぽ）
      url: "https://www.kyoukaikenpo.or.jp/application_form/benefit/009/index.html"
    sources[3]:
      - url: "https://www.kyoukaikenpo.or.jp/benefit/childbirth/001/index.html"
        title: 出産手当金（協会けんぽ）
        as_of: ""
        checked: 2026-12-30
        quotes[4]: 以前42日（多胎妊娠の場合98日）から出産の翌日以後56日目まで,"5,670円×2/3＝3,780円",出産手当金と給与の差額が支給されます,継続して1年以上あること
      - url: "https://www.kyoukaikenpo.or.jp/application_form/benefit/009/index.html"
        title: 健康保険出産手当金支給申請書（協会けんぽ）
        as_of: ""
        checked: 2026-12-30
        quotes[2]: 出産のため労務に服さなかった日ごとにその翌日となります,受けることができるようになった日の翌日
      - url: "https://www.kyoukaikenpo.or.jp/assets/R8_13tokyo.pdf"
        title: 令和8年3月分からの保険料額表（協会けんぽ）
        as_of: 令和8年3月分
        checked: 2026-12-30
        quotes[2]: "1,390,000","1,355,000"
    relations: []
    words[6]: 産休,出産で仕事を休む,産前産後,休んで給料が出ない,妊娠中の会社員,里帰り出産
    tests[3]:
      - facts:
          ev_birth: yes
          insurance: kenpo
          birth_leave: yes
          preg85: yes
          pay_month: 170000
          babies: 1
        truth: "true"
        amount: 3780
      - facts:
          ev_birth: yes
          insurance: kenpo
          birth_leave: yes
          preg85: yes
          pay_month: 300000
          babies: 2
        truth: "true"
        amount: 6667
      - facts:
          ev_birth: yes
          insurance: kokuho
          sankyu_taishoku: no
        truth: "false"
        amount: null
  - id: ikuji-kyugyo
    emoji: 🍼
    name: 育児休業給付金・出生後休業支援給付金
    plain: 育休中に給料の67％、半年後から50％が出る
    kind: money
    needs[4]:
      - any[2]: ev_birth = yes,ev_child = yes
      - koyou = yes
      - ikukyu = yes
      - youngest_age < 2
    check[4]: 原則は子が1歳になるまで。保育所に入れないなどの理由がある時だけ1歳6か月・2歳まで延び、事前の入所申込みが要る,休業前の2年間に、11日以上（または80時間以上）働いた月が12か月以上あることが要る,13％の上乗せは、出生後8週間（産後休業をした母は16週間）以内に夫婦とも14日以上休む場合。ひとり親や配偶者が自営・無業などは配偶者の休業は不要,休業中に賃金が80％以上出ると支給されない。上限額は毎年8月に変わる（ここは令和9年7月31日まで）
    amounts[3]{label,expr,unit,note}:
      最初の180日の月額の目安,"min(max(96090, pay_month) * 67 / 100, 332454) // 1",円,"休業前の賃金の67％、30日あたり。上限332,454円。賃金月額の下限96,090円（令和9年7月31日まで）"
      181日目からの月額の目安,"min(max(96090, pay_month) * 50 / 100, 248100) // 1",円,"休業前の賃金の50％、30日あたり。上限248,100円。賃金月額の下限96,090円（令和9年7月31日まで）"
      夫婦で14日以上休んだ時の上乗せ（28日分）,"min(max(96090, pay_month) / 30 * 28 * 13 / 100, 60205) // 1",円,"休業開始時賃金日額×日数（28日まで）×13％。上限60,205円。賃金月額の下限96,090円（令和9年7月31日まで）"
    deadline: 初回は、支給対象期間の初日から4か月を経過する日の属する月の末日まで
    where: 原則は勤め先を通じてハローワーク（本人の提出も可）
    online:
      label: 申請書の作成（ハローワークインターネットサービス）
      url: "https://hoken.hellowork.mhlw.go.jp/static/ikuji_first.html"
    docs[4]: 育児休業給付受給資格確認票・支給申請書,休業開始時賃金月額証明書（勤め先が用意）,賃金台帳・出勤簿など（勤め先が用意）,母子健康手帳など出産日と育児が分かる書類
    form:
      label: 受給資格確認票・初回の支給申請書
      url: "https://hoken.hellowork.mhlw.go.jp/static/ikuji_first.html"
    sources[3]:
      - url: "https://www.mhlw.go.jp/content/11600000/001739527.pdf"
        title: 雇用保険事務手続きの手引き 第3編（令和8年8月版）
        as_of: 令和8年8月
        checked: 2026-12-30
        quotes[4]: 180 日に達するまでの間に限り、給付率が 67％となります,休業開始時の賃金月額の 80％未満であること,４か月を経過する日の属する月の末日まで,あらかじめ市区町村に対して保育利用の申込みを行っていること
      - url: "https://www.mhlw.go.jp/content/11600000/001461102.pdf"
        title: 出生時育児休業給付金・出生後休業支援給付金のリーフレット（厚生労働省）
        as_of: 令和8年8月1日
        checked: 2026-12-30
        quotes[4]: 2026（令和８）年８月１日改訂版,通算して14日以上の育児休業,配偶者の育児休業を要件としない場合,休業期間の日数（28日が上限）× 13％
      - url: "https://www.mhlw.go.jp/content/001728499.pdf"
        title: 高年齢雇用継続給付・介護休業給付・育児休業等給付の支給限度額の変更
        as_of: 令和8年8月1日
        checked: 2026-12-30
        quotes[2]: "323,811 円 → 332,454 円","241,650 円 → 248,100 円"
    relations[1]{with,kind,note}:
      ikuji-jitan,either,同じ月に育休の給付と時短の給付は両方受けられない
    words[7]: 育休,産後パパ育休,パパの育休,子どもが生まれて休む,保育園に入れない,育休中の収入,給料が出ない
    tests[4]:
      - facts:
          ev_birth: yes
          koyou: yes
          ikukyu: yes
          youngest_age: 0
          pay_month: 300000
        truth: "true"
        amount: 201000
      - facts:
          ev_child: yes
          koyou: yes
          ikukyu: yes
          youngest_age: 1
          pay_month: 600000
        truth: "true"
        amount: 332454
      - facts:
          ev_birth: yes
          koyou: no
        truth: "false"
        amount: null
      - facts:
          ev_child: yes
          youngest_age: 5
        truth: "false"
        amount: null
  - id: ikuji-jitan
    emoji: ⏰
    name: 育児時短就業給付金
    plain: 2歳未満の子の育児で時短勤務中、賃金の約1割が出る
    kind: money
    needs[4]:
      - any[2]: ev_child = yes,ev_birth = yes
      - koyou = yes
      - youngest_age < 2
      - tanshuku = yes
    check[4]: 育休の給付から続けて時短を始めたか、時短前の2年間に働いた月が12か月あることが要る,"時短中の月給が前の90％を超えると率が下がり、前と同じ以上なら出ない。計算結果が2,562円以下の月も出ない",その月の初日から末日まで雇用保険に入っていて、育休・介護休業の給付を受けていないことが要る,限度額は毎年8月に変わる（ここは令和9年7月31日まで）
    amounts[1]{label,expr,unit,note}:
      1か月の目安,"max(0, min(pay_short / 10, (min(pay_month, 496200) - pay_short) * 9 / 10, 484121 - pay_short)) // 1",円,時短中の賃金×10％。90％を超える時は調整。公式は率を小数2桁に丸めるので数円ずれる
    deadline: 支給対象月の初日から4か月以内
    where: 原則は勤め先を通じてハローワーク（本人の提出も可）
    online:
      label: 申請書の作成（ハローワークインターネットサービス）
      url: "https://hoken.hellowork.mhlw.go.jp/static/ikuji_jitan.html"
    docs[5]: 育児時短就業給付受給資格確認票・支給申請書,所定労働時間短縮開始時賃金月額証明書（勤め先が用意）,育児の事実と出生日が分かる書類,時短を始めた日が分かる書類,賃金台帳・出勤簿など
    form:
      label: 受給資格確認票・初回の支給申請書
      url: "https://hoken.hellowork.mhlw.go.jp/static/ikuji_jitan.html"
    sources[2]:
      - url: "https://www.mhlw.go.jp/content/11600000/001395102.pdf"
        title: 育児時短就業給付のリーフレット（厚生労働省）
        as_of: 令和8年8月1日
        checked: 2026-12-30
        quotes[4]: ２歳未満の子を養育するために,支給対象月に支払われた賃金額 × 10％,初日から起算して４か月以内,"200,000円 × 10％ ＝ 20,000円"
      - url: "https://www.mhlw.go.jp/content/001728499.pdf"
        title: 高年齢雇用継続給付・介護休業給付・育児休業等給付の支給限度額の変更
        as_of: 令和8年8月1日
        checked: 2026-12-30
        quotes[2]: "471,393 円 → 484,121 円","2,411 円 → ２，562 円"
    relations[1]{with,kind,note}:
      ikuji-kyugyo,either,育休の給付を受けた月は時短の給付が出ない
    words[6]: 時短勤務,短時間勤務,復職,保育園のお迎え,給料が減った,育休明け
    tests[3]:
      - facts:
          ev_child: yes
          koyou: yes
          youngest_age: 1
          tanshuku: yes
          pay_month: 300000
          pay_short: 200000
        truth: "true"
        amount: 20000
      - facts:
          ev_child: yes
          koyou: yes
          youngest_age: 1
          tanshuku: yes
          pay_month: 300000
          pay_short: 280000
        truth: "true"
        amount: 18000
      - facts:
          ev_child: yes
          youngest_age: 2
        truth: "false"
        amount: null
  - id: ninpu-shien
    emoji: 🤱
    name: 妊婦のための支援給付
    plain: 妊娠すると5万円、さらに赤ちゃん1人につき5万円
    kind: money
    needs[2]: ev_birth = yes,heartbeat = yes
    check[4]: 日本に住所があることが条件。国籍の条件はない,流産・死産などの場合も対象になる,市区町村によっては現金でなくクーポンなどを選べる,申請の書類や面談の進め方は市区町村ごとに違う
    amounts[1]{label,expr,unit,note}:
      2回分の合計の目安,50000 + 50000 * babies,円,妊婦の認定で5万円、赤ちゃんの人数の届出で1人5万円
    deadline: 1回目は心拍を確認した日から2年、2回目は出産予定日の8週間前の日から2年（それより前に出産などをした時はその日から）
    where: 住民票のある市区町村の窓口
    docs[3]: 妊婦給付認定の申請書（妊娠の届出で代えられることがある）,胎児の数の届出書,振込先の口座が分かる物
    form:
      label: 妊婦のための支援給付のご案内（こども家庭庁）
      url: "https://www.cfa.go.jp/assets/contents/node/basic_page/field_ref_resources/be80930d-51d1-4084-aa3e-b80930646538/6c64aa38/20250325_policies_shussan-kosodate_53.pdf"
    sources[2]:
      - url: "https://www.cfa.go.jp/assets/contents/node/basic_page/field_ref_resources/be80930d-51d1-4084-aa3e-b80930646538/6c64aa38/20250325_policies_shussan-kosodate_53.pdf"
        title: 妊婦のための支援給付のご案内（こども家庭庁）
        as_of: ""
        checked: 2026-12-30
        quotes[4]: こどもの人数×５万円,流産・死産等の場合も支給の対象になります,出産予定日の８週間前の日から,住民票のある市区町村に申請を行うことができます
      - url: "https://www.cfa.go.jp/assets/contents/node/basic_page/field_ref_resources/be80930d-51d1-4084-aa3e-b80930646538/5f5881e1/20251014_policies_shussan-kosodate_84.pdf"
        title: 妊婦のための支援給付 自治体職員向けQ&A（令和7年10月10日）
        as_of: 令和7年10月10日
        checked: 2026-12-30
        quotes[2]: 権利の行使ができる時を起算日として、２年となります,国籍に関する要件はありません
    relations: []
    words[7]: 妊娠した,つわり,母子手帳,妊婦健診,双子,流産,死産
    tests[3]:
      - facts:
          ev_birth: yes
          heartbeat: yes
          babies: 1
        truth: "true"
        amount: 100000
      - facts:
          ev_birth: yes
          heartbeat: yes
          babies: 2
        truth: "true"
        amount: 150000
      - facts:
          ev_birth: no
        truth: "false"
        amount: null
  - id: jido-teate
    emoji: 🧒
    name: 児童手当
    plain: 高校生年代までの子に月1万〜3万円が出る
    kind: money
    needs[2]:
      - any[2]: ev_child = yes,ev_birth = yes
      - kids >= 1
    check[4]: 上の子が大学生年代でも、親が世話をして生活費などを負担していれば「第3子」の数に入る（確認書が要る）,離婚協議中などで別居の時は、子と同居している親が優先,子が海外に住む場合や施設に入っている場合は扱いが変わる,公務員は市区町村でなく勤務先に申請する
    amounts[1]{label,expr,unit,note}:
      1か月の目安,"30000 * min(kids, max(0, kids + kids_19to22 - 2)) + 10000 * (kids - min(kids, max(0, kids + kids_19to22 - 2))) + 5000 * max(0, kids_u3 - min(kids, max(0, kids + kids_19to22 - 2)))",円,"3歳未満15,000円、3歳から高校生年代10,000円、第3子以降30,000円。所得制限なし"
    deadline: 出生・引っ越しの翌日から15日以内（遅れた月の分は原則もらえない）
    where: 住んでいる市区町村（公務員は勤務先）
    docs[3]: 認定請求書（2人目以降は額改定認定請求書）,健康保険の資格が分かる物（市区町村が求める場合）,監護相当・生計費の負担についての確認書（大学生年代の子を数える場合）
    form:
      label: 児童手当制度のご案内（こども家庭庁）
      url: "https://www.cfa.go.jp/policies/kokoseido/jidouteate/annai"
    sources[3]:
      - url: "https://www.cfa.go.jp/policies/kokoseido/jidouteate/annai"
        title: 児童手当制度のご案内（こども家庭庁）
        as_of: ""
        checked: 2026-12-30
        quotes[5]: "15,000円（第3子以降は30,000円）","10,000円（第3子以降は30,000円）",異動日の翌日から15日以内,22歳に達する日以後の最初の3月31日まで,遅れた月分の手当を受けられなくなります
      - url: "https://www.cfa.go.jp/policies/kokoseido/jidouteate/faq/ippan"
        title: 児童手当Q&A（こども家庭庁）
        as_of: ""
        checked: 2026-12-30
        quotes[2]: 出生日の次の日から数えて15日以内,年齢が上の子から数えて3人目以降の子
      - url: "https://www.gov-online.go.jp/tokusyu/jidoteate/"
        title: 2024年10月分から児童手当が大幅拡充（政府広報オンライン）
        as_of: ""
        checked: 2026-12-30
        quotes[2]: 今後は所得にかかわらず全額支給されます,第3子以降の支給額を3万円に増額
    relations: []
    words[7]: 子どもが生まれた,子育て費用,3人目,引っ越した,高校生の子,毎月もらえるお金,おむつ代
    tests[4]:
      - facts:
          ev_child: yes
          kids: 1
          kids_u3: 1
          kids_19to22: 0
        truth: "true"
        amount: 15000
      - facts:
          ev_child: yes
          kids: 3
          kids_u3: 1
          kids_19to22: 0
        truth: "true"
        amount: 50000
      - facts:
          ev_child: yes
          kids: 2
          kids_u3: 0
          kids_19to22: 1
        truth: "true"
        amount: 40000
      - facts:
          ev_child: yes
          kids: 0
        truth: "false"
        amount: null
  - id: jido-fuyo
    estimate_review: 扶養親族数・法定の所得と境界額の確認が必要なため、概算は再検証中です。公式様式・申請先は案内できます。
    emoji: 👩‍👧
    name: 児童扶養手当
    plain: ひとり親などに月最大約4万8千円と加算が出る
    kind: money
    needs[7]:
      - ev_child = yes
      - any[3]: single_parent = yes,parent_shogai = yes,yoikusha = yes
      - kids >= 1
      - salary < 11600000
      - any[2]: salary <= 3850000,kids >= 2
        else: 年収の線は、給与だけで扶養が子だけの目安。親や大学生の子も扶養していると上がる（市区町村で確認）
      - any[2]: salary <= 4325000,kids >= 3
        else: 年収の線は、給与だけで扶養が子だけの目安。親や大学生の子も扶養していると上がる（市区町村で確認）
      - any[2]: salary <= 4800000,kids >= 4
        else: 年収の線は、給与だけで扶養が子だけの目安。親や大学生の子も扶養していると上がる（市区町村で確認）
    check[4]: 年収の線は給与だけ・子を全員扶養している場合の目安。自営業や養育費（8割を所得に足す）がある時は所得で決まる,届けのない結婚（事実婚）も婚姻として扱われ、対象から外れることがある,同居の親・きょうだいの所得、公的年金を受けている場合は減額や停止がある,親に一定の障害がある家庭や、親に代わり育てている人も対象になり得る。受給5年後は手続きをしないと半額停止がある
    amounts[2]{label,expr,unit,note}:
      1人目の月額の目安,48050 if shotoku < 690000 + 380000 * kids else ((48050 - ((shotoku - 690000 - 380000 * kids) * 0.0264029 + 15) // 10 * 10) if shotoku < 2080000 + 380000 * kids else 0),円,"令和8年4月からの額。所得に応じて48,040円〜11,340円に減る。子を全員扶養している前提"
      2人目からの加算（全額の場合の月額）,"11350 * max(0, kids - 1)",円,"2人目以降1人につき11,350円。所得により11,340円〜5,680円に減る"
    deadline: 期限はないが、請求した月の翌月分から。受給中は毎年8月に現況届
    where: 住んでいる市区町村の窓口
    docs[4]: 認定請求書,本人と子の戸籍謄本か抄本,世帯全員の住民票の写し,所得が分かる書類（市区町村が求める場合）
    form:
      label: 児童扶養手当について（こども家庭庁）
      url: "https://www.cfa.go.jp/policies/hitori-oya/fuyou-teate"
    sources[4]:
      - url: "https://www.cfa.go.jp/assets/contents/node/basic_page/field_ref_resources/71de338f-5ed2-4c95-9848-3fd387d0b4d7/a4e6f323/20260408_policies_hitori-oya_fuyou-teate_19.pdf"
        title: 児童扶養手当の概要（こども家庭庁）
        as_of: 令和8年4月8日
        checked: 2026-12-30
        quotes[4]: 全部支給：４８，０５０円,全部支給：１１，３５０円,18歳に達する日以後の最初の３月31日まで,一部支給（２人世帯）：３８５万円
      - url: "https://www.cfa.go.jp/assets/contents/node/basic_page/field_ref_resources/0a870592-1814-4b21-bf56-16f06080c594/0f69b7f8/20260424_policies_hitori-oya_112.pdf"
        title: ひとり親家庭等の支援 経済的支援（こども家庭庁）
        as_of: 令和8年4月
        checked: 2026-12-30
        quotes[2]: 毎年８月に提出する現況届による手当額の改定,0.0264029 ＋１０円
      - url: "https://www.mhlw.go.jp/web/t_doc?dataId=82082000&dataType=0&pageNo=1"
        title: 児童扶養手当法
        as_of: ""
        checked: 2026-12-30
        quotes[2]: 事実上婚姻関係と同様の事情にある場合を含み,認定の請求をした日の属する月の翌月
      - url: "https://www.mhlw.go.jp/web/t_doc?dataId=82084000&dataType=0&pageNo=1"
        title: 児童扶養手当法施行規則
        as_of: ""
        checked: 2026-12-30
        quotes[2]: 戸籍の謄本又は抄本,世帯の全員の住民票の写し
    relations: []
    words[8]: 離婚した,シングルマザー,シングルファザー,母子家庭,父子家庭,養育費がない,未婚で出産,配偶者が亡くなった
    tests[5]:
      - facts:
          ev_child: yes
          single_parent: yes
          kids: 1
          salary: 1810000
          shotoku: 1220000
        truth: "true"
        amount: 44080
      - facts:
          ev_child: yes
          single_parent: yes
          kids: 1
          salary: 1500000
          shotoku: 700000
        truth: "true"
        amount: 48050
      - facts:
          ev_child: yes
          single_parent: yes
          kids: 1
          salary: 5000000
        truth: unknown
        amount: null
      - facts:
          ev_child: yes
          single_parent: yes
          kids: 2
        truth: unknown
        amount: null
      - facts:
          ev_child: yes
          single_parent: no
          parent_shogai: no
          yoikusha: no
        truth: "false"
        amount: null
  - id: sanzen-nenkin
    emoji: 🧾
    name: 国民年金保険料の産前産後期間の免除
    plain: 出産前後の4か月、国民年金保険料がゼロになる
    kind: relief
    needs[3]: ev_birth = yes,kokunen1 = yes,preg85 = yes
    check[3]: 免除されても納めたものとして将来の年金に反映される。所得の条件はページに記載なし,任意加入の期間は対象外。付加保険料は納められる,令和8年10月から、1歳までの子を育てる父母の保険料が免除される別の制度（育児免除）も始まった。併せて届け出られる
    amounts: []
    deadline: 出産予定日の6か月前から届出できる。出産後でも出せる
    where: 住民票のある市区町村の国民年金の窓口（郵送も可）
    online:
      label: 電子申請（日本年金機構・産前産後免除）
      url: "https://www.nenkin.go.jp/denshibenri_kojin/shinseisho/sanzensango/sanzensangodenshi.html"
    docs[2]: 国民年金被保険者関係届書（申出書）,母子健康手帳か出産予定日の証明書（出産前の届出）
    form:
      label: 国民年金被保険者関係届書（日本年金機構）
      url: "https://www.nenkin.go.jp/shinsei/kokunen/menjoyuyo/sanzensango.html"
    sources[2]:
      - url: "https://www.nenkin.go.jp/service/kokunen/menjo/20180810.html"
        title: 国民年金保険料の産前産後期間の免除制度（日本年金機構）
        as_of: 2026年10月1日
        checked: 2026-12-30
        quotes[4]: が属する月の前月から4カ月間,3カ月前から6カ月間の国民年金保険料が免除されます,出産予定日の6カ月前から届出可能です,妊娠85日（4カ月）以上の出産をいいます
      - url: "https://www.nenkin.go.jp/service/kokunen/menjo/ikujimenjo.html"
        title: 国民年金保険料の育児免除制度（日本年金機構）
        as_of: 2026年12月11日
        checked: 2026-12-30
        quotes[2]: 産前産後免除期間に引き続く9カ月間,子を養育することとなった日の属する月から
    relations: []
    words[6]: 自営業で出産,フリーランスの産休,年金の保険料,学生で出産,無職で妊娠,双子
    tests[3]:
      - facts:
          ev_birth: yes
          kokunen1: yes
          preg85: yes
        truth: "true"
        amount: null
      - facts:
          ev_birth: yes
          kokunen1: no
        truth: "false"
        amount: null
      - facts:
          ev_birth: yes
        truth: unknown
        amount: null
  - id: shugaku-enjo
    emoji: 🎒
    name: 就学援助
    plain: 小中学校の給食費や学用品費を市区町村が助ける
    kind: money
    needs[3]:
      - any[2]: ev_child = yes,ev_study = yes
      - stu_elem = yes
      - any[3]: nontax = yes,single_parent = yes,ev_money = yes
    check[3]: 収入の基準も出る費目・金額も市区町村ごとに違う。非課税でなくても対象になる所がある,"基準の例: 住民税の非課税・減免、児童扶養手当を受けている、保護基準の1.1〜1.5倍以内の収入、家計の急変",申請の時期や年度途中の扱い、入学前の支給があるかは市区町村に要確認
    amounts: []
    deadline: 市区町村ごとに違う（学校か教育委員会に確認）
    where: 住んでいる市区町村の教育委員会か学校
    docs[2]: 申請書（市区町村の様式）,収入や非課税が分かる書類（市区町村が求める場合）
    form:
      label: 都道府県別の問い合わせ先（文部科学省）
      url: "https://www.mext.go.jp/a_menu/shotou/career/05010502/1414943_00003.htm"
    sources[2]:
      - url: "https://www.mext.go.jp/a_menu/shotou/career/05010502/017.htm"
        title: 就学援助制度について（文部科学省）
        as_of: ""
        checked: 2026-12-30
        quotes[3]: 認定基準は各市町村が規定,新入学児童生徒学用品費等,お住まいの市町村にお問い合わせください
      - url: "https://www.mext.go.jp/content/20260708-mxt_shuugaku-000050859_32.pdf"
        title: 就学援助実施状況等調査（令和7年度の認定基準）
        as_of: 令和7年度
        checked: 2026-12-30
        quotes[2]: 令和７年度当初における準要保護の認定基準,生活保護の基準額に一定の係数を掛けたもの
    relations: []
    words[8]: 給食費,ランドセル,修学旅行,学用品,PTA会費,小学校入学,中学の制服,部活の費用
    tests[3]:
      - facts:
          ev_child: yes
          stu_elem: yes
          nontax: yes
        truth: "true"
        amount: null
      - facts:
          ev_child: yes
          stu_elem: no
        truth: "false"
        amount: null
      - facts:
          ev_study: yes
          stu_elem: yes
          nontax: no
        truth: unknown
        amount: null
  - id: koko-shugaku
    emoji: 🏫
    name: 高等学校等就学支援金
    plain: 高校の授業料が所得に関係なく軽くなる
    kind: relief
    needs[3]:
      - any[2]: ev_study = yes,ev_child = yes
      - stu_high = yes
      - hs_done = no
    check[4]: 令和8年4月から所得制限がなくなった。日本に住所があり、国籍・在留資格などの条件を満たすことが要る（対象外の人には旧制度の経過措置）,"上限は学校の種類で違う。年額で公立の全日制118,800円、私立の全日制457,200円、私立の通信制337,200円",3年（定時制・通信制は4年）を超えて在学している人、専攻科・別科、科目履修生は対象外,授業料以外の費用には、所得の条件がある高校生等奨学給付金が別にある
    amounts[1]{label,expr,unit,note}:
      授業料から引かれる年額の目安（私立の全日制）,"min(hs_fee, 457200)",円,"授業料と上限457,200円の小さい方。学校が代わりに受け取り授業料に充てる"
    deadline: 原則、申し込んだ月の分から。学校が決めた期日までに
    where: 通っている（入学する）学校
    online:
      label: e-Shien（オンライン申請の案内）
      url: "https://www.mext.go.jp/a_menu/shotou/mushouka/01753.html"
    docs[2]: 学校から配られるe-ShienのID・パスワード,住民票の写し（日本国籍以外は在留カードなど。都道府県により異なる）
    form:
      label: 高校生等への修学支援（文部科学省）
      url: "https://www.mext.go.jp/a_menu/shotou/mushouka/index.htm"
    sources[3]:
      - url: "https://www.mext.go.jp/content/20260714-mxt_shuukyo03-1294807.pdf"
        title: 高校生の授業料支援制度が新しくなります（令和8年度版）
        as_of: 令和8年度
        checked: 2026-12-30
        quotes[2]: 所得制限が撤廃され,国籍・在留資格等の要件
      - url: "https://www.mext.go.jp/a_menu/shotou/mushouka/1342600.htm"
        title: 高等学校等就学支援金制度に関するQ&A（文部科学省）
        as_of: ""
        checked: 2026-12-30
        quotes[3]: "私立高校（全日制）の場合、45万7,200円",就学支援金の支給は申し込みが行われた月からの開始,高校等を既に卒業した生徒
      - url: "https://www.mext.go.jp/a_menu/shotou/mushouka/index.htm"
        title: 高校生等への修学支援（文部科学省）
        as_of: ""
        checked: 2026-12-30
        quotes[2]: 令和8年3月31日成立、4月1日施行,支給に関する法律の一部を改正する法律が成立しました
    relations: []
    words[7]: 高校の学費,授業料,私立高校,高校入学,通信制高校,高専,高校無償化
    tests[3]:
      - facts:
          ev_study: yes
          stu_high: yes
          hs_done: no
          hs_fee: 118800
        truth: "true"
        amount: 118800
      - facts:
          ev_study: yes
          stu_high: yes
          hs_done: no
          hs_fee: 600000
        truth: "true"
        amount: 457200
      - facts:
          ev_study: yes
          stu_high: yes
          hs_done: yes
        truth: "false"
        amount: null
  - id: shugaku-shien
    emoji: 🎓
    name: 高等教育の修学支援新制度（授業料等減免・給付型奨学金）
    plain: 大学などの授業料が減り、返さない奨学金が出る
    kind: money
    needs[4]:
      - ev_study = yes
      - stu_univ = yes
      - any[3]: kids_support >= 3,nontax = yes,house_income <= 8240000
      - any[3]: kids_support >= 3,nontax = yes,house_income <= 4610000
        else: 共働きの世帯や、私立の理工農系に通う人は、この年収でも支援を受けられることがある（JASSOの進学資金シミュレーターで確認）
    check[4]: 子を3人以上扶養する世帯は、所得制限なしで授業料・入学金の減免を受けられる（学生本人も扶養に入っていること）。奨学金の額は収入で変わる,年収の線は4人世帯で親1人が給与の場合の目安（JASSO）。共働きや私立の理工農系などは、合計約824万円まで一部の支援がありうる,"資産は合計5,000万円未満（多子世帯の授業料減免は3億円未満）が条件",高校卒業後2年以内の入学、学ぶ意欲・成績の条件があり、対象の学校に限る
    amounts[3]{label,expr,unit,note,when,unless}:
      授業料の減免の年額（私立大学・多子世帯か第1区分）,"min(univ_fee, 700000)",円,上限は私立大学70万円、国公立大学54万円。短大・高専・専門学校は低い。奨学金は含まない,"",""
      授業料の減免の年額（私立大学・第2区分）,"min(univ_fee, 700000) * 2 // 3",円,上限は私立大学70万円、国公立大学54万円。短大・高専・専門学校は低い。奨学金は含まない,"",kids_support >= 3 & nontax = yes & house_income <= 2950000
      授業料の減免の年額（私立大学・第3区分）,"min(univ_fee, 700000) // 3",円,上限は私立大学70万円、国公立大学54万円。短大・高専・専門学校は低い。奨学金は含まない,"",kids_support >= 3 & nontax = yes & house_income <= 2950000
    deadline: 在学生は春（4〜6月）と秋（9〜11月）、進学前は高3の春から。締切は学校ごと
    where: 通っている学校の奨学金窓口（進学前は高校）
    docs[2]: 給付奨学金の確認書兼地方税同意書,授業料等減免の申請書（大学などの様式）
    form:
      label: 高等教育の修学支援新制度（文部科学省）
      url: "https://www.mext.go.jp/kyufu/index.html"
    sources[3]:
      - url: "https://www.mext.go.jp/kyufu/index.html"
        title: 高等教育の修学支援新制度（文部科学省）
        as_of: 令和8年11月5日
        checked: 2026-12-30
        quotes[2]: 多子世帯の学生は所得制限なく授業料等の減免の対象,高3の春から申し込みOK!
      - url: "https://www.mext.go.jp/content/20260904-mxt_gakushi01-100001505_6.pdf"
        title: 多子世帯の大学等の授業料等減免に係るFAQ（文部科学省）
        as_of: 令和8年9月
        checked: 2026-12-30
        quotes[4]: 扶養する子供が３人以上,最大70万円×４年＋26万円,多子世帯の授業料等減免の場合は３億円未満,２年を経過していない者
      - url: "https://www.jasso.go.jp/shogakukin/about/kyufu/kakei/zaigaku.html"
        title: 進学後（在学採用）の給付奨学金の家計基準（日本学生支援機構）
        as_of: 2026年8月19日
        checked: 2026-12-30
        quotes[2]: 学生等本人と生計維持者の市町村民税所得割が非課税であること,"51,300円以上154,500円未満であること"
    relations: []
    words[8]: 大学の学費,入学金,専門学校,奨学金,仕送り,子どもが3人,進学をあきらめたくない,短大
    tests[4]:
      - facts:
          ev_study: yes
          stu_univ: yes
          kids_support: 3
          univ_fee: 1000000
        truth: "true"
        amount: 700000
      - facts:
          ev_study: yes
          stu_univ: yes
          kids_support: 1
          house_income: 3800000
          univ_fee: 535800
        truth: "true"
        amount: 535800
      - facts:
          ev_study: yes
          stu_univ: yes
          kids_support: 2
          nontax: no
          house_income: 9000000
        truth: "false"
        amount: null
      - facts:
          ev_study: yes
          stu_univ: yes
          kids_support: 2
        truth: unknown
        amount: null
  - id: shussei-todoke
    emoji: 📝
    name: 出生届
    plain: 赤ちゃんが生まれたら14日以内に出す届け
    kind: duty
    needs[2]: ev_birth = yes,todoke_done = no
    check[2]: 国外で生まれた時は3か月以内。国籍留保の届けも一緒に出さないと日本国籍を失う場合がある,オンラインで出せるのは、親の本籍地の市区町村が対応しているなど条件を満たす場合だけ
    amounts: []
    deadline: 生まれた日から14日以内
    where: 子の出生地・本籍地か、届け出る人のいる所の市区町村役場
    online:
      label: マイナポータルでの出生届の提出（デジタル庁の案内）
      url: "https://services.digital.go.jp/mynaportal/news/20240830-01/"
    docs[2]: 出生届書,出生証明書（医師・助産師などが書く）
    form:
      label: 出生届（法務省）
      url: "https://www.moj.go.jp/ONLINE/FAMILYREGISTER/5-1.html"
    sources[2]:
      - url: "https://www.moj.go.jp/ONLINE/FAMILYREGISTER/5-1.html"
        title: 出生届（法務省）
        as_of: ""
        checked: 2026-12-30
        quotes[3]: 出生の日から14日以内,国外で出生したときは3か月以内,手数料はかかりません
      - url: "https://services.digital.go.jp/mynaportal/news/20240830-01/"
        title: マイナポータルから、出生届のオンライン提出ができる機能をリリースしました（デジタル庁）
        as_of: 2024年8月30日
        checked: 2026-12-30
        quotes[2]: 生まれた子の親の本籍地の市区町村がオンライン提出に対応している,医療機関から取得した出生証明書の画像データを添付し
    relations: []
    words[6]: 赤ちゃんが生まれた,名前を決めた,役所に届ける,戸籍,住民票に入れる,海外で出産
    tests[2]{facts{ev_birth,todoke_done},truth,amount}:
      yes,no,"true",null
      yes,yes,"false",null
```

## 💼 離職と保険料

```toon
programs[12]:
  - id: kihon-teate
    emoji: 💼
    name: 雇用保険の基本手当（失業手当）
    plain: 仕事を探している間、前の給料の一部がもらえる
    kind: money
    needs[6]:
      - ev_left_job = yes
      - koyou_months >= 6
      - any[2]: koyou_months >= 12,leave_reason in company|reasoned
      - any[2]: age < 65,left_age < 65
      - unable30 = no
      - any[2]: left_days <= 365,encho_done = yes
    check[4]: 6か月で足りるのは会社都合・やむを得ない離職だけで、辞める前1年間で数える。離職理由はハローワークが判断する,自己都合は7日の待期の後さらに原則1か月出ない（令和7年4月1日以降の離職）。5年内に2回以上の自己都合退職などは3か月,もらえるのは原則、離職の翌日から1年の間だけ。延長や所定給付日数330日・360日の例外がある。65歳以上で辞めた人は別の一時金,雇い止めの人の日数を手厚くする特例は令和9年3月31日の離職まで。令和11年度末まで続ける案（令和8年12月22日の部会報告案）は成立を要確認
    amounts[2]{label,expr,unit,note}:
      1日あたりの目安,"((max(2562, 0.8 * (pay_month / 30)) if (pay_month / 30) < 5480 else 0.8 * (pay_month / 30) - 0.3 * (((pay_month / 30) - 5480) / 8010) * (pay_month / 30) if (pay_month / 30) <= 13490 else min(0.5 * (pay_month / 30), 7450 if age < 30 else 8270 if age < 45 else 9110)) if age < 60 else (max(2562, 0.8 * (pay_month / 30)) if (pay_month / 30) < 5480 else min(0.8 * (pay_month / 30) - 0.35 * (((pay_month / 30) - 5480) / 6640) * (pay_month / 30), 0.05 * (pay_month / 30) + 4848) if (pay_month / 30) <= 12120 else min(0.45 * (pay_month / 30), 7830)))",円,令和8年8月1日からの計算式と上限・下限。辞める前6か月の賃金÷180×45〜80％。年齢の区分は辞めた日の年齢で決まる
      90日分の目安,"((max(2562, 0.8 * (pay_month / 30)) if (pay_month / 30) < 5480 else 0.8 * (pay_month / 30) - 0.3 * (((pay_month / 30) - 5480) / 8010) * (pay_month / 30) if (pay_month / 30) <= 13490 else min(0.5 * (pay_month / 30), 7450 if age < 30 else 8270 if age < 45 else 9110)) if age < 60 else (max(2562, 0.8 * (pay_month / 30)) if (pay_month / 30) < 5480 else min(0.8 * (pay_month / 30) - 0.35 * (((pay_month / 30) - 5480) / 6640) * (pay_month / 30), 0.05 * (pay_month / 30) + 4848) if (pay_month / 30) <= 12120 else min(0.45 * (pay_month / 30), 7830))) * 90",円,日数は年齢・加入期間・離職理由で変わる。表のいちばん短い日数が90日。年齢の区分は辞めた日の年齢で決まる
    deadline: 離職の翌日から1年以内にもらい終える。離職票が届いたら早めに
    where: 住所地のハローワーク
    docs[5]: 離職票-1・離職票-2,マイナンバー確認書類,本人確認書類,写真2枚,本人名義の通帳かキャッシュカード
    form:
      label: 雇用保険の手続き（ハローワーク）
      url: "https://www.hellowork.mhlw.go.jp/insurance/insurance_procedure.html"
    sources[5]:
      - url: "https://www.hellowork.mhlw.go.jp/insurance/insurance_basicbenefit.html"
        title: 基本手当について（ハローワーク）
        as_of: 令和8年8月1日現在
        checked: 2026-12-30
        quotes[5]: 通算して12か月以上あること,離職した日の翌日から1年間,180で割って算出,およそ50～80％,令和8年8月1日現在
      - url: "https://www.mhlw.go.jp/content/001726934.pdf"
        title: 基本手当日額の計算（令和8年8月1日から）
        as_of: 令和8年8月1日
        checked: 2026-12-30
        quotes[3]: "年齢に関係なく、2,562 円になります","0.05w＋4,848",年齢区分などによって計算方法が異なります
      - url: "https://www.mhlw.go.jp/stf/seisakunitsuite/bunya/0000139508.html"
        title: Q＆A 労働者の皆様へ（基本手当、再就職手当）
        as_of: ""
        checked: 2026-12-30
        quotes[3]: 令和７年４月１日以降である場合は原則１か月,給付制限は３か月となります。,原則として離職日の翌日から１年間
      - url: "https://www.hellowork.mhlw.go.jp/insurance/insurance_benefitdays.html"
        title: 基本手当の所定給付日数
        as_of: ""
        checked: 2026-12-30
        quotes[2]: 2009年3月31日から2027年3月31日までの間,所定給付日数が特定受給資格者と同様となります
      - url: "https://www.mhlw.go.jp/content/11601000/001783319.pdf"
        title: 雇用保険部会報告（案）
        as_of: 令和8年12月22日
        checked: 2026-12-30
        quotes[1]: 令和11年度末まで（３年間）とすべきである
    relations[2]{with,kind,note}:
      jukyu-encho,either,すぐ働けない間は基本手当は出ない。先に延長を申請し、働けるようになってから受ける
      kyushokusha-shien,either,基本手当を受けられる人は対象外
    words[9]: 会社をやめた,失業,クビになった,仕事を探している,退職した,失業手当,収入がない,転職,雇い止め
    tests[4]:
      - facts:
          ev_left_job: yes
          koyou_months: 24
          leave_reason: own
          age: 40
          unable30: no
          left_days: 20
          pay_month: 150000
        truth: "true"
        amount: 4000
      - facts:
          ev_left_job: yes
          koyou_months: 8
          leave_reason: company
          age: 50
          unable30: no
          left_days: 20
          pay_month: 600000
        truth: "true"
        amount: 9110
      - facts:
          ev_left_job: yes
          koyou_months: 8
          leave_reason: own
          age: 40
          unable30: no
          left_days: 20
        truth: "false"
        amount: null
      - facts:
          ev_left_job: yes
          koyou_months: 8
          age: 40
          unable30: no
          left_days: 20
        truth: unknown
        amount: null
  - id: jukyu-encho
    emoji: ⏸️
    name: 雇用保険の受給期間の延長
    plain: すぐ働けないとき、失業手当の期限を延ばせる
    kind: relief
    needs[5]:
      - ev_left_job = yes
      - koyou_months >= 6
      - any[2]: koyou_months >= 12,leave_reason in company|reasoned
      - unable30 = yes
      - left_days <= 1461
    check[3]: 理由は病気・けが、妊娠・出産・3歳未満の育児、親族の介護など。働けない状態が30日以上続いてから申請する,期限内でも申請が遅いと、給付日数を全部は受け取れないことがある,60歳以上の定年で休養したい人は別枠で、離職の翌日から2か月以内に申請、最長1年
    amounts: []
    deadline: 30日を過ぎたらできるだけ早く。遅くとも延長後の受給期間の最後の日まで
    where: 住所地のハローワーク（窓口・郵送。詳しくは管轄に確認）
    docs[4]: 受給期間延長申請書,離職票-2,本人確認書類,働けない理由の証明書類
    form:
      label: 受給期間延長の手続き（ハローワーク足立）
      url: "https://jsite.mhlw.go.jp/tokyo-hellowork/list/adachi/kyufu_encho.html"
    sources[3]:
      - url: "https://www.mhlw.go.jp/stf/seisakunitsuite/bunya/0000139508.html"
        title: Q＆A 労働者の皆様へ（基本手当、再就職手当）
        as_of: ""
        checked: 2026-12-30
        quotes[3]: 30日以上継続して職業に就くことができない場合,加えることができる期間は最大３年間です,延長後の受給期間の最後の日までの間であれば、申請は可能です
      - url: "https://www.hellowork.mhlw.go.jp/insurance/insurance_basicbenefit.html"
        title: 基本手当について（ハローワーク）
        as_of: 令和8年8月1日現在
        checked: 2026-12-30
        quotes[2]: 引き続き30日以上働くことができなくなったとき,延長できる期間は最長で3年間
      - url: "https://jsite.mhlw.go.jp/tokyo-hellowork/list/adachi/kyufu_encho.html"
        title: 受給期間延長の手続き（ハローワーク足立）
        as_of: ""
        checked: 2026-12-30
        quotes[2]: 妊娠・出産・育児（3歳未満に限る）,申請期限は延長後の受給期間の最後の日まで
    relations[1]{with,kind,note}:
      kihon-teate,either,働けるようになったら基本手当に切り替える
    words[8]: 病気で会社をやめた,妊娠して退職,出産,育児,けが,療養,介護でやめた,すぐ働けない
    tests[3]:
      - facts:
          ev_left_job: yes
          koyou_months: 24
          unable30: yes
          left_days: 60
        truth: "true"
        amount: null
      - facts:
          ev_left_job: yes
          koyou_months: 24
          unable30: no
          left_days: 60
        truth: "false"
        amount: null
      - facts:
          ev_left_job: yes
          koyou_months: 24
          left_days: 60
        truth: unknown
        amount: null
  - id: saishushoku
    emoji: 🎉
    name: 再就職手当
    plain: 早く次の仕事が決まると、残りの失業手当の一部が出る
    kind: money
    needs[4]:
      - ev_left_job = yes
      - new_job = yes
      - left_third = yes
      - any[2]: age < 65,left_age < 65
    check[4]: 7日の待期の後の就職であること。自己都合などで給付制限がある人の最初の1か月は、ハローワークか職業紹介事業者の紹介に限る,前の会社への再就職、求職申込みより前の内定、過去3年以内に再就職手当などを受けた人は対象外。原則、雇用保険に入ること,"計算に使う1日分の上限6,745円（60〜64歳5,454円）は令和9年7月31日まで",計算方法を見直す案（令和8年12月22日の部会報告案）が出ている。成立と施行日は要確認
    amounts[1]{label,expr,unit,note}:
      再就職手当の目安,"min(daily_benefit, 6745 if age < 60 else 5454) * days_left * (7 if days_left * 3 >= days_total * 2 else 6 if days_left * 3 >= days_total else 0) // 10",円,"残日数×1日分×70％（3分の2以上残）か60％（3分の1以上残）。59歳までに辞めた人は、今60歳以上でも1日分の上限が6,745円"
    deadline: 就職した日の翌日から1か月以内。過ぎても2年の時効までは申請できる
    where: 住所地のハローワーク
    docs[4]: 再就職手当支給申請書,雇用保険受給資格者証,採用証明書,失業認定申告書
    form:
      label: 再就職手当のご案内（PDF）
      url: "https://www.hellowork.mhlw.go.jp/doc/saishuushokuteate.pdf"
    sources[3]:
      - url: "https://www.hellowork.mhlw.go.jp/doc/saishuushokuteate.pdf"
        title: 再就職手当のご案内
        as_of: 令和8年8月
        checked: 2026-12-30
        quotes[4]: 就職した日の翌日から１か月以内に,１年を超えて勤務することが確実であること,令和９年７月31日までの額です,所定給付日数の３分の１以上あること
      - url: "https://www.hellowork.mhlw.go.jp/insurance/insurance_stepup.html"
        title: 就職促進給付
        as_of: ""
        checked: 2026-12-30
        quotes[2]: 所定給付日数の3分の1以上あり,"基本手当日額の上限は、6,745円（60歳以上65歳未満は5,454円）となります"
      - url: "https://www.mhlw.go.jp/content/11601000/001783319.pdf"
        title: 雇用保険部会報告（案）
        as_of: 令和8年12月22日
        checked: 2026-12-30
        quotes[1]: 再就職手当等について、以下のとおり見直すべきである
    relations: []
    words[7]: 次の仕事が決まった,就職が決まった,転職先,早く決まった,お祝い金,開業,内定
    tests[4]:
      - facts:
          ev_left_job: yes
          new_job: yes
          left_third: yes
          age: 40
          daily_benefit: 4000
          days_total: 90
          days_left: 90
        truth: "true"
        amount: 252000
      - facts:
          ev_left_job: yes
          new_job: yes
          left_third: yes
          age: 40
          daily_benefit: 4000
          days_total: 270
          days_left: 228
        truth: "true"
        amount: 638400
      - facts:
          ev_left_job: yes
          new_job: yes
          left_third: yes
          age: 40
          daily_benefit: 4000
          days_total: 270
          days_left: 178
        truth: "true"
        amount: 427200
      - facts:
          ev_left_job: yes
          new_job: yes
          left_third: no
          age: 40
        truth: "false"
        amount: null
  - id: kyoiku-kunren
    emoji: 📚
    name: 教育訓練給付金
    plain: 資格や仕事の講座の受講料が一部戻る
    kind: money
    needs[5]:
      - any[2]: ev_study = yes,ev_left_job = yes
      - want_training = yes
      - koyou_years >= 1
      - any[3]: work = employee,left_days <= 365,encho_kunren = yes
      - course_designated = yes
    check[4]: 1年で足りるのは初めて使う人の一般・特定一般。初めての専門実践は2年、前に使った人は3年の加入と前回から3年以上が要る,離職から1年を過ぎても、妊娠・出産・育児・病気などで受講できなかった日数は延ばせる（最大20年以内）,専門実践と特定一般は受講開始の2週間前までに、訓練前キャリアコンサルティングと受給資格確認が要る。修了・就職で上乗せがある,失業中の45歳未満などへの教育訓練支援給付金は令和8年度末までの暫定措置。延長案が出ているので、令和9年4月以降の受講は要確認
    amounts[3]{label,expr,unit,note}:
      一般教育訓練なら,"min(100000, course_fee * 0.2) if course_fee * 0.2 > 4000 else 0",円,受講料の20％、上限10万円。4千円以下は出ない
      特定一般教育訓練なら,"min(200000, course_fee * 0.4) if course_fee * 0.4 > 4000 else 0",円,受講料の40％、上限20万円（資格取得・就職の上乗せ前）
      専門実践教育訓練なら（1年分）,"min(400000, course_fee * 0.5) if course_fee * 0.5 > 4000 else 0",円,1年分の受講料の50％、年間上限40万円（上乗せ前）
    deadline: 一般・特定一般は修了日の翌日から1か月以内。専門実践は6か月ごと。過ぎても2年の時効までは申請できる
    where: 住所地のハローワーク
    docs[5]: 教育訓練給付金支給申請書,修了証明書,受講料の領収書,本人・住所の確認書類,マイナンバー確認書類
    form:
      label: 教育訓練給付金（ハローワーク）
      url: "https://www.hellowork.mhlw.go.jp/insurance/insurance_education.html"
    sources[2]:
      - url: "https://www.mhlw.go.jp/stf/seisakunitsuite/bunya/0000197028.html"
        title: Q&A 一般教育訓練給付金
        as_of: ""
        checked: 2026-12-30
        quotes[5]: 初めて教育訓練給付金を受給する場合は１年,教育訓練経費の20％（上限10万円）となります,４千円を超えない場合は支給されません,受講開始日までが１年以内,原則１か月以内に支給申請手続を行ってください
      - url: "https://www.hellowork.mhlw.go.jp/insurance/insurance_education.html"
        title: 教育訓練給付金（ハローワーク）
        as_of: ""
        checked: 2026-12-30
        quotes[2]: 教育訓練経費の40％（上限20万円）をハローワークから支給します,教育訓練経費の50％（年間上限40万円）に当たる支給が受けられます
    relations: []
    words[8]: 資格を取りたい,講座,スクール,学び直し,受講料,スキルアップ,通信講座,リスキリング
    tests[4]:
      - facts:
          ev_study: yes
          want_training: yes
          koyou_years: 5
          work: employee
          course_designated: yes
          course_fee: 300000
        truth: "true"
        amount: 60000
      - facts:
          ev_left_job: yes
          want_training: yes
          koyou_years: 2
          left_days: 100
          course_designated: yes
          course_fee: 20000
        truth: "true"
        amount: 0
      - facts:
          ev_study: yes
          want_training: yes
          koyou_years: 5
          work: employee
          course_designated: no
        truth: "false"
        amount: null
      - facts:
          ev_study: yes
          want_training: yes
          koyou_years: 5
          work: employee
        truth: unknown
        amount: null
  - id: kyushokusha-shien
    emoji: 🧑‍🏫
    name: 求職者支援制度の職業訓練受講給付金
    plain: 失業手当がない人が、訓練を受けながら月10万円
    kind: money
    needs[6]:
      - any[2]: ev_left_job = yes,ev_money = yes
      - want_training = yes
      - jobless_benefit = no
      - income_month <= 120000
      - household_income_month <= 340000
      - household_assets <= 3000000
    check[5]: 住んでいる所以外に土地・建物を持っていないこと。家族に同じ給付金で訓練中の人がいないこと,訓練は原則すべて出席。やむを得ない欠席も証明が要り、8割以上の出席が条件,過去6年以内にこの給付金を受けた人、過去3年以内に不正受給をした人は対象外。ハローワークが訓練を必要と認めることが前提,要件に合わなくても訓練だけ無料で受けられることがある。給付額を引き上げる案が出ている（額と時期は要確認）,本人の月収が8万円を超えても12万円以下で、世帯が月34万円以下なら、交通費にあたる通所手当だけ受けられる
    amounts[1]{label,expr,unit,note}:
      1か月あたり,(100000 if household_income_month <= 300000 else 0) if income_month <= 80000 else 0,円,職業訓練受講手当。通所手当は別。支給単位期間が28日未満の月は別の計算
    deadline: 訓練の受講申込みと同時に審査を申請。受講中は毎月、指定された来所日に申請
    where: 住所地のハローワーク
    docs[4]: 職業訓練受講給付金支給申請書,就職支援計画書,支給状況（支給記録）,欠席の理由を証明する書類（欠席したとき）
    form:
      label: 職業支援・給付金（ハロトレ特設サイト）
      url: "https://www.mhlw.go.jp/hellotraining/support/"
    sources[3]:
      - url: "https://www.mhlw.go.jp/hellotraining/support/"
        title: 職業支援・給付金などについて知る（ハロトレ）
        as_of: ""
        checked: 2026-12-30
        quotes[2]: 本人の収入が月８万円以下,職業訓練受講給付金の支給を受けることができます
      - url: "https://www.mhlw.go.jp/content/001073991.pdf"
        title: 求職者支援制度のご案内（リーフレット）
        as_of: ""
        checked: 2026-12-30
        quotes[3]: 世帯全体の収入が月30万円以下,世帯全体の金融資産が300万円以下,現在住んでいるところ以外に土地・建物を所有していない
      - url: "https://www.mhlw.go.jp/content/11601000/001783319.pdf"
        title: 雇用保険部会報告（案）
        as_of: 令和8年12月22日
        checked: 2026-12-30
        quotes[1]: 職業訓練受講給付金の給付額の引上げを行うべきである
    relations[1]{with,kind,note}:
      kihon-teate,either,失業手当を受けられる人は対象外
    words[7]: 失業手当がもらえない,職業訓練,手に職,貯金が少ない,自営業をやめた,生活費がない,パートを辞めた
    tests[4]:
      - facts:
          ev_left_job: yes
          want_training: yes
          jobless_benefit: no
          income_month: 50000
          household_income_month: 200000
          household_assets: 1000000
        truth: "true"
        amount: 100000
      - facts:
          ev_left_job: yes
          want_training: yes
          jobless_benefit: no
          income_month: 130000
          household_income_month: 200000
          household_assets: 1000000
        truth: "false"
        amount: 0
      - facts:
          ev_left_job: yes
          want_training: yes
          jobless_benefit: no
          income_month: 50000
          household_income_month: 200000
        truth: unknown
        amount: 100000
      - facts:
          ev_left_job: yes
          want_training: yes
          jobless_benefit: no
          income_month: 100000
          household_income_month: 320000
          household_assets: 0
        truth: "true"
        amount: 0
  - id: nini-keizoku
    emoji: 🩺
    name: 健康保険の任意継続
    plain: 辞めた後も、前の健康保険を2年まで続けられる
    kind: relief
    needs[4]: ev_left_job = yes,kenpo2m = yes,left_days <= 20,age < 75
    check[4]: 20日目が土日祝日なら翌営業日まで。郵送は必着,会社の負担がなくなり保険料は全額自分もち。国民健康保険や家族の扶養と比べて選ぶ,ここの説明と上限32万円（令和8年度）は協会けんぽのもの。健康保険組合の人は加入していた組合に要確認,保険料を期限（毎月10日まで）に納めないと資格を失う
    amounts[2]{label,expr,unit,note}:
      保険料の目安（月・料率が最も低い県）,"min(pay_month, 320000) * (0.0921 + 0.0023 + (0 if age < 40 else 0.0162 if age < 65 else 0))",円,令和8年度の協会けんぽ。新潟県9.21％＋支援金0.23％、40〜64歳は介護1.62％。月給を標準報酬月額とみなした概算
      保険料の目安（月・料率が最も高い県）,"min(pay_month, 320000) * (0.1055 + 0.0023 + (0 if age < 40 else 0.0162 if age < 65 else 0))",円,同じ計算で佐賀県10.55％。標準報酬月額の上限は32万円
    deadline: 退職日の翌日から20日以内（必着）
    where: 協会けんぽの都道府県支部。健康保険組合だった人はその組合
    online:
      label: 協会けんぽの電子申請
      url: "https://www.kyoukaikenpo.or.jp/electronic_application/"
    docs[3]: 任意継続被保険者資格取得申出書,退職日が分かる書類（任意）,口座振替の依頼書（希望する人）
    form:
      label: 任意継続被保険者資格取得申出書
      url: "https://www.kyoukaikenpo.or.jp/application_form/voluntary_continuation/001/index.html"
    sources[4]:
      - url: "https://www.kyoukaikenpo.or.jp/g3/sb3270/"
        title: 任意継続（協会けんぽ）
        as_of: ""
        checked: 2026-12-30
        quotes[2]: 退職日までに被保険者期間が継続して2か月以上あること,退職日の翌日から20日以内に手続すること
      - url: "https://www.kyoukaikenpo.or.jp/application_form/voluntary_continuation/001/index.html"
        title: 任意継続被保険者資格取得申出書
        as_of: ""
        checked: 2026-12-30
        quotes[1]: 資格喪失日（退職日の翌日）から20日以内に提出してください
      - url: "https://www.kyoukaikenpo.or.jp/g1/r7-12/7121001/"
        title: 令和8年度の標準報酬月額の上限
        as_of: 令和7年12月10日
        checked: 2026-12-30
        quotes[1]: 標準報酬月額の上限は、32万円となります
      - url: "https://www.kyoukaikenpo.or.jp/about/business/insurance_rate/rate_prefectures/r08/index.html"
        title: 令和8年度の協会けんぽの保険料率
        as_of: 令和8年度
        checked: 2026-12-30
        quotes[2]: 全国一律の介護保険料率（1.62％）,全国一律の子ども・子育て支援金（0.23％）
    relations[2]{with,kind,note}:
      kokuho-kanyu,either,どちらか一方。保険料を比べて選ぶ
      kokuho-keigen,either,会社都合なら、軽減後の国民健康保険料と比べる
    words[7]: 会社をやめた,保険証,健康保険が切れる,扶養の家族がいる,退職した,病院に通っている,保険料が高い
    tests[4]:
      - facts:
          ev_left_job: yes
          kenpo2m: yes
          left_days: 10
          age: 30
          pay_month: 300000
        truth: "true"
        amount: 28320
      - facts:
          ev_left_job: yes
          kenpo2m: yes
          left_days: 20
          age: 50
          pay_month: 500000
        truth: "true"
        amount: 35392
      - facts:
          ev_left_job: yes
          kenpo2m: yes
          left_days: 40
          age: 30
        truth: "false"
        amount: null
      - facts:
          ev_left_job: yes
          left_days: 10
          age: 30
        truth: unknown
        amount: null
  - id: kokuho-kanyu
    emoji: 🏥
    name: 国民健康保険の加入届
    plain: 会社の保険が切れたら、市区町村の健康保険に入る
    kind: duty
    needs[3]: ev_left_job = yes,next_insurance = undecided,age < 75
    check[3]: 14日を過ぎても届出は必要。保険料は加入の届出日でなく、前の保険が切れた日にさかのぼってかかる,保険料の額、必要書類、オンラインで届け出られるかは市区町村で違う,家族の扶養に入れる人、任意継続を選ぶ人は届出が要らない
    amounts: []
    deadline: 前の健康保険が切れた日から14日以内
    where: 住んでいる市区町村の国民健康保険の窓口
    docs[3]: 健康保険資格喪失証明書,本人確認書類,マイナンバーが分かる物
    form:
      label: 国民健康保険の加入・脱退（厚生労働省）
      url: "https://www.mhlw.go.jp/stf/newpage_21539.html"
    sources[2]:
      - url: "https://www.mhlw.go.jp/stf/newpage_21539.html"
        title: 国民健康保険の加入・脱退について
        as_of: ""
        checked: 2026-12-30
        quotes[3]: 14日以内に、お住まいの市町村の国民健康保険の窓口,他の医療保険（健康保険）に加入している方、その被扶養者,後期高齢者医療制度に加入している方
      - url: "https://www.city.hiroshima.lg.jp/living/hoken-nenkin/1021143/1025565/1003463.html"
        title: 国民健康保険の加入・脱退などの届出（広島市の例）
        as_of: ""
        checked: 2026-12-30
        quotes[2]: 勤務先などの健康保険資格喪失証明書,さかのぼって納めることになります(最長2年間)
    relations[1]{with,kind,note}:
      nini-keizoku,either,どちらか一方。保険料を比べて選ぶ
    words[7]: 会社をやめた,保険証がない,健康保険,扶養を外れた,独立した,フリーランスになった,病院に行けない
    tests[3]:
      - facts:
          ev_left_job: yes
          next_insurance: undecided
          age: 40
        truth: "true"
        amount: null
      - facts:
          ev_left_job: yes
          next_insurance: new_company
          age: 40
        truth: "false"
        amount: null
      - facts:
          ev_left_job: yes
          age: 40
        truth: unknown
        amount: null
  - id: kokuho-keigen
    emoji: 📉
    name: 国民健康保険料（税）の非自発的失業者の軽減
    plain: 会社都合で辞めた人は、国保の保険料が下がる
    kind: relief
    needs[4]:
      - ev_left_job = yes
      - leave_reason in company|reasoned
      - any[2]: age < 65,left_age < 65
      - any[2]: insurance = kokuho,next_insurance = undecided
    check[3]: 対象は雇用保険の特定受給資格者・特定理由離職者。受給資格者証などの離職理由の番号で決まる（11・12・21・22・23・31・32・33・34）,年齢は辞めた時点で65歳未満。前年の給与所得を30％とみなして計算するので、もともと給与が少ないと下がらないことがある,いくら下がるかは市区町村の料率で違う。自動では適用されず届出が要ることが多いので窓口で確認
    amounts: []
    deadline: 国民健康保険の加入の届出と一緒に。加入した後でも届け出られる（2年を過ぎると受けられないことがある）。軽減は離職の翌日から翌年度末まで
    where: 住んでいる市区町村の国民健康保険の窓口
    docs[2]: 雇用保険受給資格者証か受給資格通知,本人確認書類
    form:
      label: 国民健康保険の保険料・保険税（厚生労働省）
      url: "https://www.mhlw.go.jp/stf/newpage_21517.html"
    sources[2]:
      - url: "https://www.mhlw.go.jp/stf/newpage_21517.html"
        title: 国民健康保険の保険料・保険税について
        as_of: ""
        checked: 2026-12-30
        quotes[2]: 前年所得の給与所得を、３０／１００として算定,失業時からその翌年度末までの間
      - url: "https://www.city.hiroshima.lg.jp/living/hoken-nenkin/1021143/1025566/1003468.html"
        title: 倒産・解雇などで離職された人の軽減措置（広島市の例）
        as_of: 2026年4月9日
        checked: 2026-12-30
        quotes[4]: 離職時における年齢が65歳未満であった人,前年中の給与所得を100分の30として計算した場合,離職理由コード=11、12、21、22、31、32,離職理由コード=23、33、34
    relations[1]{with,kind,note}:
      nini-keizoku,either,任意継続にすると使えない。軽減後の額と比べて選ぶ
    words[7]: クビになった,会社が倒産,雇い止め,リストラ,保険料が高い,解雇,契約を更新されなかった
    tests[3]:
      - facts:
          ev_left_job: yes
          leave_reason: company
          age: 45
          insurance: kokuho
        truth: "true"
        amount: null
      - facts:
          ev_left_job: yes
          leave_reason: own
          age: 45
          insurance: kokuho
        truth: "false"
        amount: null
      - facts:
          ev_left_job: yes
          leave_reason: company
          age: 45
        truth: unknown
        amount: null
  - id: nenkin-menjo
    emoji: 🧓
    name: 国民年金保険料の免除・納付猶予（失業特例を含む）
    plain: 年金の保険料を払えないとき、免除や猶予になる
    kind: relief
    needs[6]:
      - any[2]: ev_left_job = yes,ev_money = yes
      - any[2]: pension1 = yes,kokunen_minou = yes
      - age >= 20
      - any[2]: age < 60,kokunen_minou = yes
      - age < 63
      - any[2]: work != student,kokunen_minou = yes
    check[4]: 審査は本人・配偶者・世帯主の前年所得（納付猶予は20〜49歳で本人と配偶者だけ）。失業した人の分は前年所得にかかわらず審査される,全額免除の上限を超えても、4分の3・半額・4分の1の免除がある（控除のほかに88万円・128万円・168万円まで）,失業の特例は、失業等のあった月の前月から、その年の翌々年6月分まで（さかのぼれるのは申請の2年1か月前まで）。対象は国民年金を自分で払う立場だった、60歳前の月だけ,免除の期間は年金額が減り（全額免除で2分の1）、納付猶予の期間は年金額に入らない。10年以内なら後から納められる
    amounts[2]{label,expr,unit,note}:
      全額免除で払わなくてよい額（1年分）,17920 * 12,円,"令和8年度の保険料 月17,920円の12か月分"
      全額免除になる前年所得の上限,(dependents + 1) * 350000 + 320000,円,（扶養親族等の数＋1）×35万円＋32万円。納付猶予も同じ。障害者・寡婦・ひとり親は基準が違う
    deadline: いつでも。さかのぼれるのは申請の2年1か月前まで。年度（7月〜翌年6月）ごとに申請
    where: 市区町村の国民年金の窓口か年金事務所
    online:
      label: 免除・納付猶予の電子申請（マイナポータル）
      url: "https://www.nenkin.go.jp/denshibenri_kojin/shinseisho/menjo_shinseisho.html"
    docs[3]: 免除・納付猶予申請書,基礎年金番号かマイナンバーが分かる書類,離職票か雇用保険受給資格者証の写し（失業の特例）
    form:
      label: 免除・納付猶予の申請書
      url: "https://www.nenkin.go.jp/shinsei/kokunen/menjoyuyo/menjo.html"
    sources[3]:
      - url: "https://www.nenkin.go.jp/service/kokunen/menjo/20150428.html"
        title: 国民年金保険料の免除制度・納付猶予制度
        as_of: 2026年12月18日
        checked: 2026-12-30
        quotes[4]: （扶養親族等の数+1）×35万円+32万円,168万円+扶養親族等控除額+社会保険料控除額等,20歳以上50歳未満の方,失業等した方の前年所得にかかわらず
      - url: "https://www.nenkin.go.jp/service/kokunen/menjo/20150402-01.html"
        title: 免除等の申請が可能な期間
        as_of: 2026年8月3日
        checked: 2026-12-30
        quotes[3]: 申請時点から2年1カ月前までの期間,失業等のあった月の前月から免除が受けられます,年度」は、7月から翌年6月までです
      - url: "https://www.nenkin.go.jp/service/kokunen/hokenryo/hokenryo.html"
        title: 国民年金保険料
        as_of: 2026年4月1日
        checked: 2026-12-30
        quotes[1]: "1カ月あたり17,920円です（令和8年度）"
    relations[1]{with,kind,note}:
      gakusei-tokurei,either,学生は学生納付特例だけ。免除・納付猶予は使えない
    words[7]: 年金が払えない,会社をやめた,年金の督促,生活が苦しい,国民年金,収入が減った,フリーター
    tests[3]:
      - facts:
          ev_left_job: yes
          pension1: yes
          age: 35
          work: none
        truth: "true"
        amount: 215040
      - facts:
          ev_left_job: yes
          pension1: yes
          age: 64
          work: none
        truth: "false"
        amount: 215040
      - facts:
          ev_money: yes
          age: 35
          work: self
        truth: unknown
        amount: 215040
  - id: gakusei-tokurei
    emoji: 🎓
    name: 国民年金保険料の学生納付特例
    plain: 学生の間、年金の保険料を待ってもらえる
    kind: relief
    needs[5]:
      - ev_study = yes
      - work = student
      - age >= 20
      - age < 60
      - any[2]: income_net <= 1280000,ev_left_job = yes
    check[4]: 所得は本人の前年分だけを見て、家族の所得は問わない,対象校は大学・短大・高校・専修学校など。各種学校や海外大学の日本校は一部だけなので、対象校一覧で確認,承認の期間は年金額には入らない。10年以内なら後から納められる（追納）,仕事を辞めた学生は、退職を確かめられる書類で特例の審査を受けられる
    amounts[1]{label,expr,unit,note}:
      待ってもらえる額（1年分）,17920 * 12,円,"令和8年度の保険料 月17,920円の12か月分。もらえるお金ではない"
    deadline: 年度（4月〜翌年3月）ごと。さかのぼれるのは申請の2年1か月前まで
    where: 市区町村の国民年金の窓口、年金事務所、許認可を受けた在学中の学校
    online:
      label: 学生納付特例の電子申請（マイナポータル）
      url: "https://www.nenkin.go.jp/denshibenri_kojin/shinseisho/gakutoku_shinseisho.html"
    docs[4]: 学生納付特例申請書,学生証の写しか在学証明書,基礎年金番号かマイナンバーが分かる書類,退職を確認できる書類（失業した人）
    form:
      label: 学生納付特例の申請書
      url: "https://www.nenkin.go.jp/shinsei/kokunen/menjoyuyo/gakusei.html"
    sources[2]:
      - url: "https://www.nenkin.go.jp/service/kokunen/menjo/20150514.html"
        title: 国民年金保険料の学生納付特例制度
        as_of: 2026年11月5日
        checked: 2026-12-30
        quotes[3]: 128万円+扶養親族等の数×38万円+社会保険料控除等,家族の方の所得の多寡は問いません,申請時点から2年1カ月前までの期間
      - url: "https://www.nenkin.go.jp/service/kokunen/hokenryo/hokenryo.html"
        title: 国民年金保険料
        as_of: 2026年4月1日
        checked: 2026-12-30
        quotes[1]: "1カ月あたり17,920円です（令和8年度）"
    relations[1]{with,kind,note}:
      nenkin-menjo,either,学生はこちらだけを使う
    words[7]: 大学生,20歳になった,年金の納付書が届いた,学生,専門学校,大学院,アルバイト
    tests[3]:
      - facts:
          ev_study: yes
          work: student
          age: 20
          income_net: 500000
        truth: "true"
        amount: 215040
      - facts:
          ev_study: yes
          work: student
          age: 20
          income_net: 2000000
          ev_left_job: no
        truth: "false"
        amount: 215040
      - facts:
          ev_study: yes
          work: student
          age: 20
        truth: unknown
        amount: 215040
  - id: mibarai-chingin
    emoji: 🧾
    name: 未払賃金の立替払制度
    plain: 倒産で出なかった給料の8割を国が立て替える
    kind: money
    needs[3]: ev_left_job = yes,company_bankrupt = yes,unpaid_pay >= 20000
    check[4]: 裁判所への申立てなどの6か月前の日から2年の間に辞めた人が対象。会社が1年以上事業をしていたことも要る,裁判所の手続がない事実上の倒産は中小企業だけ。退職の翌日から6か月以内に労働基準監督署へ認定を申請する,辞める6か月前から後に支払日が来た給料と退職金だけ。賞与は入らない,パート・アルバイトも対象。役員は対象外。未払額は破産管財人か労働基準監督署の証明が要る
    amounts[1]{label,expr,unit,note}:
      立て替えてもらえる額,"0.8 * min(unpaid_pay, 1100000 if age < 30 else 2200000 if age < 45 else 3700000)",円,未払額（年齢別の限度110万・220万・370万円）の8割。年齢は退職日で見る
    deadline: 倒産の決定・認定の日の翌日から2年以内
    where: 労働者健康安全機構（相談は最寄りの労働基準監督署）
    online:
      label: 未払賃金立替払の電子請求サイト
      url: "https://tatekaebarai.johas.go.jp/mt-request/mt-denu-01"
    docs[3]: 未払賃金立替払請求書・証明書,退職所得申告書（請求書の下欄）,振込先の通帳の写し
    form:
      label: 立替払請求書などの様式
      url: "https://www.johas.go.jp/financial/unpaid-wage-payment/unpaid-wage-forms/"
    sources[3]:
      - url: "https://www.johas.go.jp/financial/unpaid-wage-payment/unpaid-wage-overview/"
        title: 未払賃金の立替払制度の概要
        as_of: ""
        checked: 2026-12-30
        quotes[4]: 未払賃金総額の１００分の８０の額です,６か月前の日から２年の間に,未払賃金総額が２万円未満のときは対象外です,翌日から起算して２年以内
      - url: "https://www.johas.go.jp/financial/unpaid-wage-payment/unpaid-wage-faq/"
        title: 未払賃金立替払に関するQ&A
        as_of: ""
        checked: 2026-12-30
        quotes[2]: 退職日の翌日から起算して６か月以内に行わなければならない,退職日の年齢による限度額があります
      - url: "https://www.mhlw.go.jp/stf/seisakunitsuite/bunya/koyou_roudou/roudoukijun/faq/faq_miharaichingin.html"
        title: 未払賃金の立替払制度に関するQ&A（厚生労働省）
        as_of: ""
        checked: 2026-12-30
        quotes[1]: 立替払される額は、未払賃金総額の100分の80です
    relations: []
    words[7]: 給料が出ない,会社が倒産,給料の未払い,退職金が出ない,社長と連絡が取れない,夜逃げ,破産
    tests[4]:
      - facts:
          ev_left_job: yes
          company_bankrupt: yes
          unpaid_pay: 1700000
          age: 32
        truth: "true"
        amount: 1360000
      - facts:
          ev_left_job: yes
          company_bankrupt: yes
          unpaid_pay: 4700000
          age: 48
        truth: "true"
        amount: 2960000
      - facts:
          ev_left_job: yes
          company_bankrupt: yes
          unpaid_pay: 10000
        truth: "false"
        amount: null
      - facts:
          ev_left_job: yes
          unpaid_pay: 500000
        truth: unknown
        amount: null
  - id: kanpu-shinkoku
    emoji: 💴
    name: 中途退職した年の還付申告（所得税）
    plain: 年の途中で辞めた人は、引かれすぎた税金が戻る
    kind: tax
    needs[4]: ev_left_job = yes,year_adjusted = no,taxed = yes,left_days <= 2191
    check[4]: 期限は日数でなく年で決まる。辞めた年の翌年1月1日から5年,給料から所得税が引かれていなければ戻る税金はない。ほかに所得がある人は納める側になることもある,辞めた後に自分で払った国民年金・国民健康保険料や生命保険料などの控除も足せる,辞めた年の所得税の計算は、その年分の控除額で決まる。いくら戻るかは作成コーナーで計算する
    amounts[1]{label,expr,unit,note}:
      戻る税額の上限,withheld_tax,円,引かれた税額（源泉徴収税額）より多くは戻らない。実際の額は年収と控除で決まる
    deadline: 辞めた年の翌年1月1日から5年間
    where: 住所地の税務署
    online:
      label: 確定申告書等作成コーナー（国税庁）
      url: "https://www.keisan.nta.go.jp/kyoutu/ky/sm/top#bsctrl"
    docs[4]: 確定申告書,源泉徴収票（添付は不要、入力に使う）,本人確認書類,国民年金などの控除証明書
    form:
      label: No.1910 中途退職で年末調整を受けていないとき
      url: "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1910.htm"
    sources[3]:
      - url: "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1910.htm"
        title: No.1910 中途退職で年末調整を受けていないとき
        as_of: 令和8年4月1日
        checked: 2026-12-30
        quotes[2]: 中途退職したまま再就職しない場合は年末調整を受けられません,中途退職した年の翌年以降5年以内であれば
      - url: "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/2030.htm"
        title: No.2030 還付申告
        as_of: 令和8年4月1日
        checked: 2026-12-30
        quotes[2]: その年の翌年1月1日から5年間提出することができます,申告しても還付される所得税額はありません
      - url: "https://www.nta.go.jp/taxes/shiraberu/shinkoku/tebiki/2025/04/4_01.htm"
        title: 申告書に添付・提示する書類（令和7年分の手引き）
        as_of: 令和7年分
        checked: 2026-12-30
        quotes[1]: 源泉徴収票等の添付又は提示は不要です
    relations: []
    words[7]: 年の途中で辞めた,税金が戻る,源泉徴収票,確定申告,会社をやめた,年末調整をしていない,払いすぎた税金
    tests[3]:
      - facts:
          ev_left_job: yes
          year_adjusted: no
          taxed: yes
          left_days: 200
          withheld_tax: 45000
        truth: "true"
        amount: 45000
      - facts:
          ev_left_job: yes
          year_adjusted: yes
          taxed: yes
          left_days: 200
        truth: "false"
        amount: null
      - facts:
          ev_left_job: yes
          taxed: yes
          left_days: 200
        truth: unknown
        amount: null
```

## 🧓 介護・障害・年金・家族の死亡

```toon
programs[15]:
  - id: yokaigo-nintei
    emoji: 🧓
    name: 要介護認定・要支援認定
    plain: 介護サービスを1〜3割の負担で使うための認定を受ける
    kind: service
    needs[4]:
      - ev_care = yes
      - care_level in none|denied
      - care_age >= 40
      - any[2]: care_age >= 65,care_tokutei = yes
    check[4]: 認定されるか、要支援・要介護のどの段階かは、訪問調査と主治医の意見書で市区町村が決める,40〜64歳は医療保険に入っていて、原因が国の決めた16の病気（特定疾病）のときだけ,非該当でも市区町村の介護予防サービスを使えることがある,すでに認定があり状態が変わったときは、区分変更を申請できる
    amounts: []
    deadline: 期限なし。結果の通知は申請から原則30日以内
    where: 住んでいる市区町村の介護保険の窓口（地域包括支援センターで相談できる）
    online:
      label: ぴったりサービス（使えるかは市区町村による）
      url: "https://app.oss.myna.go.jp/Application/resources/about/index.html"
    docs[4]: 要介護・要支援認定の申請書（市区町村の様式）,介護保険の被保険者証,40〜64歳は医療保険の資格が分かる物,主治医の名前・病院名
    form:
      label: サービス利用までの流れ（厚労省）
      url: "https://www.kaigokensaku.mhlw.go.jp/commentary/flow.html"
    sources[3]:
      - url: "https://www.kaigokensaku.mhlw.go.jp/commentary/flow.html"
        title: サービス利用までの流れ（介護サービス情報公表システム）
        as_of: ""
        checked: 2026-12-30
        quotes[4]: お住まいの市区町村の窓口で要介護認定,介護保険被保険者証が必要です,申請から認定の通知までは原則30日以内に行ないます,申請者の意見書作成料の自己負担はありません
      - url: "https://www.mhlw.go.jp/file/06-Seisakujouhou-12300000-Roukenkyoku/2gou_leaflet.pdf"
        title: 介護保険制度について（40歳になられた方へ）
        as_of: ""
        checked: 2026-12-30
        quotes[1]: 加齢に伴う疾病（特定疾病※）が原因で
      - url: "https://www.mhlw.go.jp/content/001240559.pdf"
        title: 介護保険最新情報 Vol.1239（オンライン申請）
        as_of: 令和6年3月29日
        checked: 2026-12-30
        quotes[1]: 介護ワンストップサービスの対象は、以下の９手続です。
    relations: []
    words[8]: 親の介護,物忘れ,転んで歩けない,一人で風呂に入れない,ヘルパー,デイサービス,退院後の生活,認知症
    tests[4]:
      - facts:
          ev_care: yes
          care_level: none
          care_age: 80
        truth: "true"
        amount: null
      - facts:
          ev_care: yes
          care_level: none
          care_age: 50
          care_tokutei: no
        truth: "false"
        amount: null
      - facts:
          ev_care: yes
          care_level: none
          care_age: 50
        truth: unknown
        amount: null
      - facts:
          ev_care: yes
          care_age: 38
        truth: "false"
        amount: null
  - id: jutaku-kaishu
    emoji: 🛠️
    name: 介護保険の住宅改修費（居宅介護・介護予防住宅改修費）
    plain: 手すりや段差解消の工事代が20万円分まで補助される
    kind: money
    needs[4]: ev_care = yes,care_level in shien|kaigo,care_home = yes,care_reform = yes
    check[5]: 工事の前に市区町村へ申請が要る。先に工事をするとやむを得ない事情がない限り対象外,20万円は同じ住宅で通算。引っ越したときや介護の段階が3段階以上上がったとき（1回だけ）は改めて使える,自己負担は所得により1〜3割。いったん全額払うか、負担分だけ払うかは市区町村で違うことがある（要確認）,利用者負担2割の対象を広げる案（令和9年8月施行予定）が国の部会で示されている。確定は要確認,入院中は、退院して家で暮らすことが前提。戻らなかったときは支給されないことがある（窓口で要確認）
    amounts[1]{label,expr,unit,note}:
      戻る額の目安（1割負担のとき）,"min(200000, reform_cost) * 9 // 10",円,対象工事費20万円までの9割（最大18万円）。2割負担は8割、3割負担は7割。過去に使った分は引く
    deadline: 必ず工事の前に申請。工事後にもう一度、領収証などを出す
    where: 住んでいる市区町村の介護保険の窓口（先にケアマネジャーに相談）
    online:
      label: ぴったりサービス（使えるかは市区町村による）
      url: "https://app.oss.myna.go.jp/Application/resources/about/index.html"
    docs[6]: 住宅改修費の支給申請書と見積書,住宅改修が必要な理由書（ケアマネジャーなど）,改修前と完成予定が分かる写真・図,"工事後: 領収証と工事費の内訳書","工事後: 改修前・後の写真（撮影日入り）",持ち主が別の人なら承諾書
    form:
      label: 住宅改修費の支給について（厚労省通知）
      url: "https://www.mhlw.go.jp/web/t_doc?dataId=00ta4385&dataType=1&pageNo=1"
    sources[3]:
      - url: "https://www.mhlw.go.jp/web/t_doc?dataId=00ta4385&dataType=1&pageNo=1"
        title: 居宅介護住宅改修費及び介護予防住宅改修費の支給について（老企第42号）
        as_of: ""
        checked: 2026-12-30
        quotes[4]: 20万円までの住宅改修を行うことが可能,被保険者は、住宅改修を行おうとする前に,住宅改修が必要な理由書,3段階以上上がった場合
      - url: "https://www.mhlw.go.jp/content/12300000/001771358.pdf"
        title: 福祉用具・住宅改修（改定の方向性）介護給付費分科会 第276回
        as_of: 令和8年11月20日
        checked: 2026-12-30
        quotes[1]: 生涯２０万円（要支援、要介護区分にかかわらず定額）
      - url: "https://www.mhlw.go.jp/content/12300000/001784590.pdf"
        title: 介護保険制度の見直しに関する意見（案）（概要）第143回
        as_of: 令和8年12月
        checked: 2026-12-30
        quotes[1]: 令和９年８月（予定）
    relations[1]{with,kind,note}:
      yokaigo-nintei,first,要支援・要介護の認定を受けてから使える
    words[8]: 手すりをつけたい,段差,お風呂で転ぶ,和式トイレ,バリアフリー,滑りやすい床,引き戸,家の工事
    tests[4]:
      - facts:
          ev_care: yes
          care_level: kaigo
          care_home: yes
          care_reform: yes
          reform_cost: 300000
        truth: "true"
        amount: 180000
      - facts:
          ev_care: yes
          care_level: shien
          care_home: yes
          care_reform: yes
          reform_cost: 100000
        truth: "true"
        amount: 90000
      - facts:
          ev_care: yes
          care_level: none
        truth: "false"
        amount: null
      - facts:
          ev_care: yes
          care_level: kaigo
          care_home: yes
        truth: unknown
        amount: null
  - id: kogaku-kaigo
    emoji: 💴
    name: 高額介護（介護予防）サービス費
    plain: 1か月の介護サービス代が上限を超えた分が戻る
    kind: money
    needs[5]:
      - ev_care = yes
      - care_level in shien|kaigo
      - care_month > 15000
      - any[2]: care_month > 24600,care_low = yes
      - any[2]: care_month > 44400,nontax = yes
    check[4]: "課税所得380万円以上の65歳以上の方がいる世帯は上限が月93,000円、690万円以上は月140,100円","非課税世帯で年金などが年82.65万円以下の方・生活保護の方は個人で月15,000円の上限（基準額は令和8年8月から）",施設の食費・部屋代、福祉用具の購入費、住宅改修費は合計に入らない,一度申請すると次からは自動で振り込む扱いが基本。申請書が届く時期は市区町村で違う（要確認）
    amounts[3]{label,expr,unit,note,when,unless}:
      戻る額の目安（課税世帯・月）,"max(0, care_month - 44400)",円,"課税所得380万円未満の世帯の上限 月44,400円","",nontax = yes
      戻る額の目安（世帯全員が非課税・月）,"max(0, care_month - 24600)",円,"世帯の上限 月24,600円。所得が低い方は個人15,000円の上限もある","",nontax = no
      戻る額の目安（世帯非課税で年金などが82.65万円以下・月）,"max(0, care_month - 15000)",円,"個人の上限 月15,000円。生活保護を受けている人も同じ",care_low = yes & nontax = yes,""
    deadline: サービスを使った月の翌月1日から2年
    where: 住んでいる市区町村の介護保険の窓口
    online:
      label: ぴったりサービス（使えるかは市区町村による）
      url: "https://app.oss.myna.go.jp/Application/resources/about/index.html"
    docs[3]: 高額介護サービス費の支給申請書（市区町村の様式）,介護保険の被保険者証,振込先の口座が分かる物
    form:
      label: サービスにかかる利用料（厚労省）
      url: "https://www.kaigokensaku.mhlw.go.jp/commentary/fee.html"
    sources[3]:
      - url: "https://www.kaigokensaku.mhlw.go.jp/commentary/fee.html"
        title: サービスにかかる利用料（介護サービス情報公表システム）
        as_of: ""
        checked: 2026-12-30
        quotes[4]: "44,400円(世帯)","24,600円(世帯)","140,100円(世帯)",福祉用具購入費や食費・居住費等一部を除く。
      - url: "https://www.mhlw.go.jp/content/001774418.pdf"
        title: 介護保険最新情報 Vol.1532（基準額の見直し）
        as_of: 令和8年7月31日
        checked: 2026-12-30
        quotes[3]: 令和８年８月１日から利用者負担段階の基準額の,合計が82.65万円以下,申請は初回のみで足りる
      - url: "https://www.mhlw.go.jp/content/000801668.pdf"
        title: 介護保険最新情報 Vol.997
        as_of: 令和3年7月5日
        checked: 2026-12-30
        quotes[1]: サービスを受けた日の属する月の翌月初日から進行する
    relations: []
    words[6]: 介護の費用が高い,老人ホームの請求,デイサービス代,ヘルパー代,ショートステイ,介護で毎月赤字
    tests[4]:
      - facts:
          ev_care: yes
          care_level: kaigo
          care_month: 60000
        truth: "true"
        amount: 15600
      - facts:
          ev_care: yes
          care_level: kaigo
          care_month: 30000
          nontax: no
          care_low: no
        truth: "false"
        amount: 0
      - facts:
          ev_care: yes
          care_level: kaigo
          care_month: 30000
        truth: unknown
        amount: 0
      - facts:
          ev_care: yes
          care_level: kaigo
          care_month: 12000
        truth: "false"
        amount: 0
  - id: kaigo-kyugyo
    emoji: 🤝
    name: 介護休業給付金
    plain: 家族の介護で会社を休む間、給料の67%ほどが出る
    kind: money
    needs[5]:
      - ev_care = yes
      - care_leave = yes
      - work = employee
      - koyou = yes
      - any[1]: koyou_12m = yes
        else: 病気などで30日以上給料が無かった期間があれば、最長4年前まで見る。ハローワークか会社に確認
    check[4]: 対象の家族は配偶者・父母・子・配偶者の父母・祖父母・兄弟姉妹・孫で、2週間以上の常時介護が必要なこと,休業中に給料の80%以上が出ると支給なし。13%を超えると減る。1か月の就業は10日以下,休業後に退職する予定の人は対象外。契約社員は休業開始予定日の93日後から6か月以内に契約が切れると決まっていないこと,"上限額（月366,222円）は令和9年7月31日まで。以後は見直しの可能性"
    amounts[1]{label,expr,unit,note}:
      30日休んだときの目安,"min(546600, max(96090, wage_month)) * 67 // 100",円,"休業開始時賃金日額×日数×67%。上限366,222円。賃金日額は休む前6か月の賃金から計算。同じ家族で通算93日・3回まで"
    deadline: 休業が終わった日の翌日から2か月たつ日の月末まで
    where: 勤め先を通してハローワークへ（本人の申請もできる）
    online:
      label: 雇用継続給付（電子申請の案内・ハローワーク）
      url: "https://www.hellowork.mhlw.go.jp/insurance/insurance_continue.html"
    docs[6]: 介護休業給付金支給申請書,休業開始時賃金月額証明書（会社が用意）,会社に出した介護休業申出書,介護する家族の氏名・続柄が分かる物（住民票など）,出勤簿・タイムカード,賃金台帳
    form:
      label: 帳票一覧（ハローワーク）
      url: "https://hoken.hellowork.mhlw.go.jp/static/ichiran.html"
    sources[2]:
      - url: "https://www.mhlw.go.jp/content/11600000/001741883.pdf"
        title: 介護休業給付の内容及び支給申請手続について（PL080801保06）
        as_of: 令和8年8月1日
        checked: 2026-12-30
        quotes[4]: "上限額は366,222円",令和９年７月３１日までの額です,93日を限度に３回までに限り支給されます,賃金支払基礎日数が11日以上ある完全月
      - url: "https://www.hellowork.mhlw.go.jp/insurance/insurance_continue.html"
        title: 雇用継続給付（ハローワークインターネットサービス）
        as_of: ""
        checked: 2026-12-30
        quotes[1]: 2週間以上にわたり常時介護
    relations: []
    words[6]: 介護で仕事を休む,親が倒れた,介護離職しそう,付き添い,仕事と介護の両立,会社を長く休む
    tests[4]:
      - facts:
          ev_care: yes
          care_leave: yes
          work: employee
          koyou: yes
          koyou_12m: yes
          wage_month: 300000
        truth: "true"
        amount: 201000
      - facts:
          ev_care: yes
          care_leave: yes
          work: employee
          koyou: yes
          koyou_12m: yes
          wage_month: 600000
        truth: "true"
        amount: 366222
      - facts:
          ev_care: yes
          work: self
        truth: "false"
        amount: null
      - facts:
          ev_care: yes
          care_leave: yes
          work: employee
        truth: unknown
        amount: null
  - id: shogai-nenkin
    emoji: ♿
    name: 障害年金（障害基礎年金・障害厚生年金）
    plain: 病気やけがで生活や仕事が制限される人に出る年金
    kind: money
    needs[5]:
      - ev_disability = yes
      - shoshin_pension in kousei|kokumin|under20|over60
      - any[2]: shoshin_months >= 18,shogai_fixed = yes
      - any[2]: nenkin_paid = yes,shoshin_pension = under20
      - any[2]: shogai_kyu <= 2,shoshin_pension = kousei
    check[4]: 等級は診断書などの審査で決まる。手帳の等級とは別で、手帳がなくても請求できる,保険料は原則、初診日の前々月までの3分の2以上を納付か免除。初診日が令和18年3月末までなら65歳未満で直近1年に未納がなければよい,後から悪くなった場合の請求（事後重症）は65歳の誕生日の前々日まで。請求した月の翌月分から,"初診日が20歳前で保険料なしの人は所得制限あり（令和8年10月分から、扶養なしで前年所得3,858,000円超は半額停止、4,918,000円超は全額停止）"
    amounts[1]{label,expr,unit,note}:
      年額の目安（基礎年金の分）,"635500 if shogai_kyu >= 3 else (1059125 if shogai_kyu <= 1 else 847300) + min(kids18, 2) * 243800 + max(0, kids18 - 2) * 81300",円,"令和8年度。1級1,059,125円、2級847,300円＋子の加算。3級は初診日が厚生年金の人だけで最低保障635,500円。厚生年金の人は1・2級でも報酬比例の年金が上乗せ。昭和31年4月1日以前生まれは少し低い"
    deadline: 認定日の分の請求に期限はないが、さかのぼれるのは5年分まで
    where: 基礎年金は市区町村の年金窓口、厚生年金は年金事務所・街角の年金相談センター
    online:
      label: 障害厚生年金の請求（e-Govの案内あり）
      url: "https://www.nenkin.go.jp/service/jukyu/tetsuduki/shougai/seikyu/20140519-02.html"
    docs[6]: 年金請求書,医師の診断書（障害年金用）,受診状況等証明書（初診の病院が違うとき）,病歴・就労状況等申立書,受取口座の通帳など,子や配偶者がいれば戸籍・収入の書類
    form:
      label: 障害基礎年金を受けられるとき（年金機構）
      url: "https://www.nenkin.go.jp/service/jukyu/tetsuduki/shougai/seikyu/20140519-01.html"
    sources[4]:
      - url: "https://www.nenkin.go.jp/service/jukyu/seido/shougainenkin/jukyu-yoken/20150514.html"
        title: 障害基礎年金の受給要件・請求時期・年金額
        as_of: 2026年4月1日更新（令和8年4月分から）
        checked: 2026-12-30
        quotes[5]: "1,059,125円","847,300円","243,800円",初診日が令和18年3月末日までのときは、初診日において65歳未満であれば,請求書は65歳の誕生日の前々日までに提出する必要があります。
      - url: "https://www.nenkin.go.jp/service/jukyu/seido/shougainenkin/jukyu-yoken/20150401-02.html"
        title: 障害厚生年金の受給要件・請求時期・年金額
        as_of: 2026年4月1日更新（令和8年4月分から）
        checked: 2026-12-30
        quotes[2]: 3級の最低保障額,300月とみなして計算します。
      - url: "https://www.nenkin.go.jp/service/yougo/sagyo/ninteibi.html"
        title: 障害認定日（年金用語集）
        as_of: 2021年9月28日更新
        checked: 2026-12-30
        quotes[2]: 初診日から1年6カ月以内に、次に該当する日があるときは,透析を初めて受けた日から起算して3カ月を経過した日
      - url: "https://www.nenkin.go.jp/service/pamphlet/kyufu.files/LK03-2.pdf"
        title: 障害年金ガイド 令和8年度版
        as_of: 令和8年度版
        checked: 2026-12-30
        quotes[2]: 初診日から1年6カ月を過ぎた日をいいます,身体障害者手帳の等級とは異なります
    relations[2]{with,kind,note}:
      rorei-nenkin,either,原則は一つを選ぶ。65歳以上は組み合わせて受けられる場合がある（年金事務所で要確認）
      izoku-nenkin,either,原則は一つを選ぶ。65歳以上は組み合わせの例外あり（年金事務所で要確認）
    words[9]: うつで働けない,長く続く病気,人工透析,がんの治療,脳卒中の後遺症,ペースメーカー,発達障害,働けない,生まれつきの障害
    tests[4]:
      - facts:
          ev_disability: yes
          shoshin_pension: kokumin
          shoshin_months: 24
          nenkin_paid: yes
          shogai_kyu: 2
          kids18: 0
        truth: "true"
        amount: 847300
      - facts:
          ev_disability: yes
          shoshin_pension: under20
          shogai_fixed: yes
          shogai_kyu: 1
          kids18: 3
        truth: "true"
        amount: 1628025
      - facts:
          ev_disability: yes
          shoshin_pension: kokumin
          shoshin_months: 24
          nenkin_paid: yes
          shogai_kyu: 3
        truth: "false"
        amount: 635500
      - facts:
          ev_disability: yes
          shoshin_pension: kousei
          shoshin_months: 10
        truth: unknown
        amount: null
  - id: shogai-techo
    emoji: 🪪
    name: 障害者手帳（身体障害者手帳・療育手帳・精神障害者保健福祉手帳）
    plain: 障害の証明。税や交通費の割引、福祉サービスの入口になる
    kind: service
    needs[4]:
      - ev_disability = yes
      - techo_have = no
      - shogai_kind in body|intellect|mental
      - any[2]: shogai_kind in body|intellect,shoshin_months >= 6
    check[4]: 交付されるか・等級は、診断書や判定をもとに都道府県・指定都市などが決める,療育手帳は児童相談所か知的障害者更生相談所の判定が要る。区分や手続きは自治体で違う,精神の手帳は有効期限が2年で、更新が要る,使える割引・助成は自治体や事業者で違う
    amounts: []
    deadline: 期限なし。精神の手帳は初診日から6か月以上たってから
    where: 市区町村の障害福祉の窓口・福祉事務所
    docs[5]: 申請書（市区町村の様式）,"身体: 指定医の診断書・意見書","精神: 診断書か、障害年金の証書などの写し",本人の写真,マイナンバーの分かる物（要確認）
    form:
      label: 障害者手帳について（厚労省）
      url: "https://www.mhlw.go.jp/stf/seisakunitsuite/bunya/hukushi_kaigo/shougaishahukushi/techou.html"
    sources[2]:
      - url: "https://www.mhlw.go.jp/stf/seisakunitsuite/bunya/hukushi_kaigo/shougaishahukushi/techou.html"
        title: 障害者手帳について（厚生労働省）
        as_of: ""
        checked: 2026-12-30
        quotes[3]: 身体の機能に一定以上の障害があると認められた方に交付される手帳です,知的障害があると判定された方に交付される手帳です,１級から３級まであります
      - url: "https://kokoro.ncnp.go.jp/support_certificate.php"
        title: 障害者手帳・障害年金（こころの情報サイト）
        as_of: ""
        checked: 2026-12-30
        quotes[2]: その精神障害による初診日から6か月以上経過していることが必要になります。,手帳の有効期限は交付日から2年が経過する日の属する月の末日
    relations: []
    words[8]: 障害がある,うつ・発達障害,耳が聞こえにくい,目が見えにくい,足が不自由,知的障害の子,割引,人工透析
    tests[4]:
      - facts:
          ev_disability: yes
          techo_have: no
          shogai_kind: body
        truth: "true"
        amount: null
      - facts:
          ev_disability: yes
          techo_have: no
          shogai_kind: mental
          shoshin_months: 3
        truth: "false"
        amount: null
      - facts:
          ev_disability: yes
          techo_have: yes
        truth: "false"
        amount: null
      - facts:
          ev_disability: yes
          techo_have: no
          shogai_kind: mental
        truth: unknown
        amount: null
  - id: shogai-kojo
    emoji: 🧾
    name: 障害者控除（所得税）
    plain: 自分や扶養家族に障害や介護があると税が安くなる
    kind: tax
    needs[4]:
      - any[2]: ev_disability = yes,ev_care = yes
      - any[1]: taxed = yes
        else: 所得税が0円でも、住民税の控除を受けられることがある（市区町村で確認）
      - shogai_family = yes
      - any[2]: techo_have = yes,shogai_age65 = yes
    check[4]: 要介護認定だけでは対象外。65歳以上は市区町村で「障害者控除対象者認定書」をもらえるか要確認（基準は市区町村が判断）,特別障害者（40万円）は身体1・2級、精神1級、重度の知的障害、寝たきりで6か月以上など。同居の家族なら75万円,その年の12月31日（亡くなった方は亡くなった日）の状態で決まる,住民税にも障害者控除がある（額は別・要確認）。手帳がなくても判断能力を欠く常況の人や戦傷病者手帳などで対象になる場合がある
    amounts[3]{label,expr,unit,note}:
      所得から引ける額（障害者）,"270000",円,控除額。戻る税額は、これに自分の税率をかけた額
      所得から引ける額（特別障害者）,"400000",円,重度の場合の控除額。戻る税額ではない
      所得から引ける額（同居の特別障害者）,"750000",円,重度の配偶者・扶養親族と同居の場合の控除額。戻る税額ではない
    deadline: 会社の年末調整か確定申告。忘れても翌年1月1日から5年間、還付の申告ができる
    where: 会社の年末調整、または税務署。認定書は市区町村の介護・高齢福祉の窓口
    online:
      label: 確定申告書等作成コーナー（国税庁）
      url: "https://www.keisan.nta.go.jp/kyoutu/ky/sm/top#bsctrl"
    docs[4]: 確定申告書（または扶養控除等申告書）,障害者手帳,"手帳がない65歳以上: 市区町村の認定書",源泉徴収票
    form:
      label: 確定申告書の様式・手引き（令和7年分）
      url: "https://www.nta.go.jp/taxes/shiraberu/shinkoku/syotoku/r07.htm"
    sources[3]:
      - url: "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1160.htm"
        title: No.1160 障害者控除（国税庁）
        as_of: 令和8年4月1日現在法令等
        checked: 2026-12-30
        quotes[4]: 納税者自身、同一生計配偶者または扶養親族が所得税法上の障害者に当てはまる場合には,扶養控除の適用がない16歳未満の扶養親族,精神または身体に障害のある年齢が満65歳以上の人で、,同居特別障害者（注）
      - url: "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1185.htm"
        title: No.1185 市町村長等の障害者認定と介護保険法の要介護認定について
        as_of: 令和8年4月1日現在法令等
        checked: 2026-12-30
        quotes[2]: 要介護認定を受けられただけでは障害者控除の対象とはなりません,お住まいの市区町村の窓口にお尋ねください。
      - url: "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/2030.htm"
        title: No.2030 還付申告（国税庁）
        as_of: 令和8年4月1日現在法令等
        checked: 2026-12-30
        quotes[1]: その年の翌年1月1日から5年間提出することができます
    relations: []
    words[7]: 親が要介護,寝たきりの親,障害者手帳,税金を安くしたい,年末調整,扶養している親,障害のある子
    tests[4]:
      - facts:
          ev_disability: yes
          taxed: yes
          shogai_family: yes
          techo_have: yes
        truth: "true"
        amount: 270000
      - facts:
          ev_care: yes
          taxed: yes
          shogai_family: yes
          techo_have: no
          shogai_age65: yes
        truth: "true"
        amount: 270000
      - facts:
          ev_care: yes
          shogai_family: no
        truth: "false"
        amount: 270000
      - facts:
          ev_care: yes
          taxed: yes
          shogai_family: yes
          techo_have: no
        truth: unknown
        amount: 270000
  - id: rorei-nenkin
    emoji: 👵
    name: 老齢年金の請求（老齢基礎年金・老齢厚生年金）
    plain: 年金は自動では始まらない。65歳からの年金を請求する
    kind: money
    needs[5]:
      - ev_pension = yes
      - nenkin_claimed = no
      - age >= 60
      - any[3]: age >= 65,nenkin_early = yes,tokubetsu = yes
      - any[1]: nenkin_years >= 10
        else: 10年に足りなくても、海外にいた期間などを足して届くことがある（年金事務所で確認）
    check[4]: 昭和41年4月1日以前生まれの女性などは、厚生年金に1年以上入っていれば65歳前から特別支給の年金がある（男性は昭和36年4月1日以前生まれ）。これは請求を遅らせても増えず、5年を過ぎた分は受け取れなくなる,10年に足りなくても、海外在住などの期間を足して届く場合がある（年金事務所で要確認）,65歳からの年金は、66〜75歳まで遅らせると増え、60〜64歳に早めると減る。詳しい増減率は年金事務所で要確認,早める請求は障害年金などに影響することがある（請求前に年金事務所で要確認）
    amounts[1]{label,expr,unit,note}:
      65歳からの基礎年金の年額（多くて）,"847300 * min(40, nenkin_years) // 40",円,"令和8年度の満額847,300円×加入年数÷40年。免除の期間はこれより少なく、会社員だった人は厚生年金が上乗せ。昭和31年4月1日以前生まれの満額は844,900円"
    deadline: 受給開始年齢の誕生日の前日から。5年を過ぎた分は時効で受け取れないことがある
    where: 年金事務所・街角の年金相談センター（共済だけの人は共済組合）
    online:
      label: 老齢年金請求書の電子申請（条件あり・年金機構）
      url: "https://www.nenkin.go.jp/denshibenri_kojin/denshibenri_rorei/denshi_rorei/rourei_seikyu.html"
    docs[5]: 年金請求書（3か月前に届く）,戸籍・住民票など（マイナンバーで省けることがある）,受取口座の通帳など,雇用保険被保険者証（持っている人）,配偶者や子がいれば収入の分かる書類
    form:
      label: 初めて老齢年金を請求するとき（年金機構）
      url: "https://www.nenkin.go.jp/shinsei/jukyu/rourei/2018030501.html"
    sources[3]:
      - url: "https://www.nenkin.go.jp/service/jukyu/seido/roureinenkin/jukyu-yoken/20150401-02.html"
        title: 老齢基礎年金の受給要件・支給開始時期・年金額
        as_of: 2026年9月4日更新（令和8年4月分から）
        checked: 2026-12-30
        quotes[3]: 受給資格期間が10年以上ある場合に,65歳から受け取ることができます,"昭和31年4月1日以前生まれの方は、844,900円となります。"
      - url: "https://www.nenkin.go.jp/service/jukyu/tetsuduki/rourei/seikyu/gaiyou.html"
        title: 老齢年金の請求手続きの流れ
        as_of: 2026年7月15日更新
        checked: 2026-12-30
        quotes[3]: 受給開始年齢に到達する3カ月前に,受給開始年齢の誕生日の前日以降に、添付書類とともに,年金を受けられるようになったときから5年を過ぎると
      - url: "https://www.nenkin.go.jp/service/jukyu/seido/roureinenkin/jukyu-yoken/20140421-02.html"
        title: 特別支給の老齢厚生年金
        as_of: 2026年8月12日更新
        checked: 2026-12-30
        quotes[2]: 昭和41年4月1日以前に生まれたこと。,厚生年金保険等に1年以上加入していたこと。
    relations[1]{with,kind,note}:
      shogai-nenkin,either,原則は一つを選ぶ。65歳以上は組み合わせて受けられる場合がある（年金事務所で要確認）
    words[7]: もうすぐ65歳,定年,年金の封筒が届いた,年金の請求書,年金をもらい忘れ,老後のお金,ねんきん定期便
    tests[4]:
      - facts:
          ev_pension: yes
          nenkin_claimed: no
          age: 65
          nenkin_years: 40
        truth: "true"
        amount: 847300
      - facts:
          ev_pension: yes
          nenkin_claimed: no
          age: 58
        truth: "false"
        amount: null
      - facts:
          ev_pension: yes
          nenkin_claimed: no
          age: 62
          nenkin_years: 20
        truth: unknown
        amount: 423650
      - facts:
          ev_pension: yes
          nenkin_claimed: yes
        truth: "false"
        amount: null
  - id: nenkin-kyufukin
    emoji: ➕
    name: 年金生活者支援給付金
    plain: 年金が少ない人の年金に、毎月およそ5千円を上乗せ
    kind: money
    needs[6]:
      - ev_pension = yes
      - kiso_kind in rorei|shogai|izoku
      - any[2]: kiso_kind in shogai|izoku,age >= 65
      - any[2]: kiso_kind in shogai|izoku,nontax = yes
      - any[2]: kiso_kind in shogai|izoku,nenkin_income <= 926500
      - any[1]: nenkin_income <= 4918000
        else: "扶養している家族がいると、所得の基準は4,918,000円より上がる"
    check[4]: "老齢の所得の基準は昭和31年4月1日以前生まれだと824,100円以下（減額ありの分は924,100円以下）","障害・遺族の所得の基準は4,918,000円＋扶養親族の数×38万円（区分により48万・63万円）で、扶養家族がいれば増える",対象になりそうな人には毎年9月にはがきの請求書が届く。令和8年分は令和9年1月4日までに届けば10月分から受けられる,"保険料の免除期間がある老齢の人は、その分の加算（11,768円×免除月数÷480など）がある"
    amounts[3]{label,expr,unit,note,when,unless}:
      老齢の月額の目安（全部納付のとき）,"5620 * min(40, nenkin_years) / 40 * (1 if nenkin_income <= 826500 else max(0, 926500 - nenkin_income) / 100000)",円,"5,620円×納付月数÷480月。所得826,500円超926,500円以下は段階的に減る。免除期間は別に計算","",kiso_kind in shogai|izoku
      障害2級・遺族の月額,"5620",円,遺族年金を子2人以上で受けるときは人数で割る,"",kiso_kind = rorei
      障害1級の月額,"7025",円,障害基礎年金1級の人,"",kiso_kind in rorei|izoku
    deadline: 早めに。原則、請求した月の翌月分から
    where: 年金機構（はがきで返送）。新しく年金を請求する人は年金の請求と一緒に
    online:
      label: 給付金請求書の電子申請（はがきが届いた人）
      url: "https://www.nenkin.go.jp/denshibenri_kojin/denshibenri_rorei/denshi_shienkyufukin/shienkyufukin_seikyu.html"
    docs[1]: 年金生活者支援給付金請求書（はがき型かA4型）
    form:
      label: 給付金を請求する方の手続き（年金機構）
      url: "https://www.nenkin.go.jp/service/jukyu/tetsuduki/sonota-kyufu/shienkyufukin/seikyu/index.html"
    sources[4]:
      - url: "https://www.nenkin.go.jp/service/jukyu/seido/sonota-kyufu/shienkyufukin/rourei.html"
        title: 老齢年金生活者支援給付金の概要
        as_of: 2026年10月1日更新
        checked: 2026-12-30
        quotes[3]: 請求者本人を含む世帯全員の市町村民税が非課税となっている,"826,500円を超え926,500円以下である方","5,620円×保険料納付済期間"
      - url: "https://www.nenkin.go.jp/service/jukyu/seido/sonota-kyufu/shienkyufukin/syougai.html"
        title: 障害年金生活者支援給付金の概要
        as_of: 2026年10月1日更新
        checked: 2026-12-30
        quotes[3]: "7,025円（月額）","5,620円（月額）","4,918,000円＋扶養親族の数×38万円"
      - url: "https://www.nenkin.go.jp/service/jukyu/seido/sonota-kyufu/shienkyufukin/izoku.html"
        title: 遺族年金生活者支援給付金の概要
        as_of: 2026年10月1日更新
        checked: 2026-12-30
        quotes[2]: "5,620円（月額）","4,918,000円＋扶養親族の数×38万円"
      - url: "https://www.nenkin.go.jp/section/faq/jukyu/seido/sonota-kyufu/shienkyufukin/hagaki/kigen.html"
        title: 手続きが遅れると給付金は受け取れなくなりますか
        as_of: 2026年9月1日更新
        checked: 2026-12-30
        quotes[2]: はがきに記載している提出期限を過ぎても、手続きは可能です。,令和9年1月4日（月曜）までに日本年金機構へ届くよう手続きした場合、
    relations[1]{with,kind,note}:
      rorei-nenkin,first,基礎年金を受けている（請求した）ことが前提
    words[6]: 年金が少ない,年金だけで生活,緑の封筒,はがきの請求書,年金の上乗せ,非課税世帯
    tests[4]:
      - facts:
          ev_pension: yes
          kiso_kind: rorei
          age: 70
          nontax: yes
          nenkin_income: 700000
          nenkin_years: 20
        truth: "true"
        amount: 2810
      - facts:
          ev_pension: yes
          kiso_kind: rorei
          age: 70
          nontax: no
        truth: "false"
        amount: null
      - facts:
          ev_pension: yes
          kiso_kind: shogai
          nenkin_income: 0
        truth: "true"
        amount: null
      - facts:
          ev_pension: yes
          kiso_kind: rorei
          age: 70
          nontax: yes
        truth: unknown
        amount: null
  - id: izoku-nenkin
    emoji: 🕊️
    name: 遺族年金（遺族基礎年金・遺族厚生年金）
    plain: 家計を支えていた家族が亡くなったとき、遺族に出る年金
    kind: money
    needs[5]:
      - ev_death = yes
      - dead_living = yes
      - any[2]: dead_relation in spouse|parent|child|grand,kids18 >= 1
      - any[2]: kids18 >= 1,dead_kousei = yes
      - any[3]: dead_relation in spouse|parent,dead_kousei = yes,kids18 >= 1
    check[5]: 受け取る人の年収が原則850万円未満。亡くなった方の保険料の納付の条件もある,"遺族厚生年金: 夫（子なし）・父母・祖父母は55歳以上、子・孫は18歳の年度末まで。子のない30歳未満の妻は5年間だけ",2028年（令和10年）4月から遺族厚生年金が見直され、子のない60歳未満の配偶者は原則5年の給付に（女性は段階的）。今受けている人は対象外,自営業などの配偶者で子がいないときは、寡婦年金・死亡一時金（2年以内）の対象になることがある（要確認）,亡くなった方の子を祖父母や親族が育てているときは、子本人の年金になり、保護者が代わりに請求する。子が父か母と暮らしている間は、子の遺族基礎年金は止まる
    amounts[1]{label,expr,unit,note}:
      遺族基礎年金の年額の目安,"847300 + min(kids18, 2) * 243800 + max(0, kids18 - 2) * 81300 if kids18 >= 1 else 0",円,令和8年度、子のいる配偶者が受ける額。子だけで受けるときは加算が1人分少ない。0円でも、会社員だった方の遺族厚生年金（報酬比例部分の4分の3）が別にある場合がある
    deadline: 早めに。権利が発生してから5年を過ぎると時効になる
    where: 遺族基礎年金は市区町村の年金窓口、遺族厚生年金は年金事務所・街角の年金相談センター
    docs[6]: 年金請求書,戸籍謄本か法定相続情報一覧図の写し,世帯全員の住民票の写し,受け取る人の収入が分かる書類,死亡診断書のコピーなど,受取口座の通帳など
    form:
      label: 遺族厚生年金を受けられるとき（年金機構）
      url: "https://www.nenkin.go.jp/service/jukyu/tetsuduki/izoku/seikyu/20140617-02.html"
    sources[5]:
      - url: "https://www.nenkin.go.jp/service/jukyu/seido/izokunenkin/jukyu-yoken/20150401-04.html"
        title: 遺族基礎年金（受給要件・対象者・年金額）
        as_of: 2026年11月12日更新（令和8年4月分から）
        checked: 2026-12-30
        quotes[4]: "847,300円","243,800円",令和18年3月末日までのとき,子のある配偶者が受け取るとき
      - url: "https://www.nenkin.go.jp/service/jukyu/seido/izokunenkin/jukyu-yoken/20150424.html"
        title: 遺族厚生年金（受給要件・対象者・年金額）
        as_of: 2026年11月12日更新
        checked: 2026-12-30
        quotes[3]: 報酬比例部分の4分の3の額となります,子のない30歳未満の妻は、5年間のみ受給できます。,子のない夫は、55歳以上である方に限り受給できますが
      - url: "https://www.nenkin.go.jp/service/pamphlet/kyufu.files/LK03-3.pdf"
        title: 遺族年金ガイド 令和8年度版
        as_of: 令和8年度版
        checked: 2026-12-30
        quotes[1]: 原則として、年収850万円未満の方が該当します
      - url: "https://www.nenkin.go.jp/service/jukyu/seido/kyotsu/shikyu/20140421-01.html"
        title: 年金の時効
        as_of: 2020年12月25日更新
        checked: 2026-12-30
        quotes[1]: 権利が発生してから5年を経過したときは、時効によって消滅します
      - url: "https://www.mhlw.go.jp/stf/seisakunitsuite/bunya/0000147284_00020.html"
        title: 遺族厚生年金の見直しについて（厚生労働省）
        as_of: 令和7年6月30日更新
        checked: 2026-12-30
        quotes[1]: 遺族厚生年金の見直しは2028年４月施行予定です
    relations[1]{with,kind,note}:
      shogai-nenkin,either,原則は一つを選ぶ。65歳以上は組み合わせの例外あり（年金事務所で要確認）
    words[6]: 夫が亡くなった,妻が亡くなった,残された子ども,葬儀のあと,一家の収入が無くなった,シングルになった
    tests[4]:
      - facts:
          ev_death: yes
          dead_living: yes
          dead_relation: spouse
          kids18: 2
        truth: "true"
        amount: 1334900
      - facts:
          ev_death: yes
          dead_living: yes
          dead_relation: spouse
          kids18: 0
          dead_kousei: no
        truth: "false"
        amount: 0
      - facts:
          ev_death: yes
          dead_living: yes
          dead_relation: spouse
          kids18: 0
        truth: unknown
        amount: 0
      - facts:
          ev_death: yes
          dead_relation: sibling
          kids18: 0
        truth: "false"
        amount: null
  - id: mishikyu-nenkin
    emoji: 📮
    name: 未支給年金の請求（年金受給権者死亡届を含む）
    plain: 亡くなった方が受け取っていない年金を家族が受け取る
    kind: money
    needs[5]: ev_death = yes,dead_pension = yes,dead_living = yes,dead_relation in spouse|parent|child|grand|sibling|kin3,death_months <= 60
    check[4]: 順番は配偶者・子・父母・孫・祖父母・兄弟姉妹・その他3親等内の親族。先の順の人がいると受け取れない,別居でも、仕送りなどで家計が一緒だったと示せれば対象になることがある,死亡の届は10日（国民年金は14日）以内。年金機構にマイナンバーが登録済みなら原則不要だが、未支給年金の請求は別に要る,亡くなった後に振り込まれた年金は、返すことになる場合がある
    amounts: []
    deadline: 5年以内（年金生活者支援給付金の未払い分は2年以内）
    where: 年金事務所・街角の年金相談センター（障害基礎・遺族基礎年金だけなら市区町村）
    online:
      label: 年金を受けている方が亡くなったとき（e-Govの案内あり）
      url: "https://www.nenkin.go.jp/service/jukyu/tetsuduki/kyotsu/jukyu/20140731-01.html"
    docs[6]: 未支給年金・未支払給付金請求書（死亡届と一体）,亡くなった方の年金証書,続柄が分かる戸籍謄本など,家計が一緒だったと分かる住民票など,受取口座の通帳など,請求する人のマイナンバーの分かる物
    form:
      label: 死亡届 兼 未支給年金請求書（年金機構）
      url: "https://www.nenkin.go.jp/shinsei/jukyu/kyotsu/20140731-02.html"
    sources[3]:
      - url: "https://www.nenkin.go.jp/service/jukyu/tetsuduki/kyotsu/jukyu/20140731-01.html"
        title: 年金を受けている方が亡くなったとき
        as_of: 2026年4月1日更新
        checked: 2026-12-30
        quotes[3]: 亡くなった月分までの年金については、未支給年金として,生計を同じくしていた遺族が受け取ることができます,戸籍謄本・住民票は、亡くなった日より後に交付されたものが必要です。
      - url: "https://www.nenkin.go.jp/shinsei/jukyu/kyotsu/20140731-02.files/514.pdf"
        title: 年金受給権者死亡届（報告書）兼 未支給年金・未支払給付金請求書
        as_of: ""
        checked: 2026-12-30
        quotes[1]: ５年（未支払給付金は２年）を経過したときは時効によって消滅します。
      - url: "https://www.nenkin.go.jp/section/faq/jukyu/jukyushatodoke/kyotsu/shibo/20140421.html"
        title: 年金受給者が亡くなりました。何か手続きは必要ですか。
        as_of: 2025年11月4日更新
        checked: 2026-12-30
        quotes[1]: 10日（国民年金は14日）以内に
    relations: []
    words[6]: 親が亡くなった,年金を止める,亡くなった人の年金,口座が凍結された,死亡後の手続き,葬儀のあと
    tests[4]:
      - facts:
          ev_death: yes
          dead_pension: yes
          dead_living: yes
          dead_relation: parent
          death_months: 1
        truth: "true"
        amount: null
      - facts:
          ev_death: yes
          dead_pension: no
        truth: "false"
        amount: null
      - facts:
          ev_death: yes
          dead_pension: yes
          dead_living: yes
          dead_relation: other
        truth: "false"
        amount: null
      - facts:
          ev_death: yes
          dead_pension: yes
        truth: unknown
        amount: null
  - id: maisoryo
    emoji: ⚱️
    name: 埋葬料・埋葬費・家族埋葬料（会社の健康保険）
    plain: 会社の健康保険の人が亡くなったとき、葬儀に5万円
    kind: money
    needs[3]:
      - ev_death = yes
      - any[2]: dead_insurance in kenpo|family,dead_left3m = yes
      - death_months <= 24
    check[4]: 仕事中・通勤中の事故などで亡くなったときは、健康保険でなく労災の葬祭料になる,家計を支えられていた人がいないときは、実際に葬儀をした人に5万円までの実費,会社を辞めた後でも3か月以内に亡くなったときなどは対象になる。家族の分は退職後は対象外,健康保険組合・共済組合は上乗せがあることがある（要確認）
    amounts[1]{label,expr,unit,note}:
      もらえる額,"50000",円,協会けんぽの額。埋葬費の場合は5万円までの実費
    deadline: 亡くなった日の翌日から2年（埋葬費は埋葬した日の翌日から2年）
    where: 加入していた協会けんぽの支部・健康保険組合
    online:
      label: 協会けんぽの電子申請
      url: "https://www.kyoukaikenpo.or.jp/electronic_application/"
    docs[4]: 健康保険埋葬料（費）支給申請書,会社の証明か、死亡診断書・埋葬許可証の写し,住民票（家計の関係が分かる物）,"埋葬費: 葬儀の領収書と内訳書"
    form:
      label: 埋葬料（費）支給申請書（協会けんぽ）
      url: "https://www.kyoukaikenpo.or.jp/application_form/benefit/012/index.html"
    sources[2]:
      - url: "https://www.kyoukaikenpo.or.jp/benefit/burial_charges/index.html"
        title: 埋葬料・埋葬費（協会けんぽ）
        as_of: ""
        checked: 2026-12-30
        quotes[4]: "埋葬料50,000円が支給される","50,000円の範囲内で実際に埋葬に要した費用","家族埋葬費として50,000円が支給される",資格喪失後3か月以内に亡くなったとき
      - url: "https://www.kyoukaikenpo.or.jp/application_form/benefit/012/index.html"
        title: 健康保険埋葬料（費）支給申請書（協会けんぽ）
        as_of: ""
        checked: 2026-12-30
        quotes[2]: 死亡年月日の翌日,（消滅時効の起算日）から2年で時効になります。
    relations[1]{with,kind,note}:
      sosaihi,either,亡くなった方が入っていた保険のどちらか一方
    words[6]: 葬式代,お葬式,火葬,家族が亡くなった,葬儀の費用,喪主
    tests[4]:
      - facts:
          ev_death: yes
          dead_insurance: kenpo
          death_months: 2
        truth: "true"
        amount: 50000
      - facts:
          ev_death: yes
          dead_insurance: kokuho
          dead_left3m: no
        truth: "false"
        amount: 50000
      - facts:
          ev_death: yes
          dead_insurance: family
          death_months: 30
        truth: "false"
        amount: 50000
      - facts:
          ev_death: yes
        truth: unknown
        amount: 50000
  - id: sosaihi
    emoji: 🏵️
    name: 葬祭費（国民健康保険・後期高齢者医療）
    plain: 国保や75歳以上の人が亡くなったとき、葬儀をした人へ
    kind: money
    needs[3]: ev_death = yes,dead_insurance in kokuho|kouki,death_months <= 24
    check[4]: 額と条件は市区町村・広域連合の条例で違う（全国共通の額は無い）,受け取れるのは葬儀をした人（喪主）。火葬だけでも対象かは窓口で要確認,期限はふつう2年と案内されるが、国の公式ページで確かめられていない（要確認）,会社を辞めて3か月以内に亡くなった方は、前の健康保険の埋葬料になることがある
    amounts: []
    deadline: 2年以内が目安（窓口で要確認）
    where: 亡くなった方が住んでいた市区町村の国保・後期高齢者医療の窓口
    docs[3]: 葬祭費の支給申請書（市区町村の様式）,葬儀の領収書・会葬礼状など（要確認）,葬儀をした人の口座が分かる物
    form:
      label: 国民健康保険制度の概要（厚労省）
      url: "https://www.mhlw.go.jp/content/000951286.pdf"
    sources[2]:
      - url: "https://www.mhlw.go.jp/content/000951286.pdf"
        title: 国民健康保険制度の概要（令和6年度末時点）
        as_of: 令和6年度末
        checked: 2026-12-30
        quotes[2]: 死亡に関しては葬祭費の支給（又は葬祭の給付）を行う。,保険者ごとに条例又は規約で定める。
      - url: "https://www.mhlw.go.jp/web/t_doc?dataId=82115000"
        title: 高齢者の医療の確保に関する法律（第86条）
        as_of: ""
        checked: 2026-12-30
        quotes[1]: 被保険者の死亡に関しては、条例の定めるところにより
    relations[1]{with,kind,note}:
      maisoryo,either,亡くなった方が入っていた保険のどちらか一方
    words[6]: 葬式代,お葬式,火葬,親の葬儀,喪主,葬儀の費用
    tests[3]:
      - facts:
          ev_death: yes
          dead_insurance: kouki
          death_months: 1
        truth: "true"
        amount: null
      - facts:
          ev_death: yes
          dead_insurance: kenpo
        truth: "false"
        amount: null
      - facts:
          ev_death: yes
          dead_insurance: kokuho
        truth: unknown
        amount: null
  - id: jun-kakutei
    emoji: 📝
    name: 準確定申告（亡くなった方の所得税の申告）
    plain: 亡くなった方の代わりに、相続人が所得税を申告する
    kind: duty
    needs[3]:
      - ev_death = yes
      - any[1]: dead_relation in spouse|parent|child|grand|sibling|kin3
        else: 誰が相続人かは家族の構成や遺言で決まる（税務署に確認）
      - dead_filing = yes
    check[4]: 相続人が申告する。遺言で財産の全部や割合を受けた人（包括受遺者）も同じ。誰が相続人かは家族の構成で決まる（要確認）,申告が要らない人でも、医療費などで税が戻るなら相続人が申告できる場合がある（税務署で要確認）,前の年の確定申告をしないまま3月15日までに亡くなったときは、前の年の分も4か月以内,医療費控除に入るのは、亡くなった日までに本人が払った分だけ
    amounts: []
    deadline: 亡くなったことを知った日の翌日から4か月以内（納税も同じ）。過ぎていてもすぐ申告
    where: 亡くなった方の住所地などの税務署
    online:
      label: 準確定申告のe-Tax対応（国税庁）
      url: "https://www.nta.go.jp/taxes/shiraberu/shinkoku/jyunkaku/index.htm"
    docs[6]: 準確定申告書（確定申告書と同じ様式）,死亡した者の確定申告書付表（相続人全員分）,亡くなった方の源泉徴収票,医療費・保険料などの証明,"e-Taxで相続人が2人以上: 確認書","代表者が還付を受ける: 委任状"
    form:
      label: 確定申告書・付表の様式（国税庁・令和7年分）
      url: "https://www.nta.go.jp/taxes/shiraberu/shinkoku/syotoku/r07.htm"
    sources[3]:
      - url: "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/2022.htm"
        title: No.2022 納税者が死亡したときの確定申告（準確定申告）
        as_of: 令和8年4月1日現在法令等
        checked: 2026-12-30
        quotes[4]: 相続の開始があったことを知った日の翌日から4か月以内,被相続人の死亡当時の納税地の税務署長に提出します,各相続人等が連署により準確定申告書を提出することになります,死亡の日までに被相続人が支払った医療費であり
      - url: "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/2020.htm"
        title: No.2020 確定申告（国税庁）
        as_of: 令和8年4月1日現在法令等
        checked: 2026-12-30
        quotes[2]: その年中の公的年金等の収入金額が400万円以下である。,"給与の収入金額が2,000万円以下、かつ、給与を1か所から受けていて"
      - url: "https://www.nta.go.jp/taxes/shiraberu/shinkoku/jyunkaku/index.htm"
        title: 準確定申告のe-Tax対応について（国税庁）
        as_of: ""
        checked: 2026-12-30
        quotes[1]: 準確定申告書をe-Taxで提出する場合には、以下の書類の提出が必要です。
    relations: []
    words[6]: 亡くなった父の税金,自営業の親が亡くなった,家賃収入,亡くなった人の確定申告,相続の手続き,源泉徴収票が届いた
    tests[3]:
      - facts:
          ev_death: yes
          dead_relation: parent
          dead_filing: yes
        truth: "true"
        amount: null
      - facts:
          ev_death: yes
          dead_relation: parent
          dead_filing: no
        truth: "false"
        amount: null
      - facts:
          ev_death: yes
          dead_relation: spouse
        truth: unknown
        amount: null
  - id: sozoku-hoki
    emoji: 🚫
    name: 相続の放棄の申述（相続放棄）
    plain: 亡くなった方の借金も財産も、いっさい受け継がない
    kind: relief
    needs[4]:
      - ev_death = yes
      - any[1]: dead_relation in spouse|parent|child|grand|sibling|kin3
        else: 誰が相続人かは家族の構成や遺言で決まる（家庭裁判所か弁護士に確認）
      - debt_refuse = yes
      - any[1]: death_months <= 3
        else: 亡くなって3か月を過ぎても、自分が相続人だと知ってから3か月以内なら間に合うことがある。すぐ家庭裁判所か弁護士へ
    check[4]: 3か月で財産を調べきれないときは、期限の前に家庭裁判所へ期間の延長（伸長）を申し立てられる,期限は死亡日でなく、自分が相続人になったと知ったときから。過ぎていても、すぐ裁判所か弁護士に相談（要確認）,財産を使ったり処分したりすると放棄できなくなることがある（要確認）,自分が放棄すると次の順の親族が相続人になることがある。財産の範囲だけで借金を受け継ぐ「限定承認」もある
    amounts: []
    deadline: 自分のために相続が始まったと知ったときから3か月以内
    where: 亡くなった方の最後の住所地の家庭裁判所
    docs[6]: 相続放棄の申述書,亡くなった方の住民票除票か戸籍附票,申述する人の戸籍謄本,続柄に応じた亡くなった方の戸籍謄本,収入印紙800円分（1人につき）,連絡用の郵便切手（裁判所ごとに違う）
    form:
      label: 相続の放棄の申述書・成人（裁判所）
      url: "https://www.courts.go.jp/saiban/syosiki/syosiki_kazisinpan/syosiki_01_13/index.html"
    sources[1]:
      - url: "https://www.courts.go.jp/saiban/syurui/syurui_kazi/kazi_06_13/index.html"
        title: 相続の放棄の申述（裁判所）
        as_of: ""
        checked: 2026-12-30
        quotes[4]: 民法により自己のために相続の開始があったことを知ったときから3か月以内,収入印紙800円分（申述人1人につき）,被相続人の最後の住所地の家庭裁判所,被相続人の権利や義務を一切受け継がない相続放棄
    relations: []
    words[7]: 親の借金,督促状が届いた,借金を相続したくない,保証人,疎遠な親が亡くなった,空き家を継ぎたくない,相続
    tests[4]:
      - facts:
          ev_death: yes
          dead_relation: parent
          debt_refuse: yes
          death_months: 1
        truth: "true"
        amount: null
      - facts:
          ev_death: yes
          dead_relation: parent
          debt_refuse: yes
          death_months: 5
        truth: unknown
        amount: null
      - facts:
          ev_death: yes
          dead_relation: sibling
          debt_refuse: yes
        truth: unknown
        amount: null
      - facts:
          ev_death: yes
          dead_relation: parent
          debt_refuse: no
        truth: "false"
        amount: null
```

## 🏠 住まい・災害・暮らし・税

```toon
programs[14]:
  - id: jutaku-loan
    emoji: 🏠
    name: 住宅借入金等特別控除（住宅ローン控除・初年度の申告）
    plain: ローンで家を買うと、毎年の所得税が減る
    kind: tax
    needs[6]:
      - ev_home = yes
      - home_buy = yes
      - loan_10y = yes
      - floor_area >= 40
      - any[2]: floor_area >= 50,income <= 10000000
      - income <= 20000000
    check[5]: "取得から6か月以内に入居し年末まで住み続けること。贈与や生計を一にする親族からの取得、前後の年に3,000万円控除などを使った場合は対象外",新築で省エネ基準を満たさない「その他の住宅」は、令和5年末までに建築確認を受けた物などを除き対象外。中古は昭和57年以後の建築か耐震の証明が要る,令和8年の改正で令和12年末の入居まで延長。40歳未満の夫婦や19歳未満の子がいる世帯は上限が上がる（50㎡以上に限る）。所得税から引く仕組みなので納める税が少なければ戻る額も少ない,令和10年以後の入居は、新築の省エネ基準適合住宅が原則対象外になり、災害レッドゾーン内の新築にも制限がある,増改築（工事費100万円超、床面積50㎡以上、返済10年以上のローンなど）は、上限が年14万円で10年間
    amounts[3]{label,expr,unit,note}:
      1年の控除の上限（新築の認定住宅）,"min(315000, loan_balance * 7 // 100000 * 100)",円,年末残高×0.7％、上限31.5万円、13年（令和6〜12年入居、上乗せなし）
      1年の控除の上限（ZEH水準、中古の認定住宅）,"min(245000, loan_balance * 7 // 100000 * 100)",円,年末残高×0.7％、上限24.5万円、13年（新築ZEHは令和6〜12年、中古は令和8〜12年入居、上乗せなし）
      1年の控除の上限（省エネ基準適合、中古のその他）,"min(140000, loan_balance * 7 // 100000 * 100)",円,年末残高×0.7％、上限14万円。省エネ基準適合は13年（新築は令和8・9年入居）、中古のその他は10年
    deadline: 1年目は入居の翌年に確定申告（令和8年分は令和9年2月16日〜3月15日。還付だけなら翌年1月1日から5年間）。会社員は2年目から年末調整
    where: 住所地の税務署
    online:
      label: 確定申告書等作成コーナー
      url: "https://www.keisan.nta.go.jp/kyoutu/ky/sm/top#bsctrl"
    docs[5]: 住宅借入金等特別控除額の計算明細書,借入金の年末残高等証明書,家屋の登記事項証明書など,売買・工事請負契約書の写し,住宅の区分の証明書（省エネ性能など）
    form:
      label: 申告書・計算明細書の様式一覧（国税庁）
      url: "https://www.nta.go.jp/taxes/tetsuzuki/shinsei/annai/shinkoku/annai/1557_2.htm"
    sources[5]:
      - url: "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1211-1.htm"
        title: No.1211-1 住宅の新築等をし、令和4年以降に居住の用に供した場合（住宅借入金等特別控除）
        as_of: 令和8年4月1日現在法令等
        checked: 2026-12-30
        quotes[5]: 令和4年1月1日から令和12年12月31日までの間,住宅の新築等の日から6か月以内に居住の用に供していること。,年末残高等×0.7％（31.5万円）,10年以上にわたり分割して返済する方法になっている,"が、2,000万円以下であること。"
      - url: "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1211-3.htm"
        title: No.1211-3 中古住宅を取得し、令和4年以降に居住の用に供した場合（住宅借入金等特別控除）
        as_of: 令和8年4月1日現在法令等
        checked: 2026-12-30
        quotes[2]: 年末残高等×0.7％（24.5万円）,昭和57年1月1日以後に建築されたものであること。
      - url: "https://www.mlit.go.jp/report/press/house02_hh_000241.html"
        title: 住宅ローン減税等の延長・拡充が閣議決定されました（国土交通省）
        as_of: ""
        checked: 2026-12-30
        quotes[1]: 控除期間を13年間に拡充する
      - url: "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/2030.htm"
        title: No.2030 還付申告
        as_of: 令和8年4月1日現在法令等
        checked: 2026-12-30
        quotes[1]: その年の翌年1月1日から5年間提出することができます。
      - url: "https://www.nta.go.jp/taxes/shiraberu/shinkoku/tebiki/2026/pdf/060.pdf"
        title: 令和8年分 所得税及び復興特別所得税の確定申告の手引き
        as_of: 令和8年分
        checked: 2026-12-30
        quotes[2]: 令和９年２月16日（火）から同年３月15日（月）まで,以前でも提出することができます。
    relations[1]{with,kind,note}:
      baikyaku-3000,either,"入居した年とその前2年・後3年に、前の家の売却で3,000万円控除を使うと住宅ローン控除は受けられない"
    words[8]: 家を買った,マンションを買った,家を建てた,住宅ローン,中古住宅,マイホーム,新居に入居,ローンの残高証明
    tests[4]:
      - facts:
          ev_home: yes
          home_buy: yes
          loan_10y: yes
          floor_area: 75
          income: 5000000
          loan_balance: 30000000
        truth: "true"
        amount: 210000
      - facts:
          ev_home: yes
          home_buy: yes
          loan_10y: yes
          floor_area: 45
          income: 9000000
          loan_balance: 50000000
        truth: "true"
        amount: 315000
      - facts:
          ev_home: yes
          home_buy: yes
          loan_10y: yes
          floor_area: 45
          income: 12000000
        truth: "false"
        amount: null
      - facts:
          ev_home: yes
          home_buy: yes
          floor_area: 75
          income: 5000000
        truth: unknown
        amount: null
  - id: baikyaku-3000
    emoji: 🏡
    name: "居住用財産を譲渡した場合の3,000万円の特別控除の特例"
    plain: "住んでいた家を売ったもうけから3,000万円まで引ける"
    kind: tax
    needs[5]: ev_home = yes,home_sell = yes,sell_lived = yes,sell_family = no,sell_gain > 0
    check[4]: 前年・前々年にこの特例やマイホームの譲渡損失の特例を、その年・前年・前々年に買換えや交換の特例を使っていると対象外,別荘、仮住まい、この特例のためだけに入居した家は対象外。家を取り壊して土地だけ売る場合は1年以内の契約などの条件がある,新しい家で住宅ローン控除を使う予定なら、どちらが得か先に比べる,相続した親の空き家を売ったときは別の特例（No.3306）になる
    amounts[1]{label,expr,unit,note}:
      もうけから引ける額（特別控除）の目安,"max(0, min(30000000, sell_gain))",円,"譲渡所得から最高3,000万円。戻る税金の額ではない"
    deadline: 売った翌年に確定申告（令和8年分は令和9年2月16日〜3月15日）。税が0円になる場合も申告が必要
    where: 住所地の税務署
    online:
      label: 確定申告書等作成コーナー
      url: "https://www.keisan.nta.go.jp/kyoutu/ky/sm/top#bsctrl"
    docs[3]: 確定申告書,譲渡所得の内訳書（土地・建物用）,戸籍の附票の写しなど（住民票の住所と家の所在地が違うとき）
    form:
      label: 譲渡所得の申告書の添付書類一覧（国税庁）
      url: "https://www.nta.go.jp/taxes/tetsuzuki/shinsei/annai/joto/annai/1647_01_01.htm"
    sources[2]:
      - url: "https://www.nta.go.jp/taxes/shiraberu/taxanswer/joto/3302.htm"
        title: No.3302 マイホームを売ったときの特例
        as_of: 令和8年4月1日現在法令等
        checked: 2026-12-30
        quotes[4]: "所有期間の長短に関係なく譲渡所得から最高3,000万円まで控除",住まなくなってから3年を経過する日の属する年の12月31日まで,親子や夫婦など「特別の関係がある人」に対して売ったものでないこと。,一定の書類を添えて確定申告をすることが必要です。
      - url: "https://www.nta.go.jp/taxes/shiraberu/shinkoku/tebiki/2026/pdf/060.pdf"
        title: 令和8年分 所得税及び復興特別所得税の確定申告の手引き
        as_of: 令和8年分
        checked: 2026-12-30
        quotes[2]: 令和９年２月16日（火）から同年３月15日（月）まで,以前でも提出することができます。
    relations[1]{with,kind,note}:
      jutaku-loan,either,入居した年とその前2年・後3年にこの特例を使うと、住宅ローン控除は受けられない
    words[7]: 家を売った,マンションを売った,自宅の売却,住み替え,売却益,不動産を売った,実家じまい
    tests[4]:
      - facts:
          ev_home: yes
          home_sell: yes
          sell_lived: yes
          sell_family: no
          sell_gain: 45000000
        truth: "true"
        amount: 30000000
      - facts:
          ev_home: yes
          home_sell: yes
          sell_lived: yes
          sell_family: no
          sell_gain: 12000000
        truth: "true"
        amount: 12000000
      - facts:
          ev_home: yes
          home_sell: yes
          sell_lived: yes
          sell_family: yes
        truth: "false"
        amount: null
      - facts:
          ev_home: yes
          home_sell: yes
          sell_lived: yes
        truth: unknown
        amount: null
  - id: kifu-kojo
    emoji: 🎁
    name: 寄附金控除（ふるさと納税を含む）
    plain: 寄附した年の所得税や住民税が減る
    kind: tax
    needs[3]:
      - ev_donation = yes
      - donation_paid > 2000
      - any[2]: taxed = yes,nontax = no
    check[5]: 対象は国・自治体、公益法人、社会福祉法人、認定NPO法人などへの寄附。学校の入学に関する寄附などは対象外,ワンストップ特例を出していても、確定申告をすると特例は無効。その分も含めて申告する,ふるさと納税は住民税からも引かれるが、特例分は所得割額の20％が限度。上限を超えた分は自己負担になる,政党、認定NPO法人、公益社団法人などへの寄附は、税額控除を選べる場合がある,所得税が0円でも、住民税（所得割）がかかっていれば、市区町村への申告で住民税が減ることがある
    amounts[1]{label,expr,unit,note}:
      所得から引ける額（所得控除）の目安,"max(0, min(donation_paid, income * 4 // 10) - 2000)",円,"寄附の合計と総所得金額等の40％の低い方から2,000円を引く。戻る税金の額ではない"
    deadline: 令和8年分は令和9年2月16日〜3月15日。還付だけなら翌年1月1日から5年間
    where: 住所地の税務署
    online:
      label: 確定申告書等作成コーナー
      url: "https://www.keisan.nta.go.jp/kyoutu/ky/sm/top#bsctrl"
    docs[3]: 確定申告書,寄附金の受領証（領収書）,寄附金控除に関する証明書（ふるさと納税で受領証の代わりにする場合）
    form:
      label: 確定申告書の様式・手引き（国税庁）
      url: "https://www.nta.go.jp/taxes/shiraberu/shinkoku/syotoku/index.htm"
    sources[4]:
      - url: "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1150.htm"
        title: No.1150 一定の寄附金を支払ったとき(寄附金控除)
        as_of: 令和8年4月1日現在法令等
        checked: 2026-12-30
        quotes[3]: のいずれか低い金額 - 2000円 ＝ 寄附金控除額,の40パーセント相当額,寄附した団体などから交付を受けた寄附金の受領証（領収書）
      - url: "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1155.htm"
        title: No.1155 ふるさと納税(寄附金控除)
        as_of: 令和8年4月1日現在法令等
        checked: 2026-12-30
        quotes[3]: 所得控除の対象となる寄附金の額は、総所得金額等の40％が上限です。,ふるさと納税ワンストップ特例の申請が無効となるため,全額控除（所得割額の20％を限度）します。
      - url: "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/2030.htm"
        title: No.2030 還付申告
        as_of: 令和8年4月1日現在法令等
        checked: 2026-12-30
        quotes[1]: その年の翌年1月1日から5年間提出することができます。
      - url: "https://www.nta.go.jp/taxes/shiraberu/shinkoku/tebiki/2026/pdf/060.pdf"
        title: 令和8年分 所得税及び復興特別所得税の確定申告の手引き
        as_of: 令和8年分
        checked: 2026-12-30
        quotes[2]: 令和９年２月16日（火）から同年３月15日（月）まで,以前でも提出することができます。
    relations[1]{with,kind,note}:
      one-stop,either,確定申告をするとワンストップ特例は無効になる
    words[8]: 寄附,募金,ふるさと納税,返礼品,赤十字に寄付,NPOに寄付,被災地に義援金,寄付金の領収書
    tests[4]:
      - facts:
          ev_donation: yes
          donation_paid: 50000
          taxed: yes
          income: 4000000
        truth: "true"
        amount: 48000
      - facts:
          ev_donation: yes
          donation_paid: 1000000
          taxed: yes
          income: 2000000
        truth: "true"
        amount: 798000
      - facts:
          ev_donation: yes
          donation_paid: 2000
          taxed: yes
        truth: "false"
        amount: null
      - facts:
          ev_donation: yes
          donation_paid: 30000
        truth: unknown
        amount: null
  - id: one-stop
    emoji: 📮
    name: ふるさと納税ワンストップ特例制度
    plain: 確定申告なしで、ふるさと納税の分の住民税が減る
    kind: tax
    needs[5]: ev_donation = yes,donation_town = yes,donation_places <= 5,tax_return = no,donation_paid > 2000
    check[5]: 寄附のつど、寄附した自治体すべてに申請書を出す。申込時のチェックだけでは申請にならない,申請後に引っ越したら、翌年1月10日までに変更届出書を出す,あとで医療費控除などの確定申告をすると特例は無効。寄附の分も申告に入れる,引かれる額には所得に応じた上限がある。オンライン申請できるかは自治体による,自治体以外（赤十字やNPOなど）への寄附の分は、確定申告をしないと控除されない
    amounts[1]{label,expr,unit,note}:
      翌年度の住民税から引かれる額の目安,"max(0, donation_paid - 2000)",円,"上限額の範囲内の寄附の場合。2,000円を超える分が翌年度の住民税から引かれる"
    deadline: 寄附した翌年の1月10日必着（令和8年中の寄附は令和9年1月10日）
    where: 寄附した自治体
    docs[3]: 寄附金税額控除に係る申告特例申請書,マイナンバーカードの両面の写し,カードが無い場合は個人番号の記載がある住民票の写しなどと身分証の写し
    form:
      label: 申告特例申請書の様式（総務省・PDF）
      url: "https://www.soumu.go.jp/main_content/000397109.pdf"
    sources[4]:
      - url: "https://www.soumu.go.jp/main_sosiki/jichi_zeisei/czaisei/czaisei_seido/furusato/mechanism/procedure.html"
        title: ふるさと納税の流れ（総務省）
        as_of: ""
        checked: 2026-12-30
        quotes[1]: ふるさと納税を行う自治体の数が5団体以内である場合に限り
      - url: "https://www.city.kyoto.lg.jp/gyozai/page/0000318763.html"
        title: 寄付にかかるワンストップ特例制度について（京都市・寄附を受ける自治体の例）
        as_of: 2025年11月28日
        checked: 2026-12-30
        quotes[3]: ワンストップ特例申請書の提出（翌年1月10日必着）,1つの自治体に複数回寄付されても、1自治体になります。,個人番号カード表面、裏面の写し
      - url: "https://www.soumu.go.jp/main_sosiki/jichi_zeisei/czaisei/czaisei_seido/furusato/file/20160818.pdf"
        title: ワンストップ特例を申請する皆様へ（総務省）
        as_of: ""
        checked: 2026-12-30
        quotes[2]: 確定申告をする方や６団体以上にワンストップ,日までに申請先に届け出れば特例が適用されます。
      - url: "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1155.htm"
        title: No.1155 ふるさと納税(寄附金控除)
        as_of: 令和8年4月1日現在法令等
        checked: 2026-12-30
        quotes[2]: ふるさと納税先が5団体以内の場合に限り,ふるさと納税ワンストップ特例の申請が無効となるため
    relations[1]{with,kind,note}:
      kifu-kojo,either,確定申告をする人、6団体以上に申請する人は寄附金控除で申告する
    words[6]: ふるさと納税,返礼品,ワンストップ,寄附した自治体から書類,確定申告しない,会社員で寄附
    tests[3]:
      - facts:
          ev_donation: yes
          donation_town: yes
          donation_places: 3
          tax_return: no
          donation_paid: 50000
        truth: "true"
        amount: 48000
      - facts:
          ev_donation: yes
          donation_town: yes
          donation_places: 6
          tax_return: no
          donation_paid: 60000
        truth: "false"
        amount: null
      - facts:
          ev_donation: yes
          donation_town: yes
          donation_places: 2
          donation_paid: 20000
        truth: unknown
        amount: 18000
  - id: zasson-kojo
    emoji: 🌀
    name: 雑損控除
    plain: 災害や盗難で損をした年の税金が減る
    kind: tax
    needs[4]:
      - ev_disaster = yes
      - loss_cause in nature|fire|theft|embezzle|pest
      - any[2]: loss > 0,disaster_cost > 0
      - any[1]: taxed = yes
        else: その年の税が0円でも、引ききれない損失を翌年以後3年繰り越すために申告できる
    check[4]: 別荘、事業用の資産、1個または1組30万円超の貴金属・書画・骨董などは対象外。家族の物は、その家族の総所得金額等が令和8年分で62万円以下のときに対象,引ききれない損失は翌年以後3年間（特定非常災害は5年間）繰り越せる,災害なら災害減免法とどちらか有利な方を選ぶ,盗難・横領の原状回復の支出も計算に入るが、この概算の「取壊しや片付け」には含めていない
    amounts[1]{label,expr,unit,note}:
      所得から引ける額（所得控除）の目安,"max(0, loss + disaster_cost - reimbursed - income // 10, disaster_cost - max(0, reimbursed - loss) - 50000)",円,(1)損害＋災害等関連支出−保険金−所得の10％、(2)災害関連支出−保険金−5万円 の多い方。戻る税金の額ではない
    deadline: 令和8年分は令和9年2月16日〜3月15日。還付だけなら翌年1月1日から5年間
    where: 住所地の税務署
    online:
      label: 確定申告書等作成コーナー
      url: "https://www.keisan.nta.go.jp/kyoutu/ky/sm/top#bsctrl"
    docs[4]: 確定申告書,災害等に関連した支出の領収書,損害額の計算に使う資料（被害の状況・取得価額など）,保険金などの額がわかる書類
    form:
      label: 確定申告書の様式・手引き（国税庁）
      url: "https://www.nta.go.jp/taxes/shiraberu/shinkoku/syotoku/index.htm"
    sources[3]:
      - url: "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1110.htm"
        title: No.1110 災害や盗難などで資産に損害を受けたとき(雑損控除)
        as_of: 令和8年4月1日現在法令等
        checked: 2026-12-30
        quotes[5]: 次の(1)と(2)のうちいずれか多い方の金額です。,（災害関連支出の金額-保険金等の額）-5万円,令和8年分から適用される金額は「62万円以下」です。,詐欺や恐喝の場合には、雑損控除は受けられません。,1個または1組の価額が30万円超のもの
      - url: "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/2030.htm"
        title: No.2030 還付申告
        as_of: 令和8年4月1日現在法令等
        checked: 2026-12-30
        quotes[1]: その年の翌年1月1日から5年間提出することができます。
      - url: "https://www.nta.go.jp/taxes/shiraberu/shinkoku/tebiki/2026/pdf/060.pdf"
        title: 令和8年分 所得税及び復興特別所得税の確定申告の手引き
        as_of: 令和8年分
        checked: 2026-12-30
        quotes[2]: 令和９年２月16日（火）から同年３月15日（月）まで,以前でも提出することができます。
    relations[1]{with,kind,note}:
      saigai-genmen,either,同じ災害の損失にはどちらか一方。有利な方を選べる
    words[9]: 空き巣,盗まれた,財布を盗られた,火事,台風,床上浸水,地震で壊れた,横領された,車が水没
    tests[4]:
      - facts:
          ev_disaster: yes
          loss_cause: nature
          loss: 3000000
          disaster_cost: 500000
          reimbursed: 1000000
          income: 5000000
          taxed: yes
        truth: "true"
        amount: 2000000
      - facts:
          ev_disaster: yes
          loss_cause: nature
          loss: 200000
          disaster_cost: 300000
          reimbursed: 100000
          income: 6000000
          taxed: yes
        truth: "true"
        amount: 250000
      - facts:
          ev_disaster: yes
          loss_cause: fraud
          taxed: yes
        truth: "false"
        amount: null
      - facts:
          ev_disaster: yes
          loss_cause: theft
          loss: 300000
        truth: unknown
        amount: null
  - id: saigai-genmen
    emoji: 🌊
    name: 災害減免法による所得税の軽減免除
    plain: 家や家財に大きな被害が出た年の所得税が減る
    kind: tax
    needs[5]: ev_disaster = yes,loss_cause in nature|fire,loss_half = yes,income <= 10000000,taxed = yes
    check[4]: 同じ損失に雑損控除を使うと受けられない。あとから修正申告や更正の請求で選び直すこともできる,盗難・横領は対象外。常時住んでいない別荘や、生活に必要な程度を超える書画・骨董・娯楽品は含まない,家族の家や家財は、その家族の総所得金額等が令和8年分で62万円以下のときに対象,会社員や年金受給者は、源泉所得税の徴収猶予や還付を先に受けられる場合がある（No.8003）
    amounts[1]{label,expr,unit,note}:
      軽減・免除される所得税の目安,income_tax if income <= 5000000 else (income_tax // 2 if income <= 7500000 else (income_tax // 4 if income <= 10000000 else 0)),円,"所得の合計が500万円以下は全額、750万円以下は2分の1、1,000万円以下は4分の1"
    deadline: 令和8年分は令和9年2月16日〜3月15日。還付だけなら翌年1月1日から5年間（期限後の申告でも受けられる）
    where: 住所地の税務署
    online:
      label: 確定申告書等作成コーナー
      url: "https://www.keisan.nta.go.jp/kyoutu/ky/sm/top#bsctrl"
    docs[3]: 確定申告書（適用を受ける旨・被害の状況・損害金額を記載）,損害額の計算に使う資料,保険金などの額がわかる書類
    form:
      label: 確定申告書の様式・手引き（国税庁）
      url: "https://www.nta.go.jp/taxes/shiraberu/shinkoku/syotoku/index.htm"
    sources[3]:
      - url: "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1902.htm"
        title: No.1902 災害減免法による所得税の軽減免除
        as_of: 令和8年4月1日現在法令等
        checked: 2026-12-30
        quotes[4]: "災害にあった年の所得金額の合計額が1,000万円以下の方",500万円を超え750万円以下,その確定申告書は期限後申告であっても適用されます。,住宅や家財の損害金額がその価額の2分の1以上
      - url: "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/2030.htm"
        title: No.2030 還付申告
        as_of: 令和8年4月1日現在法令等
        checked: 2026-12-30
        quotes[1]: その年の翌年1月1日から5年間提出することができます。
      - url: "https://www.nta.go.jp/taxes/shiraberu/shinkoku/tebiki/2026/pdf/060.pdf"
        title: 令和8年分 所得税及び復興特別所得税の確定申告の手引き
        as_of: 令和8年分
        checked: 2026-12-30
        quotes[2]: 令和９年２月16日（火）から同年３月15日（月）まで,以前でも提出することができます。
    relations[1]{with,kind,note}:
      zasson-kojo,either,同じ災害の損失にはどちらか一方。有利な方を選べる
    words[7]: 家が全壊,床上浸水,火事で家を失った,地震,台風,土砂崩れ,家財が全部だめになった
    tests[4]:
      - facts:
          ev_disaster: yes
          loss_cause: nature
          loss_half: yes
          income: 4500000
          taxed: yes
          income_tax: 120000
        truth: "true"
        amount: 120000
      - facts:
          ev_disaster: yes
          loss_cause: fire
          loss_half: yes
          income: 7000000
          taxed: yes
          income_tax: 400000
        truth: "true"
        amount: 200000
      - facts:
          ev_disaster: yes
          loss_cause: nature
          loss_half: yes
          income: 9000000
          taxed: yes
          income_tax: 800000
        truth: "true"
        amount: 200000
      - facts:
          ev_disaster: yes
          loss_cause: theft
          income: 4000000
          taxed: yes
        truth: "false"
        amount: null
  - id: risai-shomei
    emoji: 📄
    name: り災証明書（罹災証明書）
    plain: 家の被害の程度を市町村に証明してもらう
    kind: service
    needs[3]: ev_disaster = yes,home_damaged = yes,loss_cause in nature|fire
    check[4]: 申請の期限、オンライン申請、必要書類は自治体ごとに違う。被災した市町村の案内で要確認,片付けや修理の前に、家の外側4方向・浸水の高さ・部屋ごとの被害を写真に残す,火災のときの発行窓口（消防署など）は自治体で要確認,家財や車だけの被害は、別の証明になることがあるため要確認
    amounts: []
    deadline: 全国一律の期限は確認できず。自治体が定めるので早めに申請
    where: 被災した家のある市町村
    docs[3]: 申請書,身分証明書など,被害の写真（写真での判定を希望する場合）
    form:
      label: 罹災証明書の統一様式について（内閣府・PDF）
      url: "https://www.bousai.go.jp/pdf/241108_syomeisyo.pdf"
    sources[3]:
      - url: "https://www.bousai.go.jp/oyakudachi/pdf/202606_kyuujo_d_A2.pdf"
        title: 災害時の被災されたみなさまへ（内閣府防災担当）
        as_of: 令和6年8月作成
        checked: 2026-12-30
        quotes[2]: 市町村職員による住宅の被害認定調査が行われ,修理や片付けをしてしまってからでは
      - url: "https://www.bousai.go.jp/oyakudachi/pdf/kyuujo_d2.pdf"
        title: 災害時の被災されたみなさまへ（内閣府防災担当）
        as_of: 令和4年5月作成
        checked: 2026-12-30
        quotes[2]: 交付窓口は、各市町村です。,手続には、申請書、身分証明書等が必要です。
      - url: "https://www.bousai.go.jp/pdf/241108_syomeisyo.pdf"
        title: 罹災証明書の申請書様式を統一化します（内閣府）
        as_of: 令和6年11月8日
        checked: 2026-12-30
        quotes[1]: 写真の添付は必須ではありません。
    relations[1]{with,kind,note}:
      seikatsu-saiken,first,支援金の申請には、先にり災証明書が要る
    words[8]: 家が壊れた,床上浸水,台風の被害,地震の被害,屋根が飛んだ,保険や支援に証明が要る,全壊,半壊
    tests[3]:
      - facts:
          ev_disaster: yes
          home_damaged: yes
          loss_cause: nature
        truth: "true"
        amount: null
      - facts:
          ev_disaster: yes
          home_damaged: no
          loss_cause: theft
        truth: "false"
        amount: null
      - facts:
          ev_disaster: yes
          home_damaged: yes
        truth: unknown
        amount: null
  - id: seikatsu-saiken
    emoji: 🏚️
    name: 被災者生活再建支援金
    plain: 災害で家に大きな被害が出た世帯がお金をもらえる
    kind: money
    needs[5]:
      - ev_disaster = yes
      - loss_cause in nature|fire
      - any[1]: loss_cause = nature
        else: 地震や強風などの自然災害による火災に限る。ふつうの失火は対象外
      - home_damaged = yes
      - home_damage in zenkai|kaitai|choki|daikibo|chukibo
    check[4]: その災害と市区町村に制度が適用されているかを、都道府県の公示で要確認。小さな災害では対象にならないことがある,概算は家を建てる・買う場合。補修や賃借では少なくなり、中規模半壊は加算支援金だけ,半壊や敷地の被害でやむを得ず解体した場合は、全部解体したときに全壊と同じ扱い,長期避難の認定期間中は、その地域を再建先にした加算支援金は申請できない
    amounts[3]{label,expr,unit,note,when,unless}:
      全壊・解体・長期避難で建設・購入,3000000 if household >= 2 else 2250000,円,基礎100万円＋加算200万円。1人世帯は4分の3,"",home_damage in daikibo|chukibo
      大規模半壊で建設・購入,2500000 if household >= 2 else 1875000,円,基礎50万円＋加算200万円。1人世帯は4分の3,"",home_damage in zenkai|kaitai|choki & home_damage = chukibo
      中規模半壊で建設・購入,1000000 if household >= 2 else 750000,円,加算支援金のみ100万円。1人世帯は4分の3,"",home_damage in zenkai|kaitai|choki & home_damage = daikibo
    deadline: 基礎支援金は災害発生日から13か月以内、加算支援金は37か月以内
    where: 被災当時に住んでいた市区町村
    docs[6]: 支給申請書,り災証明書,住民票の写し,預金通帳の写し,契約書などの写し（加算支援金）,解体証明書など（解体した場合）
    form:
      label: 支援金の支給概要と申請書（都道府県センター）
      url: "https://www.tkai.jp/reconstruction/support.html"
    sources[2]:
      - url: "https://www.tkai.jp/reconstruction/support.html"
        title: 支援金支給概要（公益財団法人 都道府県センター）
        as_of: ""
        checked: 2026-12-30
        quotes[3]: 基礎支援金：災害発生日から13ヶ月以内,加算支援金：災害発生日から37ヶ月以内,被災当時にお住まいの市区町村に申請してください。
      - url: "https://www.tkai.jp/reconstruction/overview.html"
        title: 事業概要（公益財団法人 都道府県センター）
        as_of: ""
        checked: 2026-12-30
        quotes[3]: 全壊世帯に100万円、大規模半壊世帯に50万円が支給され,単数世帯は各3/4相当の金額,都道府県からのお知らせ(公示)を参照してください。
    relations[1]{with,kind,note}:
      risai-shomei,first,先にり災証明書を取り、被害の程度を確かめる
    words[8]: 家が全壊,地震で家が壊れた,床上浸水,大雨の被害,家を建て直す,住めなくなった,避難生活,解体した
    tests[4]:
      - facts:
          ev_disaster: yes
          loss_cause: nature
          home_damaged: yes
          home_damage: zenkai
          household: 3
        truth: "true"
        amount: 3000000
      - facts:
          ev_disaster: yes
          loss_cause: nature
          home_damaged: yes
          home_damage: kaitai
          household: 1
        truth: "true"
        amount: 2250000
      - facts:
          ev_disaster: yes
          loss_cause: nature
          home_damaged: yes
          home_damage: ichibu
        truth: "false"
        amount: null
      - facts:
          ev_disaster: yes
          loss_cause: nature
          home_damaged: yes
        truth: unknown
        amount: null
  - id: jukyo-kakuho
    emoji: 🔑
    name: 住居確保給付金
    plain: 仕事を失うなどで払えない家賃を一定期間もらえる
    kind: money
    needs[4]:
      - ev_money = yes
      - rent_trouble = yes
      - any[2]: job_lost_2y = yes,income_drop = yes
      - savings <= 1000000
    check[4]: 収入が「基準額＋家賃額」より少ないこと。基準額と家賃の上限は自治体と世帯人数で違う,預貯金の上限は基準額の6倍（最大100万円）なので、100万円以下でも超えることがある,家賃の補助はハローワークなどでの求職活動が条件（自営業は経営改善の取組で可の場合あり）,家賃の安い家へ移る費用の補助もある。家計が改善すると認められることなどが条件で、敷金・前家賃などは対象外
    amounts: []
    deadline: 離職・廃業の人は2年以内。家賃を滞納する前に早めに相談。支給は原則3か月（最長9か月）
    where: 住んでいる地域の自立相談支援機関（市区町村など）
    docs[5]: 本人確認書類,離職・廃業や減収がわかる書類（離職票など）,収入がわかる書類,預貯金がわかる書類,住居確保給付金要転居証明書（転居費用の場合）
    form:
      label: 生活困窮者自立支援制度・相談窓口（厚生労働省）
      url: "https://www.mhlw.go.jp/stf/seisakunitsuite/bunya/0000059425.html"
    sources[2]:
      - url: "https://www.mhlw.go.jp/content/12600000/001436774.pdf"
        title: 住居確保給付金のご案内（厚生労働省）
        as_of: ""
        checked: 2026-12-30
        quotes[4]: 仕事を辞めてから／事業を廃止してから２年以内の方,支給期間は原則３か月です（最長９か月）。,その額が100万円を超える場合は100万円,お住いの地域の自立相談支援機関にお問い合わせください。
      - url: "https://www.mhlw.go.jp/content/001472178.pdf"
        title: 住居確保給付金の支給に係る事務の手引き（厚生労働省）
        as_of: ""
        checked: 2026-12-30
        quotes[1]: 離職票、解雇通知書、有期雇用契約の非更新通知
    relations: []
    words[8]: 家賃が払えない,家賃滞納,会社をやめた,クビになった,廃業,シフトが減った,追い出されそう,住むところがない
    tests[4]:
      - facts:
          ev_money: yes
          rent_trouble: yes
          job_lost_2y: yes
          savings: 300000
        truth: "true"
        amount: null
      - facts:
          ev_money: yes
          rent_trouble: yes
          job_lost_2y: no
          income_drop: yes
          savings: 300000
        truth: "true"
        amount: null
      - facts:
          ev_money: yes
          rent_trouble: yes
          job_lost_2y: yes
          savings: 2000000
        truth: "false"
        amount: null
      - facts:
          ev_money: yes
          rent_trouble: yes
          job_lost_2y: no
          savings: 300000
        truth: unknown
        amount: null
  - id: seikatsu-shikin
    emoji: 🤝
    name: 生活福祉資金貸付制度
    plain: 生活費などを低い利子か無利子で借りられる（返す）
    kind: service
    needs[4]:
      - ev_money = yes
      - any[3]: nontax = yes,ev_disability = yes,age >= 65
      - cant_borrow = yes
      - can_repay = yes
    check[4]: もらえるお金ではなく貸付け。審査があり、返す見込みも見られる,低所得世帯は住民税非課税程度が目安。障害者世帯は手帳などの交付を受けた人がいる世帯。65歳以上は同居の家族でもよい,総合支援資金は、自立相談支援機関などの支援を受けることや、他の公的給付・貸付けで生活費をまかなえないことなどが条件,医療・介護・学費・住宅の補修などは別の資金の種類と上限になる
    amounts[2]{label,expr,unit,note}:
      緊急小口資金の上限（借りる額）,"100000",円,無利子・保証人不要、10万円以内
      生活支援費の月の上限（借りる額）,200000 if household >= 2 else 150000,円,総合支援資金。原則3か月、最長12か月。保証人ありは無利子、なしは年1.5％
    deadline: 申請期限の記載は見当たらず。困ったら早めに相談
    where: 住んでいる市区町村の社会福祉協議会
    docs[5]: 借入申込書（窓口で交付）,健康保険証（資格がわかる書類）と住民票の写し,世帯の状況がわかる書類,連帯保証人の資力がわかる書類（いる場合）,自立に向けた計画書
    form:
      label: 生活福祉資金貸付制度（厚生労働省）
      url: "https://www.mhlw.go.jp/stf/seisakunitsuite/bunya/hukushi_kaigo/seikatsuhogo/seikatsu-fukushi-shikin1/index.html"
    sources[2]:
      - url: "https://www.mhlw.go.jp/stf/seisakunitsuite/bunya/hukushi_kaigo/seikatsuhogo/seikatsu-fukushi-shikin1/kashitsukejoken.html"
        title: 生活福祉資金貸付条件等一覧（厚生労働省）
        as_of: ""
        checked: 2026-12-30
        quotes[3]: （二人以上）月20万円以内,"貸付期間:原則3月（最長12月）",ただし、保証人なしでも貸付可
      - url: "https://www.gov-online.go.jp/article/201001/entry-7801.html"
        title: 生活にお困りで一時的に資金が必要なかたへ「生活福祉資金貸付制度」があります。（政府広報オンライン）
        as_of: 2025年6月9日
        checked: 2026-12-30
        quotes[4]: 必要な資金を他から借りることが困難な「低所得者世帯」,65歳以上の高齢者が属する「高齢者世帯」,連帯保証人がいない場合は年1.5％になります。,窓口は、市区町村の社会福祉協議会です。
    relations[1]{with,kind,note}:
      jukyo-kakuho,first,住まいがない人は、先に住居確保給付金の相談・申請をする
    words[7]: お金が足りない,生活費を借りたい,給料日まで足りない,失業して生活費がない,滞納,急にお金が要る,無利子で借りたい
    tests[3]:
      - facts:
          ev_money: yes
          nontax: yes
          cant_borrow: yes
          can_repay: yes
          household: 1
        truth: "true"
        amount: 100000
      - facts:
          ev_money: yes
          nontax: no
          ev_disability: no
          age: 70
          cant_borrow: yes
          can_repay: yes
          household: 2
        truth: "true"
        amount: 100000
      - facts:
          ev_money: yes
          nontax: no
          ev_disability: no
          age: 40
        truth: "false"
        amount: null
  - id: seikatsu-hogo
    emoji: 🫶
    name: 生活保護（相談・申請）
    plain: 生活費に困ったとき、足りない分を支えてもらえる
    kind: money
    needs[3]: ev_money = yes,living_short = yes,assets_left = no
    check[4]: 世帯の収入が、地域と世帯で決まる最低生活費より少ないかで判断。金額は福祉事務所で要確認,年金や手当などの給付、親族からの援助も収入として数える,持ち家がある人、住むところがない人、書類がそろわない人も申請できる。親族への相談は申請の条件ではない,車は原則処分だが、通勤や障害などの事情で認められる場合がある
    amounts: []
    deadline: 困ったらすぐ相談。申請から原則14日以内（最長30日）に決定の回答
    where: 住んでいる地域の福祉事務所（無い町村は町村役場でも可）
    docs[2]: 申請書（窓口）,通帳の写しや給与明細など（調査で求められることがある）
    form:
      label: 生活保護を申請したい方へ・福祉事務所一覧（厚生労働省）
      url: "https://www.mhlw.go.jp/stf/seisakunitsuite/bunya/hukushi_kaigo/seikatsuhogo/seikatsuhogopage.html"
    sources[3]:
      - url: "https://www.mhlw.go.jp/stf/seisakunitsuite/bunya/hukushi_kaigo/seikatsuhogo/seikatsuhogopage.html"
        title: 生活保護を申請したい方へ（厚生労働省）
        as_of: ""
        checked: 2026-12-30
        quotes[4]: 必要な書類が揃っていなくても申請はできます。,住むところがない人でも申請できます。,持ち家がある人でも申請できます。,相談先はお住まいの自治体の福祉事務所までご連絡ください。
      - url: "https://www.mhlw.go.jp/content/001768162.pdf"
        title: 生活保護制度に関するQ&A（厚生労働省）
        as_of: 令和8年10月1日現在（基準額の表）
        checked: 2026-12-30
        quotes[1]: 原則14日以内（調査に日時を要する特別な理由がある場合は最長30日）
      - url: "https://www.mhlw.go.jp/stf/seisakunitsuite/bunya/hukushi_kaigo/seikatsuhogo/seikatuhogo/index.html"
        title: 生活保護制度（厚生労働省）
        as_of: ""
        checked: 2026-12-30
        quotes[1]: 最低生活費から収入を差し引いた差額が保護費として支給されます。
    relations: []
    words[8]: お金がない,食べるものがない,生活できない,家賃が払えない,住むところがない,年金だけでは足りない,働けない,貯金が尽きた
    tests[3]:
      - facts:
          ev_money: yes
          living_short: yes
          assets_left: no
        truth: "true"
        amount: null
      - facts:
          ev_money: yes
          living_short: no
        truth: "false"
        amount: null
      - facts:
          ev_money: yes
          living_short: yes
        truth: unknown
        amount: null
  - id: hitorioya-kojo
    emoji: 👩‍👧
    name: ひとり親控除
    plain: ひとりで子どもを育てる人の税金が減る
    kind: tax
    needs[4]:
      - ev_child = yes
      - single_parent = yes
      - income <= 5000000
      - any[1]: taxed = yes
        else: 所得税が0円でも、住民税の控除を受けられることがある（市区町村で確認）
    check[3]: その年の12月31日の時点で、結婚しておらず、事実婚と同様の相手もいないこと,子の総所得金額等が令和8年分で62万円以下で、他の人の扶養に入っていないこと,令和9年分の所得税から、控除額が35万円から38万円に上がる
    amounts[1]{label,expr,unit,note}:
      所得から引ける額（所得控除）の目安,"350000",円,令和8年分は35万円（令和9年分以後は38万円）。戻る税金の額ではない
    deadline: 会社員は年末調整。間に合わなければ確定申告（令和8年分は令和9年2月16日〜3月15日。還付だけなら翌年1月1日から5年間）
    where: 勤務先（年末調整）または住所地の税務署
    online:
      label: 確定申告書等作成コーナー
      url: "https://www.keisan.nta.go.jp/kyoutu/ky/sm/top#bsctrl"
    docs[2]: 給与所得者の扶養控除等申告書（年末調整の場合）,確定申告書（申告の場合）
    form:
      label: 確定申告書の様式・手引き（国税庁）
      url: "https://www.nta.go.jp/taxes/shiraberu/shinkoku/syotoku/index.htm"
    sources[4]:
      - url: "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1171.htm"
        title: No.1171 ひとり親控除
        as_of: 令和8年4月1日現在法令等
        checked: 2026-12-30
        quotes[4]: その人と事実上婚姻関係と同様の事情にあると認められる一定の人がいないこと。,が500万円以下であること。,令和8年分から適用される金額は「62万円以下」です。,ひとり親控除は令和2年分の所得税から適用されます。
      - url: "https://www.nta.go.jp/users/gensen/2026kiso/pdf/0026005-024.pdf"
        title: 令和8年度税制改正（所得税の基礎控除の引上げ等関係）Q&A
        as_of: 令和8年5月
        checked: 2026-12-30
        quotes[2]: 38 万円（改正前：35 万円）に引き上げられました,令和９年分以後の所得税について適用されます
      - url: "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/2030.htm"
        title: No.2030 還付申告
        as_of: 令和8年4月1日現在法令等
        checked: 2026-12-30
        quotes[1]: その年の翌年1月1日から5年間提出することができます。
      - url: "https://www.nta.go.jp/taxes/shiraberu/shinkoku/tebiki/2026/pdf/060.pdf"
        title: 令和8年分 所得税及び復興特別所得税の確定申告の手引き
        as_of: 令和8年分
        checked: 2026-12-30
        quotes[2]: 令和９年２月16日（火）から同年３月15日（月）まで,以前でも提出することができます。
    relations: []
    words[7]: 離婚した,シングルマザー,シングルファザー,ひとりで子育て,未婚で出産,母子家庭,父子家庭
    tests[3]:
      - facts:
          ev_child: yes
          single_parent: yes
          income: 3000000
          taxed: yes
        truth: "true"
        amount: 350000
      - facts:
          ev_child: yes
          single_parent: yes
          income: 6000000
          taxed: yes
        truth: "false"
        amount: null
      - facts:
          ev_child: yes
          single_parent: yes
          taxed: yes
        truth: unknown
        amount: 350000
  - id: fuyo-kojo
    emoji: 👵
    name: 扶養控除・特定親族特別控除（離れて暮らす親や学生の子など）
    plain: 仕送りなどで家族を養う人の税金が減る
    kind: tax
    needs[7]:
      - ev_support = yes
      - support_money = yes
      - support_age >= 16
      - support_income <= 1230000
      - any[2]: support_income <= 620000,support_age >= 19
      - any[2]: support_income <= 620000,support_age < 23
      - any[1]: taxed = yes
        else: 所得税が0円でも、住民税の控除を受けられることがある（市区町村で確認）
    check[5]: 配偶者以外の親族（6親等内の血族・3親等内の姻族）が対象。兄弟で親に仕送りしていても使えるのは1人だけ,他の人の扶養に入っている、事業専従者として給与を受けている場合は対象外,海外に住む家族は年齢などの条件と、親族関係書類・送金関係書類が要る,70歳以上の親と同居なら58万円（概算は別居の額）。老人ホーム入所は同居にあたらない,19〜22歳は所得62万円を超えても、123万円以下（給与だけなら年収197万円以下）なら特定親族特別控除（63万〜3万円）
    amounts[2]{label,expr,unit,note,when,unless}:
      所得から引ける額（1人分・別居）の目安,0 if support_age < 16 else (480000 if support_age >= 70 else (380000 if support_age >= 23 else (630000 if support_age >= 19 else 380000))),円,70歳以上の別居48万円、19〜22歳63万円、ほか38万円。戻る税金の額ではない,"",support_income > 620000
      所得から引ける額（19〜22歳・所得62万円超）の目安,"630000",円,特定親族特別控除。所得85万円以下は63万円、85万円を超えると3万円まで段階的に下がる,support_income > 620000 & support_income <= 850000,""
    deadline: 会社員は年末調整。忘れた年も還付なら翌年1月1日から5年間申告できる（令和8年分の申告は令和9年2月16日〜3月15日）
    where: 勤務先（年末調整）または住所地の税務署
    online:
      label: 確定申告書等作成コーナー
      url: "https://www.keisan.nta.go.jp/kyoutu/ky/sm/top#bsctrl"
    docs[3]: 給与所得者の扶養控除等申告書（年末調整の場合）,確定申告書（申告の場合）,振込票や現金書留の控え（仕送りの確認用）
    form:
      label: 確定申告書の様式・手引き（国税庁）
      url: "https://www.nta.go.jp/taxes/shiraberu/shinkoku/syotoku/index.htm"
    sources[5]:
      - url: "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1180.htm"
        title: No.1180 扶養控除
        as_of: 令和8年4月1日現在法令等
        checked: 2026-12-30
        quotes[4]: その年12月31日現在の年齢が16歳以上の人をいいます。,納税者と生計を一にしていること。,令和8年分から適用される金額は「62万円以下」です。,その老人ホームが居所となり、同居しているとはいえません。
      - url: "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1180_qa.htm"
        title: No.1180 扶養控除 Q&A
        as_of: 令和8年4月1日現在法令等
        checked: 2026-12-30
        quotes[3]: 常に生活費、療養費等の送金が行われているなど「生計を一」にしていること,その年の給与収入が136万円以下であれば,兄弟のうち、だれか1人だけが扶養控除の対象とすることができます。
      - url: "https://www.nta.go.jp/taxes/shiraberu/taxanswer/yogo/senmon.htm"
        title: 専門用語集（国税庁）
        as_of: ""
        checked: 2026-12-30
        quotes[2]: その年12月31日現在の年齢が19歳以上23歳未満の方,その年12月31日現在の年齢が70歳以上の方
      - url: "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/2030.htm"
        title: No.2030 還付申告
        as_of: 令和8年4月1日現在法令等
        checked: 2026-12-30
        quotes[1]: その年の翌年1月1日から5年間提出することができます。
      - url: "https://www.nta.go.jp/taxes/shiraberu/shinkoku/tebiki/2026/pdf/060.pdf"
        title: 令和8年分 所得税及び復興特別所得税の確定申告の手引き
        as_of: 令和8年分
        checked: 2026-12-30
        quotes[2]: 令和９年２月16日（火）から同年３月15日（月）まで,以前でも提出することができます。
    relations: []
    words[8]: 親に仕送り,実家の親,離れて暮らす母,年金だけの親,子どもに仕送り,下宿の学生,親の生活費,扶養に入れる
    tests[5]:
      - facts:
          ev_support: yes
          support_money: yes
          support_age: 78
          support_income: 0
          taxed: yes
        truth: "true"
        amount: 480000
      - facts:
          ev_support: yes
          support_money: yes
          support_age: 20
          support_income: 560000
          taxed: yes
        truth: "true"
        amount: 630000
      - facts:
          ev_support: yes
          support_money: yes
          support_age: 65
          support_income: 900000
          taxed: yes
        truth: "false"
        amount: null
      - facts:
          ev_support: yes
          support_money: yes
          support_age: 66
          taxed: yes
        truth: unknown
        amount: 380000
      - facts:
          ev_support: yes
          support_money: yes
          support_age: 20
          support_income: 800000
          taxed: yes
        truth: "true"
        amount: null
  - id: tenkyo
    emoji: 🚚
    name: 転出届・転入届・転居届
    plain: 引っ越したら住民票を移す（14日以内）
    kind: duty
    needs[3]: ev_move = yes,address_change = yes,move_filed = no
    check[4]: 転入届と転居届はオンラインでは出せず、新しい市区町村の窓口へ行く。引っ越し前に先に出すこともできない,オンラインの転出届はマイナンバーカード（またはスマホ用電子証明書）が要り、国外への転出には使えない,国民健康保険・国民年金・介護保険などは別の手続が要る場合がある,転出届がオンラインで受理されると、引っ越す日に署名用電子証明書が失効する。e-Taxなどを使う予定なら順番に注意
    amounts: []
    deadline: 転出届は引っ越し前。転入届・転居届は住み始めた日から14日以内（正当な理由なく届け出ないと5万円以下の過料のことがある）
    where: 転出届は今までの市区町村、転入届・転居届は新しい住所の市区町村
    online:
      label: 引越し手続オンラインサービス（デジタル庁）
      url: "https://www.digital.go.jp/policies/moving_onestop_service"
    docs[3]: 転出証明書（カードでオンライン・特例転入をしない場合）,引っ越す人のマイナンバーカード,本人確認書類（市区町村で要確認）
    form:
      label: 住所の異動届について（総務省）
      url: "https://www.soumu.go.jp/menu_kyotsuu/important/topics081127.html"
    sources[2]:
      - url: "https://www.soumu.go.jp/menu_kyotsuu/important/topics081127.html"
        title: 住所の異動届は正しく行われていますか？（総務省）
        as_of: ""
        checked: 2026-12-30
        quotes[3]: 転入した日から14日以内に,転居した日から14日以内に,5万円以下の過料に処されることがあります。
      - url: "https://www.digital.go.jp/policies/moving_onestop_service/faq-01"
        title: よくある質問：マイナポータルを通じたオンラインによる転出届・来庁予定の連絡（転入予約）について（デジタル庁）
        as_of: 2026年9月18日
        checked: 2026-12-30
        quotes[4]: 転入日から14日以内に転入予定市区町村への転入届の提出が必要です。,転入届、転居届についてオンラインで提出することはできません。,引越しを行う前に提出を行ってください。,国外への転出は本サービスの対象外となります。
    relations: []
    words[8]: 引っ越し,住所が変わった,住民票を移す,転勤,一人暮らしを始める,同棲,実家に戻る,結婚して新居へ
    tests[3]:
      - facts:
          ev_move: yes
          address_change: yes
          move_filed: no
        truth: "true"
        amount: null
      - facts:
          ev_move: yes
          address_change: no
        truth: "false"
        amount: null
      - facts:
          ev_move: yes
          address_change: yes
        truth: unknown
        amount: null
```
