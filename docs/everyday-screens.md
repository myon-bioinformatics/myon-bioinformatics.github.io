# 📱 市井の画面の見本集（絵 130 枚と動く版 118 枚）

世の中でよく見る画面を、`ui-mock` の絵で 130 枚並べました。部品が本物で動かせる画面（118 枚）は、絵の次のカードに `blocks` の動く版を置いています。タブ・絞り込み・スイッチ・折りたたみ・チェックリスト・ダイアログは実際に押せ、席・品・枚数を選ぶと数と合計が変わります（`tally`）。名前・店・数値はすべて架空です。

カードは横に送れます。各カードの次の ✍ が、その書き方（TOON）です。絵の部品と本物の部品の対応は、📗 書き方の手引きの `blocks` の「絵と本物」の表にあります。

## 🛒 買い物・支払い

::::details 20 画面（動く版 19）
:::samples 🛒 買い物・支払い（39）
```toon
ui-mock:
  title: フードデリバリーの注文
  chrome: phone
  theme: light
  parts[9]:
    - kind: statusbar
      time: "12:04"
      icons[3]: 📶,🛜,🔋
    - kind: appbar
      leading: ‹
      title: こもれび食堂
      actions[2]: 🔍,♡
    - kind: stats
      items[3]{label,value}:
        お届け,25分
        配達料,¥150
        評価,★4.6
    - kind: chip
      text: 🍱 定食
    - kind: chip
      text: 🍜 めん
    - kind: chip
      text: 🥗 サラダ
    - kind: rows
      items[4]{text,icon,note}:
        からあげ定食,🍗,¥880
        さばの塩焼き定食,🐟,¥920
        野菜たっぷりうどん,🍜,¥760
        豆腐サラダ,🥗,¥540
    - kind: toast
      icon: 🛵
      tone: info
      text: あと ¥320 で配達料が無料
    - kind: buttons
      items[1]{label,tone,mark}:
        🛒 2点 ¥1640 を注文へ,accent,cursor
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 🛵 フードデリバリーの注文
    blocks[3]:
      - type: stats
        items[3]:
          - [2]: お届け,25分
          - [2]: 配達料,¥150
          - [2]: 評価,★4.6
      - type: tally
        label: 🛒 こもれび食堂のメニュー
        unit: 円
        note: 数を変えると点数と合計が変わります。注文は送られません
        items[7]{icon,text,note,value,most,count}:
          🍗,からあげ定食,🍱 定食,880,9,1
          🐟,さばの塩焼き定食,🍱 定食,920,9,
          🍜,野菜たっぷりうどん,🍜 めん,760,9,1
          🍝,きのこの和風パスタ,🍜 めん,840,9,
          🥗,豆腐サラダ,🥗 サラダ,540,9,
          🥬,季節の温野菜,🥗 サラダ,480,9,
          🛵,配達料,"1,960円以上で無料",150,1,1
      - type: notice
        tone: info
        title: 🛵 配達料
        text: "料理の合計が 1,960円をこえたら、配達料の行を 0 にしてください。"
```

---

```toon
ui-mock:
  title: 卓上タブレットのセルフオーダー
  chrome: window
  window_title: テーブル 12 ・ 2名さま
  theme: dark
  parts[7]:
    - kind: tabs
      selected: 2
      items[5]: おすすめ,にぎり,一品,ドリンク,デザート
    - kind: gallery
      columns: 4
      items[8]{title,note,art,tone}:
        まぐろ,¥180,🍣,accent
        サーモン,¥160,🍣,neutral
        えび,¥140,🦐,neutral
        たまご,¥120,🍳,neutral
        いか,¥140,🦑,neutral
        ほたて,¥220,🐚,neutral
        いくら,¥260,🟠,neutral
        かっぱ巻,¥120,🥒,neutral
    - kind: divider
      text: まぐろ を選択中
    - kind: buttons
      items[3]{label,tone,mark}:
        －,neutral,
        2 皿,neutral,
        ＋,accent,cursor
    - kind: toggle
      text: わさび抜き
      on: false
    - kind: pairs
      items[3]{label,value,look}:
        注文済み,8皿,
        残り時間,62分,muted
        ここまでのお会計,"¥1,480",total
    - kind: buttons
      items[3]{label,tone,mark}:
        🔔 店員を呼ぶ,warning,
        📋 注文履歴,neutral,
        ✅ 注文する,success,
```

---

```toon
blocks[1]:
  - type: screen
    chrome: window
    title: 🍣 卓上タブレットのセルフオーダー
    blocks[3]:
      - type: tally
        label: 🍣 テーブル 12 のご注文
        unit: 円
        look: cells
        columns: 4
        note: 皿を押すと選んだ数と合計が変わります。薄い皿は売り切れ。注文は送られません
        items[12]{icon,text,value,count,off}:
          🍣,まぐろ 180,180,1,
          🍣,サーモン 160,160,,
          🦐,えび 140,140,,
          🍳,たまご 120,120,,
          🦑,いか 140,140,,
          🐚,ほたて 220,220,,true
          🥒,かっぱ巻 120,120,,
          🥣,茶わん蒸し 240,240,,
          🍟,ポテト 280,280,,
          🥤,りんごジュース 200,200,,
          🍮,プリン 240,240,,
          🍨,バニラアイス 200,200,,
      - type: switch
        label: 🌿 わさび抜き
        blocks[1]{type,text}:
          text,すべてのにぎりを わさび抜き で作ります。
        off[1]{type,text,muted}:
          text,わさび入りで作ります。,true
      - type: dialog
        label: 🔔 店員を呼ぶ
        title: 店員を呼びました
        note: まもなくテーブル 12 へ伺います。そのままお待ちください。
```

---

```toon
ui-mock:
  title: フリマの出品フォーム
  chrome: phone
  theme: light
  parts[9]:
    - kind: appbar
      leading: ✕
      title: 出品する
      actions[1]: 💾
    - kind: gallery
      columns: 4
      items[4]{title,note,art,tone}:
        1枚目,表紙,📷,accent
        2枚目,,🖼,neutral
        3枚目,,🖼,neutral
        追加,あと7枚,＋,neutral
    - kind: field
      label: 商品名
      text: 木のスツール（ナチュラル）
      note: 13 / 40 文字
    - kind: select
      text: 状態と発送
      items[3]: 目立った傷なし,送料込み,2〜3日で発送
    - kind: field
      label: 価格
      text: ¥200
      note: ¥300 以上で入力してください
      invalid: true
    - kind: pairs
      items[3]{label,value,look}:
        価格（¥300 のとき）,¥300,
        販売手数料 10%,－¥30,muted
        販売利益,¥270,total
    - kind: toggle
      text: 値下げの相談を受ける
      on: true
    - kind: checklist
      items[2]{text,checked}:
        禁止されている品ではない,true
        写真は自分で撮った,false
    - kind: buttons
      items[2]{label,tone,mark}:
        下書き,neutral,
        出品する,danger,cursor
```

---

```toon
ui-mock:
  title: オークションの入札
  chrome: browser
  window_title: auction.example.com/item/0042
  theme: light
  parts[9]:
    - kind: breadcrumb
      items[3]: カメラ,フィルムカメラ,二眼レフ（動作品）
    - kind: text
      text: "¥12,500"
      look: display
    - kind: stats
      items[3]{label,value}:
        入札,14件
        残り,2時間08分
        ウォッチ,37人
    - kind: image
      lines[2]:
        - [6]: 0,60,0,0,160,0
        - [16]: 0,8,35,8,35,22,75,22,75,36,115,36,115,52,160,52
      dots[1]:
        - [3]: 160,52,3
      labels[4]{x,y,text}:
        16,16,"¥3,000"
        134,60,"¥12,500"
        14,-8,12/21
        150,-8,いま
      text: 価格の動き（7日間）
    - kind: cells
      look: keys
      rows[1]:
        - [3]: "¥13,000","¥13,500","¥14,000"
      chosen[1]: "¥13,000"
    - kind: toggle
      text: 上限まで自動で入札する
      on: true
    - kind: buttons
      items[2]{label,tone,mark}:
        ♡ ウォッチ,neutral,
        🔨 入札する,accent,cursor
    - kind: table
      rows[4]:
        - [3]: 入札者,金額,時刻
        - [3]: a***3,"¥12,500","20:41"
        - [3]: k***7,"¥12,000","20:15"
        - [3]: a***3,"¥11,500","19:58"
    - kind: toast
      icon: ⏰
      tone: warning
      text: ¥500 きざみ。終了5分前の入札で5分延長されます
```

---

```toon
blocks[1]:
  - type: screen
    chrome: browser
    title: 🔨 オークションの入札
    blocks[5]:
      - type: breadcrumb
        items[3]{label,href}:
          カメラ,"#"
          フィルムカメラ,"#"
          二眼レフ（動作品）,""
      - type: stats
        items[4]:
          - [2]: 現在の価格,"¥12,500"
          - [2]: 入札,14件
          - [2]: 残り,2時間08分
          - [2]: ウォッチ,37人
      - type: notice
        tone: warn
        title: ⏰ 自動延長
        text: 終了5分前に入札があると、終了が5分延びます。
      - type: tabs
        tabs[3]:
          - label: 🧾 入札の履歴
            blocks[1]:
              - type: table
                caption: 新しい順
                headers[3]: 入札者,金額,時刻
                rows[3]:
                  - [3]: a***3,"¥12,500","20:41"
                  - [3]: k***7,"¥12,000","20:15"
                  - [3]: a***3,"¥11,500","19:58"
          - label: 📦 商品の説明
            blocks[1]:
              - type: kv
                rows[3]:
                  - [2]: 状態,動作を確認済み
                  - [2]: 付属品,革ケース・ストラップ
                  - [2]: 発送,落札者負担（60サイズ）
          - label: ❓ 入札のきまり
            blocks[1]:
              - type: accordion
                one: true
                items[3]{text,note,open}:
                  入札のきざみは？,¥500 ごとです。現在の価格より ¥500 以上高い額で入札できます。,true
                  自動入札とは？,上限額を決めておくと、ほかの入札に合わせて最小の額で入札し直します。,
                  取り消せますか？,入札の取り消しはできません。金額を確かめてから入札してください。,
      - type: dialog
        label: 🔨 ¥13,000 で入札する
        title: 入札の確認
        note: ¥13,000 で入札します。入札の取り消しはできません。
```

---

```toon
ui-mock:
  title: クーポン一覧
  chrome: phone
  theme: light
  parts[8]:
    - kind: appbar
      leading: ‹
      title: クーポン
      actions[1]: ⓘ
    - kind: segments
      selected: 1
      items[3]: 使える 3,使用済み,期限切れ
    - kind: card
      title: 🎫 全品 10% OFF
      text: "2,000円以上のお買い物で"
      note: 12/31 まで
      action: 使う
      tone: accent
    - kind: card
      title: 🥤 ドリンク1杯 無料
      text: パンを2点以上お買い上げで
      note: あと2日
      action: 使う
      tone: warning
    - kind: card
      title: 🚚 送料無料
      text: オンライン注文のみ
      note: 1/15 まで
      action: 使う
      tone: info
    - kind: divider
      text: ✂ ─ ─ レジで見せる ─ ─ ✂
    - kind: barcode
      text: 見本 0000 1234 5678
    - kind: progress
      text: 画面を閉じるまで 0:42
      value: 70
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 🎫 クーポン一覧
    blocks[1]:
      - type: tabs
        look: segments
        tabs[3]:
          - label: 使える 3
            blocks[3]:
              - type: card
                title: 🎫 全品 10% OFF
                text: "2,000円以上のお買い物で使えます。"
                note: 12/31 まで
              - type: card
                title: 🥤 ドリンク1杯 無料
                text: パンを2点以上お買い上げで使えます。
                note: あと2日
              - type: card
                title: 🚚 送料無料
                text: オンライン注文のみ。
                note: 1/15 まで
          - label: 使用済み
            blocks[1]:
              - type: list
                items[2]{icon,text,note}:
                  ✓,ポイント2倍,12/20 に使用
                  ✓,初回 300円引き,12/02 に使用
          - label: 期限切れ
            blocks[1]:
              - type: text
                text: 期限切れのクーポンはありません。
                muted: true
```

---

```toon
ui-mock:
  title: ポイントカード
  chrome: phone
  theme: dark
  parts[9]:
    - kind: appbar
      leading: ☰
      title: つばめベーカリー
      avatar: 🐦
      actions[1]: 🔔
    - kind: cells
      rows[2]:
        - [5]: 印,印,印,印,印
        - [5]: 印,印,8,9,10 🎁パン
      tones[2]{cell,tone}:
        印,danger
        10 🎁パン,warning
    - kind: text
      text: スタンプ 7 / 10 ・ 会員 No. 0000-0000-0042
      look: muted
    - kind: progress
      text: あと3個でパン1個プレゼント
      value: 70
    - kind: stats
      items[3]{label,value}:
        ポイント,"1,280"
        ランク,シルバー
        有効期限,3/31
    - kind: rows
      items[3]{text,icon,note}:
        お買い物 ¥860,＋,8pt
        スタンプ 1個,●,12/27
        クーポンと交換,－,300pt
    - kind: toast
      icon: 🎂
      tone: success
      text: お誕生月はポイント3倍
    - kind: buttons
      items[2]{label,tone,mark}:
        🎁 交換する,neutral,
        ▦ カードを見せる,accent,cursor
    - kind: nav
      selected: 2
      items[4]{label,icon}:
        ホーム,⌂
        カード,💳
        クーポン,🎫
        店舗,📍
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 💳 ポイントカード
    blocks[5]:
      - type: progress
        shape: waffle
        label: スタンプ
        value: 7
        maximum: 10
      - type: notice
        tone: info
        title: 🎁 あと3個
        text: スタンプが10個たまると、パンを1個プレゼントします。
      - type: stats
        items[3]:
          - [2]: ポイント,"1,280"
          - [2]: ランク,シルバー
          - [2]: 有効期限,3/31
      - type: list
        items[3]{icon,text,note}:
          ＋,お買い物 ¥860,8pt
          ●,スタンプ 1個,12/27
          －,クーポンと交換,300pt
      - type: accordion
        items[2]{text,note,open}:
          ポイントの有効期限は？,最後のお買い物から1年です。,
          ランクはいつ変わる？,毎月1日に、前の6か月のお買い物額で決まります。,
```

---

```toon
ui-mock:
  title: QRコード決済
  chrome: phone
  theme: light
  parts[8]:
    - kind: statusbar
      time: "18:32"
      icons[3]: 📶,🛜,🔋
    - kind: segments
      selected: 1
      items[2]: 見せて払う,読み取って払う
    - kind: barcode
      text: 見本 0000 0000 0000 0042
    - kind: barcode
      look: qr
      text: レジで見せる（見本）
    - kind: progress
      text: コードの更新まで 0:48
      value: 80
    - kind: stats
      items[2]{label,value}:
        残高,"¥3,420"
        今月のポイント,128pt
    - kind: buttons
      items[3]{label,tone,mark}:
        ＋ チャージ,accent,
        ⇄ 送る,neutral,
        🧾 履歴,neutral,
    - kind: toast
      icon: ☀
      tone: neutral
      text: 画面を明るくしています
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 📱 QRコード決済
    blocks[3]:
      - type: stats
        items[2]:
          - [2]: 残高,"¥3,420"
          - [2]: 今月のポイント,128pt
      - type: tabs
        look: segments
        tabs[2]:
          - label: 見せて払う
            blocks[1]:
              - type: notice
                tone: info
                title: ▦ コードは絵だけ
                text: 本物の支払いと間違われないよう、コードはここに出しません。レジでは 48秒ごとに新しくなります。
          - label: 読み取って払う
            blocks[1]{type,text}:
              text,お店のコードをカメラで読み取り、金額を入れて店員に見せます。
      - type: tally
        label: ＋ チャージする額
        unit: 円
        look: cells
        columns: 4
        note: 押した額を足します。お金は動きません
        items[4]{icon,text,value,count}:
          💴,"1,000",1000,
          💴,"3,000",3000,1
          💴,"5,000",5000,
          💴,"10,000",10000,
```

---

```toon
ui-mock:
  title: カートの中身
  chrome: browser
  window_title: shop.example.com/cart
  theme: light
  parts[8]:
    - kind: stepper
      selected: 1
      items[4]: カート,お届け先,お支払い,完了
    - kind: table
      rows[4]:
        - [4]: 商品,数量,単価,小計
        - [4]: 🧦 ウールの靴下,－ 2 ＋,¥980,"¥1,960"
        - [4]: ☕ マグカップ 白,－ 1 ＋,"¥1,400","¥1,400"
        - [4]: 🕯 キャンドル,－ 1 ＋,¥860,¥860
    - kind: field
      label: クーポンコード
      text: FUYU300
      note: 300円引きを適用しました
    - kind: toggle
      text: ギフト包装（＋¥200）
      on: false
    - kind: pairs
      items[4]{label,value,look}:
        小計,"¥4,220",
        クーポン FUYU300,－¥300,
        送料,¥0,muted
        合計（税込）,"¥3,920",total
    - kind: toast
      icon: 🚚
      tone: success
      text: 送料無料の対象です
    - kind: chip
      text: ♡ あとで買う 1点
    - kind: buttons
      items[2]{label,tone,mark}:
        買い物を続ける,neutral,
        レジへ進む,accent,cursor
```

---

```toon
blocks[1]:
  - type: screen
    chrome: browser
    title: 🛒 カートの中身
    blocks[5]:
      - type: stepper
        label: ご注文の流れ
        current: 1
        steps[4]{label,note}:
          カート,中身を確かめる
          お届け先,住所と日時
          お支払い,方法を選ぶ
          完了,注文を確定
      - type: tally
        label: 🛒 カートの商品
        unit: 円
        note: 数を変えると点数と合計（税込）が変わります。送料は 3500円以上で 0円。注文は送られません
        items[5]{icon,text,note,value,most,count}:
          🧦,ウールの靴下,1足 980円,980,9,2
          ☕,マグカップ 白,"1個 1,400円",1400,9,1
          🕯,キャンドル,1個 860円,860,9,1
          🎁,ギフト包装,まとめて1つ,200,1,
          🎫,クーポン FUYU300,300円引き,-300,1,1
      - type: notice
        tone: info
        title: 🚚 送料無料
        text: "¥3,500 以上のご注文は送料がかかりません。"
      - type: checklist
        title: レジへ進む前に
        items[3]{text,checked,note}:
          数量を確かめた,true,
          クーポンを入れた,true,FUYU300
          お届け先を確かめた,,次の画面で変えられます
      - type: links
        look: buttons
        items[2]{label,href}:
          ← 買い物を続ける,"#"
          レジへ進む →,"#"
```

---

```toon
ui-mock:
  title: 支払い方法の選択
  chrome: phone
  theme: light
  parts[8]:
    - kind: appbar
      leading: ‹
      title: お支払い
    - kind: stepper
      selected: 3
      items[4]: カート,お届け先,お支払い,完了
    - kind: radio
      selected: 1
      items[5]: 💳 クレジットカード,▦ コード決済,🏪 コンビニ払い,📦 代金引換,🏦 銀行振込
    - kind: card
      title: 💳 •••• •••• •••• 0000
      text: 有効期限 00/00 ・ 名義 YAMADA
      note: 登録済み
      action: 変更
      tone: info
    - kind: select
      text: お支払い回数
      items[1]: 1回払い
    - kind: toggle
      text: "ポイントを使う（1,280pt）"
      on: false
    - kind: pairs
      items[3]{label,value,look}:
        商品と送料,"¥3,920",
        手数料,¥0,muted
        お支払い額,"¥3,920",total
    - kind: buttons
      items[1]{label,tone,mark}:
        🔒 注文を確定する,accent,cursor
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 💳 支払い方法の選択
    blocks[4]:
      - type: stepper
        label: ご注文の流れ
        current: 3
        steps[4]{label,note}:
          カート,
          お届け先,
          お支払い,方法を選ぶ
          完了,
      - type: tabs
        look: select
        tabs[5]:
          - label: 💳 クレジットカード
            blocks[1]:
              - type: kv
                rows[3]:
                  - [2]: カード,•••• 0000（登録済み）
                  - [2]: 手数料,¥0
                  - [2]: お支払い額,"¥3,920"
          - label: ▦ コード決済
            blocks[1]:
              - type: kv
                rows[3]:
                  - [2]: 手続き,確定のあとアプリが開きます
                  - [2]: 手数料,¥0
                  - [2]: お支払い額,"¥3,920"
          - label: 🏪 コンビニ払い
            blocks[1]:
              - type: kv
                rows[3]:
                  - [2]: 期限,ご注文から3日以内
                  - [2]: 手数料,¥220
                  - [2]: お支払い額,"¥4,140"
          - label: 📦 代金引換
            blocks[1]:
              - type: kv
                rows[3]:
                  - [2]: 手続き,受け取りのときに配達員へ
                  - [2]: 手数料,¥330
                  - [2]: お支払い額,"¥4,250"
          - label: 🏦 銀行振込
            blocks[1]:
              - type: kv
                rows[3]:
                  - [2]: 期限,ご注文から7日以内
                  - [2]: 手数料,お客さま負担
                  - [2]: お支払い額,"¥3,920"
      - type: switch
        label: "🪙 ポイントを使う（1,280pt）"
        blocks[1]{type,text}:
          text,"1,280pt を使い、お支払い額から ¥1,280 を引きます。"
        off[1]{type,text,muted}:
          text,ポイントは使いません。,true
      - type: dialog
        label: 🔒 注文を確定する
        title: 注文の確認
        note: 選んだ方法で注文を確定します。確定のあとは、注文履歴から変更できます。
```

---

```toon
ui-mock:
  title: 注文の配送状況
  chrome: phone
  theme: light
  parts[8]:
    - kind: appbar
      leading: ‹
      title: 配送状況
      actions[1]: ↻
    - kind: card
      title: 🚚 配達中
      text: "本日 14:00〜16:00 にお届け"
      note: 伝票 0000-0000-0042
      tone: success
    - kind: stepper
      selected: 3
      items[4]: 受付,発送,配達中,お届け
    - kind: timeline
      items[5]{time,text,note,state}:
        "12/27 15:30",荷物を受付,,done
        "12/27 21:05",中継センターを通過,,done
        "12/28 06:40",営業所に到着,みなと営業所,done
        "12/28 09:12",配達に出発,あと3件でお伺いします,now
        "14:00〜16:00",お届けの予定,,todo
    - kind: image
      art: 🗺
      text: 配達員はあと3件でお伺いします
    - kind: select
      text: 受け取り方法
      items[1]: 玄関前に置く
    - kind: buttons
      items[2]{label,tone,mark}:
        📅 日時を変える,neutral,
        📦 置き配にする,accent,
    - kind: toast
      icon: 🔔
      tone: info
      text: 到着の10分前にお知らせします
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 🚚 注文の配送状況
    blocks[5]:
      - type: notice
        tone: info
        title: 🚚 配達中
        text: "本日 14:00〜16:00 にお届けします。伝票 0000-0000-0042"
      - type: stepper
        label: お届けまで
        current: 3
        steps[4]{label,note}:
          受付,"12/27 15:30"
          発送,"12/27 21:05"
          配達中,"12/28 09:12"
          お届け,"14:00〜16:00"
      - type: progress
        label: 配達員の残り件数
        value: 9
        maximum: 12
      - type: stepper
        look: timeline
        label: 荷物の動き
        current: 4
        steps[5]{time,label,note}:
          "12/27 15:30",📦 荷物を受付,
          "12/27 21:05",🔀 中継センターを通過,
          "12/28 06:40",🏢 営業所に到着,みなと営業所
          "12/28 09:12",🚚 配達に出発,あと3件でお伺いします
          "14:00〜16:00",🏠 お届けの予定,
      - type: tabs
        look: select
        tabs[3]:
          - label: 🚪 玄関前に置く
            blocks[1]{type,text}:
              text,玄関の前に置き、写真でお知らせします。
          - label: 🤝 手渡しで受け取る
            blocks[1]{type,text}:
              text,ご不在のときは不在票を入れます。
          - label: 📮 宅配ボックス
            blocks[1]{type,text}:
              text,ボックスの番号を通知でお伝えします。
```

---

```toon
ui-mock:
  title: 返品の手続き
  chrome: browser
  window_title: shop.example.com/returns/new
  theme: light
  parts[8]:
    - kind: breadcrumb
      items[3]: 注文履歴,注文 #0042,返品
    - kind: stepper
      selected: 2
      items[4]: 商品を選ぶ,理由,返送方法,確認
    - kind: card
      title: 👟 スニーカー 26.0cm
      text: 12/20 お届け ・ ¥6,800
      note: 返品期限 1/19
      tone: neutral
    - kind: radio
      selected: 2
      items[4]: 傷や汚れがあった,サイズが合わない,注文と違う商品,気が変わった
    - kind: field
      label: くわしく（任意）
      text: 少し小さく感じました
    - kind: checklist
      items[3]{text,checked}:
        未使用で、タグが付いている,true
        元の箱に入れられる,true
        付属品がそろっている,false
    - kind: select
      text: 返金の方法
      items[1]: 元の支払い方法へ
    - kind: buttons
      items[2]{label,tone,mark}:
        戻る,neutral,
        返送方法へ,accent,cursor
```

---

```toon
blocks[1]:
  - type: screen
    chrome: browser
    title: ↩️ 返品の手続き
    blocks[6]:
      - type: breadcrumb
        items[3]{label,href}:
          注文履歴,"#"
          "注文 #0042","#"
          返品,""
      - type: stepper
        label: 返品の流れ
        current: 2
        steps[4]{label,note}:
          商品を選ぶ,👟 スニーカー 26.0cm
          理由,1つ選ぶ
          返送方法,集荷か持ち込み
          確認,返金は約7日後
      - type: tabs
        look: select
        tabs[4]:
          - label: サイズが合わない
            blocks[1]{type,text}:
              text,サイズ交換もできます。送料はかかりません。
          - label: 傷や汚れがあった
            blocks[1]{type,text}:
              text,送料は当店が負担します。写真を添えると早く進みます。
          - label: 注文と違う商品
            blocks[1]{type,text}:
              text,送料は当店が負担します。正しい商品をすぐにお送りします。
          - label: 気が変わった
            blocks[1]{type,text}:
              text,返送の送料 ¥600 はお客さまのご負担です。
      - type: checklist
        title: 返品できる条件
        items[3]{text,checked,note}:
          未使用で、タグが付いている,true,
          元の箱に入れられる,true,
          付属品がそろっている,,替えのひも・中敷き
      - type: accordion
        one: true
        items[3]{text,note,open}:
          返金はいつ？,商品が届いてから約7日で、元の支払い方法へ返金します。,true
          返送の方法は？,自宅への集荷か、お近くの受付店への持ち込みを選べます。,
          期限は？,お届けから30日以内（この注文は 1/19 まで）です。,
      - type: pager
        prev: 商品を選ぶ
        prev_href: "#"
        next: 返送方法
        next_href: "#"
```

---

```toon
ui-mock:
  title: レビュー投稿
  chrome: dialog
  window_title: レビューを書く
  theme: light
  parts[9]:
    - kind: image
      art: ☕
      text: マグカップ 白
    - kind: rating
      value: 4
      text: よい
    - kind: chip
      text: 👍 使いやすい
    - kind: chip
      text: 🎨 色がきれい
    - kind: chip
      text: 📦 梱包がていねい
    - kind: field
      label: 感想
      text: 手になじむ形で、毎朝使っています。
      note: 17 / 500 文字
    - kind: gallery
      columns: 4
      items[2]{title,note,art,tone}:
        写真1,,🖼,neutral
        追加,あと4枚,＋,neutral
    - kind: toggle
      text: ニックネームで投稿する
      on: true
    - kind: buttons
      items[2]{label,tone,mark}:
        やめる,neutral,
        投稿する,accent,cursor
```

---

```toon
blocks[1]:
  - type: screen
    chrome: window
    title: ⭐ レビュー投稿
    blocks[5]:
      - type: rating
        items[4]{label,value,note}:
          総合,4.5,128件
          使いやすさ,4.5,
          デザイン,5,
          値段,3.5,
      - type: filter
        label: みんなのレビュー
        tags[3]: 👍 使いやすい,🎨 色がきれい,📦 梱包がていねい
        items[4]{icon,text,tags,href}:
          ★5,毎朝使っています。手になじみます。,👍 使いやすい,
          ★5,写真より落ち着いた白でした。,🎨 色がきれい,
          ★4,箱も緩衝材もしっかりしていました。,📦 梱包がていねい,
          ★4,軽くて洗いやすく、色もよいです。,👍 使いやすい|🎨 色がきれい,
      - type: bubbles
        items[2]{who,text,side,reaction}:
          みかん,電子レンジは使えますか？,,
          ショップ,はい、電子レンジ・食洗機に対応しています。,right,👍
      - type: switch
        label: 🙈 ニックネームで投稿する
        blocks[1]{type,text}:
          text,「みかん」として表示されます。
        off[1]{type,text}:
          text,「購入者さん」として表示されます。
      - type: dialog
        label: ✍️ レビューを投稿する
        title: 投稿しました
        note: ありがとうございます。確認のあと、1〜2日で公開されます。
```

---

```toon
ui-mock:
  title: 家計簿の月まとめ
  chrome: phone
  theme: light
  parts[8]:
    - kind: appbar
      leading: ‹
      title: 12月
      actions[2]: ›,📅
    - kind: stats
      items[3]{label,value}:
        収入,"¥248,000"
        支出,"¥176,400"
        残り,"¥71,600"
    - kind: bars
      items[6]{label,value,note,tone}:
        🏠 住まい,41,"¥72,000",info
        🍚 食費,25,"¥43,800",warning
        💡 光熱,9,"¥15,200",info
        🚃 交通,6,"¥11,400",info
        🎈 娯楽,11,"¥19,000",danger
        📦 ほか,9,"¥15,000",info
    - kind: progress
      text: "食費の予算 ¥45,000"
      value: 97
    - kind: toast
      icon: ⚠
      tone: warning
      text: "食費は予算まで あと ¥1,200"
    - kind: rows
      items[3]{text,icon,note}:
        スーパー,🛒,"－¥2,340"
        電気料金,💡,"－¥6,820"
        給与,💼,"＋¥248,000"
    - kind: fab
      icon: ＋
      label: 記録
      tone: accent
    - kind: nav
      selected: 1
      items[4]{label,icon}:
        まとめ,◔
        入力,✎
        予算,🎯
        設定,⚙
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 📒 家計簿の月まとめ
    blocks[2]:
      - type: tabs
        look: segments
        tabs[2]:
          - label: 12月
            blocks[7]:
              - type: stats
                items[3]:
                  - [2]: 収入,"¥248,000"
                  - [2]: 支出,"¥176,400"
                  - [2]: 残り,"¥71,600"
              - type: progress
                label: 🏠 住まい（予算 ¥72,000）
                value: 72000
                maximum: 72000
              - type: progress
                label: 🍚 食費（予算 ¥45,000）
                value: 43800
                maximum: 45000
              - type: progress
                label: 💡 光熱（予算 ¥18,000）
                value: 15200
                maximum: 18000
              - type: progress
                label: 🚃 交通（予算 ¥12,000）
                value: 11400
                maximum: 12000
              - type: progress
                label: 🎈 娯楽（予算 ¥15,000）
                value: 15000
                maximum: 15000
              - type: notice
                tone: warn
                title: ⚠ 娯楽
                text: "¥19,000 を使い、予算 ¥15,000 を ¥4,000 こえています。"
          - label: 11月
            blocks[2]:
              - type: stats
                items[3]:
                  - [2]: 収入,"¥248,000"
                  - [2]: 支出,"¥162,900"
                  - [2]: 残り,"¥85,100"
              - type: progress
                label: 食費の予算
                value: 39600
                maximum: 45000
      - type: filter
        label: 最近の記録
        one: true
        tags[3]: 🍚 食費,💡 光熱,💼 収入
        items[5]{icon,text,tags,href}:
          🛒,"スーパー －¥2,340",🍚 食費,
          🥐,パン屋 －¥620,🍚 食費,
          💡,"電気料金 －¥6,820",💡 光熱,
          🚿,"水道料金 －¥3,180",💡 光熱,
          💼,"給与 ＋¥248,000",💼 収入,
```

---

```toon
ui-mock:
  title: サブスクの管理
  chrome: phone
  theme: dark
  parts[8]:
    - kind: appbar
      leading: ‹
      title: 定期購入
      actions[1]: ＋
    - kind: stats
      items[2]{label,value}:
        毎月の合計,"¥3,460"
        契約中,4件
    - kind: rows
      items[4]{text,icon,note}:
        🎬 えいがの森 ¥980,▶,1/05 更新
        🎵 おとの泉 ¥780,♪,1/12 更新
        ☁ そら保管 200GB ¥400,☁,1/20 更新
        📰 あさ刊デジタル ¥1300,✎,無料期間 あと3日
    - kind: toast
      icon: ⏳
      tone: warning
      text: "あさ刊デジタルは 12/31 から有料になります"
    - kind: divider
      text: 🎬 えいがの森
    - kind: toggle
      text: 更新の3日前に知らせる
      on: true
    - kind: select
      text: プラン
      items[1]: スタンダード（月払い）
    - kind: buttons
      items[2]{label,tone,mark}:
        一時停止,neutral,
        解約する,danger,
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 🔁 サブスクの管理
    blocks[5]:
      - type: stats
        items[2]:
          - [2]: 毎月の合計,"¥3,460"
          - [2]: 契約中,4件
      - type: tally
        label: 🔁 続けるサービス
        unit: 円
        note: 外すと、毎月の合計がいくらになるかを試せます。解約はされません
        items[4]{icon,text,note,value,count}:
          🎬,えいがの森,1/05 更新,980,1
          🎵,おとの泉,1/12 更新,780,1
          ☁,そら保管 200GB,1/20 更新,400,1
          📰,あさ刊デジタル,無料期間 あと3日,1300,1
      - type: notice
        tone: warn
        title: ⏳ 無料期間がもうすぐ終わります
        text: "あさ刊デジタルは 12/31 から月 ¥1,300 になります。"
      - type: switch
        label: 🔔 更新の3日前に知らせる
        blocks[1]{type,text}:
          text,更新日の3日前の朝に通知します。
        off[1]{type,text,muted}:
          text,通知しません。更新日はこの画面で確かめられます。,true
      - type: accordion
        one: true
        items[3]{text,note,open}:
          解約するとどうなる？,次の更新日まではそのまま使えます。日割りの返金はありません。,
          一時停止とは？,最長3か月、請求を止められます。保存したものは残ります。,
          年払いに変えると？,月払いより約2か月分お得になります。,
```

---

```toon
ui-mock:
  title: 料金プランの比較
  chrome: browser
  window_title: sora-hokan.example.com/plans
  theme: light
  parts[6]:
    - kind: text
      text: あなたに合うプランを選ぶ
      look: heading
    - kind: segments
      selected: 2
      items[2]: 月払い,年払い（2か月分お得）
    - kind: columns
      items[3]:
        - title: 🌱 フリー
          parts[2]:
            - kind: text
              text: ¥0
              look: display
            - kind: text
              text: 5GB ・ 1人
              look: muted
        - title: ⭐ スタンダード
          parts[3]:
            - kind: text
              text: ¥400
              look: display
            - kind: text
              text: 月あたり ・ 200GB ・ 1人
              look: muted
            - kind: chip
              text: ⭐ いちばん選ばれています
        - title: 👪 ファミリー
          parts[2]:
            - kind: text
              text: ¥900
              look: display
            - kind: text
              text: 月あたり ・ 2TB ・ 6人まで
              look: muted
    - kind: table
      rows[5]:
        - [4]: 機能,フリー,スタンダード,ファミリー
        - [4]: 容量,5GB,200GB,2TB
        - [4]: 人数,1人,1人,6人まで
        - [4]: 自動バックアップ,－,✓,✓
        - [4]: 30日前に戻す,－,✓,✓
    - kind: accordion
      items[3]{text,open}:
        途中でプランを変えられますか？,true
        解約はいつでもできますか？,false
        支払い方法は？,false
    - kind: buttons
      items[2]{label,tone,mark}:
        まずは無料で,neutral,
        スタンダードにする,accent,cursor
```

---

```toon
blocks[1]:
  - type: screen
    chrome: browser
    title: 💰 料金プランの比較
    blocks[4]:
      - type: tabs
        look: segments
        tabs[2]:
          - label: 月払い
            blocks[1]:
              - type: table
                caption: 月払いの料金
                headers[4]: 機能,🌱 フリー,⭐ スタンダード,👪 ファミリー
                rows[5]:
                  - [4]: 料金,¥0,¥480 / 月,"¥1,080 / 月"
                  - [4]: 容量,5GB,200GB,2TB
                  - [4]: 人数,1人,1人,6人まで
                  - [4]: 自動バックアップ,－,✓,✓
                  - [4]: 30日前に戻す,－,✓,✓
          - label: 年払い（2か月分お得）
            blocks[1]:
              - type: table
                caption: 年払いの料金（1か月あたり）
                headers[4]: 機能,🌱 フリー,⭐ スタンダード,👪 ファミリー
                rows[5]:
                  - [4]: 料金,¥0,¥400 / 月,¥900 / 月
                  - [4]: 容量,5GB,200GB,2TB
                  - [4]: 人数,1人,1人,6人まで
                  - [4]: 自動バックアップ,－,✓,✓
                  - [4]: 30日前に戻す,－,✓,✓
      - type: badges
        items[2]:
          - text: ⭐ いちばん選ばれています：スタンダード
            status: pass
          - 14日間は無料で試せます
      - type: accordion
        one: true
        items[3]{text,note,open}:
          途中でプランを変えられますか？,いつでも変えられます。差額は日割りで計算します。,true
          解約はいつでもできますか？,できます。次の更新日までは使えます。,
          支払い方法は？,クレジットカード・コード決済・コンビニ払いに対応しています。,
      - type: links
        look: buttons
        items[2]{label,href}:
          🌱 まずは無料で,"#"
          ⭐ スタンダードにする,"#"
```

---

```toon
ui-mock:
  title: 請求書
  chrome: paper
  parts[8]:
    - kind: text
      text: 御 請 求 書
      look: heading
    - kind: text
      text: No. 2026-0042 ・ 発行日 2026/12/28
      look: muted
    - kind: card
      title: 株式会社みかん商店 御中
      text: 下記のとおりご請求申し上げます。
      note: 発行 こもれびデザイン室
      tone: neutral
    - kind: text
      text: "¥132,000"
      look: display
    - kind: table
      rows[4]:
        - [4]: 品目,数量,単価,金額
        - [4]: パンフレットのデザイン,"1","¥80,000","¥80,000"
        - [4]: 写真の撮影,"2","¥15,000","¥30,000"
        - [4]: 修正の対応,"2","¥5,000","¥10,000"
    - kind: pairs
      items[3]{label,value,look}:
        小計,"¥120,000",
        消費税 10%,"¥12,000",muted
        ご請求金額（税込）,"¥132,000",total
    - kind: pairs
      items[3]{label,value}:
        お支払い期限,2027/01/31
        お振込先,みかん銀行 ひまわり支店
        口座,普通 0000000
    - kind: toast
      icon: ⏳
      tone: warning
      text: 未払い ・ 期限まで 34日
```

---

```toon
blocks[1]:
  - type: screen
    chrome: window
    title: 🧾 請求書
    blocks[5]:
      - type: kv
        rows[5]:
          - [2]: 請求書番号,2026-0042
          - [2]: 発行日,2026/12/28
          - [2]: 宛先,株式会社みかん商店 御中
          - [2]: 発行,こもれびデザイン室
          - [2]: お支払い期限,2027/01/31
      - type: stats
        items[2]:
          - [2]: ご請求金額（税込）,"¥132,000"
          - [2]: 状態,未払い
      - type: table
        caption: 明細
        headers[4]: 品目,数量,単価,金額
        rows[6]:
          - [4]: パンフレットのデザイン,"1","¥80,000","¥80,000"
          - [4]: 写真の撮影,"2","¥15,000","¥30,000"
          - [4]: 修正の対応,"2","¥5,000","¥10,000"
          - [4]: 小計,,,"¥120,000"
          - [4]: 消費税 10%,,,"¥12,000"
          - [4]: 合計,,,"¥132,000"
      - type: details
        summary: 🏦 お振込先
        blocks[1]:
          - type: kv
            rows[3]:
              - [2]: 銀行,みかん銀行 ひまわり支店
              - [2]: 口座,普通 0000000
              - [2]: 名義,コモレビデザインシツ
      - type: badges
        items[2]:
          - ⏳ 未払い
          - 期限まで 34日
```

---

```toon
ui-mock:
  title: 商品の比較
  chrome: browser
  window_title: shop.example.com/compare
  theme: light
  parts[8]:
    - kind: breadcrumb
      items[3]: 家電,掃除機,比較（3点）
    - kind: gallery
      columns: 3
      items[3]{title,note,art,tone}:
        かるがる S,"¥19,800",🧹,neutral
        しずか M,"¥27,800",🧹,accent
        ぱわふる L,"¥39,800",🧹,neutral
    - kind: toggle
      text: ちがう項目だけ見る
      on: false
    - kind: table
      rows[6]:
        - [4]: 項目,かるがる S,しずか M,ぱわふる L
        - [4]: 重さ,1.1kg,1.6kg,2.4kg
        - [4]: 連続運転,20分,40分,60分
        - [4]: 音の大きさ,68dB,54dB,70dB
        - [4]: 充電,3時間,3時間,4時間
        - [4]: 保証,1年,1年,3年
    - kind: rating
      value: 4
      text: しずか M（212件）
    - kind: chip
      text: ✕ かるがる S
    - kind: chip
      text: ＋ 商品を追加
    - kind: buttons
      items[3]{label,tone,mark}:
        🛒 S,neutral,
        🛒 M,accent,cursor
        🛒 L,neutral,
```

---

```toon
blocks[1]:
  - type: screen
    chrome: browser
    title: ⚖️ 商品の比較
    blocks[4]:
      - type: breadcrumb
        items[3]{label,href}:
          家電,"#"
          掃除機,"#"
          比較（3点）,""
      - type: switch
        label: 🔍 ちがう項目だけ見る
        blocks[1]:
          - type: table
            caption: ちがう項目（4）
            headers[4]: 項目,かるがる S,しずか M,ぱわふる L
            rows[4]:
              - [4]: 価格,"¥19,800","¥27,800","¥39,800"
              - [4]: 重さ,1.1kg,1.6kg,2.4kg
              - [4]: 連続運転,20分,40分,60分
              - [4]: 音の大きさ,68dB,54dB,70dB
        off[1]:
          - type: table
            caption: すべての項目（7）
            headers[4]: 項目,かるがる S,しずか M,ぱわふる L
            rows[7]:
              - [4]: 価格,"¥19,800","¥27,800","¥39,800"
              - [4]: 重さ,1.1kg,1.6kg,2.4kg
              - [4]: 連続運転,20分,40分,60分
              - [4]: 音の大きさ,68dB,54dB,70dB
              - [4]: 方式,コードレス,コードレス,コードレス
              - [4]: ごみ捨て,ワンタッチ,ワンタッチ,ワンタッチ
              - [4]: 色,白,白,白
      - type: rating
        items[3]{label,value,note}:
          かるがる S,4,96件
          しずか M,4.5,212件
          ぱわふる L,4,58件
      - type: links
        look: buttons
        items[3]{label,href}:
          🛒 かるがる S,"#"
          🛒 しずか M,"#"
          🛒 ぱわふる L,"#"
```

---

```toon
ui-mock:
  title: ほしい物リスト
  chrome: phone
  theme: light
  parts[8]:
    - kind: appbar
      leading: ‹
      title: ほしい物 6点
      actions[2]: ↗,⋯
    - kind: select
      items[2]: 追加が新しい順,すべての状態
    - kind: chip
      text: ↓ 値下げ 2
    - kind: chip
      text: ⚠ 在庫わずか 1
    - kind: gallery
      columns: 2
      items[4]{title,note,art,tone}:
        ランタン,"¥3,200 ↓12%",🏮,success
        ひざ掛け,"¥2,480",🧣,neutral
        保温ボトル,残り2点,🍶,warning
        折りたたみ椅子,売り切れ,🪑,danger
    - kind: toggle
      text: 家族とリストを共有
      on: true
    - kind: toast
      icon: ↓
      tone: success
      text: ランタンが ¥440 値下がりしました
    - kind: buttons
      items[2]{label,tone,mark}:
        ✓ 選ぶ,neutral,
        🛒 すべてカートへ,accent,
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 🎁 ほしい物リスト
    blocks[4]:
      - type: notice
        tone: info
        title: ↓ 値下がり
        text: ランタンが ¥440 値下がりしました。
      - type: filter
        label: ほしい物（6点）
        tags[4]: ↓ 値下げ,⚠ 在庫わずか,✕ 売り切れ,🛒 買える
        items[6]{icon,text,tags,href}:
          🏮,"ランタン ¥3,200（12% 引き）",↓ 値下げ|🛒 買える,
          🧣,"ひざ掛け ¥2,480",🛒 買える,
          🍶,"保温ボトル ¥2,900（残り2点）",⚠ 在庫わずか|🛒 買える,
          🪑,"折りたたみ椅子 ¥4,600",✕ 売り切れ,
          🧤,"手ぶくろ ¥1,500（20% 引き）",↓ 値下げ|🛒 買える,
          📚,"木のブックエンド ¥1,800",🛒 買える,
      - type: switch
        label: 👪 家族とリストを共有
        blocks[1]{type,text}:
          text,家族3人がこのリストを見られます。買った物には ✓ が付きます。
        off[1]{type,text,muted}:
          text,このリストは自分だけが見られます。,true
      - type: menu
        label: ⋯ リストの操作
        items[3]{icon,text,note,href}:
          🛒,すべてカートへ,買える5点,"#"
          ↗,リストを送る,リンクを作る,"#"
          🗂,別のリストへ移す,誕生日・引っ越し,"#"
```

---

```toon
ui-mock:
  title: 再入荷のお知らせ登録
  chrome: dialog
  window_title: 再入荷をお知らせ
  theme: light
  parts[8]:
    - kind: image
      art: 🪑
      text: 折りたたみ椅子
    - kind: toast
      icon: ✕
      tone: danger
      text: ただいま売り切れです
    - kind: cells
      look: grid
      header: true
      rows[3]:
        - [4]: 色＼サイズ,S,M,L
        - [4]: 🟢 グリーン,○,売切,残2
        - [4]: 🟤 ブラウン,無,○,○
      chosen[1]: 売切
      off[1]: 無
      tones[2]{cell,tone}:
        売切,danger
        残2,warning
    - kind: radio
      selected: 1
      items[2]: ✉ メールで知らせる,🔔 アプリの通知で知らせる
    - kind: field
      label: メールアドレス
      text: taro@example
      note: メールアドレスの形を確かめてください
      invalid: true
    - kind: checklist
      items[2]{text,checked}:
        値下げのときも知らせる,true
        似た商品のおすすめも受け取る,false
    - kind: text
      text: 入荷から24時間は取り置きされません。お知らせは1回だけ届きます。
      look: muted
    - kind: buttons
      items[2]{label,tone,mark}:
        閉じる,neutral,
        登録する,accent,cursor
```

---

```toon
blocks[1]:
  - type: screen
    chrome: window
    title: 🔔 再入荷のお知らせ登録
    blocks[4]:
      - type: notice
        tone: block
        title: ✕ 売り切れ
        text: 折りたたみ椅子（グリーン・M）は、ただいま売り切れです。
      - type: tabs
        look: select
        tabs[2]:
          - label: ✉ メールで知らせる
            blocks[1]{type,text}:
              text,登録のメールアドレスへ、入荷したら1回だけ送ります。
          - label: 🔔 アプリの通知で知らせる
            blocks[1]{type,text}:
              text,通知をオンにした端末へ、入荷したらすぐに届きます。
      - type: checklist
        title: いっしょに受け取る
        items[2]{text,checked,note}:
          値下げのときも知らせる,true,
          似た商品のおすすめも受け取る,,週に1回まで
      - type: dialog
        label: 🔔 登録する
        title: 登録しました
        note: 入荷したらお知らせします。入荷から24時間は取り置きされません。
```

---

```toon
ui-mock:
  title: 近くの店舗検索
  chrome: phone
  theme: light
  parts[9]:
    - kind: appbar
      leading: ‹
      title: 店舗をさがす
      actions[1]: ◎
    - kind: input
      leading: 📍
      text: 000-0000 または 町の名前
      trailing: 🔍
    - kind: chip
      text: 🟢 営業中
    - kind: chip
      text: 🅿 駐車場
    - kind: chip
      text: 📦 店舗受け取り
    - kind: image
      lines[6]:
        - [4]: 0,25,160,25
        - [4]: 0,60,160,60
        - [4]: 45,0,45,80
        - [4]: 115,0,115,80
        - [10]: 60,32,105,32,105,53,60,53,60,32
        - [8]: 0,78,50,72,110,76,160,70
      dots[5]:
        - [3]: 30,42,5
        - [3]: 45,25,3
        - [3]: 22,60,3
        - [3]: 115,60,3
        - [3]: 140,25,3
      labels[7]{x,y,text}:
        30,33,◎ 現在地
        56,18,① 250m
        22,68,② 480m
        126,52,③ 620m
        146,17,④ 900m
        82,43,公園
        82,84,～ 川 ～
      text: 現在地から 1km
    - kind: segments
      selected: 1
      items[2]: 近い順,営業時間が長い順
    - kind: rows
      items[4]{text,icon,note}:
        ① みなと通り店,🟢,250m
        ② 川ぞい店,🟢,480m
        ③ 公園前店,🔴,"620m 9:00〜"
        ④ 駅南店,🟢,900m
    - kind: buttons
      items[2]{label,tone,mark}:
        📞 電話,neutral,
        🧭 道順,accent,cursor
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 📍 近くの店舗検索
    blocks[2]:
      - type: filter
        label: 現在地から 1km の店舗
        tags[3]: 🟢 営業中,🅿 駐車場,📦 店舗受け取り
        items[4]{icon,text,tags,href}:
          ①,"みなと通り店 250m（〜21:00）",🟢 営業中|📦 店舗受け取り,
          ②,"川ぞい店 480m（〜20:00）",🟢 営業中|🅿 駐車場,
          ③,"公園前店 620m（あす 9:00〜）",🅿 駐車場|📦 店舗受け取り,
          ④,"駅南店 900m（〜23:00）",🟢 営業中,
      - type: accordion
        one: true
        items[3]{text,note,open}:
          ① みなと通り店,"9:00〜21:00 ・ 000-0000-0000 ・ 店舗受け取りは当日 15:00 までの注文",true
          ② 川ぞい店,"10:00〜20:00 ・ 駐車場 12台 ・ 毎週水曜はお休み",
          ④ 駅南店,"7:00〜23:00 ・ 改札から歩いて2分",
```
:::
::::

## 🚉 移動・予約・公共の端末

::::details 21 画面（動く版 21）
:::samples 🚉 移動・予約・公共の端末（42）
```toon
ui-mock:
  title: ホテルの空室検索
  chrome: phone
  theme: light
  parts[9]:
    - kind: statusbar
      time: "9:41"
      icons[3]: 📶,🛜,🔋
    - kind: appbar
      leading: ‹
      title: 宿をさがす
      actions[1]: ♡
    - kind: field
      label: 行き先
      text: みなと温泉
    - kind: select
      text: 日程と人数
      items[3]: 1/16 から,2泊,大人2名
    - kind: chip
      text: ♨ 温泉
    - kind: chip
      text: 🍳 朝食付き
    - kind: card
      title: 海風ホテルみなと
      text: "1泊 12,800円から・駅から徒歩8分"
      note: 残り2室
      action: 空室を見る
      tone: info
    - kind: rating
      value: 4
      text: 口コミ 128件
    - kind: nav
      selected: 1
      items[4]{label,icon}:
        さがす,🔍
        予約,🧳
        保存,♡
        設定,⚙
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 🏨 ホテルの空室検索
    blocks[4]:
      - type: filter
        label: 条件でしぼる
        tags[3]: ♨ 温泉,🍳 朝食付き,🚉 駅近
        items[4]{icon,text,tags,href}:
          🏨,"海風ホテルみなと 12,800円",♨ 温泉|🍳 朝食付き,
          🏡,"旅館しおさい 18,400円",♨ 温泉,
          🏢,"みなと駅前イン 7,200円",🚉 駅近|🍳 朝食付き,
          🛏,"カプセルなぎさ 3,600円",🚉 駅近,
      - type: rating
        items[3]{label,value,note}:
          海風ホテルみなと,4,128件
          旅館しおさい,4.5,64件
          みなと駅前イン,3.5,212件
      - type: accordion
        one: true
        items[2]{text,note,open}:
          キャンセルはいつまで？,前日の18時まで無料です。,true
          チェックインの時間は？,15時から24時までです。,
      - type: notice
        tone: info
        title: 残りわずか
        text: 海風ホテルみなとは残り2室です。
```

---

```toon
ui-mock:
  title: デジタル搭乗券
  chrome: phone
  theme: dark
  parts[8]:
    - kind: appbar
      leading: ‹
      title: 搭乗券
      actions[1]: ⤴
    - kind: text
      text: みなと ✈ はるかぜ
      look: display
    - kind: text
      text: あおぞら航空 AZ 204 便・1月16日・山田 太郎 様
      look: muted
    - kind: cells
      look: grid
      header: true
      rows[2]:
        - [4]: 搭乗口,座席,搭乗,出発
        - [4]: 12,23A,"10:05","10:30"
      tones[1]{cell,tone}:
        r2c1,warning
    - kind: stepper
      selected: 2
      items[3]: チェックイン,保安検査,搭乗
    - kind: barcode
      text: 搭乗口でかざしてください（見本）
    - kind: toast
      icon: ⚠
      tone: warning
      text: 搭乗口が 14 から 12 に変わりました
    - kind: buttons
      items[2]{label,tone,mark}:
        ウォレットに追加,accent,cursor
        座席を変更,neutral,
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: ✈ デジタル搭乗券
    blocks[4]:
      - type: stats
        items[4]:
          - [2]: 搭乗口,"12"
          - [2]: 座席,23A
          - [2]: 搭乗,"10:05"
          - [2]: 出発,"10:30"
      - type: stepper
        label: 搭乗までの流れ
        current: 2
        steps[3]{label,note}:
          チェックイン,済み
          保安検査,出発の20分前まで
          搭乗,"10:05 から"
      - type: kv
        rows[3]:
          - [2]: 便,あおぞら航空 AZ 204
          - [2]: 区間,みなと空港 → はるかぜ空港
          - [2]: 手荷物,預け1個・機内1個
      - type: notice
        tone: warn
        title: 搭乗口の変更
        text: 搭乗口が 14 から 12 に変わりました。
```

---

```toon
ui-mock:
  title: 配車の手配
  chrome: phone
  theme: light
  parts[8]:
    - kind: input
      leading: ◉
      text: 現在地・みどり町2丁目
      trailing: ✕
    - kind: input
      leading: ⚑
      text: みなと市民ホール
      trailing: ＋
    - kind: image
      lines[5]:
        - [4]: 0,20,160,20
        - [4]: 0,60,160,60
        - [4]: 40,0,40,80
        - [4]: 110,0,110,80
        - [8]: 10,60,110,60,110,20,150,20
      dots[3]:
        - [3]: 10,60,4
        - [3]: 70,60,7
        - [3]: 150,20,4
      labels[4]{x,y,text}:
        14,72,乗車地
        70,46,車
        75,9,みなと通り
        140,32,市民ホール
      text: 太い丸が車・目的地まで 2.4km
    - kind: text
      text: あと 4分
      look: display
    - kind: radio
      selected: 1
      items[3]: "ふつう 1,480円","ワゴン 2,100円","ハイヤー 3,200円"
    - kind: card
      title: 白のセダン・みなと 000 あ 00-00
      text: 運転手 山田さん・★4.9
      note: お迎えに向かっています
      action: 連絡する
      tone: success
    - kind: select
      text: 支払い
      items[1]: カード 末尾0000
    - kind: buttons
      items[2]{label,tone,mark}:
        配車を確定,accent,cursor
        キャンセル,neutral,
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 🚕 配車の手配
    blocks[4]:
      - type: kv
        rows[2]:
          - [2]: ◉ 乗車地,みどり町2丁目
          - [2]: ⚑ 目的地,みなと市民ホール
      - type: tabs
        look: segments
        tabs[3]:
          - label: 🚕 ふつう
            blocks[1]:
              - type: stats
                items[3]:
                  - [2]: 料金,"1,480円"
                  - [2]: 到着まで,4分
                  - [2]: 定員,4名
          - label: 🚐 ワゴン
            blocks[1]:
              - type: stats
                items[3]:
                  - [2]: 料金,"2,100円"
                  - [2]: 到着まで,7分
                  - [2]: 定員,6名
          - label: 🚘 ハイヤー
            blocks[1]:
              - type: stats
                items[3]:
                  - [2]: 料金,"3,200円"
                  - [2]: 到着まで,12分
                  - [2]: 定員,4名
      - type: stepper
        look: timeline
        label: お迎えから到着まで
        current: 2
        steps[4]{time,label,note}:
          "10:02",🚕 配車を受け付けました,白のセダン・山田さん
          "10:04",◉ お迎えに向かっています,あと4分
          "10:08",🚪 乗車,みどり町2丁目
          "10:20",⚑ 到着の予定,みなと市民ホール
      - type: dialog
        label: ✕ キャンセル
        title: 配車をキャンセルしますか
        note: 車が到着する前なら、キャンセル料はかかりません。
```

---

```toon
ui-mock:
  title: 映画館の座席選択
  chrome: browser
  window_title: cinema.example.com/seats
  theme: dark
  parts[8]:
    - kind: breadcrumb
      items[3]: 作品,上映時間,座席
    - kind: stepper
      selected: 2
      items[4]: 時間,座席,券種,支払い
    - kind: text
      text: "星くずの航海・1月16日 18:40・スクリーン3"
      look: muted
    - kind: divider
      text: スクリーン
    - kind: cells
      rows[5]:
        - [11]: A1,A2,A3,A4,A5,"",A6,A7,A8,A9,A10
        - [11]: B1,B2,B3,B4,B5,"",B6,B7,B8,B9,B10
        - [11]: C1,C2,C3,C4,C5,"",C6,C7,C8,C9,C10
        - [11]: D1,D2,D3,D4,D5,"",D6,D7,D8,D9,D10
        - [11]: E1,E2,E3,E4,E5,"",E6,E7,E8,E9,E10
      chosen[2]: D4,D5
      off[12]: A4,A5,B3,B4,B5,B6,C8,C9,E1,E2,E9,E10
    - kind: text
      text: 太い枠は選んだ席、線で消した席は販売済み
      look: muted
    - kind: pairs
      items[3]{label,value,look}:
        D4 一般,"1,900円",
        D5 一般,"1,900円",
        合計 2枚,"3,800円",total
    - kind: buttons
      items[2]{label,tone,mark}:
        券種へ進む,accent,cursor
        選び直す,neutral,
```

---

```toon
blocks[1]:
  - type: screen
    chrome: browser
    title: 🎬 映画館の座席選択
    blocks[3]:
      - type: breadcrumb
        items[3]{label,href}:
          作品,"#"
          上映時間,"#"
          座席,""
      - type: stepper
        label: 購入の流れ
        current: 2
        steps[4]{label,note}:
          時間,"18:40 か 21:10"
          座席,席を選ぶ
          券種,一般・学生・シニア
          支払い,
      - type: tabs
        look: select
        tabs[2]:
          - label: "18:40 スクリーン3"
            blocks[1]:
              - type: tally
                label: 💺 席を選ぶ（一般 1,900円）
                look: cells
                columns: 11
                unit: 円
                note: 薄い席は販売済み。上がスクリーン側。購入は行われません
                items[55]{text,value,count,off}:
                  A1,1900,,
                  A2,1900,,
                  A3,1900,,
                  A4,1900,,true
                  A5,1900,,true
                  "","","",""
                  A6,1900,,
                  A7,1900,,
                  A8,1900,,
                  A9,1900,,
                  A10,1900,,
                  B1,1900,,
                  B2,1900,,
                  B3,1900,,true
                  B4,1900,,true
                  B5,1900,,true
                  "","","",""
                  B6,1900,,true
                  B7,1900,,
                  B8,1900,,
                  B9,1900,,
                  B10,1900,,
                  C1,1900,,
                  C2,1900,,
                  C3,1900,,
                  C4,1900,,
                  C5,1900,,
                  "","","",""
                  C6,1900,,
                  C7,1900,,
                  C8,1900,,true
                  C9,1900,,true
                  C10,1900,,
                  D1,1900,,
                  D2,1900,,
                  D3,1900,,
                  D4,1900,1,
                  D5,1900,1,
                  "","","",""
                  D6,1900,,
                  D7,1900,,
                  D8,1900,,
                  D9,1900,,
                  D10,1900,,
                  E1,1900,,true
                  E2,1900,,true
                  E3,1900,,
                  E4,1900,,
                  E5,1900,,
                  "","","",""
                  E6,1900,,
                  E7,1900,,
                  E8,1900,,
                  E9,1900,,true
                  E10,1900,,true
          - label: "21:10 スクリーン1"
            blocks[1]:
              - type: tally
                label: 💺 席を選ぶ（一般 1,900円）
                look: cells
                columns: 11
                unit: 円
                note: 薄い席は販売済み。上がスクリーン側。購入は行われません
                items[33]{text,value,count,off}:
                  A1,1900,,
                  A2,1900,,
                  A3,1900,,
                  A4,1900,,
                  A5,1900,,
                  "","","",""
                  A6,1900,,
                  A7,1900,,
                  A8,1900,,
                  A9,1900,,
                  A10,1900,,
                  B1,1900,,
                  B2,1900,,
                  B3,1900,,true
                  B4,1900,,true
                  B5,1900,,
                  "","","",""
                  B6,1900,,
                  B7,1900,,
                  B8,1900,,
                  B9,1900,,
                  B10,1900,,
                  C1,1900,,
                  C2,1900,,
                  C3,1900,,
                  C4,1900,,
                  C5,1900,,
                  "","","",""
                  C6,1900,,
                  C7,1900,,
                  C8,1900,,
                  C9,1900,,
                  C10,1900,,
```

---

```toon
ui-mock:
  title: 美容院の予約
  chrome: phone
  theme: light
  parts[8]:
    - kind: appbar
      leading: ‹
      title: ヘアサロンこもれび
      actions[1]: ☎
    - kind: stepper
      selected: 2
      items[3]: メニュー,日時,確認
    - kind: checklist
      items[3]{text,checked}:
        "カット 4,400円",true
        "カラー 6,600円",true
        "トリートメント 2,200円",false
    - kind: segments
      selected: 2
      items[4]: 16金,17土,18日,19月
    - kind: cells
      look: keys
      rows[4]:
        - [4]: "10:00","10:30","11:00","11:30"
        - [4]: "13:00","13:30","14:00","14:30"
        - [4]: "15:00","15:30","16:00","16:30"
        - [4]: "17:00","17:30","18:00","18:30"
      chosen[1]: "13:30"
      off[6]: "10:00","10:30","14:00","14:30","16:30","17:00"
    - kind: card
      title: 担当 佐藤さん
      text: ショートとカラーが得意です
      note: 線で消した時間は満席
      action: 変える
    - kind: pairs
      items[4]{label,value,look}:
        カットとカラー,"11,000円",
        指名料,550円,
        所要時間,2時間,muted
        合計,"11,550円",total
    - kind: buttons
      items[1]{label,tone,mark}:
        確認へ進む,accent,cursor
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 💇 美容院の予約
    blocks[3]:
      - type: stepper
        label: 予約の流れ
        current: 2
        steps[3]{label,note}:
          メニュー,カットとカラー
          日時,空いている時間を選ぶ
          確認,
      - type: tally
        label: 💇 メニュー
        unit: 円
        note: 店も値段も架空の見本です。予約は送られません
        items[5]{icon,text,note,value,count,off}:
          ✂️,カット,約60分,4400,1,
          🎨,カラー,約60分,6600,1,
          🧴,トリートメント,約20分,2200,,
          🌀,パーマ,きょうは受け付けていません,8800,,true
          🙋,佐藤さんを指名,指名料,550,1,
      - type: tabs
        look: segments
        tabs[3]:
          - label: 16 金
            blocks[1]:
              - type: tally
                label: 🕐 16日の時間
                look: cells
                columns: 4
                note: 薄い時間は満席
                items[8]{text,count,off}:
                  "10:00",,true
                  "11:00",,
                  "13:00",,true
                  "14:00",,true
                  "15:00",,true
                  "16:00",,true
                  "17:30",,
                  "18:30",,true
          - label: 17 土
            blocks[1]:
              - type: tally
                label: 🕐 17日の時間
                look: cells
                columns: 4
                note: 薄い時間は満席
                items[16]{text,count,off}:
                  "10:00",,true
                  "10:30",,true
                  "11:00",,
                  "11:30",,
                  "13:00",,
                  "13:30",1,
                  "14:00",,true
                  "14:30",,true
                  "15:00",,
                  "15:30",,
                  "16:00",,
                  "16:30",,true
                  "17:00",,true
                  "17:30",,
                  "18:00",,
                  "18:30",,
          - label: 18 日
            blocks[1]:
              - type: notice
                tone: warn
                title: 満席
                text: この日は空きがありません。
```

---

```toon
ui-mock:
  title: 病院の診察予約
  chrome: phone
  theme: light
  parts[9]:
    - kind: appbar
      leading: ‹
      title: 診察の予約
      actions[1]: ？
    - kind: tabs
      selected: 1
      items[4]: 内科,小児科,皮膚科,眼科
    - kind: cells
      header: true
      rows[6]:
        - [7]: 月,火,水,木,金,土,日
        - [7]: "","","","",1,2,3
        - [7]: 4,5,6,7,8,9,10
        - [7]: 11,12,13,14,15,16,17
        - [7]: 18,19,20,21,22,23,24
        - [7]: 25,26,27,28,29,30,31
      chosen[1]: "16"
      off[11]: "1","2","3","7","10","11","17","20","24","28","31"
      tones[5]{cell,tone}:
        "6",warning
        "9",warning
        "14",warning
        "23",warning
        "30",warning
    - kind: text
      text: 2027年1月・線で消した日は満員、色の付いた日は残りわずか
      look: muted
    - kind: cells
      look: keys
      rows[1]:
        - [4]: "9:00","9:30","10:30","11:00"
      chosen[1]: "9:30"
      off[1]: "11:00"
    - kind: field
      label: 診察券番号
      text: "000-0000"
      note: 初めての方は空欄のままで
    - kind: select
      text: 受診する方
      items[1]: 本人
    - kind: toast
      icon: ℹ
      tone: info
      text: 予約の10分前までに受付へお越しください
    - kind: buttons
      items[2]{label,tone,mark}:
        予約する,accent,cursor
        戻る,neutral,
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 🏥 病院の診察予約
    blocks[3]:
      - type: tabs
        tabs[3]:
          - label: 内科
            blocks[1]:
              - type: tally
                label: 🕐 1月16日の内科
                look: cells
                columns: 4
                note: 薄い時間は満員。予約は送られません
                items[8]{text,note,count,off}:
                  "9:00",空き,,
                  "9:30",残りわずか,1,
                  "10:00",,,true
                  "10:30",空き,,
                  "11:00",,,true
                  "14:00",空き,,
                  "14:30",,,true
                  "15:00",空き,,
          - label: 小児科
            blocks[1]:
              - type: tally
                label: 🕐 1月16日の小児科
                look: cells
                columns: 4
                note: 薄い時間は満員。予約は送られません
                items[4]{text,note,count,off}:
                  "9:00",,,true
                  "10:00",,,true
                  "14:00",空き,,
                  "15:30",空き,,
          - label: 皮膚科
            blocks[1]:
              - type: notice
                tone: warn
                title: 今週は満員です
                text: 来週の枠は月曜の9時に開きます。
      - type: tool-screen
        pattern: calendar
        year: 2027
        month: 1
        events[3]{day,title,id}:
          16,"内科 9:30",v1
          18,休診,v2
          30,午前のみ,v3
      - type: notice
        tone: info
        title: 受付について
        text: 予約の10分前までに受付へお越しください。
```

---

```toon
ui-mock:
  title: デジタル診察券
  chrome: phone
  theme: light
  parts[8]:
    - kind: appbar
      leading: ☰
      title: 診察券
      actions[1]: 🔔
    - kind: card
      title: こもれびクリニック
      text: 診察券番号 000-0000・山田 太郎 様
      note: 内科
      tone: info
    - kind: barcode
      text: 受付機にかざしてください（見本）
    - kind: text
      text: 42番
      look: display
    - kind: stats
      items[3]{label,value}:
        診察中,38番
        あと,4人
        目安,約20分
    - kind: progress
      text: 順番まで
      value: 70
    - kind: rows
      items[3]{text,icon,note}:
        次の予約,📅,"1/30 9:30"
        会計の履歴,🧾,3件
        問診票を書く,✎,未記入
    - kind: nav
      selected: 1
      items[4]{label,icon}:
        診察券,🪪
        予約,📅
        順番,⏳
        設定,⚙
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 🪪 デジタル診察券
    blocks[4]:
      - type: card
        title: こもれびクリニック
        text: 診察券番号 000-0000・山田 太郎 様
        note: 内科
      - type: stats
        items[3]:
          - [2]: 受付番号,"42"
          - [2]: 診察中,"38"
          - [2]: あと,4人
      - type: progress
        shape: ticks
        label: 順番まで
        value: 38
        maximum: 42
      - type: list
        items[3]{icon,text,note,href}:
          📅,次の予約,"1/30 9:30",
          🧾,会計の履歴,3件,
          ✎,問診票を書く,未記入,
```

---

```toon
ui-mock:
  title: おくすり手帳
  chrome: phone
  theme: light
  parts[8]:
    - kind: appbar
      leading: ☰
      title: おくすり手帳
      actions[2]: 🔍,⋯
    - kind: tabs
      selected: 1
      items[3]: 記録,きょう,薬局
    - kind: divider
      text: 2027年1月9日・こもれび薬局
    - kind: card
      title: ミカリン錠（架空）
      text: 14日分
      note: 内科
    - kind: card
      title: ソラミント点眼液（架空）
      text: 1本
      note: 眼科
    - kind: checklist
      items[3]{text,checked}:
        朝の分を記録,true
        昼の分を記録,true
        夜の分を記録,false
    - kind: accordion
      items[2]{text,open}:
        薬局からのお知らせ,false
        アレルギーの記録,false
    - kind: fab
      icon: ▣
      label: 読み取る
      tone: accent
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 💊 おくすり手帳
    blocks[1]:
      - type: tabs
        tabs[3]:
          - label: 📖 記録
            blocks[2]:
              - type: table
                caption: もらった薬（名前は架空）
                headers[3]: 日付,名前,日数
                rows[3]:
                  - [3]: 1/9,ミカリン錠,14日分
                  - [3]: 1/9,ソラミント点眼液,1本
                  - [3]: 12/12,ユズノール顆粒,7日分
              - type: accordion
                items[2]{text,note,open}:
                  薬局からのお知らせ,年始は1月4日から開きます。,
                  アレルギーの記録,記録はありません。,
          - label: ☑ きょう
            blocks[1]:
              - type: checklist
                title: きょうの記録
                items[3]{text,checked,note}:
                  朝の分を記録,true,"7:30"
                  昼の分を記録,true,"12:40"
                  夜の分を記録,,
          - label: 🏪 薬局
            blocks[1]:
              - type: kv
                rows[3]:
                  - [2]: かかりつけ,こもれび薬局
                  - [2]: 電話,000-0000-0000
                  - [2]: 営業,"9:00 から 18:30"
```

---

```toon
ui-mock:
  title: 駐車場の空き状況
  chrome: phone
  theme: dark
  parts[9]:
    - kind: input
      leading: 🔍
      text: みなと駅の近く
      trailing: ◎
    - kind: segments
      selected: 2
      items[3]: 1階,2階,屋上
    - kind: cells
      rows[3]:
        - [12]: 1,2,3,4,5,6,7,8,9,10,♿11,♿12
        - [12]: "","","","","","","","","","","",""
        - [12]: 13,14,15,16,17,18,19,20,21,22,23,24
      off[15]: "1","2","4","7","8","9","13","16","17","18","20","21","22","24","♿12"
      tones[2]{cell,tone}:
        ♿11,info
        ♿12,info
    - kind: text
      text: 2階 A列（入口側）・線で消したマスは駐車中、♿ は優先
      look: muted
    - kind: bars
      items[3]{label,value,note,tone}:
        1階,97,空き 2,danger
        2階,73,空き 16,warning
        屋上,53,空き 30,success
    - kind: stats
      items[3]{label,value}:
        空き,"48"
        満車率,74%
        30分,220円
    - kind: rows
      items[3]{text,icon,note}:
        みなと駅前パーキング,Ｐ,空き 48
        市民ホール駐車場,Ｐ,空き 3
        海岸通りパーキング,Ｐ,満車
    - kind: toggle
      text: 空きのある所だけ
      on: true
    - kind: nav
      selected: 1
      items[3]{label,icon}:
        地図,⌖
        一覧,☰
        履歴,◷
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 🅿 駐車場の空き状況
    blocks[3]:
      - type: switch
        label: 空きのある所だけ
        blocks[1]:
          - type: list
            items[2]{icon,text,note,href}:
              Ｐ,みなと駅前パーキング,空き 48,
              Ｐ,市民ホール駐車場,空き 3,
        off[1]:
          - type: list
            items[3]{icon,text,note,href}:
              Ｐ,みなと駅前パーキング,空き 48,
              Ｐ,市民ホール駐車場,空き 3,
              Ｐ,海岸通りパーキング,満車,
      - type: tabs
        look: segments
        tabs[3]:
          - label: 1階
            blocks[1]{type,shape,label,value,maximum}:
              progress,waffle,駐車中,58,60
          - label: 2階
            blocks[1]{type,shape,label,value,maximum}:
              progress,waffle,駐車中,44,60
          - label: 屋上
            blocks[1]{type,shape,label,value,maximum}:
              progress,waffle,駐車中,34,64
      - type: table
        caption: 料金
        headers[2]: 区分,料金
        rows[2]:
          - [2]: 30分ごと,220円
          - [2]: 1日の上限,"1,320円"
```

---

```toon
ui-mock:
  title: EV充電スタンド
  chrome: panel
  window_title: ⚡ 充電器 3 番（見本）
  theme: dark
  parts[8]:
    - kind: radio
      selected: 1
      items[2]: 急速 50kW,普通 6kW
    - kind: text
      text: 64%
      look: display
    - kind: progress
      text: 充電中
      value: 64
    - kind: stats
      items[4]{label,value}:
        出力,48 kW
        経過,18分
        充電量,14.2 kWh
        料金,781円
    - kind: image
      lines[2]:
        - [6]: 0,60,0,0,180,0
        - [12]: 0,5,12,40,30,50,120,50,150,49,180,48
      dots[1]:
        - [3]: 180,48,3
      labels[4]{x,y,text}:
        6,-8,0分
        90,-8,9分
        172,-8,18分
        160,38,48 kW
      text: 出力の推移（kW）
    - kind: slider
      text: ここまで充電する
      value: 80
    - kind: toast
      icon: ⏳
      tone: info
      text: 80% まで あと約9分
    - kind: buttons
      items[1]{label,tone,mark}:
        ■ 充電を止める,danger,cursor
```

---

```toon
blocks[1]:
  - type: screen
    chrome: window
    title: ⚡ EV充電スタンド
    blocks[3]:
      - type: tabs
        look: segments
        tabs[2]:
          - label: ⚡ 急速 50kW
            blocks[2]:
              - type: progress
                shape: ring
                label: 充電中
                value: 64
                maximum: 100
              - type: stats
                items[4]:
                  - [2]: 出力,48 kW
                  - [2]: 経過,18分
                  - [2]: 充電量,14.2 kWh
                  - [2]: 料金,781円
          - label: 🔌 普通 6kW
            blocks[1]:
              - type: notice
                tone: info
                title: 空いています
                text: コネクターを差すと始まります。
      - type: output
        text: "50┤  ╭──────────╮\n40┤ ╭╯          ╰──╮\n30┤╭╯              ╰──●\n  └┬─────┬─────┬─────┬──\n   0     6     12    18 分"
      - type: notice
        tone: info
        title: もうすぐ
        text: 80% まで あと約9分です。
```

---

```toon
ui-mock:
  title: 駅の券売機
  chrome: panel
  window_title: きっぷうりば 2番（見本）
  theme: dark
  parts[8]:
    - kind: text
      text: きっぷをお選びください
      look: heading
    - kind: segments
      selected: 1
      items[4]: きっぷ,回数券,定期券,チャージ
    - kind: cells
      look: keys
      rows[2]:
        - [4]: 150,180,210,240
        - [4]: 280,320,360,410
      chosen[1]: "320"
    - kind: cells
      look: keys
      rows[1]:
        - [4]: 1枚,2枚,3枚,4枚
      chosen[1]: 2枚
    - kind: toggle
      text: こども
      on: false
    - kind: pairs
      items[3]{label,value,look}:
        320円 × 2枚,640円,
        投入,"1,000円",
        おつり,360円,total
    - kind: select
      text: 🌐
      items[1]: 日本語
    - kind: buttons
      items[3]{label,tone,mark}:
        とりけし,danger,
        領収書,neutral,
        発券,success,cursor
```

---

```toon
blocks[1]:
  - type: screen
    chrome: window
    title: 🎫 駅の券売機
    blocks[2]:
      - type: tabs
        look: segments
        tabs[3]:
          - label: 🎫 きっぷ
            blocks[1]:
              - type: tally
                label: 🎫 みなと駅から
                unit: 円
                note: 駅も運賃も架空の見本です。きっぷは出ません
                items[6]{icon,text,note,value,most,count}:
                  🧑,みどり町,おとな,150,6,
                  🧑,市民ホール前,おとな,210,6,
                  🧑,はるかぜ空港,おとな,320,6,2
                  🧑,しおさい温泉,おとな,410,6,
                  🧒,はるかぜ空港,こども,160,6,
                  🧒,しおさい温泉,こども,210,6,
          - label: 🎟 回数券
            blocks[1]:
              - type: kv
                rows[2]:
                  - [2]: 11枚つづり,10枚分の運賃
                  - [2]: 有効期間,3か月
          - label: 💳 チャージ
            blocks[1]:
              - type: tally
                label: 💳 チャージする額
                unit: 円
                items[3]{icon,text,value,most,count}:
                  ＋,"1,000円",1000,9,
                  ＋,"3,000円",3000,3,
                  ＋,"5,000円",5000,2,
      - type: notice
        tone: info
        title: 投入できるお金
        text: 千円札と硬貨が使えます。おつりは発券と一緒に出ます。
```

---

```toon
ui-mock:
  title: ATMの引き出し
  chrome: panel
  window_title: みかん銀行 ATM（見本）
  theme: light
  parts[8]:
    - kind: stepper
      selected: 3
      items[4]: カード,暗証番号,金額,受け取り
    - kind: text
      text: お引き出しの金額を入力してください
      look: heading
    - kind: text
      text: "30,000 円"
      look: display
    - kind: text
      text: 1回 50万円まで・手数料 0円
      look: muted
    - kind: cells
      look: keys
      rows[4]:
        - [4]: 7,8,9,万
        - [4]: 4,5,6,千
        - [4]: 1,2,3,円
        - [4]: 0,00,訂正,確認
      chosen[1]: 確認
      tones[2]{cell,tone}:
        訂正,warning
        確認,success
    - kind: chip
      text: 1万円
    - kind: chip
      text: 3万円
    - kind: buttons
      items[2]{label,tone,mark}:
        とりけし,danger,
        確認,success,cursor
```

---

```toon
blocks[1]:
  - type: screen
    chrome: window
    title: 🏧 ATMの引き出し
    blocks[3]:
      - type: stepper
        label: お引き出しの流れ
        current: 3
        steps[4]{label,note}:
          カード,済み
          暗証番号,済み
          金額,お札の枚数で決める
          受け取り,
      - type: tally
        label: 💴 引き出す金額
        unit: 円
        note: 銀行も口座も架空の見本です。お金は動きません
        items[2]{icon,text,note,value,most,count}:
          💴,1万円札,9枚まで,10000,9,3
          💵,千円札,9枚まで,1000,9,
      - type: notice
        tone: info
        title: 手数料
        text: この時間の手数料は 0円です。
```

---

```toon
ui-mock:
  title: セルフレジ
  chrome: panel
  window_title: セルフレジ 4 番（見本）
  theme: light
  parts[8]:
    - kind: stepper
      selected: 1
      items[3]: 読み取り,支払い,レシート
    - kind: toast
      icon: ▣
      tone: info
      text: 商品のバーコードを読み取ってください
    - kind: table
      rows[5]:
        - [3]: 商品,数,金額
        - [3]: 食パン 6枚切り,"1",198円
        - [3]: 牛乳 1L,"2",476円
        - [3]: りんご,"3",384円
        - [3]: レジ袋 大,"1",5円
    - kind: pairs
      items[3]{label,value,look}:
        小計 7点,"1,063円",
        値引き,−30円,
        合計,"1,033円",total
    - kind: rows
      items[2]{text,icon,note}:
        バーコードのない商品,🍎,さがす
        マイバッグを使う,👜,
    - kind: radio
      items[4]: 現金,カード,電子マネー,コード払い
    - kind: field
      label: ポイントカード
      text: 読み取り済み
      note: 10 ポイントがつきます
    - kind: buttons
      items[3]{label,tone,mark}:
        店員を呼ぶ,warning,
        1点とりけし,neutral,
        お会計へ,accent,cursor
```

---

```toon
blocks[1]:
  - type: screen
    chrome: window
    title: 🛒 セルフレジ
    blocks[4]:
      - type: stepper
        label: お会計の流れ
        current: 1
        steps[3]{label,note}:
          読み取り,バーコードをかざす
          支払い,方法を選ぶ
          レシート,
      - type: tally
        label: 🛒 読み取った商品
        unit: 円
        note: 数を変えると合計が変わります。支払いは行われません
        items[5]{icon,text,note,value,most,count}:
          🍞,食パン 6枚切り,198円,198,9,1
          🥛,牛乳 1L,238円,238,9,2
          🍎,りんご,128円,128,9,3
          👜,レジ袋 大,5円,5,9,1
          🏷,まとめ買いの値引き,りんご3個,-30,,1
      - type: tabs
        look: segments
        tabs[3]:
          - label: 💴 現金
            blocks[1]{type,text}:
              text,紙幣と硬貨を投入口に入れてください。
          - label: 💳 カード
            blocks[1]{type,text}:
              text,カードを読み取り機に差してください。
          - label: 📱 コード払い
            blocks[1]{type,text}:
              text,スマホのコードを読み取り機にかざしてください。
      - type: dialog
        label: 🙋 店員を呼ぶ
        title: 店員を呼びました
        note: そのままお待ちください。年齢確認の商品もこちらで対応します。
```

---

```toon
ui-mock:
  title: 行政手続きのオンライン申請
  chrome: browser
  window_title: shinsei.example.com/tenkyo
  theme: light
  parts[9]:
    - kind: breadcrumb
      items[3]: 手続き一覧,引っ越し,転入の届出
    - kind: stepper
      selected: 2
      items[4]: 本人確認,入力,書類,送信
    - kind: progress
      text: 入力の進み具合
      value: 50
    - kind: field
      label: 新しい住所（必須）
      text: みなと市みどり町 0-0-0
    - kind: field
      label: 引っ越した日（必須）
      text: 2027/13/01
      note: 日付を正しく入力してください
      invalid: true
    - kind: select
      text: 世帯
      items[2]: 世帯主,2人
    - kind: checklist
      items[3]{text,checked}:
        本人確認書類の写真,true
        転出証明書,false
        委任状（代理のとき）,false
    - kind: toast
      icon: 💾
      tone: success
      text: 入力内容を一時保存しました
    - kind: buttons
      items[3]{label,tone,mark}:
        戻る,neutral,
        一時保存,neutral,
        次へ,accent,cursor
```

---

```toon
blocks[1]:
  - type: screen
    chrome: browser
    title: 🏛 行政手続きのオンライン申請
    blocks[6]:
      - type: breadcrumb
        items[3]{label,href}:
          手続き一覧,"#"
          引っ越し,"#"
          転入の届出,""
      - type: stepper
        label: 申請の流れ
        current: 2
        steps[4]{label,note}:
          本人確認,済み
          入力,住所と日付
          書類,写真を添える
          送信,
      - type: notice
        tone: warn
        title: 入力を確かめてください
        text: 引っ越した日の日付が正しくありません。
      - type: checklist
        title: 用意する書類
        items[3]{text,checked,note}:
          本人確認書類の写真,true,
          転出証明書,,前の市区町村でもらう
          委任状,,代理のときだけ
      - type: accordion
        one: true
        items[3]{text,note,open}:
          いつまでに届け出ますか？,引っ越した日から14日以内です。,true
          窓口でも手続きできますか？,市民課の窓口で平日に受け付けます。,
          途中でやめたら？,一時保存した内容は30日間残ります。,
      - type: pager
        prev: 本人確認
        prev_href: "#"
        next: 書類
        next_href: "#"
```

---

```toon
ui-mock:
  title: 図書館の貸出状況
  chrome: phone
  theme: light
  parts[7]:
    - kind: appbar
      leading: ☰
      title: みなと市立図書館
      actions[2]: 🔍,▣
    - kind: tabs
      selected: 1
      items[3]: 借りている,予約,履歴
    - kind: stats
      items[3]{label,value}:
        貸出中,3 / 10
        予約,"2"
        延滞,"0"
    - kind: bars
      items[3]{label,value,note,tone}:
        📕 星をめぐる旅,86,1/18 まで・あと2日,danger
        📗 はじめての天体観測,36,1/25 まで・あと9日,success
        📘 海辺の料理帖,36,1/25 まで・あと9日,success
    - kind: card
      title: 予約の本が届きました
      text: 月夜の図鑑・中央館カウンター
      note: 1/23 まで取り置き
      action: 場所を見る
      tone: success
    - kind: buttons
      items[2]{label,tone,mark}:
        まとめて延長,accent,cursor
        貸出カード,neutral,
    - kind: nav
      selected: 2
      items[4]{label,icon}:
        さがす,🔍
        マイ本棚,📚
        お知らせ,🔔
        設定,⚙
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 📚 図書館の貸出状況
    blocks[2]:
      - type: stats
        items[3]:
          - [2]: 貸出中,3 / 10
          - [2]: 予約,"2"
          - [2]: 延滞,"0"
      - type: tabs
        tabs[3]:
          - label: 📕 借りている
            blocks[2]:
              - type: table
                caption: 返却期限
                headers[3]: 本,期限,延長
                rows[3]:
                  - [3]: 星をめぐる旅,1/18,できます
                  - [3]: はじめての天体観測,1/25,できます
                  - [3]: 海辺の料理帖,1/25,予約あり
              - type: dialog
                label: 🔁 まとめて延長
                title: 2冊を延長します
                note: 星をめぐる旅と、はじめての天体観測の期限が2週間のびます。予約のある本は延長できません。
          - label: 🔖 予約
            blocks[1]:
              - type: list
                items[2]{icon,text,note,href}:
                  ✓,月夜の図鑑,受け取れます,
                  ⏳,森のパン屋さん,3人待ち,
          - label: ◷ 履歴
            blocks[1]:
              - type: list
                items[3]{icon,text,note,href}:
                  📗,雨の日のスケッチ,12/20 返却,
                  📘,小さな畑のつくり方,12/20 返却,
                  📙,やさしい星座入門,12/6 返却,
```

---

```toon
ui-mock:
  title: 防災速報
  chrome: phone
  theme: dark
  parts[8]:
    - kind: statusbar
      time: "5:12"
      icons[3]: 🔔,📶,🔋
    - kind: toast
      icon: ⚠
      tone: danger
      text: 大雨警報・みなと市（5時10分発表）
    - kind: card
      title: 警戒レベル 3
      text: 高齢の方などは避難を始めてください
      note: これは訓練用の見本です
      tone: warning
    - kind: canvas
      text: いまの雨（░ 弱い ▒ 強い ▓ 非常に強い）
      lines[5]:
        - "┌──────────────────────────┐"
        - "│ ░░░▒▒▒▓▓▓▒▒░░            │"
        - "│  ░░▒▒▓▓▓◉▓▒▒░░   みなと市 │"
        - "│    ░░▒▒▒▒▒░░░            │"
        - "└──────────────────────────┘"
    - kind: bars
      items[3]{label,value,note,tone}:
        いま,53,42 mm,warning
        1時間後,69,55 mm,danger
        3時間後,15,12 mm,info
    - kind: rows
      items[3]{text,icon,note}:
        みどり小学校,🏫,400m・開設
        市民ホール,🏛,1.2km・開設
        海岸公園,🌳,使えません
    - kind: toggle
      text: この地域の通知
      on: true
    - kind: buttons
      items[2]{label,tone,mark}:
        避難所への道,accent,cursor
        家族に知らせる,neutral,
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 🚨 防災速報
    blocks[4]:
      - type: notice
        tone: block
        title: 大雨警報・みなと市
        text: 警戒レベル 3。これは訓練用の見本です。
      - type: tabs
        look: segments
        tabs[3]:
          - label: いま
            blocks[1]:
              - type: stats
                items[2]:
                  - [2]: 1時間の雨量,42 mm
                  - [2]: 川の水位,3.1 m
          - label: 1時間後
            blocks[1]:
              - type: stats
                items[2]:
                  - [2]: 1時間の雨量,55 mm
                  - [2]: 川の水位,3.6 m
          - label: 3時間後
            blocks[1]:
              - type: stats
                items[2]:
                  - [2]: 1時間の雨量,12 mm
                  - [2]: 川の水位,3.2 m
      - type: filter
        one: true
        label: 避難所
        tags[2]: 開設,使えません
        items[3]{icon,text,tags,href}:
          🏫,みどり小学校 400m,開設,
          🏛,市民ホール 1.2km,開設,
          🌳,海岸公園,使えません,
      - type: checklist
        title: 持ち出すもの
        items[4]{text,checked,note}:
          飲み水,true,
          懐中電灯,true,
          モバイルバッテリー,,
          常備している薬と手帳,,
```

---

```toon
ui-mock:
  title: 宅配ロッカーの受け取り
  chrome: panel
  window_title: 📦 みどり町ロッカー（見本）
  theme: light
  parts[6]:
    - kind: stepper
      selected: 2
      items[3]: 番号入力,とびらが開く,受け取り
    - kind: columns
      items[2]:
        - title: とびら
          wide: true
          parts[2]:
            - kind: cells
              look: grid
              rows[3]:
                - [5]: 01,04,07,10,13
                - [5]: 02,05,08,11,14
                - [5]: 03,06,09,12,15
              chosen[1]: "07"
              tones[2]{cell,tone}:
                "07",success
                "11",info
            - kind: text
              text: 太い枠の 07 番が開きました。11 番にも荷物があります
              look: muted
        - title: 受け取り番号（6けた）
          parts[2]:
            - kind: text
              text: ●●●●●●
              look: display
            - kind: cells
              look: keys
              rows[4]:
                - [3]: 1,2,3
                - [3]: 4,5,6
                - [3]: 7,8,9
                - [3]: 消す,0,決定
    - kind: toast
      icon: ✓
      tone: success
      text: 荷物を取り出して、とびらを閉めてください
    - kind: text
      text: 保管期限 1月19日 まで・残り 1 個
      look: muted
    - kind: text
      text: 番号は通知メールに書かれています
      look: muted
    - kind: buttons
      items[2]{label,tone,mark}:
        もう1個受け取る,accent,cursor
        終わる,neutral,
```

---

```toon
blocks[1]:
  - type: screen
    chrome: window
    title: 📦 宅配ロッカーの受け取り
    blocks[3]:
      - type: stepper
        label: 受け取りの流れ
        current: 2
        steps[3]{label,note}:
          番号入力,通知メールの6けた
          とびらが開く,開けるとびらを選ぶ
          受け取り,とびらを閉める
      - type: tally
        label: 📦 開けるとびら
        look: cells
        columns: 5
        note: 選べるのは自分の荷物が入った 07 番と 11 番だけ。とびらは開きません
        items[15]{text,note,count,off}:
          "01",,,true
          "04",,,true
          "07",小さな箱,1,
          "10",,,true
          "13",,,true
          "02",,,true
          "05",,,true
          "08",,,true
          "11",大きな箱,,
          "14",,,true
          "03",,,true
          "06",,,true
          "09",,,true
          "12",,,true
          "15",,,true
      - type: notice
        tone: info
        title: 保管期限
        text: 1月19日までに受け取ってください。
```

---

```toon
ui-mock:
  title: イベントのチケット
  chrome: phone
  theme: dark
  parts[8]:
    - kind: appbar
      leading: ‹
      title: マイチケット
      actions[1]: ⤴
    - kind: segments
      selected: 1
      items[2]: 1枚目,2枚目
    - kind: image
      art: 🎪
      text: 星空フェスティバル 2027
    - kind: pairs
      items[3]{label,value,look}:
        日時,"2/11 開場 16:00 開演 17:00",
        会場,みなと市民ホール,
        座席,1階 C列 14番,total
    - kind: barcode
      look: qr
      text: 入場口でこの画面を見せてください（見本）
    - kind: toast
      icon: ℹ
      tone: info
      text: 画面の写しでは入場できません
    - kind: pagination
      count: 2
      selected: 1
    - kind: buttons
      items[2]{label,tone,mark}:
        同行者に渡す,accent,cursor
        会場への道,neutral,
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 🎪 イベントのチケット
    blocks[3]:
      - type: tabs
        look: segments
        tabs[2]:
          - label: 🎫 1枚目
            blocks[1]:
              - type: kv
                rows[4]:
                  - [2]: 公演,星空フェスティバル 2027
                  - [2]: 日時,"2/11 開場 16:00 開演 17:00"
                  - [2]: 会場,みなと市民ホール
                  - [2]: 座席,1階 C列 14番
          - label: 🎫 2枚目
            blocks[1]:
              - type: kv
                rows[4]:
                  - [2]: 公演,星空フェスティバル 2027
                  - [2]: 日時,"2/11 開場 16:00 開演 17:00"
                  - [2]: 会場,みなと市民ホール
                  - [2]: 座席,1階 C列 15番
      - type: notice
        tone: info
        title: 入場について
        text: 画面の写しでは入場できません。
      - type: accordion
        items[2]{text,note,open}:
          同行者に渡すには？,2枚目を選び、相手のメールアドレスへ送ります。,
          行けなくなったら？,公演の3日前まで払い戻しができます。,
```

---

```toon
ui-mock:
  title: レンタカーの車種選び
  chrome: browser
  window_title: rentacar.example.com/cars
  theme: light
  parts[7]:
    - kind: breadcrumb
      items[3]: 日時と店舗,車種,オプション
    - kind: select
      text: 出発
      items[3]: みなと駅前店,"1/16 10:00","1/17 18:00"
    - kind: chip
      text: 🚭 禁煙
    - kind: chip
      text: 👥 5人まで
    - kind: gallery
      columns: 3
      items[3]{title,note,art,tone}:
        軽,"5,500円から",🚗,neutral
        コンパクト,"7,150円から",🚙,accent
        ミニバン,"13,200円から",🚐,neutral
    - kind: checklist
      items[3]{text,checked}:
        "免責補償 1,100円",true
        "チャイルドシート 550円",false
        "ETCカード 330円",true
    - kind: pairs
      items[3]{label,value,look}:
        コンパクト 2日,"14,300円",
        オプション,"1,430円",
        合計,"15,730円",total
```

---

```toon
blocks[1]:
  - type: screen
    chrome: browser
    title: 🚗 レンタカーの車種選び
    blocks[3]:
      - type: breadcrumb
        items[3]{label,href}:
          日時と店舗,"#"
          車種,""
          オプション,"#"
      - type: filter
        label: 条件でしぼる
        tags[3]: 👥 5人まで,👪 7人まで,🚭 禁煙
        items[4]{icon,text,tags,href}:
          🚗,"軽 5,500円から",🚭 禁煙,
          🚙,"コンパクト 7,150円から",👥 5人まで|🚭 禁煙,
          🚘,"セダン 9,900円から",👥 5人まで,
          🚐,"ミニバン 13,200円から",👪 7人まで|🚭 禁煙,
      - type: tally
        label: 🧾 日数とオプション
        unit: 円
        note: 店も料金も架空の見本です。数は借りる日数（9日まで）
        items[6]{icon,text,note,value,most,count}:
          🚗,軽,1日,5500,9,
          🚙,コンパクト,1日,7150,9,2
          🚐,ミニバン,1日,13200,9,
          🛡,免責補償,1回,1100,,1
          👶,チャイルドシート,1回,550,2,
          💳,ETCカード,1回,330,,1
```

---

```toon
ui-mock:
  title: 粗大ごみの申込確認
  chrome: dialog
  window_title: 申込内容の確認
  theme: light
  parts[6]:
    - kind: table
      rows[4]:
        - [3]: 品目,数,手数料
        - [3]: いす,"2",400円
        - [3]: 本棚（高さ180cmまで）,"1",800円
        - [3]: 電子レンジ,"1",400円
    - kind: pairs
      items[3]{label,value,look}:
        収集日,1/21 水,
        受付番号,"0000",
        合計 4点,"1,600円",total
    - kind: field
      label: 出す場所
      text: 玄関先（道路に面した所）
    - kind: toast
      icon: 🏷
      tone: info
      text: 処理券を買い、受付番号を書いて貼ってください
    - kind: checklist
      items[2]{text,checked}:
        朝8時までに出します,true
        立ち会いは不要です,true
    - kind: buttons
      items[2]{label,tone,mark}:
        直す,neutral,
        この内容で申し込む,accent,cursor
```

---

```toon
blocks[1]:
  - type: screen
    chrome: browser
    title: 🛋 粗大ごみの申込
    blocks[4]:
      - type: stepper
        label: 申込の流れ
        current: 3
        steps[4]{label,note}:
          品目,数を決める
          収集日,1/21 水
          確認,
          処理券を貼る,
      - type: tally
        label: 🛋 申し込む品目
        unit: 円
        note: 品目も手数料も架空の見本です。申込は送られません
        items[5]{icon,text,note,value,most,count}:
          🪑,いす,1点 200円,200,5,2
          📚,本棚,高さ180cmまで,800,5,1
          🍱,電子レンジ,,400,5,1
          🛏,ふとん,1点 200円,200,5,
          🚲,自転車,,400,5,
      - type: checklist
        title: 出すときの約束
        items[2]{text,checked,note}:
          朝8時までに出します,true,
          処理券に受付番号を書いて貼ります,,
      - type: dialog
        label: 📮 この内容で申し込む
        title: 申込内容の確認
        note: 収集日は 1月21日（水）です。合計の額の処理券を買い、受付番号 0000 を書いて貼ってください。
```

---

```toon
ui-mock:
  title: バスの接近表示
  chrome: tv
  theme: dark
  parts[7]:
    - kind: text
      text: 🚏 みどり町二丁目・のりば 2
      look: heading
    - kind: text
      text: まもなく
      look: display
    - kind: table
      rows[4]:
        - [4]: 系統,行き先,時刻,あと
        - [4]: "12",みなと駅,"10:24",まもなく
        - [4]: "21",市民ホール,"10:31",約7分
        - [4]: "12",みなと駅,"10:44",約20分
    - kind: cells
      rows[3]:
        - [4]: 3つ前,2つ前,1つ前,ここ
        - [4]: 海岸通り,みどり小前,みどり町1丁目,二丁目
        - [4]: "","",🚌,📍
      chosen[1]: r3c3
      tones[1]{cell,tone}:
        r3c3,info
    - kind: toast
      icon: 🚌
      tone: success
      text: まもなく 12 系統 みなと駅ゆきが まいります
    - kind: toast
      icon: ⚠
      tone: warning
      text: 21 系統は 道路の混雑で 約5分 おくれています
    - kind: text
      text: "10:23 現在・♿ は低床のバスです"
      look: muted
```

---

```toon
blocks[1]:
  - type: screen
    chrome: window
    title: 🚏 バスの接近表示
    blocks[4]:
      - type: table
        caption: みどり町二丁目・のりば 2
        headers[4]: 系統,行き先,時刻,あと
        rows[3]:
          - [4]: "12",みなと駅,"10:24",まもなく
          - [4]: "21",市民ホール,"10:31",約7分
          - [4]: "12",みなと駅,"10:44",約20分
      - type: stepper
        look: timeline
        label: 12 系統 みなと駅ゆき（バスは 1つ前）
        current: 3
        steps[4]{time,label,note}:
          "10:19",海岸通り,3つ前
          "10:21",みどり小前,2つ前
          "10:23",🚌 みどり町1丁目,1つ前
          "10:24",📍 みどり町二丁目,ここ
      - type: filter
        one: true
        label: 系統でしぼる
        tags[2]: 12 系統,21 系統
        items[3]{icon,text,tags,href}:
          🚌,"10:24 みなと駅 まもなく",12 系統,
          🚌,"10:31 市民ホール 約7分",21 系統,
          🚌,"10:44 みなと駅 約20分",12 系統,
      - type: notice
        tone: warn
        title: おくれ
        text: 21 系統は道路の混雑で約5分おくれています。
```
:::
::::

## 💼 仕事・開発

::::details 23 画面（動く版 23）
:::samples 💼 仕事・開発（46）
```toon
ui-mock:
  title: カンバンボード
  chrome: window
  window_title: 開発ボード
  theme: light
  parts[6]:
    - kind: segments
      selected: 1
      items[3]: ボード,一覧,バックログ
    - kind: chip
      text: 👤 自分の担当
    - kind: chip
      text: 🏷 不具合
    - kind: columns
      items[3]:
        - title: 未着手 4
          parts[3]:
            - kind: card
              title: 検索の絞込
              note: 🏷 改善
            - kind: card
              title: 印刷の崩れ
              note: 🏷 不具合
              tone: danger
            - kind: card
              title: 月次の集計
              note: 🏷 改善
        - title: 進行中 2 / 3
          parts[3]:
            - kind: card
              title: 通知の文面
              note: 👤 佐藤
              tone: info
            - kind: card
              title: 保存の遅さ
              text: ⚠ 3日動いていません
              note: 👤 田中
              tone: warning
            - kind: text
              text: あと1枚まで
              look: muted
        - title: 完了 5
          parts[2]:
            - kind: checklist
              items[3]{text,checked}:
                画面の余白,true
                初期設定,true
                色の統一,true
            - kind: text
              text: ほか2枚
              look: muted
    - kind: toast
      icon: ⚠
      tone: warning
      text: 「保存の遅さ」が3日動いていません
    - kind: fab
      icon: ＋
      label: カード
      tone: accent
```

---

```toon
blocks[1]:
  - type: screen
    chrome: window
    title: 🗂 カンバンボード
    blocks[3]:
      - type: stats
        items[3]:
          - [2]: 未着手,4
          - [2]: 進行中,2
          - [2]: 完了,5
      - type: tool-screen
        pattern: kanban
        columns[3]:
          - id: todo
            title: 未着手
            items[3]{id,title}:
              k1,検索の絞込
              k2,印刷の崩れ
              k3,月次の集計
          - id: doing
            title: 進行中
            items[2]{id,title}:
              k4,通知の文面
              k5,保存の遅さ
          - id: done
            title: 完了
            items[3]{id,title}:
              k6,画面の余白
              k7,初期設定
              k8,色の統一
      - type: notice
        tone: warn
        title: 滞留
        text: 「保存の遅さ」が3日動いていません。
```

---

```toon
ui-mock:
  title: 課題票の詳細
  chrome: browser
  window_title: tracker.example.com/issues/128
  theme: light
  parts[3]:
    - kind: breadcrumb
      items[3]: 開発,課題,"#128"
    - kind: text
      text: 印刷すると表の右端が切れる
      look: heading
    - kind: columns
      items[2]:
        - wide: true
          parts[4]:
            - kind: bubble
              text: A4縦で5列目が欠けます。横向きなら入ります。
              side: left
              reaction: 👀
            - kind: checklist
              items[3]{text,checked}:
                再現する手順を書く,true
                列幅の計算を直す,false
                印刷の確認を足す,false
            - kind: input
              leading: 💬
              text: コメントを書く
            - kind: buttons
              items[2]{label,tone,mark}:
                コメントする,accent,cursor
                閉じる,neutral,
        - title: 詳細
          parts[4]:
            - kind: chip
              text: 🟢 オープン
            - kind: chip
              text: 🏷 不具合
            - kind: chip
              text: 👤 田中
            - kind: pairs
              items[3]{label,value}:
                優先度,高
                期限,12/25
                関連,"#131"
```

---

```toon
blocks[1]:
  - type: screen
    chrome: browser
    title: 🐞 課題票の詳細
    blocks[5]:
      - type: breadcrumb
        items[3]{label,href}:
          開発,"#"
          課題,"#"
          "#128 印刷すると表の右端が切れる",""
      - type: badges
        items[3]:
          - text: オープン
            status: pass
          - 不具合
          - 担当 田中
      - type: bubbles
        items[3]{who,text,side,reaction}:
          鈴木,A4縦で5列目が欠けます。横向きなら入ります。,,👀
          田中,列幅の合計が用紙の幅を超えていました。直します。,right,
          鈴木,お願いします。,,👍
      - type: checklist
        title: やること
        items[3]{text,checked,note}:
          再現する手順を書く,true,
          列幅の計算を直す,,
          印刷の確認を足す,,A4縦と横
      - type: kv
        rows[3]:
          - [2]: 優先度,高
          - [2]: 期限,12/25
          - [2]: 関連,"#131"
```

---

```toon
ui-mock:
  title: プルリクエストのレビュー
  chrome: browser
  window_title: code.example.com/pulls/42
  theme: light
  parts[8]:
    - kind: text
      text: "列幅の合計を用紙幅に収める #42"
      look: heading
    - kind: tabs
      selected: 3
      items[4]: 会話,コミット,変更 2,チェック
    - kind: canvas
      text: print_layout.py
      tone: info
      lines[6]:
        - " 12   def fit(cols, page):"
        - " 13 -     return cols"
        - " 13 +     total = sum(cols)"
        - " 14 +     if total <= page:"
        - " 15 +         return cols"
        - " 16 +     return scale(cols, page / total)"
    - kind: bubble
      text: 0列のときは total が 0 になりませんか？
      side: left
      reaction: 👍
    - kind: stats
      items[3]{label,value}:
        追加,"+18"
        削除,"-3"
        ファイル,"2"
    - kind: radio
      selected: 2
      items[3]: コメントだけ,承認する,修正を求める
    - kind: field
      label: まとめ
      text: 0列の扱いだけ確認してください
    - kind: buttons
      items[1]{label,tone,mark}:
        レビューを送る,success,cursor
```

---

```toon
blocks[1]:
  - type: screen
    chrome: browser
    title: 🔀 プルリクエストのレビュー
    blocks[3]:
      - type: badges
        items[3]:
          - text: チェック 3/3
            status: pass
          - "+18 / -3"
          - 2ファイル
      - type: tabs
        tabs[3]:
          - label: 💬 会話
            blocks[1]:
              - type: bubbles
                items[2]{who,text,side,reaction}:
                  鈴木,0列のときは total が 0 になりませんか？,,👍
                  田中,空ならそのまま返すようにしました。,right,
          - label: ± 変更
            blocks[2]:
              - type: output
                text: " 12   def fit(cols, page):\n 13 -     return cols\n 13 +     total = sum(cols)\n 14 +     if total <= page:\n 15 +         return cols\n 16 +     return scale(cols, page / total)"
              - type: revision
                old: return cols
                new: "return scale(cols, page / total)"
          - label: ✅ チェック
            blocks[1]:
              - type: table
                headers[2]: チェック,結果
                rows[3]:
                  - [2]: 単体テスト,合格
                  - [2]: 書式,合格
                  - [2]: 印刷の比較,合格
      - type: checklist
        title: 見るところ
        items[3]{text,checked,note}:
          0列・1列の入力,,
          用紙より狭い表は変えない,true,
          テストが足されている,true,
```

---

```toon
ui-mock:
  title: CIの実行結果
  chrome: browser
  window_title: ci.example.com/runs/3051
  theme: dark
  parts[7]:
    - kind: text
      text: "実行 #3051 · main · 4分12秒"
      look: muted
    - kind: stepper
      selected: 3
      items[4]: 取得,ビルド,テスト,配備
    - kind: timeline
      items[4]{time,text,note,state}:
        18秒,lint,✅ 合格,done
        1分40秒,build,✅ 合格,done
        2分02秒,test (3.13),❌ 2件が失敗,now
        —,deploy,⏸ 待ち,todo
    - kind: accordion
      items[2]{text,open}:
        test (3.13) のログ,true
        成果物 2件,false
    - kind: progress
      text: テスト 212 / 214 合格
      value: 99
    - kind: toast
      icon: ✕
      tone: danger
      text: 2件のテストが失敗しました
    - kind: buttons
      items[2]{label,tone,mark}:
        失敗だけ再実行,accent,cursor
        全部やり直す,neutral,
```

---

```toon
blocks[1]:
  - type: screen
    chrome: browser
    title: 🚦 CIの実行結果
    blocks[5]:
      - type: stepper
        label: "実行 #3051"
        current: 3
        steps[4]{label,note}:
          取得,6秒
          ビルド,1分40秒
          テスト,失敗
          配備,待ち
      - type: table
        caption: ジョブ
        headers[3]: ジョブ,時間,結果
        rows[4]:
          - [3]: lint,18秒,✅
          - [3]: build,1分40秒,✅
          - [3]: test (3.13),2分02秒,❌
          - [3]: deploy,—,⏸
      - type: progress
        label: テスト合格
        value: 212
        maximum: 214
      - type: accordion
        items[2]{text,note,open}:
          test (3.13) のログ,"test_fit_empty: ZeroDivisionError / test_fit_one: 幅が 0 になる",true
          成果物 2件,build.zip と coverage.xml,
      - type: notice
        tone: warn
        title: 失敗
        text: 2件のテストが失敗したため、配備は止まっています。
```

---

```toon
ui-mock:
  title: コードエディタ
  chrome: window
  window_title: print_layout.py — 帳票
  theme: dark
  parts[2]:
    - kind: columns
      items[2]:
        - title: 📁 帳票
          parts[1]:
            - kind: menu
              selected: 2
              items[5]: layout/,print_layout.py,test_layout.py,README.md,pyproject.toml
        - wide: true
          parts[5]:
            - kind: tabs
              selected: 1
              items[3]: print_layout.py,test_layout.py,README.md
            - kind: breadcrumb
              items[3]: 帳票,layout,fit
            - kind: canvas
              lines[8]:
                - " 10 │ def fit(cols, page):"
                - " 11 │     total = sum(cols)"
                - " 12 │     if total <= page:"
                - " 13 │         return cols"
                - " 14 │     ratio = page / total"
                - " 15 │     return [c * ratio for c in cols]"
                - " 16 │"
                - " 17 │ def render(table):▌"
            - kind: menu
              selected: 2
              items[4]: render,render_page,render_row,reversed
            - kind: toast
              icon: ⚠
              tone: warning
              text: 17行目 関数の本体がありません
    - kind: text
      text: ⎇ fix/print-width · UTF-8 · 行17 列19 · ⚠1
      look: muted
```

---

```toon
blocks[1]:
  - type: screen
    chrome: window
    title: 📝 コードエディタ
    blocks[2]:
      - type: tabs
        tabs[3]:
          - label: print_layout.py
            blocks[1]:
              - type: output
                text: "def fit(cols, page):\n    total = sum(cols)\n    if total <= page:\n        return cols\n    ratio = page / total\n    return [c * ratio for c in cols]"
          - label: test_layout.py
            blocks[1]:
              - type: output
                text: "def test_fit_keeps_narrow():\n    assert fit([10, 20], 100) == [10, 20]\n\ndef test_fit_scales_wide():\n    assert sum(fit([80, 80], 80)) == 80"
          - label: README.md
            blocks[1]:
              - type: text
                text: 帳票の列幅を用紙に合わせて縮めます。
      - type: badges
        items[3]:
          - fix/print-width
          - UTF-8
          - text: 問題 0
            status: pass
```

---

```toon
ui-mock:
  title: ターミナル
  chrome: window
  window_title: "~/work/report — zsh"
  theme: dark
  parts[4]:
    - kind: tabs
      selected: 1
      items[2]: zsh,サーバー
    - kind: canvas
      lines[8]:
        - "$ git status -sb"
        - "## fix/print-width"
        - " M print_layout.py"
        - "?? tests/test_layout.py"
        - "$ python -m pytest -q"
        - "......                          [100%]"
        - "6 passed in 0.42s"
        - "$ ▌"
    - kind: chip
      text: ↑ 履歴
    - kind: chip
      text: ⌃C 中断
```

---

```toon
blocks[1]:
  - type: screen
    chrome: window
    title: 💻 ターミナル
    blocks[1]:
      - type: tabs
        tabs[2]:
          - label: zsh
            blocks[1]:
              - type: output
                text: "$ git status -sb\n## fix/print-width\n M print_layout.py\n?? tests/test_layout.py\n$ python -m pytest -q\n......                          [100%]\n6 passed in 0.42s\n$"
          - label: サーバー
            blocks[1]:
              - type: output
                text: "$ python -m http.server 8080\nServing HTTP on 0.0.0.0 port 8080 ...\n127.0.0.1 - - \"GET /print HTTP/1.1\" 200 -"
```

---

```toon
ui-mock:
  title: ログビューア
  chrome: window
  window_title: ログ — 帳票サーバー
  theme: dark
  parts[8]:
    - kind: input
      leading: 🔍
      text: timeout
      trailing: ⏎
    - kind: select
      text: 期間
      items[2]: 直近1時間,すべての機器
    - kind: chip
      text: 🔴 ERROR 2
    - kind: chip
      text: 🟡 WARN 5
    - kind: chip
      text: ⚪ INFO 318
    - kind: canvas
      lines[6]:
        - "10:02:11 INFO  起動しました port=8080"
        - "10:04:37 WARN  応答が遅い 1.8s /print"
        - "10:04:52 ERROR timeout 5.0s /print"
        - "10:04:52 INFO  再試行 1/3"
        - "10:05:03 ERROR timeout 5.0s /print"
        - "10:05:20 INFO  復旧しました"
    - kind: toggle
      text: 新しい行を追いかける
      on: true
    - kind: pagination
      count: 5
      selected: 5
```

---

```toon
blocks[1]:
  - type: screen
    chrome: window
    title: 📜 ログビューア
    blocks[2]:
      - type: filter
        label: レベル
        tags[3]: 🔴 ERROR,🟡 WARN,⚪ INFO
        items[6]{icon,text,tags,href}:
          ⚪,"10:02:11 起動しました port=8080",⚪ INFO,
          🟡,"10:04:37 応答が遅い 1.8s /print",🟡 WARN,
          🔴,"10:04:52 timeout 5.0s /print",🔴 ERROR,
          ⚪,"10:04:52 再試行 1/3",⚪ INFO,
          🔴,"10:05:03 timeout 5.0s /print",🔴 ERROR,
          ⚪,"10:05:20 復旧しました",⚪ INFO,
      - type: switch
        label: 🧾 1行をくわしく
        blocks[1]:
          - type: kv
            rows[4]:
              - [2]: 時刻,"10:04:52"
              - [2]: レベル,ERROR
              - [2]: 経路,/print
              - [2]: 待ち時間,5.0秒
        off[1]:
          - type: text
            text: オンにすると、選んだ行の項目が出ます。
            muted: true
```

---

```toon
ui-mock:
  title: 監視アラートの一覧
  chrome: phone
  window_title: アラート
  theme: dark
  parts[8]:
    - kind: statusbar
      time: "03:14"
      icons[3]: 🔔,📶,🔋
    - kind: appbar
      leading: ☰
      title: アラート
      actions[2]: 🔍,⚙
    - kind: stats
      items[3]{label,value}:
        発生中,"2"
        確認済み,"1"
        復旧,"7"
    - kind: card
      title: 🔴 帳票サーバー 応答なし
      text: 3分間 応答が返っていません
      note: "03:11 から"
      action: 確認する
      tone: danger
    - kind: card
      title: 🟡 ディスク残り 12%
      text: 保管庫1 の空きが減っています
      note: "02:40 から"
      action: 確認する
      tone: warning
    - kind: canvas
      text: 応答時間（直近30分）
      lines[4]:
        - "5s┤                  ▂▆██"
        - "  ┤            ▁▂▃▅▇████"
        - "1s┤▁▁▂▁▁▂▂▁▂▃▄▅█████████"
        - "  └─────────┬─────────┬─"
    - kind: toggle
      text: 1時間だけ通知を止める
      on: false
    - kind: nav
      selected: 1
      items[4]{label,icon}:
        発生中,🔔
        履歴,◷
        当番,👤
        設定,⚙
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 🚨 監視アラートの一覧
    blocks[4]:
      - type: stats
        items[3]:
          - [2]: 発生中,2
          - [2]: 確認済み,1
          - [2]: 復旧,7
      - type: filter
        label: 状態
        one: true
        tags[3]: 🔴 重大,🟡 注意,🟢 復旧
        items[5]{icon,text,tags,href}:
          🔴,帳票サーバー 応答なし（03:11 から）,🔴 重大,
          🟡,ディスク残り 12%（02:40 から）,🟡 注意,
          🟡,待ち行列が長い（確認済み）,🟡 注意,
          🟢,証明書の期限（更新済み）,🟢 復旧,
          🟢,メモリ使用量（01:05 復旧）,🟢 復旧,
      - type: switch
        label: 🔕 1時間だけ通知を止める
        blocks[1]:
          - type: notice
            tone: warn
            title: 停止中
            text: 04:14 まで通知しません。重大なものは当番に届きます。
        off[1]:
          - type: text
            text: 通知は届く状態です。
            muted: true
      - type: stepper
        look: timeline
        label: 今夜の出来事
        current: 3
        steps[3]{time,label,note}:
          "01:05",メモリ使用量が復旧した,
          "02:40",ディスク残りが 12% を下回った,保管庫1
          "03:11",帳票サーバーが応答なしになった,3分間 応答なし
```

---

```toon
ui-mock:
  title: APIコンソール
  chrome: browser
  window_title: api.example.com/console
  theme: light
  parts[1]:
    - kind: columns
      items[2]:
        - title: 要求
          wide: true
          parts[5]:
            - kind: select
              text: メソッド
              items[2]: GET,v2
            - kind: field
              label: パス
              text: /orders?status=open&limit=2
            - kind: tabs
              selected: 1
              items[3]: パラメータ,ヘッダー,本文
            - kind: table
              rows[3]:
                - [2]: 名前,値
                - [2]: status,open
                - [2]: limit,"2"
            - kind: buttons
              items[2]{label,tone,mark}:
                送る,accent,cursor
                curl を写す,neutral,
        - title: 応答
          wide: true
          parts[3]:
            - kind: chip
              text: 🟢 200 OK
            - kind: chip
              text: ⏱ 84ms
            - kind: canvas
              text: 応答の本文
              lines[7]:
                - "{"
                - "  \"total\": 2,"
                - "  \"orders\": ["
                - "    {\"id\": 1001, \"status\": \"open\"},"
                - "    {\"id\": 1002, \"status\": \"open\"}"
                - "  ]"
                - "}"
```

---

```toon
blocks[1]:
  - type: screen
    chrome: browser
    title: 🔌 APIコンソール
    blocks[2]:
      - type: tabs
        look: select
        tabs[3]:
          - label: GET /orders
            blocks[3]:
              - type: table
                caption: パラメータ
                headers[2]: 名前,値
                rows[2]:
                  - [2]: status,open
                  - [2]: limit,2
              - type: badges
                items[2]:
                  - text: 200 OK
                    status: pass
                  - 84ms
              - type: output
                text: "{\n  \"total\": 2,\n  \"orders\": [\n    {\"id\": 1001, \"status\": \"open\"},\n    {\"id\": 1002, \"status\": \"open\"}\n  ]\n}"
          - label: GET /orders/9999
            blocks[2]:
              - type: badges
                items[2]:
                  - text: 404 Not Found
                    status: fail
                  - 31ms
              - type: output
                text: "{\n  \"error\": \"order not found\"\n}"
          - label: POST /orders
            blocks[2]:
              - type: badges
                items[2]:
                  - text: 201 Created
                    status: pass
                  - 120ms
              - type: output
                text: "{\n  \"id\": 1003,\n  \"status\": \"open\"\n}"
      - type: accordion
        items[2]{text,note,open}:
          応答ヘッダー,content-type は application/json、残り回数は 58 です。,
          curl,"curl -H 'Authorization: Bearer ***' 'https://api.example.com/orders?status=open&limit=2'",
```

---

```toon
ui-mock:
  title: データベースのテーブル閲覧
  chrome: window
  window_title: 帳票DB — orders
  theme: light
  parts[3]:
    - kind: breadcrumb
      items[3]: 帳票DB,public,orders
    - kind: columns
      items[2]:
        - title: 🗄 テーブル
          parts[1]:
            - kind: menu
              selected: 2
              items[4]: customers,orders,order_items,payments
        - wide: true
          parts[5]:
            - kind: tabs
              selected: 1
              items[3]: データ,列の定義,索引
            - kind: input
              leading: ⌕
              text: "WHERE status = 'open'"
              trailing: ▶
            - kind: table
              rows[5]:
                - [4]: id 🔑,customer,total,status
                - [4]: "1001",みかん商店,"12,800",open
                - [4]: "1002",あおば文具,"3,300",open
                - [4]: "1005",こだま印刷,"48,000",open
                - [4]: "1009",ひなた堂,"960",open
            - kind: text
              text: 4行 / 全 1,204行 · 12ms
              look: muted
            - kind: pagination
              count: 6
              selected: 1
    - kind: buttons
      items[2]{label,tone,mark}:
        ＋ 行を足す,neutral,
        CSVで出す,neutral,
```

---

```toon
blocks[1]:
  - type: screen
    chrome: window
    title: 🗄 データベースのテーブル閲覧
    blocks[3]:
      - type: breadcrumb
        items[3]{label,href}:
          帳票DB,"#"
          public,"#"
          orders,""
      - type: tabs
        tabs[3]:
          - label: データ
            blocks[1]:
              - type: table
                caption: "status = 'open' の 4行"
                headers[4]: id,customer,total,status
                rows[4]:
                  - [4]: 1001,みかん商店,"12,800",open
                  - [4]: 1002,あおば文具,"3,300",open
                  - [4]: 1005,こだま印刷,"48,000",open
                  - [4]: 1009,ひなた堂,960,open
          - label: 列の定義
            blocks[1]:
              - type: table
                headers[3]: 列,型,空を許す
                rows[4]:
                  - [3]: id,integer,いいえ
                  - [3]: customer,text,いいえ
                  - [3]: total,integer,いいえ
                  - [3]: status,text,はい
          - label: 索引
            blocks[1]:
              - type: kv
                rows[2]:
                  - [2]: orders_pkey,id（主キー）
                  - [2]: orders_status_idx,status
      - type: pager
        prev: 前の50行
        prev_href: "#"
        next: 次の50行
        next_href: "#"
```

---

```toon
ui-mock:
  title: 管理画面のユーザー一覧
  chrome: browser
  window_title: admin.example.com/users
  theme: light
  parts[8]:
    - kind: text
      text: ユーザー 24人
      look: heading
    - kind: input
      leading: 🔍
      text: 名前かメールで探す
      trailing: ⏎
    - kind: segments
      selected: 1
      items[4]: すべて,有効,招待中,停止
    - kind: table
      rows[5]:
        - [4]: 名前,役割,状態,""
        - [4]: 田中 a@example.com,管理者,🟢 有効,⋯
        - [4]: 鈴木 b@example.com,編集者,🟢 有効,⋯
        - [4]: 佐藤 c@example.com,閲覧者,✉ 招待中,⋯
        - [4]: 高橋 d@example.com,編集者,⏸ 停止,⋯
    - kind: menu
      items[4]: 役割を変える,招待を送り直す,停止する,削除する
    - kind: pagination
      count: 3
      selected: 1
    - kind: buttons
      items[2]{label,tone,mark}:
        ＋ 招待する,accent,cursor
        CSVで出す,neutral,
    - kind: toast
      icon: ✓
      tone: success
      text: 佐藤さんに招待を送りました
```

---

```toon
blocks[1]:
  - type: screen
    chrome: browser
    title: 👥 管理画面のユーザー一覧
    blocks[3]:
      - type: stats
        items[3]:
          - [2]: 有効,20
          - [2]: 招待中,3
          - [2]: 停止,1
      - type: filter
        label: 絞り込み
        tags[6]: 🟢 有効,✉ 招待中,⏸ 停止,管理者,編集者,閲覧者
        items[5]{icon,text,tags,href}:
          田,田中 a@example.com（管理者）,🟢 有効|管理者,
          鈴,鈴木 b@example.com（編集者）,🟢 有効|編集者,
          佐,佐藤 c@example.com（閲覧者）,✉ 招待中|閲覧者,
          高,高橋 d@example.com（編集者）,⏸ 停止|編集者,
          伊,伊藤 e@example.com（閲覧者）,🟢 有効|閲覧者,
      - type: menu
        label: ⋯ 選んだ人に
        items[3]{icon,text,note,href}:
          🎚,役割を変える,管理者・編集者・閲覧者,"#"
          ✉,招待を送り直す,招待中の人だけ,"#"
          ⏸,停止する,ログインできなくなります,"#"
```

---

```toon
ui-mock:
  title: 権限設定
  chrome: dialog
  window_title: 鈴木さんの権限
  theme: light
  parts[8]:
    - kind: select
      text: 役割
      items[1]: 編集者
    - kind: cells
      look: grid
      header: true
      rows[4]:
        - [4]: 対象,見る,書く,消す
        - [4]: 帳票,✅,✅,—
        - [4]: 顧客,✅,✅,—
        - [4]: 請求,—,—,—
      chosen[1]: r3c3
      tones[1]{cell,tone}:
        ✅,success
    - kind: divider
      text: 個別に足す（太い枠）
    - kind: toggle
      text: 顧客を書き換える
      on: true
    - kind: toggle
      text: 請求を見る
      on: false
    - kind: field
      label: 期限
      text: 2027-03-31
      note: 過ぎると役割の既定に戻ります
    - kind: toast
      icon: ⚠
      tone: warning
      text: 役割より広い権限が1つあります
    - kind: buttons
      items[2]{label,tone,mark}:
        取り消す,neutral,
        保存する,accent,cursor
```

---

```toon
blocks[1]:
  - type: screen
    chrome: window
    title: 🔑 権限設定
    blocks[3]:
      - type: tabs
        look: select
        tabs[3]:
          - label: 閲覧者
            blocks[1]:
              - type: table
                headers[4]: 対象,見る,書く,消す
                rows[3]:
                  - [4]: 帳票,✅,—,—
                  - [4]: 顧客,✅,—,—
                  - [4]: 請求,—,—,—
          - label: 編集者
            blocks[1]:
              - type: table
                headers[4]: 対象,見る,書く,消す
                rows[3]:
                  - [4]: 帳票,✅,✅,—
                  - [4]: 顧客,✅,—,—
                  - [4]: 請求,—,—,—
          - label: 管理者
            blocks[1]:
              - type: table
                headers[4]: 対象,見る,書く,消す
                rows[3]:
                  - [4]: 帳票,✅,✅,✅
                  - [4]: 顧客,✅,✅,✅
                  - [4]: 請求,✅,✅,—
      - type: switch
        label: ✏️ 顧客を書き換える（個別に足す）
        blocks[1]:
          - type: notice
            tone: warn
            title: 役割より広い権限
            text: この人だけ顧客を書き換えられます。期限は 2027-03-31 です。
        off[1]:
          - type: text
            text: 役割の既定どおりです。
            muted: true
      - type: dialog
        label: 💾 保存する
        title: 権限を保存しますか
        note: 鈴木さんの次の操作から反映されます。
```

---

```toon
ui-mock:
  title: 勤怠の打刻
  chrome: phone
  window_title: 打刻
  theme: light
  parts[9]:
    - kind: statusbar
      time: "18:32"
      icons[3]: 📶,🛜,🔋
    - kind: appbar
      leading: ☰
      title: 打刻
      avatar: 田
    - kind: text
      text: 12月28日（月）
      look: muted
    - kind: text
      text: "18:32"
      look: display
    - kind: segments
      selected: 1
      items[3]: 出社,在宅,外出
    - kind: buttons
      items[3]{label,tone,mark}:
        出勤,neutral,
        休憩,neutral,
        退勤,accent,cursor
    - kind: timeline
      items[4]{time,text,note,state}:
        "09:01",出勤,出社,done
        "12:00",休憩に入る,,done
        "13:00",休憩から戻る,いま仕事中,now
        —,退勤,まだ押していません,todo
    - kind: stats
      items[3]{label,value}:
        今日,"8:31"
        今月の残業,"6:20"
        有休 残り,"11日"
    - kind: nav
      selected: 1
      items[4]{label,icon}:
        打刻,◷
        月の一覧,▦
        申請,✎
        設定,⚙
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: ⏱ 勤怠の打刻
    blocks[3]:
      - type: stats
        items[3]:
          - [2]: 今日,"8:31"
          - [2]: 今月の残業,"6:20"
          - [2]: 有休 残り,11日
      - type: tabs
        look: segments
        tabs[2]:
          - label: 今日
            blocks[1]:
              - type: stepper
                look: timeline
                label: 今日の打刻
                current: 3
                steps[4]{time,label,note}:
                  "09:01",出勤した,出社
                  "12:00",休憩に入った,
                  "13:00",休憩から戻った,いま仕事中
                  "",退勤,まだ押していません
          - label: 今週
            blocks[1]:
              - type: table
                headers[4]: 日,出勤,退勤,実働
                rows[4]:
                  - [4]: 12/21 月,"09:00","18:05","8:05"
                  - [4]: 12/22 火,"09:02","19:40","9:38"
                  - [4]: 12/23 水,"08:58","18:00","8:02"
                  - [4]: 12/24 木,在宅,"18:10","8:10"
      - type: progress
        label: 今月の残業（上限20時間）
        value: 6
        maximum: 20
```

---

```toon
ui-mock:
  title: 経費精算の申請
  chrome: phone
  window_title: 経費の申請
  theme: light
  parts[9]:
    - kind: appbar
      leading: ‹
      title: 経費の申請
      actions[1]: ⋯
    - kind: stepper
      selected: 1
      items[4]: 入力,確認,承認,振込
    - kind: image
      art: 🧾
      text: 領収書_1228.jpg
    - kind: select
      text: 科目
      items[1]: 交通費
    - kind: field
      label: 金額
      text: "1,480 円"
    - kind: field
      label: 利用日
      text: ""
      note: 利用日を入れてください
      invalid: true
    - kind: field
      label: 用途
      text: 客先との打ち合わせ（往復）
    - kind: toggle
      text: 立て替え払い
      on: true
    - kind: buttons
      items[2]{label,tone,mark}:
        下書きに保存,neutral,
        確認へ進む,accent,cursor
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 🧾 経費精算の申請
    blocks[3]:
      - type: stepper
        label: 申請の流れ
        current: 2
        steps[4]{label,note}:
          入力,領収書と金額
          確認,内容を見直す
          承認,上長
          振込,翌月10日
      - type: tally
        label: 🧾 今回の申請に入れる領収書
        unit: 円
        note: 外すと合計から引かれます。申請は送られません
        items[4]{icon,text,note,value,count,off}:
          🚃,交通費,12/24 客先との打ち合わせ（往復）,1480,1,
          ☕,会議費,12/25 打ち合わせの飲み物,2200,1,
          🖊,消耗品,12/26 付箋とペン,860,1,
          🏨,宿泊費,利用日がなく、まだ選べません,9800,,true
      - type: checklist
        title: 出す前に
        items[3]{text,checked,note}:
          領収書の写真が読める,true,
          利用日が入っている,,
          用途が書いてある,true,
```

---

```toon
ui-mock:
  title: 経費の承認待ち
  chrome: browser
  window_title: keihi.example.com/approvals
  theme: light
  parts[8]:
    - kind: tabs
      selected: 1
      items[3]: 承認待ち 3,差し戻し 1,済み
    - kind: card
      title: 鈴木 · 交通費ほか 3件
      text: "4,540円 · 客先との打ち合わせ"
      note: 12/26 申請
      action: 開く
      tone: info
    - kind: card
      title: 佐藤 · 宿泊費
      text: "18,000円 · 上限 15,000円を超えています"
      note: 12/25 申請
      action: 開く
      tone: warning
    - kind: checklist
      items[3]{text,checked}:
        "鈴木 · 4,540円",true
        "佐藤 · 18,000円",false
        "伊藤 · 3,300円",true
    - kind: pairs
      items[3]{label,value,look}:
        鈴木 交通費ほか,"4,540円",
        伊藤 書籍,"3,300円",
        選んだ 2件の合計,"7,840円",total
    - kind: field
      label: コメント
      text: ""
      note: 差し戻すときは理由が要ります
    - kind: buttons
      items[2]{label,tone,mark}:
        差し戻す,neutral,
        承認する,success,cursor
    - kind: toast
      icon: ✓
      tone: success
      text: 高橋さんの申請を承認しました
```

---

```toon
blocks[1]:
  - type: screen
    chrome: browser
    title: 📥 経費の承認待ち
    blocks[3]:
      - type: tool-screen
        pattern: dashboard
        stats[3]:
          - [2]: 承認待ち,3
          - [2]: 差し戻し,1
          - [2]: 今月の合計,"82,400円"
      - type: tally
        label: ☑ まとめて承認する申請
        unit: 円
        note: 選んだ申請の件数と合計が変わります。承認は送られません
        items[3]{icon,text,note,value,count}:
          鈴,鈴木 交通費ほか 3件,12/26 客先との打ち合わせ,4540,1
          佐,佐藤 宿泊費,12/25 上限 15000円を超過,18000,
          伊,伊藤 書籍,12/24 技術書,3300,1
      - type: tool-screen
        pattern: inbox
        items[3]{id,title,meta,by}:
          e1,"交通費ほか 4,540円",客先との打ち合わせ,鈴木
          e2,"宿泊費 18,000円",上限 15000円を超過,佐藤
          e3,"書籍 3,300円",技術書,伊藤
```

---

```toon
ui-mock:
  title: 顧客管理の顧客詳細
  chrome: browser
  window_title: crm.example.com/accounts/37
  theme: light
  parts[8]:
    - kind: breadcrumb
      items[3]: 顧客,関東,みかん商店
    - kind: card
      title: みかん商店
      text: 小売 · 従業員 40人 · 担当 田中
      note: info@example.com · 000-0000-0000
      action: 編集
    - kind: stepper
      selected: 3
      items[5]: 見込み,提案,見積,契約,継続
    - kind: stats
      items[3]{label,value}:
        見積額,"48万"
        確度,"60%"
        次回,"1/8"
    - kind: tabs
      selected: 1
      items[3]: 活動,案件,連絡先
    - kind: timeline
      items[4]{time,text,note,state}:
        12/10,問い合わせを受けた,☎ 電話,done
        12/18,訪問して要件を聞いた,👣 山田店長,done
        12/24,見積書を送った,✉ 返事待ち,now
        1/8,次回の打ち合わせ,契約の条件,todo
    - kind: input
      leading: ✎
      text: メモを足す
    - kind: buttons
      items[2]{label,tone,mark}:
        予定を入れる,accent,cursor
        電話を記録,neutral,
```

---

```toon
blocks[1]:
  - type: screen
    chrome: browser
    title: 🤝 顧客管理の顧客詳細
    blocks[4]:
      - type: breadcrumb
        items[3]{label,href}:
          顧客,"#"
          関東,"#"
          みかん商店,""
      - type: stepper
        label: 商談の段階
        current: 3
        steps[5]{label,note}:
          見込み,12/10
          提案,12/18
          見積,12/24
          契約,
          継続,
      - type: stats
        items[3]:
          - [2]: 見積額,48万
          - [2]: 確度,60%
          - [2]: 次回,1/8
      - type: tabs
        tabs[3]:
          - label: 活動
            blocks[1]:
              - type: stepper
                look: timeline
                label: 活動
                current: 3
                steps[4]{time,label,note}:
                  12/10,☎ 問い合わせを受けた,電話
                  12/18,👣 訪問して要件を聞いた,山田店長
                  12/24,✉ 見積書を送った,返事待ち
                  1/8,🗓 次回の打ち合わせ,契約の条件
          - label: 案件
            blocks[1]:
              - type: table
                headers[3]: 案件,金額,段階
                rows[2]:
                  - [3]: 帳票の入れ替え,48万,見積
                  - [3]: 保守,年6万,提案
          - label: 連絡先
            blocks[1]:
              - type: list
                items[2]{icon,text,note}:
                  山,山田（店長）,yamada@example.com
                  小,小林（経理）,kobayashi@example.com
```

---

```toon
ui-mock:
  title: 在庫管理の一覧
  chrome: window
  window_title: 在庫 — 第1倉庫
  theme: light
  parts[8]:
    - kind: select
      text: 倉庫
      items[2]: 第1倉庫,すべての分類
    - kind: input
      leading: ▥
      text: 品番を読み取る・探す
      trailing: 📷
    - kind: radio
      selected: 2
      items[3]: すべて,少ないものだけ,切れたもの
    - kind: table
      rows[5]:
        - [4]: 品番,品名,在庫,発注点
        - [4]: A-101,コピー用紙 A4,"8",20 ⚠
        - [4]: A-204,トナー 黒,"2",5 ⚠
        - [4]: B-017,封筒 長3,"0",10 ✕
        - [4]: C-330,付箋,"64","30"
    - kind: bars
      items[4]{label,value,note,tone}:
        コピー用紙 A4,40,発注点の 40%,warning
        トナー 黒,40,発注点の 40%,warning
        封筒 長3,0,切れ,danger
        付箋,100,発注点の 2倍,success
    - kind: toast
      icon: ⚠
      tone: warning
      text: 3品が発注点を下回っています
    - kind: buttons
      items[3]{label,tone,mark}:
        入庫,neutral,
        出庫,neutral,
        まとめて発注,accent,cursor
    - kind: pagination
      count: 4
      selected: 1
```

---

```toon
blocks[1]:
  - type: screen
    chrome: window
    title: 📦 在庫管理の一覧
    blocks[4]:
      - type: stats
        items[3]:
          - [2]: 品目,128
          - [2]: 少ない,2
          - [2]: 切れ,1
      - type: filter
        label: 状態
        one: true
        tags[3]: ⚠ 少ない,✕ 切れ,✓ 足りている
        items[5]{icon,text,tags,href}:
          📄,A-101 コピー用紙 A4 — 在庫 8 / 発注点 20,⚠ 少ない,
          🖨,A-204 トナー 黒 — 在庫 2 / 発注点 5,⚠ 少ない,
          ✉,B-017 封筒 長3 — 在庫 0 / 発注点 10,✕ 切れ,
          🗒,C-330 付箋 — 在庫 64 / 発注点 30,✓ 足りている,
          🖊,C-412 ボールペン — 在庫 120 / 発注点 50,✓ 足りている,
      - type: progress
        shape: tank
        label: 棚の使用率
        value: 72
        maximum: 100
      - type: tally
        label: 🛒 まとめて発注
        unit: 円
        note: ＋ と － で箱の数を変えると、点数と合計が変わります。発注は送られません
        items[4]{icon,text,note,value,most,count}:
          📄,A-101 コピー用紙 A4,1箱 5冊入り,2400,9,3
          🖨,A-204 トナー 黒,1本,6800,9,3
          ✉,B-017 封筒 長3,1束 100枚,550,9,5
          🗒,C-330 付箋,足りています,320,9,
```

---

```toon
ui-mock:
  title: ビデオ会議
  chrome: window
  window_title: 週次の定例 · 00:24:10
  theme: dark
  parts[4]:
    - kind: chip
      text: 🔴 録画中
    - kind: chip
      text: 👥 4人
    - kind: columns
      items[2]:
        - wide: true
          parts[1]:
            - kind: gallery
              columns: 2
              items[4]{title,note,art,tone}:
                田中,🎙 話し中,웃,success
                鈴木,🔇,웃,neutral
                佐藤,🖥 画面を共有,▤,info
                高橋,✋ 挙手,웃,warning
        - title: 💬 チャット
          parts[3]:
            - kind: bubble
              text: 資料の3枚目をもう一度見せてください
              side: left
              reaction: 👍
            - kind: bubble
              text: 共有し直します
              side: right
              tone: info
            - kind: input
              leading: 💬
              text: 全員にメッセージ
    - kind: cells
      look: keys
      rows[1]:
        - [5]: 🎙 ミュート,📷 カメラ,🖥 共有,✋ 挙手,📞 退出
      chosen[1]: 🎙 ミュート
      tones[1]{cell,tone}:
        📞 退出,danger
```

---

```toon
blocks[1]:
  - type: screen
    chrome: window
    title: 🎥 ビデオ会議
    blocks[4]:
      - type: badges
        items[3]:
          - 🔴 録画中
          - 👥 4人
          - "00:24:10"
      - type: gallery
        label: 参加者
        items[4]{art,title,note}:
          웃,田中,🎙 話し中
          웃,鈴木,🔇 ミュート
          ▤,佐藤,🖥 画面を共有
          웃,高橋,✋ 挙手
      - type: bubbles
        items[2]{who,text,side,reaction}:
          高橋,資料の3枚目をもう一度見せてください,,👍
          佐藤,共有し直します,right,
      - type: switch
        label: 🎙 マイク
        on: false
        blocks[1]:
          - type: notice
            tone: info
            title: マイクはオン
            text: あなたの声が全員に届きます。
        off[1]:
          - type: text
            text: ミュート中です。話すときはオンにします。
            muted: true
```

---

```toon
ui-mock:
  title: 日程調整の候補投票
  chrome: browser
  window_title: chosei.example.com/p/kickoff
  theme: light
  parts[8]:
    - kind: text
      text: キックオフの日程
      look: heading
    - kind: text
      text: 1時間 · オンライン · 回答 3 / 4人
      look: muted
    - kind: cells
      look: grid
      header: true
      rows[5]:
        - [4]: 候補,田中,鈴木,佐藤
        - [4]: "1/6(水)10:00",○,△,○
        - [4]: "1/7(木)14:00",○,○,○
        - [4]: "1/8(金)16:00",×,○,△
        - [4]: "1/12(火)10:00",△,×,○
      chosen[1]: "1/7(木)14:00"
      tones[3]{cell,tone}:
        ○,success
        △,warning
        ×,danger
    - kind: toast
      icon: ★
      tone: success
      text: "いちばん合うのは 1/7 (木) 14:00"
    - kind: field
      label: 名前
      text: 高橋
    - kind: cells
      look: keys
      header: true
      rows[2]:
        - [4]: 1/6,1/7,1/8,1/12
        - [4]: △,○,×,○
      tones[3]{cell,tone}:
        ○,success
        △,warning
        ×,danger
    - kind: field
      label: ひとこと
      text: 金曜は15時以降なら可
    - kind: buttons
      items[1]{label,tone,mark}:
        回答する,accent,cursor
```

---

```toon
blocks[1]:
  - type: screen
    chrome: browser
    title: 🗓 日程調整の候補投票
    blocks[4]:
      - type: table
        caption: キックオフの日程（回答 3 / 4人）
        headers[4]: 候補,田中,鈴木,佐藤
        rows[4]:
          - [4]: 1/6 (水) 10:00,○,△,○
          - [4]: 1/7 (木) 14:00,○,○,○
          - [4]: 1/8 (金) 16:00,×,○,△
          - [4]: 1/12 (火) 10:00,△,×,○
      - type: notice
        tone: info
        title: いちばん合う候補
        text: 1/7 (木) 14:00 は全員が ○ です。
      - type: tally
        label: 🙋 行ける候補を選ぶ
        look: cells
        columns: 2
        unit: 枠
        note: 押すと選んだ枠の数が変わります。回答は送られません
        items[4]{text,note,value,count}:
          "1/6 (水) 10:00",○2 △1,1,
          "1/7 (木) 14:00",○3,1,1
          "1/8 (金) 16:00",○1 △1 ×1,1,
          "1/12 (火) 10:00",○1 △1 ×1,1,1
      - type: tool-screen
        pattern: calendar
        year: 2027
        month: 1
        events[4]{day,title,id}:
          6,候補1,d1
          7,候補2,d2
          8,候補3,d3
          12,候補4,d4
```

---

```toon
ui-mock:
  title: 表計算のシート
  chrome: window
  window_title: 12月の経費.sheet
  theme: light
  parts[7]:
    - kind: chip
      text: 𝐁
    - kind: chip
      text: ¥
    - kind: chip
      text: Σ
    - kind: input
      leading: fx
      text: "=SUM(C2:C4)"
      trailing: ✓
    - kind: cells
      look: grid
      header: true
      rows[6]:
        - [4]: "",A,B,C
        - [4]: 1,日付,科目,金額
        - [4]: 2,12/24,交通費,"1,480"
        - [4]: 3,12/25,会議費,"2,200"
        - [4]: 4,12/26,消耗品,860
        - [4]: 5,"",合計,"4,540"
      chosen[1]: r6c4
    - kind: text
      text: C5 を選択中 · 合計 4,540
      look: muted
    - kind: tabs
      selected: 1
      items[3]: 12月,11月,＋
```

---

```toon
blocks[1]:
  - type: screen
    chrome: window
    title: 🧮 表計算のシート
    blocks[1]:
      - type: tabs
        tabs[2]:
          - label: 12月
            blocks[2]:
              - type: table
                headers[3]: 日付,科目,金額
                rows[4]:
                  - [3]: 12/24,交通費,"1,480"
                  - [3]: 12/25,会議費,"2,200"
                  - [3]: 12/26,消耗品,"860"
                  - [3]: "",合計,"4,540"
              - type: kv
                rows[1]:
                  - [2]: C5,"=SUM(C2:C4)"
          - label: 11月
            blocks[1]:
              - type: table
                headers[3]: 日付,科目,金額
                rows[3]:
                  - [3]: 11/05,交通費,"640"
                  - [3]: 11/19,書籍,"3,300"
                  - [3]: "",合計,"3,940"
```

---

```toon
ui-mock:
  title: 社内Wikiの記事
  chrome: browser
  window_title: wiki.example.com/dev/release
  theme: light
  parts[5]:
    - kind: input
      leading: 🔍
      text: Wikiを探す
    - kind: breadcrumb
      items[3]: 開発,手順,リリースの手順
    - kind: columns
      items[2]:
        - title: 📂 手順
          parts[1]:
            - kind: menu
              selected: 2
              items[4]: ビルドの手順,リリースの手順,障害対応の手順,配備の仕組み
        - wide: true
          parts[5]:
            - kind: text
              text: リリースの手順
              look: heading
            - kind: text
              text: 最終更新 12/22 田中 · 版 14 · 👁 86
              look: muted
            - kind: toast
              icon: ℹ
              tone: info
              text: 毎週木曜の15時に行います
            - kind: lines
              count: 3
            - kind: accordion
              items[3]{text,open}:
                1. 前日の準備,true
                2. 当日の流れ,false
                3. うまくいかないとき,false
    - kind: rows
      items[2]{text,icon,note}:
        配備の仕組み,📄,関連
        障害の連絡先,📄,関連
    - kind: buttons
      items[2]{label,tone,mark}:
        ✎ 編集,accent,
        履歴,neutral,
```

---

```toon
blocks[1]:
  - type: screen
    chrome: browser
    title: 📚 社内Wikiの記事
    blocks[6]:
      - type: breadcrumb
        items[3]{label,href}:
          開発,"#"
          手順,"#"
          リリースの手順,""
      - type: notice
        tone: info
        title: いつ
        text: 毎週木曜の15時に行います。
      - type: accordion
        one: true
        items[3]{text,note,open}:
          1. 前日の準備,変更の一覧をまとめ、担当と戻し方を決めます。,true
          2. 当日の流れ,チェックが緑なのを見てから配備し、10分ようすを見ます。,
          3. うまくいかないとき,前の版に戻し、チャットの障害スレッドに書きます。,
      - type: tool-screen
        pattern: history
        entries[2]{id,when,who,field,old,new}:
          w1,12/22 11:40,田中,実施の時刻,14時,15時
          w2,12/15 09:12,鈴木,ようすを見る時間,5分,10分
      - type: list
        items[2]{icon,text,note,href}:
          📄,配備の仕組み,関連,"#"
          📄,障害の連絡先,関連,"#"
      - type: pager
        prev: ビルドの手順
        prev_href: "#"
        next: 障害対応の手順
        next_href: "#"
        up: 手順
        up_href: "#"
```

---

```toon
ui-mock:
  title: チャットのスレッド
  chrome: phone
  window_title: スレッド
  theme: light
  parts[9]:
    - kind: appbar
      leading: ‹
      title: "スレッド #開発"
      actions[2]: 🔔,⋯
    - kind: bubble
      text: 木曜のリリース、帳票の修正も入れますか？
      side: left
      reaction: 👀
    - kind: divider
      text: 3件の返信
    - kind: bubble
      text: テストが通れば入れたいです
      side: left
    - kind: bubble
      text: 今 CI を回しています。10分ください
      side: right
      tone: info
    - kind: bubble
      text: 通りました ✅
      side: right
      tone: info
      reaction: 🎉
    - kind: toggle
      text: チャンネルにも投稿する
      on: false
    - kind: input
      leading: ＋
      text: 返信する
      trailing: ➤
    - kind: text
      text: 鈴木さんが入力中…
      look: muted
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 🧵 チャットのスレッド
    blocks[4]:
      - type: bubbles
        items[1]{who,text,side,reaction}:
          佐藤,木曜のリリース、帳票の修正も入れますか？,,👀
      - type: divider
        text: 3件の返信
      - type: bubbles
        items[3]{who,text,side,reaction}:
          鈴木,テストが通れば入れたいです,,
          わたし,今 CI を回しています。10分ください,right,
          わたし,通りました ✅,right,🎉
      - type: switch
        label: 📌 スレッドの要点
        blocks[1]:
          - type: notice
            tone: info
            title: 決まったこと
            text: 帳票の修正は木曜のリリースに入れます。
        off[1]:
          - type: text
            text: オンにすると、決まったことが出ます。
            muted: true
```

---

```toon
ui-mock:
  title: ガントチャート
  chrome: window
  window_title: 帳票の入れ替え — 工程
  theme: light
  parts[8]:
    - kind: segments
      selected: 2
      items[3]: 日,週,月
    - kind: select
      text: 表示
      items[2]: 全員,遅れを強調
    - kind: bars
      items[5]{label,from,value,note,tone}:
        要件,0,13,12/7–12/11 済み,success
        設計,13,31,12/11–12/21 済み,success
        実装,44,34,12/21–1/1 進行中,accent
        試験,72,22,12/30–1/6,neutral
        移行,91,9,1/5–1/8 ◆,neutral
    - kind: text
      text: 左端が 12/7、右端が 1/8。今日 12/28 は実装の帯の途中です
      look: muted
    - kind: progress
      text: 全体の進み
      value: 55
    - kind: stats
      items[3]{label,value}:
        済み,"2"
        進行中,"1"
        遅れ,"0"
    - kind: toast
      icon: ◆
      tone: info
      text: 次の節目 1/8 移行の完了
    - kind: buttons
      items[2]{label,tone,mark}:
        ＋ 作業,accent,
        書き出す,neutral,
```

---

```toon
blocks[1]:
  - type: screen
    chrome: window
    title: 📊 ガントチャート
    blocks[3]:
      - type: tool-screen
        pattern: gantt
        start: "2026-12-07"
        end: "2027-01-08"
        ticks[5]: 12/7,12/14,12/21,12/28,1/4
        rows[5]{id,title,start,end,status}:
          g1,要件,"2026-12-07","2026-12-11",done
          g2,設計,"2026-12-11","2026-12-21",done
          g3,実装,"2026-12-21","2027-01-01",doing
          g4,試験,"2026-12-30","2027-01-06",todo
          g5,移行,"2027-01-05","2027-01-08",todo
      - type: progress
        label: 全体の進み
        value: 55
        maximum: 100
      - type: stats
        items[3]:
          - [2]: 済み,2
          - [2]: 進行中,1
          - [2]: 遅れ,0
```
:::
::::

## 📰 メディア・学び・交流

::::details 22 画面（動く版 18）
:::samples 📰 メディア・学び・交流（40）
```toon
ui-mock:
  title: ニュースの一覧
  chrome: browser
  window_title: news.example.com/top
  theme: light
  parts[5]:
    - kind: tabs
      selected: 1
      items[5]: 主要,国内,経済,スポーツ,科学
    - kind: toast
      icon: ⚡
      tone: danger
      text: 速報　みかん市で初雪を観測
    - kind: columns
      items[2]:
        - title: 主要
          wide: true
          parts[2]:
            - kind: card
              title: 新しい市立図書館が来春オープン
              text: 蔵書は30万冊、屋上に読書テラスを設置
              note: 12分前・くらし
              action: 続きを読む
              tone: info
            - kind: rows
              items[4]{text,icon,note}:
                商店街で冬の灯りまつり始まる,🏮,1時間前
                路線バスが新ダイヤへ,🚌,2時間前
                地元チームが3連勝,⚽,3時間前
                流星群は今夜が見ごろ,🌠,5時間前
        - title: ランキング
          parts[2]:
            - kind: pairs
              items[3]{label,value}:
                1 流星群は今夜が見ごろ,"8,204"
                2 図書館が来春オープン,"6,518"
                3 バスが新ダイヤへ,"3,977"
            - kind: chip
              text: "# 冬のイベント"
    - kind: pagination
      count: 5
      selected: 1
    - kind: text
      text: 12月28日（月）9:40 更新
      look: muted
```

---

```toon
blocks[1]:
  - type: screen
    chrome: browser
    title: 📰 ニュースの一覧
    blocks[3]:
      - type: notice
        tone: warn
        title: ⚡ 速報
        text: みかん市で初雪を観測
      - type: tabs
        tabs[3]:
          - label: 主要
            blocks[2]:
              - type: card
                title: 新しい市立図書館が来春オープン
                text: 蔵書は30万冊、屋上に読書テラスを設置
                note: 12分前・くらし
              - type: list
                items[3]{icon,text,note}:
                  🏮,商店街で冬の灯りまつり始まる,1時間前
                  🚌,路線バスが新ダイヤへ,2時間前
                  🌠,流星群は今夜が見ごろ,5時間前
          - label: スポーツ
            blocks[1]:
              - type: list
                items[2]{icon,text,note}:
                  ⚽,地元チームが3連勝,3時間前
                  🏃,市民マラソンの受付始まる,昨日
          - label: 科学
            blocks[1]:
              - type: list
                items[2]{icon,text,note}:
                  🌠,流星群は今夜が見ごろ,5時間前
                  🔭,天文台が冬の観望会を開催,昨日
      - type: table
        caption: 閲覧ランキング
        headers[3]: 順位,見出し,閲覧
        rows[3]:
          - [3]: "1",流星群は今夜が見ごろ,"8,204"
          - [3]: "2",図書館が来春オープン,"6,518"
          - [3]: "3",バスが新ダイヤへ,"3,977"
```

---

```toon
ui-mock:
  title: 電子書籍の本棚
  chrome: phone
  window_title: 本棚
  theme: light
  parts[8]:
    - kind: statusbar
      time: "22:14"
      icons[2]: 🛜,🔋
    - kind: appbar
      title: 本棚
      actions[2]: 🔍,⇅
    - kind: segments
      selected: 1
      items[3]: すべて,読みかけ,読了
    - kind: card
      title: 続きを読む　雨の日の喫茶店
      text: 第4章　窓ぎわの席
      note: 残り 約38分
      action: 開く
      tone: accent
    - kind: progress
      text: 雨の日の喫茶店
      value: 62
    - kind: gallery
      columns: 3
      items[6]{title,note,art,tone}:
        雨の日の喫茶店,62%,☕,accent
        星をよむ本,読了,✦,success
        はじめての園芸,18%,🌱,info
        猫と暮らす,未読,🐈,neutral
        山歩き入門,読了,⛰,success
        夜のレシピ,5%,🍲,info
    - kind: chip
      text: ⬇ 端末に保存 4冊
    - kind: nav
      selected: 1
      items[4]{label,icon}:
        本棚,📚
        ストア,🛍
        検索,🔍
        設定,⚙
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 📚 電子書籍の本棚
    blocks[3]:
      - type: progress
        label: 続きを読む　雨の日の喫茶店
        value: 62
        maximum: 100
      - type: filter
        label: 棚
        one: true
        tags[3]: 📖 読みかけ,✅ 読了,🆕 未読
        items[6]{icon,text,tags}:
          ☕,雨の日の喫茶店,📖 読みかけ
          ✦,星をよむ本,✅ 読了
          🌱,はじめての園芸,📖 読みかけ
          🐈,猫と暮らす,🆕 未読
          ⛰,山歩き入門,✅ 読了
          🍲,夜のレシピ,📖 読みかけ
      - type: stats
        items[3]:
          - [2]: 蔵書,6
          - [2]: 読了,2
          - [2]: 端末に保存,4
```

---

```toon
ui-mock:
  title: ポッドキャストの番組ページ
  chrome: phone
  window_title: 番組
  theme: dark
  parts[9]:
    - kind: appbar
      leading: ‹
      title: 番組
      actions[2]: ⤴,⋯
    - kind: image
      art: 🎙
      text: ゆるっと科学ラジオ
    - kind: text
      text: 毎週木曜 更新・全48話
      look: muted
    - kind: buttons
      items[2]{label,tone,mark}:
        ＋ フォロー,accent,cursor
        ▶ 最新話,neutral,
    - kind: rating
      value: 4
      text: 4.5（312件）
    - kind: rows
      items[3]{text,icon,note}:
        "#48 雪の結晶はなぜ六角形",▶,24分
        "#47 眠気と昼ごはん",▶,31分
        "#46 渡り鳥の地図",⬇,28分
    - kind: divider
      text: 再生中
    - kind: slider
      text: "#48　08:12 / 24:05"
      value: 34
    - kind: buttons
      items[3]{label,tone,mark}:
        ↺15,neutral,
        ⏸,accent,
        1.2倍,neutral,
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 🎙 ポッドキャストの番組ページ
    blocks[4]:
      - type: card
        title: ゆるっと科学ラジオ
        text: 身のまわりの「なぜ」を、ふたりでゆるく話します。
        note: 毎週木曜 更新・全48話
      - type: rating
        items[1]{label,value,note}:
          評価,4.5,312件
      - type: accordion
        one: true
        items[3]{text,note,open}:
          "#48 雪の結晶はなぜ六角形（24分）",水の分子のならび方から、結晶の形ができるまでを話します。,true
          "#47 眠気と昼ごはん（31分）",午後に眠くなる理由と、よくある思いこみを整理します。,
          "#46 渡り鳥の地図（28分）",鳥はどうやって方角を知るのか、観察の記録を紹介します。,
      - type: progress
        label: "#48 再生中 08:12 / 24:05"
        value: 34
        maximum: 100
```

---

```toon
ui-mock:
  title: 写真ギャラリー
  chrome: phone
  window_title: 写真
  theme: light
  parts[8]:
    - kind: appbar
      title: 写真
      actions[2]: 🔍,☑
    - kind: segments
      selected: 1
      items[3]: 日,月,年
    - kind: divider
      text: 12月27日・みなと公園
    - kind: gallery
      columns: 4
      items[8]{title,note,art,tone}:
        波,,🌊,neutral
        ヨット,,⛵,neutral
        かもめ,,🐦,neutral
        夕焼け,☆,🌅,accent
        おにぎり,,🍙,neutral
        散歩,,🐕,neutral
        動画,▶ 0:12,🎞,info
        月,,🌙,neutral
    - kind: divider
      text: 12月24日・自宅
    - kind: gallery
      columns: 4
      items[4]{title,note,art,tone}:
        ツリー,,🎄,neutral
        ケーキ,,🍰,neutral
        キャンドル,,🕯,neutral
        プレゼント,,🎁,neutral
    - kind: toast
      icon: ☁
      tone: info
      text: 12枚をバックアップしました
    - kind: nav
      selected: 1
      items[4]{label,icon}:
        写真,🖼
        アルバム,▦
        思い出,✦
        検索,🔍
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 🖼 写真ギャラリー
    blocks[2]:
      - type: tabs
        look: segments
        tabs[3]:
          - label: 📅 日付
            blocks[2]:
              - type: gallery
                label: 12月27日・みなと公園
                items[5]{art,title,note}:
                  🌊,波,"10:02"
                  ⛵,ヨット,"10:15"
                  🐦,かもめ,"10:31"
                  🌅,夕焼け,"16:48"
                  🎞,動画,0:12
              - type: gallery
                label: 12月24日・自宅
                items[3]{art,title,note}:
                  🎄,ツリー,"18:20"
                  🍰,ケーキ,"19:05"
                  🎁,プレゼント,"19:40"
          - label: ▦ アルバム
            blocks[1]:
              - type: list
                items[3]{icon,text,note}:
                  🌊,海と公園,48枚
                  🐕,散歩,120枚
                  🍰,ごはん,76枚
          - label: ⭐ お気に入り
            blocks[1]:
              - type: gallery
                label: お気に入り
                items[2]{art,title,note}:
                  🌅,夕焼け,12月27日
                  🎄,ツリー,12月24日
      - type: notice
        tone: info
        title: ☁ バックアップ
        text: 12枚をバックアップしました
```

---

```toon
ui-mock:
  title: カメラの撮影画面
  chrome: phone
  theme: dark
  parts[8]:
    - kind: appbar
      leading: ⚡
      title: 写真
      actions[3]: ◐,⏱,⚙
    - kind: image
      lines[7]:
        - [10]: 0,0,120,0,120,90,0,90,0,0
        - [4]: 40,0,40,90
        - [4]: 80,0,80,90
        - [4]: 0,30,120,30
        - [4]: 0,60,120,60
        - [10]: 48,34,72,34,72,56,48,56,48,34
        - [12]: 0,18,22,26,40,16,66,24,92,14,120,22
      labels[2]{x,y,text}:
        60,45,🌷
        60,76,☁
      text: 3分割の構図ガイドとピント枠
    - kind: chip
      text: "0.5"
    - kind: chip
      text: 1x ●
    - kind: chip
      text: "3"
    - kind: segments
      selected: 2
      items[4]: 動画,写真,ポートレート,パノラマ
    - kind: buttons
      items[3]{label,tone,mark}:
        🖼,neutral,
        ◉ 撮影,accent,cursor
        ⟲,neutral,
    - kind: slider
      text: 明るさ補正
      value: 55
```

---

```toon
ui-mock:
  title: ストーリーの閲覧画面
  chrome: phone
  theme: dark
  parts[8]:
    - kind: canvas
      text: 3枚中 2枚目
      lines[1]:
        - "━━━━━━━━━━━━  ━━━━━━──────  ────────────"
    - kind: appbar
      avatar: 🐧
      title: ぺんぎん食堂
      actions[2]: ⏸,✕
    - kind: text
      text: 5時間前・あと19時間で消えます
      look: muted
    - kind: image
      art: 🍜
      text: 本日のまかない　味噌バターコーン
    - kind: chip
      text: 📍 みかん町
    - kind: chip
      text: "# 今日のごはん"
    - kind: input
      text: メッセージを送信
      trailing: ❤
    - kind: buttons
      items[3]{label,tone,mark}:
        😍,neutral,
        👏,neutral,
        🔥,neutral,
```

---

```toon
ui-mock:
  title: ライブ配信の視聴画面
  chrome: phone
  theme: dark
  parts[9]:
    - kind: appbar
      avatar: 🎸
      title: 夜ふかし弾き語り
      actions[2]: ⤴,✕
    - kind: chip
      text: 🔴 LIVE
    - kind: chip
      text: 👁 1,284
    - kind: chip
      text: ⏱ 42:10
    - kind: image
      art: 🎤
      text: リクエスト曲を演奏中
    - kind: bubble
      text: 音がきれい！
      side: left
    - kind: bubble
      text: 次は冬の曲をお願いします
      side: left
      reaction: 👍
    - kind: toast
      icon: 🎁
      tone: accent
      text: そらまめ さんが 花束 を贈りました
    - kind: input
      leading: 💬
      text: コメントする
      trailing: 🎁
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 🔴 ライブ配信の視聴画面
    blocks[4]:
      - type: badges
        items[3]:
          - text: 🔴 LIVE
            status: fail
          - "👁 1,284"
          - ⏱ 42分
      - type: tabs
        look: segments
        tabs[3]:
          - label: 💬 コメント
            blocks[1]:
              - type: bubbles
                items[3]{who,text,side,reaction}:
                  そらまめ,音がきれい！,,
                  ゆきんこ,次は冬の曲をお願いします,,👍
                  配信者,ありがとう、このあと弾きます,right,
          - label: 📋 曲目
            blocks[1]:
              - type: checklist
                title: 今夜の曲
                items[4]{text,checked,note}:
                  朝のうた,true,
                  坂道,true,
                  リクエスト曲,,演奏中
                  おやすみの歌,,
          - label: 🎁 ギフト
            blocks[1]:
              - type: tally
                label: 🎁 贈るギフトを選ぶ
                unit: ポイント
                note: 手持ちは 500ポイントの見本。ここからは何も贈られません
                items[4]{icon,text,note,value,most,count}:
                  👏,拍手,1回,10,9,2
                  💐,花束,,100,5,1
                  🌟,きらきら星,画面に星が流れる,200,3,
                  🎂,ケーキ,記念日に,300,1,
      - type: notice
        tone: info
        title: 🎁 ギフト
        text: そらまめ さんが 花束 を贈りました
      - type: stats
        items[3]:
          - [2]: 視聴中,"1,284"
          - [2]: いいね,"9,620"
          - [2]: コメント,418
```

---

```toon
ui-mock:
  title: 質問掲示板のスレッド
  chrome: browser
  window_title: qa.example.com/q/1024
  theme: light
  parts[9]:
    - kind: breadcrumb
      items[3]: ホーム,料理,質問
    - kind: card
      title: 炊飯器なしでご飯をおいしく炊くには？
      text: 鍋で炊くと底がこげます。火加減と時間を教えてください。
      note: はるまき さん・2時間前・回答 3
      tone: info
    - kind: chip
      text: "# 自炊"
    - kind: chip
      text: 解決済み ✓
    - kind: stats
      items[3]{label,value}:
        役に立った,"42"
        回答,"3"
        閲覧,"1,205"
    - kind: card
      title: ✓ ベストアンサー
      text: 沸とうしたら弱火で10分、火を止めて10分むらします。
      note: おこげ博士 さん・▲ 28
      action: 役に立った
      tone: success
    - kind: accordion
      items[2]{text,open}:
        ほかの回答（2件）,false
        関連する質問,false
    - kind: field
      label: 回答を書く
      text: 土鍋なら…
      note: 投稿の前にガイドラインをご確認ください
    - kind: buttons
      items[2]{label,tone,mark}:
        下書き保存,neutral,
        回答する,accent,cursor
```

---

```toon
blocks[1]:
  - type: screen
    chrome: browser
    title: ❓ 質問掲示板のスレッド
    blocks[5]:
      - type: breadcrumb
        items[3]{label,href}:
          ホーム,"#"
          料理,"#"
          質問,""
      - type: card
        title: 炊飯器なしでご飯をおいしく炊くには？
        text: 鍋で炊くと底がこげます。火加減と時間を教えてください。
        note: はるまき さん・2時間前
      - type: stats
        items[3]:
          - [2]: 役に立った,42
          - [2]: 回答,3
          - [2]: 閲覧,"1,205"
      - type: notice
        tone: info
        title: ✓ ベストアンサー（おこげ博士 さん）
        text: 沸とうしたら弱火で10分、火を止めて10分むらします。
      - type: accordion
        items[3]{text,note,open}:
          ほかの回答 1（▲ 9）,水は米の1.2倍、ふたは最後まで開けないのがこつです。,
          ほかの回答 2（▲ 5）,厚手の鍋を使うとこげにくくなります。,
          関連する質問,「土鍋でご飯を炊く時間」「冷めたご飯をおいしく温める」,
```

---

```toon
ui-mock:
  title: 投票のダイアログ
  chrome: dialog
  window_title: みんなの投票
  theme: light
  parts[7]:
    - kind: text
      text: 忘年会の料理、どれがいい？
      look: heading
    - kind: text
      text: 1つ選択・あと2日・84人が投票
      look: muted
    - kind: radio
      selected: 2
      items[4]: 🍲 鍋,🍣 すし,🍕 ピザ,🥗 おまかせ
    - kind: divider
      text: 途中経過
    - kind: bars
      items[4]{label,value,note,tone}:
        🍲 鍋,45,38票,success
        🍣 すし,30,25票,accent
        🍕 ピザ,17,14票,
        🥗 おまかせ,8,7票,
    - kind: toggle
      text: 名前を出さずに投票
      on: true
    - kind: buttons
      items[2]{label,tone,mark}:
        あとで,neutral,
        投票する,accent,cursor
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 🗳 投票
    blocks[5]:
      - type: card
        title: 忘年会の料理、どれがいい？
        text: 1つ選択・あと2日・84人が投票
      - type: tally
        label: 🗳 1つ選ぶ
        unit: 票
        one: true
        note: 選びなおせます。票は送られません
        items[4]{icon,text,value,count}:
          🍲,鍋,1,
          🍣,すし,1,1
          🍕,ピザ,1,
          🥗,おまかせ,1,
      - type: switch
        label: 📊 途中経過を見る
        blocks[4]{type,label,value,maximum}:
          progress,🍲 鍋,38,84
          progress,🍣 すし,25,84
          progress,🍕 ピザ,14,84
          progress,🥗 おまかせ,7,84
        off[1]{type,text,muted}:
          text,投票すると途中経過が見られます。,true
      - type: tally
        label: 📅 行ける日を選ぶ（いくつでも）
        unit: 日
        look: cells
        columns: 3
        items[3]{text,note,value,count}:
          12/29（火）,,1,1
          12/30（水）,,1,
          1/8（金）,新年会に変更,1,
      - type: dialog
        label: ℹ️ 投票のきまり
        title: 投票のきまり
        note: 投票は1人1回です。締め切りまでは選びなおせます。結果は締め切り後に全員へ公開されます。
```

---

```toon
ui-mock:
  title: 語学学習のレッスン
  chrome: phone
  theme: light
  parts[8]:
    - kind: appbar
      leading: ✕
      title: レッスン 3
      actions[1]: ❤3
    - kind: progress
      text: 6 / 10 問
      value: 60
    - kind: text
      text: この文を英語にしましょう
      look: heading
    - kind: bubble
      text: 私は毎朝コーヒーを飲みます。
      side: left
      tone: info
    - kind: field
      label: あなたの答え
      text: I drink coffee
      note: 単語をタップして並べます。線で消えた札は使った札
    - kind: cells
      look: keys
      rows[2]:
        - [4]: I,drink,coffee,every
        - [4]: morning,tea,night,eat
      off[3]: I,drink,coffee
      chosen[1]: every
    - kind: toast
      icon: 🔥
      tone: warning
      text: 7日連続で学習中
    - kind: buttons
      items[2]{label,tone,mark}:
        スキップ,neutral,
        答え合わせ,success,cursor
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 🗣 語学学習のレッスン
    blocks[5]:
      - type: stepper
        label: レッスン 3　あいさつと習慣
        current: 2
        steps[3]{label,note}:
          単語,8語をおぼえる
          文をつくる,10問
          聞きとり,5問
      - type: progress
        shape: ticks
        label: 問題
        value: 6
        maximum: 10
      - type: bubbles
        items[2]{who,text,side,reaction}:
          問題,私は毎朝コーヒーを飲みます。,,
          あなた,I drink coffee every morning.,right,⭕
      - type: accordion
        items[2]{text,note,open}:
          💡 ヒント,「毎朝」は every morning で、文の最後に置きます。,
          📖 解説,習慣を言うときは動詞を現在形にします。,
      - type: stats
        items[3]:
          - [2]: 連続,7日
          - [2]: 今日の経験値,45
          - [2]: ハート,3
```

---

```toon
ui-mock:
  title: 携帯ゲーム機のクイズ
  chrome: handheld
  theme: dark
  parts[6]:
    - kind: stats
      items[3]{label,value}:
        問題,7/10
        正解,"5"
        点,"500"
    - kind: progress
      text: のこり時間
      value: 70
    - kind: text
      text: 1日がいちばん長い惑星はどれ？
      look: heading
    - kind: cells
      look: keys
      rows[2]:
        - [2]: Ⓐ 地球,Ⓑ 金星
        - [2]: Ⓒ 火星,Ⓓ 木星
      chosen[1]: Ⓑ 金星
      off[1]: Ⓓ 木星
    - kind: toast
      icon: 💡
      tone: info
      text: ヒント：太陽に近いほうから2番目（木星は消しました）
    - kind: buttons
      items[2]{label,tone,mark}:
        Ⓑ もどる,neutral,
        Ⓐ けってい,accent,cursor
```

---

```toon
ui-mock:
  title: 時間割
  chrome: phone
  window_title: 時間割
  theme: light
  parts[8]:
    - kind: appbar
      leading: ☰
      title: 2年B組　後期
      actions[1]: ✎
    - kind: segments
      selected: 1
      items[2]: 週,今日
    - kind: cells
      look: grid
      header: true
      rows[6]:
        - [6]: 限,月,火,水,木,金
        - [6]: 1,国語,数学,英語,理科,社会
        - [6]: 2,数学,体育,国語,英語,数学
        - [6]: 3,理科,英語,数学,音楽,国語
        - [6]: 4,社会,国語,美術,自習,体育
        - [6]: 5,英語,理科,美術,国語,総合
      chosen[1]: r4c4
      tones[7]{cell,tone}:
        r1c4,info
        r2c4,info
        r3c4,info
        r4c4,info
        r5c4,info
        r6c4,info
        自習,warning
    - kind: text
      text: 色の列は今日（水）、太い枠はつぎの授業。昼休みは4時間目のあと
      look: muted
    - kind: card
      title: つぎは 3時間目　数学
      text: 10:50〜11:40・2年B組教室
      note: 持ち物　コンパス・定規
      tone: accent
    - kind: toast
      icon: ⚠
      tone: warning
      text: 木曜4時間目は自習に変更
    - kind: checklist
      items[3]{text,checked}:
        数学のワーク p.42,true
        英単語テストの勉強,false
        美術の絵の具,false
    - kind: nav
      selected: 1
      items[4]{label,icon}:
        時間割,▦
        課題,✎
        連絡,✉
        設定,⚙
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 🗓 時間割
    blocks[3]:
      - type: tabs
        look: segments
        tabs[2]:
          - label: ▦ 週
            blocks[1]:
              - type: table
                caption: 2年B組　後期
                headers[6]: 限,月,火,水,木,金
                rows[5]:
                  - [6]: 1,国語,数学,英語,理科,社会
                  - [6]: 2,数学,体育,国語,英語,数学
                  - [6]: 3,理科,英語,数学,音楽,国語
                  - [6]: 4,社会,国語,美術,自習,体育
                  - [6]: 5,英語,理科,美術,国語,総合
          - label: ☀ 今日（水）
            blocks[1]:
              - type: list
                items[5]{icon,text,note}:
                  ①,英語,"8:50"
                  ②,国語,"9:50"
                  ③,数学,"10:50"
                  ④,美術,"11:50"
                  ⑤,美術,"13:30"
      - type: notice
        tone: warn
        title: 変更
        text: 木曜4時間目は自習になりました。
      - type: checklist
        title: 明日の持ち物
        items[3]{text,checked,note}:
          数学のワーク,true,p.42
          英単語帳,,テストあり
          絵の具,,
```

---

```toon
ui-mock:
  title: 成績表
  chrome: paper
  parts[8]:
    - kind: text
      text: 通知表　2学期
      look: heading
    - kind: text
      text: 2年B組 14番　見本 花子
      look: muted
    - kind: stats
      items[3]{label,value}:
        平均,"4.1"
        出席,58/60日
        順位,12/34
    - kind: table
      rows[6]:
        - [4]: 教科,評定,テスト,前期比
        - [4]: 国語,"4","82",→
        - [4]: 数学,"5","94",↑
        - [4]: 英語,"4","78",↑
        - [4]: 理科,"3","65",↓
        - [4]: 社会,"4","80",→
    - kind: bars
      items[5]{label,value,note,tone}:
        国語,80,"4",
        数学,100,"5",success
        英語,80,"4",
        理科,60,"3",warning
        社会,80,"4",
    - kind: divider
      text: 所見
    - kind: text
      text: 数学の発表が増え、班の活動でもよくまとめ役を務めました。
    - kind: checklist
      items[2]{text,checked}:
        保護者 確認,false
        担任 確認,true
```

---

```toon
blocks[1]:
  - type: screen
    chrome: window
    title: 📋 成績表
    blocks[4]:
      - type: stats
        items[3]:
          - [2]: 平均,4.1
          - [2]: 出席,58/60日
          - [2]: 順位,12/34
      - type: tabs
        tabs[2]:
          - label: 2学期
            blocks[1]:
              - type: table
                caption: 2学期の成績
                headers[4]: 教科,評定,テスト,前期比
                rows[5]:
                  - [4]: 国語,4,82,→
                  - [4]: 数学,5,94,↑
                  - [4]: 英語,4,78,↑
                  - [4]: 理科,3,65,↓
                  - [4]: 社会,4,80,→
          - label: 1学期
            blocks[1]:
              - type: table
                caption: 1学期の成績
                headers[3]: 教科,評定,テスト
                rows[5]:
                  - [3]: 国語,4,80
                  - [3]: 数学,4,85
                  - [3]: 英語,3,70
                  - [3]: 理科,4,74
                  - [3]: 社会,4,79
      - type: rating
        items[5]{label,value,note}:
          国語,4,""
          数学,5,""
          英語,4,""
          理科,3,""
          社会,4,""
      - type: details
        summary: 所見を読む
        blocks[1]:
          - type: text
            text: 数学の発表が増え、班の活動でもよくまとめ役を務めました。
```

---

```toon
ui-mock:
  title: オンライン講座の受講ページ
  chrome: browser
  window_title: learn.example.com/photo/2-3
  theme: light
  parts[4]:
    - kind: breadcrumb
      items[3]: 講座一覧,はじめての写真,2-3 光の向き
    - kind: columns
      items[2]:
        - title: 2-3 光の向き（8:40）
          wide: true
          parts[4]:
            - kind: image
              art: ▶
            - kind: slider
              text: "03:12 / 08:40・字幕 オン・1.0倍"
              value: 37
            - kind: progress
              text: 講座の進み具合　7 / 18 レッスン
              value: 39
            - kind: toast
              icon: 🏅
              tone: success
              text: 2章を終えると修了バッジがもらえます
        - title: はじめての写真
          parts[3]:
            - kind: tabs
              selected: 1
              items[3]: 目次,ノート,質問
            - kind: accordion
              items[3]{text,open}:
                1章　カメラの持ち方 ✓,false
                2章　光を見る（3/5）,true
                3章　構図,false
            - kind: checklist
              items[3]{text,checked}:
                2-1 明るさ,true
                2-2 影,true
                2-3 光の向き,false
    - kind: buttons
      items[2]{label,tone,mark}:
        ‹ 前へ,neutral,
        完了して次へ ›,accent,cursor
    - kind: text
      text: 資料（見本）は目次の下からひらけます
      look: muted
```

---

```toon
blocks[1]:
  - type: screen
    chrome: browser
    title: 🎓 オンライン講座の受講ページ
    blocks[5]:
      - type: breadcrumb
        items[3]{label,href}:
          講座一覧,"#"
          はじめての写真,"#"
          2-3 光の向き,""
      - type: progress
        shape: ring
        label: 講座の進み具合
        value: 7
        maximum: 18
      - type: tabs
        tabs[3]:
          - label: 📑 目次
            blocks[1]:
              - type: accordion
                one: true
                items[3]{text,note,open}:
                  1章　カメラの持ち方 ✓,1-1 構え方／1-2 ピント／1-3 練習,
                  2章　光を見る（3/5）,2-1 明るさ／2-2 影／2-3 光の向き／2-4 逆光／2-5 練習,true
                  3章　構図,3-1 3分割／3-2 余白／3-3 練習,
          - label: 📝 ノート
            blocks[1]:
              - type: checklist
                title: 今日のまとめ
                items[3]{text,checked,note}:
                  順光は色がはっきり出る,true,
                  逆光はふちが光る,true,
                  横からの光で立体感,,"03:12"
          - label: 💬 質問
            blocks[1]:
              - type: bubbles
                items[2]{who,text,side,reaction}:
                  受講生,くもりの日はどう考えればいいですか？,right,
                  講師,空全体が大きな照明になるので、影がやわらかくなります。,,👍
      - type: notice
        tone: info
        title: 🏅 修了バッジ
        text: 2章を終えると修了バッジがもらえます。
      - type: pager
        prev: 2-2 影
        prev_href: "#"
        next: 2-4 逆光
        next_href: "#"
        up: はじめての写真
        up_href: "#"
```

---

```toon
ui-mock:
  title: 辞書の検索結果
  chrome: phone
  window_title: 辞書
  theme: light
  parts[9]:
    - kind: input
      leading: 🔍
      text: こもれび
      trailing: ✕
    - kind: segments
      selected: 1
      items[3]: 国語,英和,類語
    - kind: text
      text: 木漏れ日【こもれび】
      look: heading
    - kind: chip
      text: 名詞
    - kind: chip
      text: 🔊 発音
    - kind: chip
      text: ☆ 単語帳へ
    - kind: card
      title: ① 意味
      text: 木の葉のあいだからさしこむ日の光。
      note: 例　木漏れ日の中を歩く。
      tone: info
    - kind: accordion
      items[3]{text,open}:
        類語　日だまり・薄日,true
        英語　sunlight through leaves,false
        漢字　木・漏・日,false
    - kind: rows
      items[3]{text,icon,note}:
        木枯らし,🕘,さっき
        こだま,🕘,昨日
        小春日和,☆,単語帳
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 📖 辞書の検索結果
    blocks[4]:
      - type: heading
        text: 木漏れ日【こもれび】
        level: 3
      - type: badges
        items[2]:
          - 名詞
          - 3拍
      - type: tabs
        look: segments
        tabs[3]:
          - label: 国語
            blocks[2]:
              - type: text
                text: ① 木の葉のあいだからさしこむ日の光。
              - type: text
                text: 例　木漏れ日の中を歩く。
                muted: true
          - label: 英和
            blocks[1]:
              - type: kv
                rows[2]:
                  - [2]: 英語,sunlight through leaves
                  - [2]: 例,Sunlight filtered through the leaves.
          - label: 類語
            blocks[1]:
              - type: list
                items[3]{icon,text,note}:
                  ☀,日だまり,日の当たる暖かい場所
                  🌤,薄日,雲を通した弱い日の光
                  🌳,木陰,木の下の日かげ
      - type: details
        summary: 🕘 しらべた言葉
        blocks[1]:
          - type: list
            items[3]{icon,text,note}:
              🕘,木枯らし,さっき
              🕘,こだま,昨日
              ☆,小春日和,単語帳
```

---

```toon
ui-mock:
  title: 翻訳画面
  chrome: phone
  window_title: 翻訳
  theme: light
  parts[8]:
    - kind: appbar
      title: 翻訳
      actions[2]: ☆,🕘
    - kind: select
      items[3]: 日本語,⇄,英語
    - kind: field
      label: 原文
      text: 駅までの道を教えてください。
      note: 14 / 500 文字
    - kind: card
      title: Could you tell me the way to the station?
      text: ていねいな言い方
      note: 🔊 読み上げ・⧉ コピー
      action: 共有
      tone: info
    - kind: accordion
      items[2]{text,open}:
        ほかの言い方（2）,true
        単語ごとの意味,false
    - kind: toggle
      text: ていねいな表現にする
      on: true
    - kind: buttons
      items[3]{label,tone,mark}:
        🎙 音声,neutral,
        📷 カメラ,neutral,
        💬 会話,accent,
    - kind: toast
      icon: ⬇
      tone: neutral
      text: 英語はオフラインでも使えます
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 🌐 翻訳画面
    blocks[4]:
      - type: card
        title: 原文（日本語）
        text: 駅までの道を教えてください。
        note: 14 / 500 文字
      - type: tabs
        look: select
        tabs[3]:
          - label: → 英語
            blocks[1]:
              - type: switch
                label: 🎩 ていねいな表現
                blocks[1]{type,text}:
                  output,Could you tell me the way to the station?
                off[1]{type,text}:
                  output,Which way is the station?
          - label: → フランス語
            blocks[1]{type,text}:
              output,Pourriez-vous m'indiquer le chemin de la gare ?
          - label: → スペイン語
            blocks[1]{type,text}:
              output,¿Podría decirme cómo llegar a la estación?
      - type: accordion
        items[2]{text,note,open}:
          ほかの言い方（2）,How do I get to the station? ／ Where is the station?,true
          単語ごとの意味,駅 = station／道 = way／教える = tell,
      - type: notice
        tone: info
        title: ⬇ オフライン
        text: 英語はオフラインでも使えます。
```

---

```toon
ui-mock:
  title: 音声アシスタント
  chrome: phone
  theme: dark
  parts[8]:
    - kind: statusbar
      time: "7:02"
      icons[3]: 📶,🛜,🔋
    - kind: text
      text: 聞き取り中…
      look: muted
    - kind: bubble
      text: 明日の朝7時に起こして
      side: right
    - kind: canvas
      tone: accent
      lines[3]:
        - "   ▂▄▆█▆▄▂ ▁▃▅▇▅▃▁ ▂▄▆█▆▄▂ ▁▃▅▃▁   "
        - "──────────────── 🎙 ────────────────"
        - "   ▔▀▀█▀▀▔ ▔▔▀▀▀▔▔ ▔▀▀█▀▀▔ ▔▔▀▔▔   "
    - kind: card
      title: ⏰ 7:00 にアラームをセットしました
      text: 明日（火）・1回だけ
      action: 変更
      tone: success
    - kind: chip
      text: 6時半にして
    - kind: chip
      text: 明日の天気は？
    - kind: buttons
      items[3]{label,tone,mark}:
        ⌨,neutral,
        🎙,accent,cursor
        ✕,neutral,
```

---

```toon
ui-mock:
  title: AIチャットの相談画面
  chrome: window
  window_title: あおぞらAI ― 新しいチャット
  theme: light
  parts[5]:
    - kind: select
      text: モデル
      items[2]: 標準,じっくり考える
    - kind: columns
      items[2]:
        - title: 履歴
          parts[2]:
            - kind: buttons
              items[1]{label,tone,mark}:
                ＋ 新しいチャット,neutral,
            - kind: rows
              items[3]{text,icon,note}:
                北国旅行の持ち物,💬,いま
                作りおきの献立,💬,昨日
                読書感想文の書き出し,💬,12/25
        - title: 北国旅行の持ち物
          wide: true
          parts[6]:
            - kind: bubble
              text: 3泊4日の北国旅行、持ち物を表にして
              side: right
            - kind: bubble
              text: 冬の北国向けに、重ね着を中心にまとめました。
              side: left
              reaction: 👍
            - kind: table
              rows[4]:
                - [3]: 分類,持ち物,数
                - [3]: 服,厚手の上着,"1"
                - [3]: 服,あたたかい肌着,"3"
                - [3]: 小物,手ぶくろ・帽子,各1
            - kind: chip
              text: ⧉ コピー
            - kind: chip
              text: ↻ 作りなおす
            - kind: chip
              text: 👎
    - kind: toast
      icon: ℹ
      tone: neutral
      text: AIの回答はまちがうことがあります
    - kind: input
      leading: 📎
      text: 続けて質問する
      trailing: ➤
    - kind: text
      text: 今日はあと 18 回まで送れます
      look: muted
```

---

```toon
blocks[1]:
  - type: screen
    chrome: window
    title: 🤖 AIチャットの相談画面
    blocks[5]:
      - type: bubbles
        items[2]{who,text,side,reaction}:
          あなた,3泊4日の北国旅行、持ち物を表にして,right,
          あおぞらAI,冬の北国向けに、重ね着を中心にまとめました。,,👍
      - type: table
        caption: 持ち物
        headers[3]: 分類,持ち物,数
        rows[3]:
          - [3]: 服,厚手の上着,1
          - [3]: 服,あたたかい肌着,3
          - [3]: 小物,手ぶくろ・帽子,各1
      - type: checklist
        title: 荷づくり
        items[3]{text,checked,note}:
          厚手の上着,true,
          あたたかい肌着,,3枚
          手ぶくろ・帽子,,
      - type: filter
        label: つづけて聞く
        one: true
        tags[3]: 🧳 荷物,🍜 食事,🚃 移動
        items[5]{icon,text,tags}:
          🧳,機内に持ちこめる大きさにまとめて,🧳 荷物
          🧦,くつ下は何足いる？,🧳 荷物
          🍜,あたたまる名物料理を教えて,🍜 食事
          🚃,雪の日の移動で気をつけることは？,🚃 移動
          🗺,3泊4日の回り方を考えて,🚃 移動
      - type: notice
        tone: info
        title: ℹ️ ご注意
        text: AIの回答はまちがうことがあります。
```

---

```toon
ui-mock:
  title: 画像生成の作成画面
  chrome: window
  window_title: おえかきAI
  theme: dark
  parts[2]:
    - kind: columns
      items[2]:
        - title: 指示
          parts[4]:
            - kind: field
              label: どんな絵を作りますか
              text: 雪の森を歩く白いきつね、水彩、朝の光
              note: 入れたくないもの　文字、枠
            - kind: select
              text: 画風・大きさ
              items[3]: 水彩,正方形,4枚
            - kind: slider
              text: 細かさ
              value: 72
            - kind: buttons
              items[2]{label,tone,mark}:
                🎲 おまかせ,neutral,
                ✨ 生成する,accent,cursor
        - title: 今回の4枚
          wide: true
          parts[4]:
            - kind: progress
              text: 生成中　3 / 4 枚
              value: 75
            - kind: gallery
              columns: 2
              items[4]{title,note,art,tone}:
                案1,完了,🦊,success
                案2,完了,🌲,success
                案3,完了,❄,success
                案4,生成中,…,neutral
            - kind: chip
              text: ⬇ 保存
            - kind: chip
              text: ⤢ 高画質にする
    - kind: text
      text: 今月の残り 46 回・生成した絵はAI生成と表示されます
      look: muted
```

---

```toon
blocks[1]:
  - type: screen
    chrome: window
    title: 🎨 画像生成の作成画面
    blocks[4]:
      - type: card
        title: 📝 指示
        text: 雪の森を歩く白いきつね、水彩、朝の光
        note: 入れたくないもの　文字、枠
      - type: progress
        label: 生成中
        value: 3
        maximum: 4
      - type: tabs
        look: segments
        tabs[2]:
          - label: ✨ 今回の4枚
            blocks[1]:
              - type: gallery
                label: 今回の4枚
                items[4]{art,title,note}:
                  🦊,案1,完了
                  🌲,案2,完了
                  ❄,案3,完了
                  …,案4,生成中
          - label: 🕘 履歴
            blocks[1]:
              - type: list
                items[3]{icon,text,note}:
                  🌊,夏の海と灯台、切り絵,昨日
                  🐈,窓辺でねむる猫、色えんぴつ,12/25
                  🏔,夕焼けの山なみ、油絵,12/20
      - type: kv
        rows[3]:
          - [2]: 画風,水彩
          - [2]: 大きさ,正方形
          - [2]: 今月の残り,46回
```

---

```toon
ui-mock:
  title: 動画編集のタイムライン
  chrome: window
  window_title: 旅のまとめ.proj ― 動画編集
  theme: dark
  parts[7]:
    - kind: tabs
      selected: 2
      items[4]: 素材,編集,文字,書き出し
    - kind: columns
      items[2]:
        - title: 素材
          parts[1]:
            - kind: rows
              items[3]{text,icon,note}:
                出発.mp4,🎞,0:09
                海辺.mp4,🎞,0:10
                夕食.jpg,🖼,0:05
        - title: プレビュー
          wide: true
          parts[2]:
            - kind: image
              art: 🎬
              text: 00:07 / 00:24
            - kind: buttons
              items[3]{label,tone,mark}:
                ⏮,neutral,
                ▶,accent,cursor
                ✂ 分割,neutral,
    - kind: bars
      items[8]{label,from,value,note,tone}:
        文字 題名,12,21,3〜8秒,info
        文字 おわり,88,12,21〜24秒,info
        映像 出発,0,38,0〜9秒,accent
        映像 海辺,38,41,9〜19秒,accent
        映像 夕食,79,21,19〜24秒,accent
        BGM 冬の朝,0,100,0〜24秒,success
        声 語り1,12,25,3〜9秒,warning
        声 語り2,54,25,13〜19秒,warning
    - kind: text
      text: 左端が0秒、右端が24秒。再生ヘッドは 7秒（出発の途中）
      look: muted
    - kind: slider
      text: 拡大
      value: 40
    - kind: toggle
      text: クリップを吸着
      on: true
    - kind: toast
      icon: 💾
      tone: success
      text: 自動保存しました
```

---

```toon
blocks[1]:
  - type: screen
    chrome: window
    title: 🎬 動画編集のタイムライン
    blocks[3]:
      - type: media-timeline
        label: 旅のまとめ
        duration_us: 24000000
        position_us: 7000000
        tracks[4]:
          - id: title
            label: 文字
            clips[2]{id,label,start_us,duration_us}:
              t1,題名,3000000,5000000
              t2,おわり,21000000,3000000
          - id: video
            label: 映像
            clips[3]{id,label,start_us,duration_us}:
              v1,出発,0,9000000
              v2,海辺,9000000,10000000
              v3,夕食,19000000,5000000
          - id: bgm
            label: BGM
            clips[1]{id,label,start_us,duration_us}:
              b1,冬の朝,0,24000000
          - id: voice
            label: 声
            clips[2]{id,label,start_us,duration_us}:
              n1,語り1,3000000,6000000
              n2,語り2,13000000,6000000
      - type: list
        items[3]{icon,text,note}:
          🎞,出発.mp4,0:09
          🎞,海辺.mp4,0:10
          🖼,夕食.jpg,0:05
      - type: stepper
        label: 仕上げまで
        current: 2
        steps[4]{label,note}:
          素材,3本を読みこみ
          編集,並べて切る
          文字,題名を入れる
          書き出し,動画ファイルにする
```

---

```toon
ui-mock:
  title: コメント欄
  chrome: phone
  window_title: コメント
  theme: light
  parts[9]:
    - kind: appbar
      leading: ⌄
      title: コメント 128
      actions[1]: ⇅
    - kind: segments
      selected: 1
      items[2]: 人気順,新着順
    - kind: toast
      icon: 📌
      tone: info
      text: 投稿者が固定：レシピは概要欄にあります
    - kind: bubble
      text: 焼き色がきれい！オーブンは何度ですか？
      side: left
      reaction: ❤
    - kind: bubble
      text: 180度で25分です。ありがとう！
      side: right
      tone: accent
    - kind: bubble
      text: 週末に作ってみます
      side: left
    - kind: accordion
      items[1]{text,open}:
        返信 6件を表示,false
    - kind: chip
      text: 🚩 報告
    - kind: input
      leading: 🙂
      text: コメントを追加
      trailing: ➤
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 💬 コメント欄
    blocks[3]:
      - type: notice
        tone: info
        title: 📌 投稿者が固定
        text: レシピは概要欄にあります。
      - type: tabs
        look: segments
        tabs[2]:
          - label: 🔥 人気順
            blocks[2]:
              - type: bubbles
                items[3]{who,text,side,reaction}:
                  もなか,焼き色がきれい！オーブンは何度ですか？,,❤️
                  投稿者,180度で25分です。ありがとう！,right,
                  くるみ,週末に作ってみます,,
              - type: accordion
                items[1]{text,note,open}:
                  返信 6件を表示,バターは無塩ですか？／型は18cmで合っていますか？／冷凍できますか？ ほか,
          - label: 🕘 新着順
            blocks[1]:
              - type: bubbles
                items[3]{who,text,side,reaction}:
                  あずき,いま見ました。おいしそう,,
                  くるみ,週末に作ってみます,,
                  もなか,焼き色がきれい！オーブンは何度ですか？,,❤️
      - type: stats
        items[2]:
          - [2]: コメント,128
          - [2]: いいね,"1,902"
```

---

```toon
ui-mock:
  title: イベント告知ページ
  chrome: browser
  window_title: event.example.com/winter-market
  theme: light
  parts[10]:
    - kind: image
      art: 🎪
      text: みかん町　冬の手づくり市
    - kind: chip
      text: 参加無料
    - kind: chip
      text: 雨天決行
    - kind: text
      text: あと19日
      look: display
    - kind: rows
      items[3]{text,icon,note}:
        "1月16日（土）10:00〜16:00",📅,
        みかん町 中央広場,📍,駅から徒歩8分
        出店 42・ワークショップ 5,🛍,
    - kind: stats
      items[2]{label,value}:
        参加予定,"312"
        残り席,"24"
    - kind: timeline
      items[4]{time,text,note}:
        "10:00",開場・朝市,広場
        "13:00",リース作り教室,テントA・材料費 800円
        "15:00",弾き語りライブ,ステージ
        "16:00",閉場,
    - kind: accordion
      items[2]{text,open}:
        持ち物・注意,false
        よくある質問,false
    - kind: progress
      text: ワークショップの申し込み 26 / 50
      value: 52
    - kind: buttons
      items[2]{label,tone,mark}:
        📅 予定に追加,neutral,
        参加を申し込む,accent,cursor
```

---

```toon
blocks[1]:
  - type: screen
    chrome: browser
    title: 🎪 イベント告知ページ
    blocks[7]:
      - type: card
        title: みかん町　冬の手づくり市
        text: 手づくりの品と、あたたかい食べものがならぶ1日です。
        note: 参加無料・雨天決行
      - type: kv
        rows[3]:
          - [2]: 📅 日時,1月16日（土）10:00〜16:00
          - [2]: 📍 場所,みかん町 中央広場（駅から徒歩8分）
          - [2]: 🛍 規模,出店 42・ワークショップ 5
      - type: stats
        items[3]:
          - [2]: 開催まで,19日
          - [2]: 参加予定,312
          - [2]: 残り席,24
      - type: stepper
        look: timeline
        label: 当日の流れ
        steps[4]{time,label,note}:
          "10:00",🧺 開場・朝市,広場
          "13:00",🎄 リース作り教室,テントA
          "15:00",🎸 弾き語りライブ,ステージ
          "16:00",👋 閉場,
      - type: tally
        label: 🎨 ワークショップを選ぶ
        unit: 円
        note: 材料費の見本です。人数を選ぶと合計が変わります。申し込みは送られません
        items[5]{icon,text,note,value,most,count,off}:
          🎄,リース作り,13:00 テントA,800,4,2,
          🕯,ろうそく作り,11:00 テントB,600,4,,
          🧶,指あみのマフラー,14:00 テントB,500,4,,
          🍪,クッキーの絵付け,11:30 テントA・満席,400,,,true
          🪵,木のスプーンけずり,10:30 テントC,900,2,,
      - type: accordion
        one: true
        items[2]{text,note,open}:
          持ち物・注意,あたたかい服装でお越しください。買い物ぶくろがあると便利です。,
          よくある質問,駐車場はありません。ベビーカーでも入れます。,
      - type: progress
        label: ワークショップの申し込み
        value: 26
        maximum: 50
```
:::
::::

## 📱 端末・システム・状態

::::details 22 画面（動く版 18）
:::samples 📱 端末・システム・状態（40）
```toon
ui-mock:
  title: ロック画面
  chrome: phone
  theme: dark
  parts[8]:
    - kind: statusbar
      time: "7:42"
      icons[3]: 📶,🛜,🔋
    - kind: text
      text: "7:42"
      look: display
    - kind: text
      text: 12月28日 月曜日 ☁ 6℃
      look: muted
    - kind: toast
      icon: ✉
      tone: info
      text: メール 2件の新着
    - kind: toast
      icon: 📅
      tone: neutral
      text: "10:00 定例の打ち合わせ"
    - kind: text
      text: パスコードを入力　● ● ○ ○ ○ ○
      look: muted
    - kind: cells
      look: keys
      rows[4]:
        - [3]: 1,2,3
        - [3]: 4,5,6
        - [3]: 7,8,9
        - [3]: 緊急,0,⌫
      tones[1]{cell,tone}:
        緊急,danger
    - kind: buttons
      items[2]{label,tone,mark}:
        🔦,neutral,
        📷,neutral,
```

---

```toon
ui-mock:
  title: ホーム画面のアプリ一覧
  chrome: phone
  theme: light
  parts[5]:
    - kind: statusbar
      time: "9:05"
      icons[3]: 📶,🛜,🔋
    - kind: gallery
      columns: 4
      items[8]{title,note,art,tone}:
        メール,"3",✉,info
        予定,,📅,neutral
        写真,,🖼,neutral
        地図,,🗺,success
        メモ,,📝,warning
        時計,,⏰,neutral
        天気,,⛅,info
        設定,"1",⚙,neutral
    - kind: input
      leading: 🔍
      text: 検索
      trailing: 🎙
    - kind: divider
      text: "● ○ ○"
    - kind: nav
      items[4]{label,icon}:
        ,📞
        ,💬
        ,🌐
        ,🎵
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 📱 ホーム画面のアプリ一覧
    blocks[2]:
      - type: filter
        label: フォルダ
        one: true
        tags[3]: 💬 連絡,🧰 道具,🎨 楽しむ
        items[8]{icon,text,tags}:
          ✉,メール,💬 連絡
          📞,電話,💬 連絡
          📅,予定,🧰 道具
          📝,メモ,🧰 道具
          ⏰,時計,🧰 道具
          ⚙,設定,🧰 道具
          🖼,写真,🎨 楽しむ
          🎵,音楽,🎨 楽しむ
      - type: badges
        items[2]:
          - text: メール 3
            status: fail
          - 設定 1
```

---

```toon
ui-mock:
  title: 電卓
  chrome: phone
  theme: dark
  parts[5]:
    - kind: segments
      selected: 1
      items[3]: 標準,関数,換算
    - kind: text
      text: 1280 × 1.1 =
      look: muted
    - kind: text
      text: "1,408"
      look: display
    - kind: cells
      look: keys
      rows[5]:
        - [4]: AC,±,"%",÷
        - [4]: 7,8,9,×
        - [4]: 4,5,6,−
        - [4]: 1,2,3,＋
        - [4]: 0,"00",".",＝
      chosen[1]: ＝
      tones[6]{cell,tone}:
        AC,danger
        ÷,warning
        ×,warning
        −,warning
        ＋,warning
        ＝,accent
    - kind: chip
      text: 🕘 履歴 3件
```

---

```toon
ui-mock:
  title: 時計とアラーム
  chrome: phone
  theme: dark
  parts[9]:
    - kind: appbar
      title: アラーム
      actions[2]: ＋,⋯
    - kind: toggle
      text: "6:30 平日"
      on: true
    - kind: toggle
      text: "7:15 ごみの日（火・金）"
      on: true
    - kind: toggle
      text: "9:00 休日"
      on: false
    - kind: toast
      icon: ⏰
      tone: info
      text: 次のアラームまで 10時間48分
    - kind: text
      text: "03:12"
      look: display
    - kind: progress
      text: ⏳ タイマー（5分のうち残り 64%）
      value: 64
    - kind: buttons
      items[2]{label,tone,mark}:
        ⏸ 一時停止,accent,cursor
        ✕ 取消,neutral,
    - kind: nav
      selected: 1
      items[4]{label,icon}:
        アラーム,⏰
        世界時計,🌐
        タイマー,⏳
        計測,⏱
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: ⏰ 時計とアラーム
    blocks[1]:
      - type: tabs
        tabs[4]:
          - label: ⏰ アラーム
            blocks[3]:
              - type: switch
                label: "6:30 平日"
                blocks[1]{type,text}:
                  text,🔔 月〜金に鳴ります
                off[1]{type,text,muted}:
                  text,鳴りません,true
              - type: switch
                label: "7:15 ごみの日"
                blocks[1]{type,text}:
                  text,🔔 火・金に鳴ります
                off[1]{type,text,muted}:
                  text,鳴りません,true
              - type: notice
                tone: info
                title: 次のアラーム
                text: あと 10時間48分
          - label: 🌐 世界時計
            blocks[1]:
              - type: table
                caption: いまの時刻
                headers[3]: 都市,時刻,時差
                rows[3]:
                  - [3]: みかん市,"20:42",今日
                  - [3]: 北の港町,"11:42",−9時間
                  - [3]: 西の岬,"06:42",−14時間
          - label: ⏳ タイマー
            blocks[2]:
              - type: progress
                shape: ring
                label: 残り 03:12
                value: 64
                maximum: 100
              - type: badges
                items[3]:
                  - 1分
                  - 3分
                  - 5分
          - label: ⏱ 計測
            blocks[1]:
              - type: table
                caption: ラップ
                headers[2]: 周,時間
                rows[3]:
                  - [2]: 1周め,"01:12.4"
                  - [2]: 2周め,"01:09.8"
                  - [2]: 3周め,"01:15.1"
```

---

```toon
ui-mock:
  title: ファイル管理
  chrome: window
  window_title: 書類 — ファイル
  theme: light
  parts[5]:
    - kind: breadcrumb
      items[3]: ホーム,書類,2026年度
    - kind: input
      leading: 🔍
      text: このフォルダを検索
      trailing: ⇅
    - kind: columns
      items[2]:
        - title: 場所
          parts[2]:
            - kind: menu
              selected: 2
              items[5]: 🏠 ホーム,📄 書類,🖼 写真,⬇ 受け取り,🗑 ごみ箱
            - kind: bars
              items[1]{label,value,note,tone}:
                💾 本体,54,空き 118GB,info
        - title: 2026年度
          wide: true
          parts[3]:
            - kind: segments
              selected: 1
              items[2]: ☰ 一覧,▦ アイコン
            - kind: cells
              look: grid
              header: true
              rows[5]:
                - [4]: 名前,種類,サイズ,更新日
                - [4]: 📁 見積,フォルダ,4項目,12/20
                - [4]: 📁 議事録,フォルダ,12項目,12/24
                - [4]: 📄 計画書.pdf,PDF,1.2MB,12/18
                - [4]: 📊 集計.csv,CSV,48KB,12/27
              chosen[1]: 📄 計画書.pdf
            - kind: menu
              selected: 2
              items[5]: 開く,名前を変更,コピー,移動,ごみ箱へ
    - kind: divider
    - kind: text
      text: 4項目のうち 1項目を選択 ・ 空き 118GB
      look: muted
```

---

```toon
blocks[1]:
  - type: screen
    chrome: window
    title: 📁 ファイル管理
    blocks[3]:
      - type: breadcrumb
        items[3]{label,href}:
          🏠 ホーム,"#"
          書類,"#"
          2026年度,""
      - type: tabs
        look: segments
        tabs[2]:
          - label: ☰ 一覧
            blocks[1]:
              - type: table
                caption: 2026年度
                headers[4]: 名前,種類,サイズ,更新日
                rows[4]:
                  - [4]: 📁 見積,フォルダ,4項目,12/20
                  - [4]: 📁 議事録,フォルダ,12項目,12/24
                  - [4]: 📄 計画書.pdf,PDF,1.2MB,12/18
                  - [4]: 📊 集計.csv,CSV,48KB,12/27
          - label: ▦ アイコン
            blocks[1]:
              - type: gallery
                label: 2026年度
                items[4]{art,title,note}:
                  📁,見積,4項目
                  📁,議事録,12項目
                  📄,計画書.pdf,1.2MB
                  📊,集計.csv,48KB
      - type: text
        text: 4項目 ・ 空き 118GB
        muted: true
```

---

```toon
ui-mock:
  title: 検索結果
  chrome: browser
  window_title: search.example.com
  theme: light
  parts[8]:
    - kind: input
      leading: 🔍
      text: 自転車 空気入れ 選び方
      trailing: ✕
    - kind: tabs
      selected: 1
      items[4]: すべて,画像,動画,ニュース
    - kind: text
      text: 約 1,240件 ・ 0.31秒
      look: muted
    - kind: card
      title: 空気入れの選び方 — くらしの手帖
      text: バルブの形は3種類。まず自分の自転車の口金を確かめます。
      note: example.com › くらし
    - kind: card
      title: 初めての空気入れ、失敗しない3つの点
      text: 圧力計つき・軽さ・収納のしやすさで比べました。
      note: example.org › 特集
    - kind: accordion
      items[2]{text,open}:
        空気はどのくらいの頻度で入れる？,true
        口金の種類の見分け方は？,false
    - kind: chip
      text: 関連 携帯ポンプ
    - kind: pagination
      count: 5
      selected: 1
```

---

```toon
blocks[1]:
  - type: screen
    chrome: browser
    title: 🔍 検索結果
    blocks[3]:
      - type: tabs
        tabs[3]:
          - label: すべて
            blocks[2]:
              - type: text
                text: 約 1,240件 ・ 0.31秒
                muted: true
              - type: list
                items[3]{icon,text,note}:
                  🌐,空気入れの選び方 — くらしの手帖,example.com
                  🌐,初めての空気入れ、失敗しない3つの点,example.org
                  🌐,携帯ポンプの比べ方,example.net
          - label: 🖼 画像
            blocks[1]:
              - type: gallery
                label: 画像
                items[3]{art,title,note}:
                  🚲,口金の形,example.com
                  🔧,圧力計,example.org
                  🎒,携帯ポンプ,example.net
          - label: 📰 ニュース
            blocks[1]:
              - type: text
                text: 一致するニュースはありません。
                muted: true
      - type: accordion
        one: true
        items[2]{text,note,open}:
          空気はどのくらいの頻度で入れる？,2〜4週間に一度が目安です。,true
          口金の種類の見分け方は？,先端の太さと形で見分けます。,
      - type: pager
        prev: 前へ
        prev_href: "#"
        next: 次へ
        next_href: "#"
```

---

```toon
ui-mock:
  title: アプリストアの詳細
  chrome: phone
  theme: light
  parts[7]:
    - kind: appbar
      leading: ‹
      title: アプリ
      actions[1]: ⇪
    - kind: card
      title: 🍊 みかんメモ
      text: さっと書ける、かんたんメモ帳
      note: 仕事効率化 ・ アプリ内課金なし
      action: 入手
      tone: accent
    - kind: stats
      items[3]{label,value}:
        評価,"4.6"
        年齢,4+
        サイズ,24MB
    - kind: columns
      items[2]:
        - parts[3]:
            - kind: text
              text: "4.6"
              look: display
            - kind: rating
              value: 5
            - kind: text
              text: "1,280件の評価"
              look: muted
        - wide: true
          parts[1]:
            - kind: bars
              items[5]{label,value,note,tone}:
                ★5,72,922件,success
                ★4,19,243件,success
                ★3,5,64件,warning
                ★2,2,26件,danger
                ★1,2,25件,danger
    - kind: gallery
      columns: 3
      items[3]{title,note,art,tone}:
        一覧,,☰,neutral
        編集,,✎,neutral
        検索,,🔍,neutral
    - kind: accordion
      items[3]{text,open}:
        新機能 2.4,true
        プライバシー,false
        情報,false
    - kind: nav
      selected: 3
      items[4]{label,icon}:
        今日,☀
        ゲーム,🎮
        アプリ,▦
        検索,🔍
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 🛍️ アプリストアの詳細
    blocks[6]:
      - type: card
        title: 🍊 みかんメモ
        text: さっと書ける、かんたんメモ帳
        note: 仕事効率化 ・ アプリ内課金なし
        action: 入手
        href: "#"
      - type: stats
        items[3]:
          - [2]: 評価,"4.6"
          - [2]: 年齢,4+
          - [2]: サイズ,24MB
      - type: tabs
        look: segments
        tabs[2]:
          - label: ★ 星ごとの件数
            blocks[5]{type,shape,label,value,maximum}:
              progress,bar,★5,922,1280
              progress,bar,★4,243,1280
              progress,bar,★3,64,1280
              progress,bar,★2,26,1280
              progress,bar,★1,25,1280
          - label: 🔎 項目ごと
            blocks[1]:
              - type: rating
                items[3]{label,value,note}:
                  使いやすさ,4.5,""
                  見た目,5,""
                  安定性,4,1280件
      - type: gallery
        label: 画面の写真
        items[3]{art,title,note}:
          ☰,一覧,メモが並ぶ
          ✎,編集,書いてすぐ保存
          🔍,検索,言葉で探す
      - type: accordion
        items[3]{text,note,open}:
          新機能 2.4,フォルダの色分けと、検索の速さを直しました。,true
          プライバシー,集めるデータはありません。,
          情報,提供元 みかん工房 ・ 24MB ・ 日本語,
      - type: text
        text: 評価も件数も架空の見本です
        muted: true
```

---

```toon
ui-mock:
  title: パスワード管理
  chrome: phone
  theme: dark
  parts[8]:
    - kind: appbar
      leading: 🔐
      title: 保管庫
      actions[2]: ＋,⚙
    - kind: input
      leading: 🔍
      text: 保管庫を検索
      trailing: ⇅
    - kind: chip
      text: すべて 24
    - kind: chip
      text: ⚠ 弱い 2
    - kind: rows
      items[4]{text,icon,note}:
        みかん銀行,🏦,••••••••
        ことり通販,🛒,••••••••
        社内ポータル,🏢,••••••••
        図書館カード,📚,••••
    - kind: field
      label: ことり通販のパスワード
      text: ••••••••••••
      note: 同じものを2か所で使っています
      invalid: true
    - kind: buttons
      items[3]{label,tone,mark}:
        👁 表示,neutral,
        ⧉ コピー,accent,cursor
        ♻ 作り直す,neutral,
    - kind: toast
      icon: ✓
      tone: success
      text: コピーしました（30秒で消去）
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 🔐 パスワード管理
    blocks[3]:
      - type: stats
        items[3]:
          - [2]: 保管,"24"
          - [2]: 弱い,"2"
          - [2]: 使い回し,"1"
      - type: filter
        label: 絞り込み
        one: true
        tags[3]: 💴 お金,🛒 買い物,⚠ 要確認
        items[4]{icon,text,tags}:
          🏦,みかん銀行 ••••••••,💴 お金
          🛒,ことり通販 ••••••••,🛒 買い物|⚠ 要確認
          🏢,社内ポータル ••••••••,⚠ 要確認
          📚,図書館カード ••••,🛒 買い物
      - type: switch
        label: 👁 ことり通販の詳細
        blocks[2]:
          - type: kv
            rows[3]:
              - [2]: ユーザー名,user@example.com
              - [2]: パスワード,••••••••••••
              - [2]: 更新,2026-03-02
          - type: notice
            tone: warn
            title: 使い回し
            text: 同じパスワードを2か所で使っています。
        off[1]{type,text,muted}:
          text,値は伏せています,true
```

---

```toon
ui-mock:
  title: 二段階認証
  chrome: dialog
  window_title: 本人確認
  theme: light
  parts[8]:
    - kind: stepper
      selected: 2
      items[3]: パスワード,確認コード,完了
    - kind: text
      text: 認証アプリに表示された6桁のコードを入力してください。
    - kind: cells
      look: keys
      rows[1]:
        - [6]: 4,8,1,▏,・,・
      chosen[1]: r1c4
    - kind: progress
      text: "残り 0:24 で次のコードに切り替わります"
      value: 80
    - kind: checklist
      items[1]{text,checked}:
        この端末を30日間信頼する,false
    - kind: buttons
      items[2]{label,tone,mark}:
        戻る,neutral,
        確認,accent,cursor
    - kind: divider
      text: 届かないとき
    - kind: rows
      items[2]{text,icon,note}:
        メールで受け取る,✉,u***@example.com
        予備コードを使う,🔑,残り8個
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 🔑 二段階認証
    blocks[4]:
      - type: stepper
        label: 本人確認
        current: 2
        steps[3]{label,note}:
          パスワード,入力済み
          確認コード,6桁を入力
          完了,ログイン
      - type: output
        text: "[4][8][1] [_][ ][ ]   残り 0:24"
      - type: checklist
        title: この端末
        items[1]{text,checked,note}:
          30日間信頼する,,共用の端末では付けない
      - type: accordion
        one: true
        items[3]{text,note,open}:
          コードが届かない,時刻のずれを直して、もう一度開きます。,
          メールで受け取る,u***@example.com に送ります。,
          予備コードを使う,残り8個。1つは1回だけ使えます。,
```

---

```toon
ui-mock:
  title: Cookieの同意
  chrome: browser
  window_title: shop.example.com
  theme: light
  parts[8]:
    - kind: lines
      count: 3
    - kind: card
      title: 🍪 Cookieの使用について
      text: 表示の改善と利用状況の把握のためにCookieを使います。
      note: いつでも設定から変更できます
      tone: info
    - kind: toggle
      text: 必須（常にオン）
      on: true
    - kind: toggle
      text: 分析
      on: false
    - kind: toggle
      text: 広告
      on: false
    - kind: accordion
      items[1]{text,open}:
        くわしい説明,false
    - kind: buttons
      items[3]{label,tone,mark}:
        必須のみ,neutral,cursor
        選んだものを保存,neutral,
        すべて同意,accent,
    - kind: chip
      text: 📄 プライバシーポリシー
```

---

```toon
blocks[1]:
  - type: screen
    chrome: browser
    title: 🍪 Cookieの同意
    blocks[5]:
      - type: notice
        tone: info
        title: Cookieの使用について
        text: 表示の改善と利用状況の把握のためにCookieを使います。
      - type: switch
        label: 📊 分析
        blocks[1]{type,text}:
          text,どのページが読まれたかを数えます。
        off[1]{type,text,muted}:
          text,分析のCookieは使いません。,true
      - type: switch
        label: 📣 広告
        blocks[1]{type,text}:
          text,関心に合わせた広告を出します。
        off[1]{type,text,muted}:
          text,広告のCookieは使いません。,true
      - type: accordion
        items[2]{text,note,open}:
          必須のCookieとは？,ログインやカートの保持に使い、オフにできません。,
          保存される期間は？,最長で13か月です。,
      - type: links
        look: buttons
        items[2]{label,href}:
          必須のみ,"#"
          すべて同意,"#"
```

---

```toon
ui-mock:
  title: ページが見つからない（404）
  chrome: browser
  window_title: www.example.com/old-page
  theme: light
  parts[7]:
    - kind: text
      text: "404"
      look: display
    - kind: image
      art: 🧭
    - kind: text
      text: ページが見つかりません
      look: heading
    - kind: text
      text: 移動したか、アドレスが違うようです。
      look: muted
    - kind: input
      leading: 🔍
      text: サイト内を検索
    - kind: buttons
      items[2]{label,tone,mark}:
        ⌂ トップへ,accent,cursor
        ‹ 前のページ,neutral,
    - kind: rows
      items[3]{text,icon,note}:
        お知らせ,📣,
        よくある質問,❓,
        お問い合わせ,✉,
```

---

```toon
blocks[1]:
  - type: screen
    chrome: browser
    title: 🧭 ページが見つからない（404）
    blocks[4]:
      - type: output
        text: "404  ページが見つかりません"
      - type: notice
        tone: warn
        title: 見つかりません
        text: 移動したか、アドレスが違うようです。
      - type: links
        look: buttons
        items[2]{label,href}:
          ⌂ トップへ,"#"
          ‹ 前のページ,"#"
      - type: list
        items[3]{icon,text,note,href}:
          📣,お知らせ,新着,"#"
          ❓,よくある質問,12件,"#"
          ✉,お問い合わせ,,"#"
```

---

```toon
ui-mock:
  title: 空の状態
  chrome: phone
  theme: light
  parts[7]:
    - kind: appbar
      leading: ☰
      title: お気に入り
      actions[1]: 🔍
    - kind: segments
      selected: 2
      items[2]: すべて,お気に入り
    - kind: image
      art: 📭
    - kind: text
      text: まだ何もありません
      look: heading
    - kind: text
      text: ☆ を押すと、ここに集まります。
      look: muted
    - kind: buttons
      items[1]{label,tone,mark}:
        ＋ 探しに行く,accent,cursor
    - kind: nav
      selected: 3
      items[4]{label,icon}:
        ホーム,⌂
        探す,🔍
        お気に入り,☆
        自分,◯
```

---

```toon
ui-mock:
  title: 読み込み中のスケルトン
  chrome: phone
  theme: light
  parts[8]:
    - kind: appbar
      leading: ☰
      title: ホーム
      actions[1]: 🔔
    - kind: columns
      items[2]:
        - parts[1]:
            - kind: image
              art: ░░
        - wide: true
          parts[1]:
            - kind: lines
              count: 2
    - kind: image
      art: ░░░░
    - kind: lines
      count: 3
    - kind: columns
      items[2]:
        - parts[2]:
            - kind: image
              art: ░░
            - kind: lines
              count: 1
        - parts[2]:
            - kind: image
              art: ░░
            - kind: lines
              count: 1
    - kind: divider
    - kind: progress
      text: 読み込み中…
      value: 40
    - kind: nav
      items[4]{label,icon}:
        ,⌂
        ,🔍
        ,🔔
        ,◯
```

---

```toon
ui-mock:
  title: オフライン
  chrome: phone
  theme: light
  parts[8]:
    - kind: statusbar
      time: "18:20"
      icons[2]: ✈,🔋
    - kind: toast
      icon: ⚠
      tone: danger
      text: インターネットに接続していません
    - kind: image
      art: 📡
      text: 接続を確かめています
    - kind: buttons
      items[2]{label,tone,mark}:
        ↻ 再試行,accent,cursor
        ⚙ 通信の設定,neutral,
    - kind: toggle
      text: ✈ 機内モード
      on: true
    - kind: divider
      text: 保存済みは読めます
    - kind: rows
      items[3]{text,icon,note}:
        朝のニュースまとめ,📰,保存済み
        旅のしおり,🧳,保存済み
        レシピ帳,🍳,一部のみ
    - kind: text
      text: 最終更新 17:52
      look: muted
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 📡 オフライン
    blocks[2]:
      - type: switch
        label: ✈ 機内モード
        blocks[2]:
          - type: notice
            tone: block
            title: オフライン
            text: インターネットに接続していません。保存済みは読めます。
          - type: list
            items[3]{icon,text,note}:
              📰,朝のニュースまとめ,保存済み
              🧳,旅のしおり,保存済み
              🍳,レシピ帳,一部のみ
        off[2]:
          - type: notice
            tone: info
            title: オンライン
            text: 最新の内容を表示しています。
          - type: list
            items[4]{icon,text,note}:
              📰,朝のニュースまとめ,"18:20"
              🧳,旅のしおり,"18:02"
              🍳,レシピ帳,"17:52"
              🎬,今週の動画,"17:30"
      - type: text
        text: 最終更新 17:52
        muted: true
```

---

```toon
ui-mock:
  title: アップデートの案内
  chrome: dialog
  window_title: ソフトウェア更新
  theme: light
  parts[8]:
    - kind: image
      art: ⬆
    - kind: text
      text: バージョン 5.2 を利用できます
      look: heading
    - kind: text
      text: いま 5.1 ・ 320MB ・ 約6分
      look: muted
    - kind: accordion
      items[3]{text,open}:
        新しくなったこと,true
        直した不具合,false
        対応する機種,false
    - kind: progress
      text: ダウンロード中 198MB / 320MB
      value: 62
    - kind: toggle
      text: 夜間に自動で更新する
      on: true
    - kind: toast
      icon: 🔌
      tone: warning
      text: 電源につないだままにしてください
    - kind: buttons
      items[2]{label,tone,mark}:
        あとで,neutral,
        今すぐ再起動,accent,cursor
```

---

```toon
blocks[1]:
  - type: screen
    chrome: window
    title: ⬆️ アップデートの案内
    blocks[5]:
      - type: revision
        old: バージョン 5.1
        new: バージョン 5.2
      - type: progress
        label: ダウンロード（MB）
        value: 198
        maximum: 320
      - type: accordion
        one: true
        items[3]{text,note,open}:
          新しくなったこと,ロック画面のウィジェットと、検索の速さ。,true
          直した不具合,時計のアラームが鳴らないことがある問題。,
          対応する機種,2022年以降の機種。,
      - type: switch
        label: 🌙 夜間に自動で更新する
        blocks[1]{type,text}:
          text,2:00〜4:00 の充電中に更新します。
        off[1]{type,text,muted}:
          text,更新は手動で始めます。,true
      - type: dialog
        label: 🔁 今すぐ再起動
        title: 再起動しますか？
        note: 開いている書類を保存してから再起動します。約6分かかります。
```

---

```toon
ui-mock:
  title: 権限の要求
  chrome: dialog
  theme: light
  parts[5]:
    - kind: text
      text: 「おさんぽ地図」に位置情報の使用を許可しますか？
      look: heading
    - kind: text
      text: 現在地の周りの道と、歩いた距離を表示するために使います。
      look: muted
    - kind: image
      lines[5]:
        - [4]: 0,30,160,30
        - [4]: 0,70,160,70
        - [4]: 50,0,50,90
        - [4]: 120,0,120,90
        - [10]: 62,40,108,40,108,62,62,62,62,40
      dots[2]:
        - [3]: 85,51,4
        - [3]: 85,51,34
      labels[2]{x,y,text}:
        85,80,おおよそ
        85,22,正確 📍
      text: 大きい円がおおよその位置、点が正確な位置
    - kind: radio
      selected: 2
      items[3]: 1度だけ許可,アプリの使用中は許可,許可しない
    - kind: toggle
      text: 正確な位置情報
      on: false
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 📍 権限の要求
    blocks[3]:
      - type: dialog
        label: 📍 位置情報を使う
        title: 「おさんぽ地図」に位置情報の使用を許可しますか？
        note: 現在地の周りの道と、歩いた距離を表示するために使います。設定からいつでも変えられます。
      - type: switch
        label: 🎯 正確な位置情報
        blocks[1]{type,text}:
          text,数メートルの精度で現在地を使います。
        off[1]{type,text,muted}:
          text,おおよその位置（数km）だけを使います。,true
      - type: table
        caption: このアプリの権限
        headers[2]: 権限,状態
        rows[3]:
          - [2]: 📍 位置情報,使用中のみ
          - [2]: 📷 カメラ,未設定
          - [2]: 🔔 通知,許可
```

---

```toon
ui-mock:
  title: スマートウォッチ
  chrome: watch
  theme: dark
  parts[6]:
    - kind: text
      text: "10:09"
      look: display
    - kind: text
      text: 月 28 ・ ☁ 6℃
      look: muted
    - kind: bars
      items[3]{label,value,note,tone}:
        🔥 ムーブ,82,410kcal,danger
        🏃 運動,60,18分,success
        🧍 立つ,75,9時間,info
    - kind: stats
      items[3]{label,value}:
        ♥ 心拍,"72"
        👣 歩数,"6,480"
        🔋,"68%"
    - kind: toast
      icon: 💬
      tone: info
      text: 佐藤さん「着きました」
    - kind: buttons
      items[2]{label,tone,mark}:
        ✕,neutral,
        ↩ 返信,accent,cursor
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: ⌚ スマートウォッチ
    blocks[1]:
      - type: tabs
        look: segments
        tabs[3]:
          - label: 🏃 きょうの動き
            blocks[3]{type,shape,label,value,maximum}:
              progress,ring,🔥 ムーブ（kcal）,410,500
              progress,ring,🏃 運動（分）,18,30
              progress,ring,🧍 立つ（時間）,9,12
          - label: ♥ からだ
            blocks[1]:
              - type: stats
                items[3]:
                  - [2]: ♥ 心拍,"72"
                  - [2]: 👣 歩数,"6,480"
                  - [2]: 🔋 電池,"68%"
          - label: 💬 通知
            blocks[1]:
              - type: bubbles
                items[2]{who,text,side,reaction}:
                  佐藤さん,着きました,,
                  わたし,いま行きます,right,👍
```

---

```toon
ui-mock:
  title: スマートホーム
  chrome: phone
  theme: dark
  parts[9]:
    - kind: appbar
      leading: 🏠
      title: わが家
      actions[2]: ＋,⚙
    - kind: segments
      selected: 1
      items[4]: リビング,寝室,台所,玄関
    - kind: stats
      items[3]{label,value}:
        室温,22℃
        湿度,48%
        電力,320W
    - kind: toggle
      text: 💡 天井の照明
      on: true
    - kind: slider
      text: 明るさ
      value: 70
    - kind: toggle
      text: ❄ エアコン 23℃
      on: true
    - kind: toggle
      text: 🔒 玄関の鍵
      on: true
    - kind: buttons
      items[3]{label,tone,mark}:
        ☀ おはよう,neutral,
        🎬 映画,accent,cursor
        🌙 おやすみ,neutral,
    - kind: nav
      items[3]{label,icon}:
        ホーム,🏠
        自動化,⚙
        履歴,🕘
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 🏠 スマートホーム
    blocks[2]:
      - type: stats
        items[3]:
          - [2]: 室温,22℃
          - [2]: 湿度,48%
          - [2]: 電力,320W
      - type: tabs
        look: segments
        tabs[3]:
          - label: 🛋 リビング
            blocks[2]:
              - type: switch
                label: 💡 天井の照明
                blocks[1]{type,shape,label,value,maximum}:
                  progress,bar,明るさ,70,100
                off[1]{type,text,muted}:
                  text,消灯中,true
              - type: switch
                label: ❄ エアコン
                blocks[1]:
                  - type: kv
                    rows[2]:
                      - [2]: 設定,冷房 23℃
                      - [2]: 風量,自動
                off[1]{type,text,muted}:
                  text,停止中,true
          - label: 🛏 寝室
            blocks[1]:
              - type: switch
                label: 🌙 間接照明
                blocks[1]{type,shape,label,value,maximum}:
                  progress,bar,明るさ,20,100
                off[1]{type,text,muted}:
                  text,消灯中,true
          - label: 🚪 玄関
            blocks[2]:
              - type: switch
                label: 🔒 玄関の鍵
                blocks[1]{type,text}:
                  text,施錠しています
                off[1]:
                  - type: notice
                    tone: warn
                    title: 解錠中
                    text: 玄関の鍵が開いています。
              - type: list
                items[2]{icon,text,note}:
                  🔔,呼び鈴が鳴りました,"14:02"
                  🔒,自動で施錠しました,"8:31"
```

---

```toon
ui-mock:
  title: 車載ナビ
  chrome: tv
  theme: dark
  parts[4]:
    - kind: columns
      items[2]:
        - title: 北が上 ・ 縮尺 200m
          wide: true
          parts[1]:
            - kind: image
              lines[6]:
                - [4]: 0,25,200,25
                - [4]: 0,75,200,75
                - [4]: 40,0,40,100
                - [4]: 110,0,110,100
                - [4]: 170,0,170,100
                - [10]: 40,8,40,25,110,25,110,75,170,75
              dots[2]:
                - [3]: 40,8,5
                - [3]: 170,75,4
              labels[5]{x,y,text}:
                56,8,▲ 自車
                75,33,みどり通り
                184,84,🏁 目的地
                185,33,⛽
                125,50,🚧
              text: 太い折れ線が案内の道
        - title: 次の案内
          parts[3]:
            - kind: text
              text: ↱ 300m
              look: display
            - kind: text
              text: みどり通り方面へ右折 ・ その先 ↑ 2.4km 直進
            - kind: pairs
              items[3]{label,value,look}:
                到着,"15:42",total
                残り,18分,
                距離,7.6km,
    - kind: toast
      icon: 🚧
      tone: warning
      text: 2km 先 工事で車線規制
    - kind: buttons
      items[3]{label,tone,mark}:
        🔍 目的地,neutral,
        🔇 音声,neutral,
        ✕ 案内終了,danger,
    - kind: nav
      selected: 1
      items[4]{label,icon}:
        ナビ,🧭
        音楽,🎵
        電話,📞
        車両,🚗
```

---

```toon
blocks[1]:
  - type: screen
    chrome: window
    title: 🧭 車載ナビ
    blocks[3]:
      - type: notice
        tone: warn
        title: 🚧 2km 先
        text: 工事で車線規制
      - type: stepper
        look: timeline
        label: 目的地までの道順
        current: 2
        steps[5]{time,label,note}:
          "15:24",▲ 出発,いまの場所から北へ
          "15:25",↱ 右折,300m 先・みどり通り方面
          "15:31",↑ 直進,2.4km・途中に工事の車線規制
          "15:39",↰ 左折,⛽ の角を曲がる
          "15:42",🏁 到着,目的地は右側
      - type: kv
        rows[3]:
          - [2]: 到着,"15:42"
          - [2]: 残り,18分
          - [2]: 距離,7.6km
```

---

```toon
ui-mock:
  title: テレビのホーム
  chrome: tv
  theme: dark
  parts[6]:
    - kind: tabs
      selected: 1
      items[5]: ホーム,映画,番組,アプリ,入力切替
    - kind: card
      title: 🎬 今夜のおすすめ「海辺の灯台」
      text: ドラマ ・ 全8話 ・ 字幕
      note: 続きから 第3話 12:40
      action: ▶ 再生
      tone: accent
    - kind: divider
      text: 続きを見る
    - kind: gallery
      columns: 4
      items[4]{title,note,art,tone}:
        海辺の灯台,第3話,🌊,accent
        森の食堂,第1話,🍲,neutral
        星空さんぽ,45分,✨,neutral
        ねこ日和,第7話,🐈,neutral
    - kind: gallery
      columns: 4
      items[4]{title,note,art,tone}:
        動画,,▶,info
        音楽,,♪,success
        写真,,🖼,neutral
        設定,,⚙,neutral
    - kind: text
      text: ◀ ▶ で選ぶ ・ 決定で開く ・ 戻るで閉じる
      look: muted
```

---

```toon
blocks[1]:
  - type: screen
    chrome: window
    title: 📺 テレビのホーム
    blocks[1]:
      - type: tabs
        tabs[4]:
          - label: ⌂ ホーム
            blocks[2]:
              - type: card
                title: 🎬 今夜のおすすめ「海辺の灯台」
                text: ドラマ ・ 全8話 ・ 字幕
                note: 続きから 第3話 12:40
                action: ▶ 再生
                href: "#"
              - type: gallery
                label: 続きを見る
                items[4]{art,title,note}:
                  🌊,海辺の灯台,第3話
                  🍲,森の食堂,第1話
                  ✨,星空さんぽ,45分
                  🐈,ねこ日和,第7話
          - label: 🎬 映画
            blocks[1]:
              - type: gallery
                label: 新着の映画
                items[3]{art,title,note}:
                  🚂,夜行列車の約束,112分
                  🏔,雪山のパン屋,98分
                  🎈,風船の旅,87分
          - label: ▦ アプリ
            blocks[1]:
              - type: gallery
                label: アプリ
                items[4]{art,title,note}:
                  ▶,動画,
                  ♪,音楽,
                  🖼,写真,
                  ⚙,設定,
          - label: 🔌 入力切替
            blocks[1]:
              - type: list
                items[3]{icon,text,note}:
                  📡,放送,視聴中
                  🎮,入力1,ゲーム機
                  💻,入力2,未接続
```

---

```toon
ui-mock:
  title: 印刷ダイアログ
  chrome: dialog
  window_title: 印刷
  theme: light
  parts[4]:
    - kind: columns
      items[2]:
        - title: 設定
          wide: true
          parts[6]:
            - kind: select
              text: プリンター
              items[1]: 2階 複合機（準備完了）
            - kind: cells
              look: keys
              rows[1]:
                - [4]: 部数,－,2,＋
              chosen[1]: r1c3
            - kind: radio
              selected: 2
              items[3]: すべて,ページ指定,選択した部分
            - kind: field
              label: ページ
              text: "1-3, 5"
              note: 全 8ページ
            - kind: segments
              selected: 1
              items[2]: ▯ 縦,▭ 横
            - kind: select
              items[3]: A4,白黒,両面（長辺）
        - title: 仕上がり
          parts[2]:
            - kind: canvas
              lines[6]:
                - "┌────────────┐"
                - "│ ━━━━━━     │"
                - "│ ────────── │"
                - "│ ───────    │"
                - "│ ▦▦▦  ───── │"
                - "└────────────┘"
            - kind: pagination
              count: 4
              selected: 1
    - kind: pairs
      items[3]{label,value,look}:
        印刷するページ,4ページ,
        1部の紙（両面）,2枚,
        使う紙 2部,4枚,total
    - kind: toggle
      text: PDFとして保存
      on: false
    - kind: buttons
      items[2]{label,tone,mark}:
        キャンセル,neutral,
        🖨 印刷,accent,cursor
```

---

```toon
blocks[1]:
  - type: screen
    chrome: window
    title: 🖨️ 印刷ダイアログ
    blocks[4]:
      - type: tabs
        look: select
        tabs[2]:
          - label: 2階 複合機（準備完了）
            blocks[1]:
              - type: kv
                rows[3]:
                  - [2]: 用紙,A4
                  - [2]: 色,白黒・カラー
                  - [2]: 両面,できる
          - label: 受付 ラベルプリンター（用紙切れ）
            blocks[1]:
              - type: notice
                tone: warn
                title: 用紙切れ
                text: ラベル用紙を補充してください。
      - type: tally
        label: 🖨 部数と使う紙
        unit: 枚
        note: 部数を増やすと、使う紙の枚数が変わります。印刷はされません
        items[3]{icon,text,note,value,most,count}:
          📄,本文 1〜3・5ページ,両面で1部 2枚,2,9,2
          📑,表紙をつける,片面で1部 1枚,1,9,
          🧾,控えを1枚,片面,1,1,
      - type: tabs
        look: segments
        tabs[2]:
          - label: ▯ 縦
            blocks[1]:
              - type: output
                text: "┌────────┐\n│ ━━━━   │\n│ ────── │\n│ ─────  │\n│ ▦▦ ─── │\n└────────┘"
          - label: ▭ 横
            blocks[1]:
              - type: output
                text: "┌──────────────┐\n│ ━━━━   ▦▦▦   │\n│ ──────  ──── │\n└──────────────┘"
      - type: dialog
        label: 🖨 印刷
        title: 印刷しますか？
        note: A4 白黒 両面。上で数えた枚数の紙を使います。
```

---

```toon
ui-mock:
  title: ストレージの使用量
  chrome: phone
  theme: light
  parts[8]:
    - kind: appbar
      leading: ‹
      title: ストレージ
    - kind: progress
      text: 98GB / 128GB 使用中
      value: 77
    - kind: bars
      items[5]{label,from,value,note,tone}:
        🖼 写真と動画,0,36,46GB,accent
        ▦ アプリ,36,23,30GB,info
        📄 書類,59,11,14GB,success
        ⚙ システム,70,7,8GB,neutral
        空き,77,23,30GB,
    - kind: toast
      icon: 💡
      tone: info
      text: 整理すると 12GB 空けられます
    - kind: checklist
      items[3]{text,checked}:
        ごみ箱を空にする（3.2GB）,true
        重複した写真（5.1GB）,true
        使っていないアプリ（3.7GB）,false
    - kind: pairs
      items[2]{label,value,look}:
        選んだ 2件で空く量,8.3GB,total
        整理したあとの空き,38.3GB,muted
    - kind: buttons
      items[1]{label,tone,mark}:
        🧹 選んだものを整理,accent,cursor
    - kind: text
      text: 最終確認 今日 9:12
      look: muted
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 💾 ストレージの使用量
    blocks[4]:
      - type: progress
        shape: bar
        label: 使用中（GB）
        value: 98
        maximum: 128
      - type: tabs
        look: segments
        tabs[2]:
          - label: 📊 内訳
            blocks[4]{type,shape,label,value,maximum}:
              progress,bar,🖼 写真と動画（GB）,46,128
              progress,bar,▦ アプリ（GB）,30,128
              progress,bar,📄 書類（GB）,14,128
              progress,bar,⚙ システム（GB）,8,128
          - label: ▦ 升目
            blocks[1]:
              - type: progress
                shape: waffle
                label: 使用中（%）
                value: 77
                maximum: 100
      - type: tally
        label: 🧹 整理するものを選ぶ
        unit: MB
        note: 選ぶと、空く量の合計が変わります（1GB = 1000MB の見本）。何も消しません
        items[5]{icon,text,note,value,count}:
          🗑,ごみ箱を空にする,30日より前のもの,3200,1
          🖼,重複した写真,412枚,5100,1
          ▦,使っていないアプリ,半年開いていない 6個,3700,
          ⬇,受け取ったままのファイル,28個,1900,
          💬,古いやりとりの添付,1年より前,2400,
      - type: notice
        tone: info
        title: ヒント
        text: 上の3つで 12GB 空けられます。
```
:::
::::

## 🌱 記録・暮らし・お金

::::details 22 画面（動く版 19）
:::samples 🌱 記録・暮らし・お金（41）
```toon
ui-mock:
  title: 歩数の記録
  chrome: phone
  theme: light
  parts[7]:
    - kind: statusbar
      time: "07:42"
      icons[3]: 📶,🛜,🔋
    - kind: appbar
      leading: ☰
      title: 歩数
      actions[1]: 📅
    - kind: segments
      selected: 2
      items[3]: 日,週,月
    - kind: stats
      items[3]{label,value}:
        今日,"6,214"
        距離,4.1km
        階段,"8"
    - kind: bars
      items[6]{label,value,note,tone}:
        月,81,"8,120",
        火,65,"6,480",
        水,100,"10,032",success
        木,84,"8,406",
        金,50,"4,950",warning
        土（今日）,62,"6,214",accent
    - kind: rows
      items[3]{text,icon,note}:
        朝の散歩,🚶,"2,104歩"
        通勤,🚉,"3,020歩"
        買い物,🛒,"1,090歩"
    - kind: nav
      selected: 1
      items[4]{label,icon}:
        歩数,👣
        記録,☰
        なかま,웃
        設定,⚙
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 👣 歩数の記録
    blocks[1]:
      - type: tabs
        look: segments
        tabs[3]:
          - label: 日
            blocks[2]:
              - type: stats
                items[3]:
                  - [2]: 今日,"6,214"
                  - [2]: 距離,4.1km
                  - [2]: 階段,8
              - type: list
                items[3]{icon,text,note}:
                  🚶,朝の散歩,"2,104歩"
                  🚉,通勤,"3,020歩"
                  🛒,買い物,"1,090歩"
          - label: 週
            blocks[6]:
              - type: progress
                label: 月 8,120歩
                value: 8120
                maximum: 10000
              - type: progress
                label: 火 6,480歩
                value: 6480
                maximum: 10000
              - type: progress
                label: 水 10,032歩（目標に届いた）
                value: 10000
                maximum: 10000
              - type: progress
                label: 木 8,406歩
                value: 8406
                maximum: 10000
              - type: progress
                label: 金 4,950歩
                value: 4950
                maximum: 10000
              - type: progress
                label: 土 6,214歩（今日）
                value: 6214
                maximum: 10000
          - label: 月
            blocks[1]:
              - type: stats
                items[2]:
                  - [2]: 今月の合計,"186,420"
                  - [2]: 記録した日,26
```

---

```toon
ui-mock:
  title: 睡眠の記録
  chrome: phone
  theme: dark
  parts[7]:
    - kind: appbar
      leading: ‹
      title: 昨夜の睡眠
      actions[1]: ⋯
    - kind: stats
      items[3]{label,value}:
        就寝,"23:40"
        起床,"06:35"
        時間,6時間55分
    - kind: text
      text: 眠りの深さ（左が就寝、右が起床）
      look: muted
    - kind: bars
      items[7]{label,from,value,note,tone}:
        浅い,0,14,"23:40",info
        深い,14,22,"00:40",accent
        浅い,36,16,"02:10",info
        夢を見る,52,12,"03:15",success
        深い,64,10,"04:05",accent
        浅い,74,20,"04:45",info
        目が覚めた,94,6,"06:10",warning
    - kind: table
      rows[4]:
        - [3]: 日付,就寝,時間
        - [3]: 12/27,"23:40",6時間55分
        - [3]: 12/26,"00:10",6時間20分
        - [3]: 12/25,"23:05",7時間30分
    - kind: toggle
      text: めざまし 06:30
      on: true
    - kind: nav
      selected: 2
      items[3]{label,icon}:
        今日,☾
        記録,▦
        設定,⚙
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: ☾ 睡眠の記録
    blocks[6]:
      - type: stats
        items[3]:
          - [2]: 就寝,"23:40"
          - [2]: 起床,"06:35"
          - [2]: 時間,6時間55分
      - type: progress
        label: 深い眠り 2時間13分
        value: 32
        maximum: 100
      - type: progress
        label: 浅い眠り 3時間27分
        value: 50
        maximum: 100
      - type: progress
        label: 夢を見る眠り 50分
        value: 12
        maximum: 100
      - type: table
        caption: 最近の記録
        headers[3]: 日付,就寝,時間
        rows[3]:
          - [3]: 12/27,"23:40",6時間55分
          - [3]: 12/26,"00:10",6時間20分
          - [3]: 12/25,"23:05",7時間30分
      - type: switch
        label: ⏰ めざまし
        blocks[1]{type,text}:
          text,あす 06:30 に鳴ります。
        off[1]{type,text,muted}:
          text,めざましはオフです。,true
```

---

```toon
ui-mock:
  title: 瞑想タイマー
  chrome: phone
  theme: dark
  parts[7]:
    - kind: appbar
      leading: ‹
      title: しずかな時間
      actions[1]: ♪
    - kind: image
      art: ◯
      text: 息を吸って、ゆっくり吐く
    - kind: text
      text: "10:00"
      look: display
    - kind: slider
      text: 長さ（分）
      value: 10
    - kind: radio
      selected: 2
      items[4]: 無音,雨,波,鈴
    - kind: buttons
      items[2]{label,tone,mark}:
        ▶ はじめる,accent,cursor
        ↺ リセット,neutral,
    - kind: toast
      icon: ☾
      tone: info
      text: 終わりに鈴が1回鳴ります
```

---

```toon
ui-mock:
  title: 食事の記録一覧
  chrome: phone
  theme: light
  parts[7]:
    - kind: appbar
      leading: ‹
      title: 12月28日（月）
      actions[2]: 📅,🔍
    - kind: segments
      selected: 1
      items[4]: 朝,昼,夜,間食
    - kind: rows
      items[3]{text,icon,note}:
        トーストと目玉焼き,🍞,"07:10"
        ヨーグルト,🥛,"07:15"
        コーヒー,☕,"07:20"
    - kind: gallery
      columns: 3
      items[3]{title,note,art,tone}:
        朝,3品,🍳,info
        昼,2品,🍱,success
        夜,未記録,🍽,neutral
    - kind: input
      leading: ＋
      text: 食べたものを書く
      trailing: 📷
    - kind: divider
      text: きのうの記録
    - kind: rows
      items[2]{text,icon,note}:
        焼き魚定食,🐟,夜
        みかん,🍊,間食
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 🍽 食事の記録一覧
    blocks[1]:
      - type: tabs
        look: segments
        tabs[4]:
          - label: 朝
            blocks[1]:
              - type: list
                items[3]{icon,text,note}:
                  🍞,トーストと目玉焼き,"07:10"
                  🥛,ヨーグルト,"07:15"
                  ☕,コーヒー,"07:20"
          - label: 昼
            blocks[1]:
              - type: list
                items[2]{icon,text,note}:
                  🍱,のり弁当,"12:20"
                  🍵,緑茶,"12:25"
          - label: 夜
            blocks[1]:
              - type: text
                text: まだ記録がありません。
                muted: true
          - label: 間食
            blocks[1]:
              - type: list
                items[1]{icon,text,note}:
                  🍊,みかん,"15:30"
```

---

```toon
ui-mock:
  title: 習慣トラッカー
  chrome: phone
  theme: light
  parts[7]:
    - kind: appbar
      leading: ☰
      title: 今日の習慣
      actions[1]: ＋
    - kind: cells
      look: grid
      header: true
      rows[5]:
        - [8]: 今週,月,火,水,木,金,土,日
        - [8]: ストレッチ,●,●,●,○,●,●,""
        - [8]: 読書,●,○,●,●,●,○,""
        - [8]: 水を飲む,●,●,●,●,●,●,""
        - [8]: 片づけ,○,●,○,●,○,●,""
      chosen[3]: r2c7,r4c7,r5c7
      tones[1]{cell,tone}:
        ●,success
    - kind: checklist
      items[4]{text,checked}:
        ストレッチ 5分,true
        読書 10ページ,false
        水を飲む,true
        机を片づける,true
    - kind: progress
      text: 今日 3 / 4
      value: 75
    - kind: chip
      text: 🔥 12日つづいています
    - kind: chip
      text: ⏰ 21時に知らせる
    - kind: nav
      selected: 1
      items[3]{label,icon}:
        今日,☑
        ふりかえり,▦
        設定,⚙
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: ☑ 習慣トラッカー
    blocks[4]:
      - type: checklist
        title: 今日の習慣
        items[4]{text,checked,note}:
          ストレッチ 5分,true,朝
          読書 10ページ,,夜
          水を飲む,true,
          机を片づける,true,
      - type: progress
        shape: waffle
        label: 今週つけたしるし
        value: 17
        maximum: 24
      - type: badges
        items[2]:
          - 🔥 12日つづいています
          - ⏰ 21時に知らせる
      - type: table
        caption: 今週のしるし
        headers[4]: 習慣,月〜水,木〜土,数
        rows[4]:
          - [4]: ストレッチ,●●●,○●●,5
          - [4]: 読書,●○●,●●○,4
          - [4]: 水を飲む,●●●,●●●,6
          - [4]: 片づけ,○●○,●○●,3
```

---

```toon
ui-mock:
  title: 日記の入力
  chrome: note
  parts[6]:
    - kind: text
      text: 12月28日（月）くもり
      look: heading
    - kind: cells
      look: keys
      rows[1]:
        - [4]: 😄 よい,😐 ふつう,🙁 いまいち,😴 ねむい
      chosen[1]: 😄 よい
    - kind: text
      text: 大掃除の一日目。窓をふいたら部屋が明るくなった。
    - kind: lines
      count: 4
    - kind: image
      art: 🪟
      text: ぴかぴかの窓
    - kind: text
      text: 328文字 ・ 下書きを保存しました
      look: muted
```

---

```toon
ui-mock:
  title: ペットの世話当番
  chrome: phone
  theme: light
  parts[6]:
    - kind: appbar
      leading: ☰
      title: むぎ（柴・3歳）
      avatar: 🐕
      actions[1]: 🔔
    - kind: card
      title: 次の予定
      text: 夕方の散歩 17:00 ごろ
      note: 当番 はると
      action: 交代する
      tone: info
    - kind: checklist
      items[5]{text,checked}:
        朝ごはん,true
        朝の散歩,true
        水の交換,true
        夕方の散歩,false
        ブラッシング,false
    - kind: timeline
      items[5]{time,text,note,state}:
        "07:05",朝ごはんをあげた,母,done
        "07:40",朝の散歩 25分,父,done
        "12:10",水を替えた,はると,done
        "17:00",夕方の散歩,はると,now
        "20:00",ブラッシング,まだ決まっていない,todo
    - kind: toast
      icon: 🦴
      tone: success
      text: 水の交換を記録しました
    - kind: nav
      selected: 1
      items[4]{label,icon}:
        今日,🐾
        記録,☰
        当番表,📅
        家族,웃
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 🐕 ペットの世話当番
    blocks[4]:
      - type: card
        title: 次の予定
        text: 夕方の散歩 17:00 ごろ
        note: 当番 はると
      - type: checklist
        title: 今日の世話
        items[5]{text,checked,note}:
          朝ごはん,true,母
          朝の散歩,true,父
          水の交換,true,はると
          夕方の散歩,,はると
          ブラッシング,,
      - type: stepper
        look: timeline
        label: きょうの流れ
        current: 4
        steps[5]{time,label,note}:
          "07:05",🍚 朝ごはんをあげた,母
          "07:40",🐾 朝の散歩 25分,父
          "12:10",💧 水を替えた,はると
          "17:00",🐾 夕方の散歩,はると
          "20:00",🪮 ブラッシング,まだ決まっていない
      - type: notice
        tone: info
        title: 記録しました
        text: 水の交換を記録しました。
```

---

```toon
ui-mock:
  title: 植物の水やり
  chrome: phone
  theme: light
  parts[7]:
    - kind: appbar
      leading: ☰
      title: わたしの鉢
      actions[1]: 🔍
    - kind: select
      text: 置き場所
      items[2]: 窓ぎわ,すべての鉢
    - kind: gallery
      columns: 2
      items[4]{title,note,art,tone}:
        モンステラ,きょう水やり,🪴,warning
        サボテン,あと12日,🌵,success
        バジル,あと1日,🌿,info
        シクラメン,きょう水やり,🌸,warning
    - kind: bars
      items[4]{label,value,note,tone}:
        🪴 モンステラ,22,かわき気味,danger
        🌸 シクラメン,28,かわき気味,warning
        🌿 バジル,46,あと1日,info
        🌵 サボテン,70,あと12日,success
    - kind: toggle
      text: 朝8時に知らせる
      on: true
    - kind: buttons
      items[2]{label,tone,mark}:
        💧 水をあげた,accent,cursor
        あとで,neutral,
    - kind: fab
      icon: ＋
      label: 鉢を足す
      tone: accent
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 🪴 植物の水やり
    blocks[7]:
      - type: filter
        label: いつ水やり？
        one: true
        tags[3]: 💧 きょう,🌤 あした,🗓 来週より先
        items[4]{icon,text,tags}:
          🪴,モンステラ,💧 きょう
          🌸,シクラメン,💧 きょう
          🌿,バジル,🌤 あした
          🌵,サボテン,🗓 来週より先
      - type: progress
        shape: tank
        label: モンステラの土の水分
        value: 22
        maximum: 100
      - type: progress
        label: シクラメンの土の水分
        value: 28
        maximum: 100
      - type: progress
        label: バジルの土の水分
        value: 46
        maximum: 100
      - type: progress
        label: サボテンの土の水分
        value: 70
        maximum: 100
      - type: switch
        label: 🔔 朝8時に知らせる
        blocks[1]{type,text}:
          text,水やりの日の朝8時に知らせます。
        off[1]{type,text,muted}:
          text,お知らせはオフです。,true
      - type: checklist
        title: きょうの水やり
        items[2]{text,checked,note}:
          モンステラ,,コップ1杯
          シクラメン,,受け皿から
```

---

```toon
ui-mock:
  title: 株価ボード（架空の銘柄）
  chrome: window
  window_title: かぶ板 — お気に入り
  theme: dark
  parts[6]:
    - kind: tabs
      selected: 1
      items[4]: お気に入り,値上がり,値下がり,出来高
    - kind: stats
      items[3]{label,value}:
        みかん平均,"28,410"
        前日比,+0.42%
        出来高,12.6億株
    - kind: cells
      look: grid
      header: true
      rows[5]:
        - [4]: 銘柄,現在値,前日比,出来高
        - [4]: 9901 みかん電機,"1,248",▲ 12,82万
        - [4]: 9902 あおぞら食品,"3,015",▼ 40,31万
        - [4]: 9903 こもれび運輸,"862",▲ 3,120万
        - [4]: 9904 ひだまり薬局,"2,430",— 0,18万
      chosen[1]: 9901 みかん電機
      tones[3]{cell,tone}:
        ▲ 12,success
        ▲ 3,success
        ▼ 40,danger
    - kind: canvas
      text: 9901 みかん電機（きょうの動き）
      tone: info
      lines[6]:
        - "1260 |            ╭─╮"
        - "1250 |      ╭─╮  ╭╯ ╰╮       ╭──"
        - "1240 |  ╭───╯ ╰──╯    ╰─╮  ╭─╯"
        - "1230 |──╯                ╰──╯"
        - "     +------+------+------+-----"
        - "     9:00   11:30  12:30  15:00"
    - kind: segments
      selected: 1
      items[4]: 1日,1週,1か月,1年
    - kind: text
      text: 表示はすべて架空の見本です。20分おくれの値として描いています。
      look: muted
```

---

```toon
blocks[1]:
  - type: screen
    chrome: window
    title: 📈 株価ボード（架空の銘柄）
    blocks[3]:
      - type: stats
        items[3]:
          - [2]: みかん平均,"28,410"
          - [2]: 前日比,+0.42%
          - [2]: 出来高,12.6億株
      - type: tabs
        tabs[3]:
          - label: お気に入り
            blocks[1]:
              - type: table
                headers[4]: 銘柄,現在値,前日比,出来高
                rows[4]:
                  - [4]: 9901 みかん電機,"1,248",▲ 12,82万
                  - [4]: 9902 あおぞら食品,"3,015",▼ 40,31万
                  - [4]: 9903 こもれび運輸,"862",▲ 3,120万
                  - [4]: 9904 ひだまり薬局,"2,430",— 0,18万
          - label: 値上がり
            blocks[1]:
              - type: table
                headers[3]: 銘柄,現在値,前日比
                rows[2]:
                  - [3]: 9901 みかん電機,"1,248",▲ 12
                  - [3]: 9903 こもれび運輸,"862",▲ 3
          - label: 値下がり
            blocks[1]:
              - type: table
                headers[3]: 銘柄,現在値,前日比
                rows[1]:
                  - [3]: 9902 あおぞら食品,"3,015",▼ 40
      - type: text
        text: 表示はすべて架空の見本です。
        muted: true
```

---

```toon
ui-mock:
  title: 為替レートの換算
  chrome: phone
  theme: light
  parts[7]:
    - kind: appbar
      leading: ‹
      title: 換算
      actions[1]: ↻
    - kind: select
      text: 通貨
      items[2]: 円 → ドル,手数料なし
    - kind: field
      label: 金額（円）
      text: "10,000"
      note: 1ドル = 150.00円（見本のレート）
    - kind: text
      text: 66.67 ドル
      look: display
    - kind: table
      rows[4]:
        - [3]: 通貨,1単位,前日比
        - [3]: ドル,150.00円,"+0.20"
        - [3]: ユーロ,165.00円,"-0.35"
        - [3]: ポンド,190.00円,"+0.10"
    - kind: cells
      look: keys
      rows[4]:
        - [4]: 7,8,9,⌫
        - [4]: 4,5,6,C
        - [4]: 1,2,3,⇅
        - [4]: 0,"00",.,換算
      tones[1]{cell,tone}:
        換算,accent
    - kind: text
      text: レートは架空の見本です
      look: muted
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 💱 為替レートの換算
    blocks[4]:
      - type: tally
        label: 💱 外貨をいくら受け取るか
        unit: 円
        note: 数を足すと、払う円の合計が変わります。レートは架空の見本で、両替はされません
        items[3]{icon,text,note,value,most,count}:
          💵,10ドル,1ドル = 150.00円,1500,9,6
          💶,10ユーロ,1ユーロ = 165.00円,1650,9,
          💷,10ポンド,1ポンド = 190.00円,1900,9,
      - type: text
        text: 下は 10,000円を換算した見本です。通貨を選びます。
      - type: tabs
        look: select
        tabs[3]:
          - label: 円 → ドル
            blocks[1]:
              - type: kv
                rows[3]:
                  - [2]: 見本のレート,1ドル = 150.00円
                  - [2]: 金額,"10,000円"
                  - [2]: 結果,66.67 ドル
          - label: 円 → ユーロ
            blocks[1]:
              - type: kv
                rows[3]:
                  - [2]: 見本のレート,1ユーロ = 165.00円
                  - [2]: 金額,"10,000円"
                  - [2]: 結果,60.61 ユーロ
          - label: 円 → ポンド
            blocks[1]:
              - type: kv
                rows[3]:
                  - [2]: 見本のレート,1ポンド = 190.00円
                  - [2]: 金額,"10,000円"
                  - [2]: 結果,52.63 ポンド
      - type: text
        text: レートは架空の見本です。
        muted: true
```

---

```toon
ui-mock:
  title: 保険の契約一覧
  chrome: browser
  window_title: member.example.com/policies
  theme: light
  parts[7]:
    - kind: breadcrumb
      items[3]: マイページ,ご契約,一覧
    - kind: text
      text: ご契約の一覧（3件）
      look: heading
    - kind: accordion
      items[3]{text,open}:
        自動車のほけん ・ 契約中,true
        火災のほけん ・ 契約中,false
        旅行のほけん ・ 満了,false
    - kind: pairs
      items[5]{label,value,look}:
        証券番号,A-000-0000,
        保険期間,2027/03/31 まで（1年）,
        払込の方法,口座振替・月払い,muted
        次の払込日,2027/01/27,
        次の払込額,"4,980円",total
    - kind: toast
      icon: 🔔
      tone: warning
      text: 更新のご案内が1件あります
    - kind: buttons
      items[3]{label,tone,mark}:
        証券を表示,accent,
        住所の変更,neutral,
        問い合わせ,neutral,
    - kind: pagination
      count: 2
      selected: 1
```

---

```toon
blocks[1]:
  - type: screen
    chrome: browser
    title: 🛡 保険の契約一覧
    blocks[5]:
      - type: breadcrumb
        items[3]{label,href}:
          マイページ,"#"
          ご契約,"#"
          一覧,""
      - type: notice
        tone: warn
        title: お知らせ
        text: 更新のご案内が1件あります。
      - type: accordion
        one: true
        items[3]{text,note,open}:
          自動車のほけん ・ 契約中,証券番号 A-000-0000。期間は 2027/03/31 まで。次の払込は 2027/01/27 の口座振替です。,true
          火災のほけん ・ 契約中,証券番号 B-000-0000。期間は 2030/09/30 まで。5年分を払込済みです。,
          旅行のほけん ・ 満了,証券番号 C-000-0000。2026/08/20 に満了しました。,
      - type: kv
        rows[4]:
          - [2]: 証券番号,A-000-0000
          - [2]: 保険期間,2027/03/31 まで（1年）
          - [2]: 次の払込日,2027/01/27（口座振替）
          - [2]: 次の払込額,"4,980円"
      - type: dialog
        label: 📄 証券を表示
        title: 自動車のほけん
        note: 証券番号 A-000-0000 ・ 保険期間 2026/04/01 〜 2027/03/31（見本）
```

---

```toon
ui-mock:
  title: 確定申告の入力ステップ
  chrome: browser
  window_title: shinkoku.example.com/input
  theme: light
  parts[8]:
    - kind: stepper
      selected: 2
      items[5]: 準備,収入,控除,確認,送信
    - kind: progress
      text: 入力の進み具合
      value: 40
    - kind: radio
      selected: 1
      items[3]: 給与,年金,そのほか
    - kind: field
      label: 支払金額（源泉徴収票の左上）
      text: "4,200,000"
      note: 円。カンマは自動で入ります
    - kind: field
      label: 源泉徴収税額
      text: 八万円
      note: 数字で入力してください
      invalid: true
    - kind: accordion
      items[2]{text,open}:
        源泉徴収票のどこを見る？,false
        入力を途中で保存するには,false
    - kind: toast
      icon: 💾
      tone: info
      text: 入力は自動で一時保存されます
    - kind: buttons
      items[3]{label,tone,mark}:
        ‹ 戻る,neutral,
        一時保存,neutral,
        次へ ›,accent,cursor
```

---

```toon
blocks[1]:
  - type: screen
    chrome: browser
    title: 🧾 確定申告の入力ステップ
    blocks[5]:
      - type: stepper
        label: 申告書をつくる
        current: 2
        steps[5]{label,note}:
          準備,書類をそろえる
          収入,源泉徴収票を写す
          控除,証明書を写す
          確認,内容を見直す
          送信,控えを保存する
      - type: progress
        label: 入力の進み具合
        value: 2
        maximum: 5
      - type: notice
        tone: warn
        title: 源泉徴収税額
        text: 数字で入力してください。
      - type: accordion
        items[2]{text,note,open}:
          源泉徴収票のどこを見る？,支払金額は左上、源泉徴収税額はその右の欄です。,
          入力を途中で保存するには,「一時保存」を押すと、入力した内容がファイルで手元に残ります。,
      - type: checklist
        title: 手元にそろえる書類
        items[3]{text,checked,note}:
          源泉徴収票,true,
          控除の証明書,,はがきで届くもの
          本人確認の書類,,
```

---

```toon
ui-mock:
  title: 寄付の申し込み
  chrome: dialog
  window_title: 図書館の本を増やす
  theme: light
  parts[8]:
    - kind: progress
      text: 目標 100万円のうち 64万円
      value: 64
    - kind: segments
      selected: 1
      items[2]: 今回だけ,毎月
    - kind: cells
      look: keys
      rows[1]:
        - [4]: "1,000円","3,000円","5,000円",金額を書く
      chosen[1]: "3,000円"
    - kind: field
      label: お名前（芳名帳にのせる名前）
      text: 山田 はな
      note: 30文字まで
    - kind: toggle
      text: 名前をのせない
      on: false
    - kind: checklist
      items[1]{text,checked}:
        受領証をメールで受け取る,true
    - kind: pairs
      items[2]{label,value,look}:
        絵本が2冊ふえます,今回だけ,muted
        寄付する金額,"3,000円",total
    - kind: buttons
      items[2]{label,tone,mark}:
        やめる,neutral,
        確認へ進む,accent,cursor
```

---

```toon
blocks[1]:
  - type: screen
    chrome: window
    title: 📚 寄付の申し込み
    blocks[4]:
      - type: progress
        label: 目標 100万円のうち 64万円
        value: 64
        maximum: 100
      - type: tally
        label: 🎁 寄付する口数
        unit: 円
        note: 口数を足すと合計が変わります。見本なので、申し込みは送られません
        items[3]{icon,text,note,value,most,count}:
          📗,"1,000円の口",文庫本が1冊,1000,9,
          📚,"3,000円の口",絵本が2冊,3000,9,1
          🗄,"5,000円の口",図鑑が1冊,5000,9,
      - type: switch
        label: 🙈 名前をのせない
        on: false
        blocks[1]{type,text,muted}:
          text,芳名帳には「匿名」とのります。,true
        off[1]{type,text}:
          text,芳名帳に「山田 はな」とのります。
      - type: checklist
        title: 受け取るもの
        items[2]{text,checked,note}:
          受領証をメールで受け取る,true,
          活動の報告を年に1回受け取る,,
```

---

```toon
ui-mock:
  title: 物件検索の結果
  chrome: browser
  window_title: sumai.example.com/search
  theme: light
  parts[9]:
    - kind: input
      leading: 🔍
      text: みどり町 徒歩10分
      trailing: ☰
    - kind: chip
      text: 1LDK
    - kind: chip
      text: 8万円まで
    - kind: chip
      text: 2階より上
    - kind: chip
      text: ＋ 条件
    - kind: select
      text: 並べかえ
      items[2]: 新着順,20件ずつ
    - kind: gallery
      columns: 2
      items[4]{title,note,art,tone}:
        "7.2万円 1LDK",みどり町 徒歩6分 築8年,🏢,info
        "7.8万円 1LDK",みどり町 徒歩9分 新築,🏠,success
        "6.9万円 1DK",さくら台 徒歩4分 築15年,🏢,neutral
        "8.0万円 2DK",みどり町 徒歩10分 築3年,🏘,neutral
    - kind: text
      text: 48件のうち 1〜20件
      look: muted
    - kind: pagination
      count: 3
      selected: 1
```

---

```toon
blocks[1]:
  - type: screen
    chrome: browser
    title: 🏠 物件検索の結果
    blocks[3]:
      - type: filter
        label: 条件でしぼる
        tags[4]: 1LDK,8万円まで,駅から5分,新築
        items[5]{icon,text,tags}:
          🏢,7.2万円 1LDK ・ みどり町 徒歩6分 築8年,1LDK|8万円まで
          🏠,7.8万円 1LDK ・ みどり町 徒歩9分 新築,1LDK|8万円まで|新築
          🏢,6.9万円 1DK ・ さくら台 徒歩4分 築15年,8万円まで|駅から5分
          🏘,8.0万円 2DK ・ みどり町 徒歩10分 築3年,8万円まで
          🏢,9.4万円 1LDK ・ さくら台 徒歩2分 新築,1LDK|駅から5分|新築
      - type: dialog
        label: 🗺 地図で見る
        title: みどり町のまわり
        note: 地図は見本にはありません。物件の一覧からお選びください。
      - type: pager
        next: 次の20件
        next_href: "#"
```

---

```toon
ui-mock:
  title: 求人検索
  chrome: phone
  theme: light
  parts[8]:
    - kind: appbar
      leading: ☰
      title: しごとを探す
      actions[2]: ♡,🔔
    - kind: input
      leading: 🔍
      text: 事務 みどり市
      trailing: ⚙
    - kind: chip
      text: 週3日から
    - kind: chip
      text: 在宅あり
    - kind: chip
      text: 未経験可
    - kind: card
      title: 一般事務（みかん商事）
      text: 時給 1,300円 ・ みどり市 ・ 週3日から
      note: 新着 ・ 2時間前
      action: くわしく
      tone: info
    - kind: card
      title: 受付スタッフ（こもれび医院）
      text: 月給 21万円 ・ さくら台 ・ 土日休み
      note: あと3日で締切
      action: くわしく
      tone: warning
    - kind: nav
      selected: 1
      items[4]{label,icon}:
        探す,🔍
        保存,♡
        応募,✉
        自分,◯
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 🔍 求人検索
    blocks[2]:
      - type: filter
        label: はたらき方
        tags[3]: 週3日から,在宅あり,未経験可
        items[4]{icon,text,tags}:
          🗂,一般事務（みかん商事）時給 1300円,週3日から|未経験可
          🏥,受付スタッフ（こもれび医院）月給 21万円,未経験可
          💻,データ入力（あおぞら企画）時給 1250円,週3日から|在宅あり
          📞,電話の受付（ひだまり通販）時給 1400円,在宅あり|未経験可
      - type: accordion
        one: true
        items[2]{text,note,open}:
          一般事務（みかん商事）のくわしい内容,書類の整理と電話の取り次ぎ。9時から16時のあいだで週3日から。応募は 12/31 まで。,true
          受付スタッフ（こもれび医院）のくわしい内容,窓口での案内と予約の受付。土日休み。応募は 12/31 まで。,
```

---

```toon
ui-mock:
  title: 引っ越しのチェックリスト
  chrome: window
  window_title: 引っ越しノート
  theme: light
  parts[7]:
    - kind: stepper
      selected: 2
      items[4]: 1か月前,2週間前,前日,当日
    - kind: progress
      text: 2週間前のやること 3 / 6
      value: 50
    - kind: checklist
      items[6]{text,checked}:
        転出届を出す,true
        電気・ガス・水道に連絡,true
        郵便の転送を申し込む,true
        ネット回線の移転,false
        段ボールを受け取る,false
        粗大ごみを予約,false
    - kind: divider
      text: メモ
    - kind: accordion
      items[3]{text,open}:
        役所でいるもの,true
        新居の採寸,false
        業者の見積もり,false
    - kind: stats
      items[3]{label,value}:
        引っ越しまで,12日
        箱,"8 / 30"
        見積もり,3社
    - kind: buttons
      items[2]{label,tone,mark}:
        ＋ やることを足す,accent,
        🖨 印刷,neutral,
```

---

```toon
blocks[1]:
  - type: screen
    chrome: window
    title: 📦 引っ越しのチェックリスト
    blocks[5]:
      - type: stepper
        label: 引っ越しまで
        current: 2
        steps[4]{label,note}:
          1か月前,業者を決める
          2週間前,届け出と連絡
          前日,冷蔵庫を空にする
          当日,かぎを返す
      - type: stats
        items[3]:
          - [2]: 引っ越しまで,12日
          - [2]: 箱,8 / 30
          - [2]: 見積もり,3社
      - type: checklist
        title: 2週間前のやること
        items[6]{text,checked,note}:
          転出届を出す,true,役所
          電気・ガス・水道に連絡,true,
          郵便の転送を申し込む,true,
          ネット回線の移転,,工事日を決める
          段ボールを受け取る,,
          粗大ごみを予約,,
      - type: divider
        text: メモ
      - type: accordion
        items[3]{text,note,open}:
          役所でいるもの,本人確認の書類と印かん。窓口は平日の17時まで。,true
          新居の採寸,冷蔵庫の置き場 幅64cm、洗濯機の置き場 幅64cm、カーテン 丈200cm。,
          業者の見積もり,3社に依頼。返事は 12/30 まで。,
```

---

```toon
ui-mock:
  title: 子どもの見守り
  chrome: phone
  theme: light
  parts[7]:
    - kind: appbar
      leading: ‹
      title: はるとのいま
      avatar: は
      actions[1]: ⚙
    - kind: image
      lines[5]:
        - [4]: 0,60,160,60
        - [4]: 0,24,160,24
        - [4]: 48,0,48,80
        - [4]: 120,0,120,80
        - [8]: 20,60,48,60,48,24,104,24
      dots[3]:
        - [3]: 20,60,4
        - [3]: 104,24,7
        - [3]: 120,24,4
      labels[5]{x,y,text}:
        20,71,学校
        92,70,公園
        20,10,いえ
        134,12,塾
        100,38,はると
      text: いまの場所 ・ 2分前
    - kind: timeline
      items[4]{time,text,note,state}:
        "07:48",いえを出ました,,done
        "08:05",学校に着きました,,done
        "15:32",学校を出ました,塾へ向かっています,now
        "16:00",塾に着く予定,,todo
    - kind: toggle
      text: 塾に着いたら知らせる
      on: true
    - kind: progress
      text: 端末の電池
      value: 68
    - kind: buttons
      items[2]{label,tone,mark}:
        📞 電話する,accent,
        💬 メッセージ,neutral,
    - kind: toast
      icon: 📍
      tone: success
      text: 塾の近くにいます
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 📍 子どもの見守り
    blocks[4]:
      - type: notice
        tone: info
        title: いまの場所
        text: 塾の近くにいます（2分前）。
      - type: stepper
        look: timeline
        label: きょうの足どり
        current: 3
        steps[4]{time,label,note}:
          "07:48",🏠 いえを出ました,
          "08:05",🏫 学校に着きました,
          "15:32",🏫 学校を出ました,塾へ向かっています
          "16:00",📚 塾に着く予定,
      - type: switch
        label: 🔔 塾に着いたら知らせる
        blocks[1]{type,text}:
          text,塾に着いたら家族に知らせます。
        off[1]{type,text,muted}:
          text,到着のお知らせはオフです。,true
      - type: progress
        label: 端末の電池
        value: 68
        maximum: 100
```

---

```toon
ui-mock:
  title: 雨雲レーダー
  chrome: phone
  theme: dark
  parts[7]:
    - kind: appbar
      leading: ‹
      title: みどり市の雨雲
      actions[2]: ◎,▦
    - kind: segments
      selected: 1
      items[3]: 雨,雷,風
    - kind: canvas
      text: "15:40 の予想"
      tone: info
      lines[8]:
        - "  ░░░▒▒▒░░            ·   北"
        - " ░░▒▒▓▓▓▒▒░░               ↑"
        - "░░▒▒▓▓██▓▓▒▒░░    ~~~~~"
        - " ░▒▒▓▓██▓▓▒░░   ~~ 湾 ~~"
        - "  ░░▒▒▓▓▒▒░  ◎ いま ~~~"
        - "    ░░▒▒░░  ───┬───"
        - "      ░░       │ 駅"
        - "弱 ░ ▒ ▓ █ 強"
    - kind: cells
      rows[1]:
        - [7]: "15:00","15:10","15:20","15:30","15:40","15:50","16:00"
      chosen[1]: "15:40"
      tones[2]{cell,tone}:
        "15:50",warning
        "16:00",warning
    - kind: buttons
      items[3]{label,tone,mark}:
        ⏮,neutral,
        ▶,accent,cursor
        ⏭,neutral,
    - kind: chip
      text: ☔ 10分後に降りはじめ
    - kind: toast
      icon: ☔
      tone: warning
      text: 15:50 ごろから 30分ほど強い雨
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: ☔ 雨雲レーダー
    blocks[2]:
      - type: notice
        tone: warn
        title: みどり市
        text: 15:50 ごろから 30分ほど強い雨になりそうです（見本）。
      - type: tabs
        look: segments
        tabs[3]:
          - label: 雨
            blocks[1]:
              - type: stepper
                look: timeline
                label: これからの雨
                current: 2
                steps[5]{time,label,note}:
                  "15:30",☁ くもり,降っていない
                  "15:40",🌦 ぱらつく,1時間に 1mm ほど
                  "15:50",🌧 強い雨,1時間に 20mm ほど
                  "16:10",🌧 強い雨,1時間に 15mm ほど
                  "16:20",🌥 やむ,西から明るくなる
          - label: 雷
            blocks[1]:
              - type: stepper
                look: timeline
                label: これからの雷
                current: 1
                steps[3]{time,label,note}:
                  "15:40",⚪ 心配なし,
                  "15:50",⚡ 遠くで鳴る,建物の中へ
                  "16:20",⚪ 心配なし,
          - label: 風
            blocks[1]:
              - type: stepper
                look: timeline
                label: これからの風
                current: 1
                steps[3]{time,label,note}:
                  "15:40",🍃 南の風 3m,
                  "15:50",💨 西の風 8m,かさが差しにくい
                  "16:20",🍃 西の風 4m,
```

---

```toon
ui-mock:
  title: 試合速報（架空のチーム）
  chrome: phone
  theme: dark
  parts[8]:
    - kind: appbar
      leading: ‹
      title: 7回ウラ 進行中
      actions[2]: 🔔,↻
    - kind: text
      text: 3 － 4
      look: display
    - kind: text
      text: みかんスターズ － あおぞらウェーブ（7回ウラ 2アウト）
      look: muted
    - kind: tabs
      selected: 1
      items[3]: 速報,スコア,成績
    - kind: cells
      look: grid
      header: true
      rows[3]:
        - [9]: チーム,1,2,3,4,5,6,7,計
        - [9]: みかん,0,1,0,2,0,0,0,3
        - [9]: あおぞら,1,0,0,0,2,0,1,4
      chosen[1]: r3c8
    - kind: columns
      items[2]:
        - title: 走者 一・三塁
          wide: true
          parts[1]:
            - kind: image
              lines[1]:
                - [10]: 40,0,80,40,40,80,0,40,40,0
              dots[2]:
                - [3]: 80,40,6
                - [3]: 0,40,6
              labels[4]{x,y,text}:
                40,-10,本
                96,40,一
                40,90,二
                -16,40,三
        - title: カウント
          parts[1]:
            - kind: cells
              rows[3]:
                - [4]: B,●,●,○
                - [4]: S,●,○,""
                - [4]: O,●,●,""
              tones[3]{cell,tone}:
                r1c2,success
                r1c3,success
                r2c2,warning
    - kind: bubble
      text: 4番 木下、レフト前へ！ 三塁走者がかえって勝ち越し
      side: left
      tone: success
      reaction: 🎉
    - kind: bubble
      text: 3番 大野は空振り三振で2アウト
      side: left
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: ⚾ 試合速報（架空のチーム）
    blocks[2]:
      - type: stats
        items[3]:
          - [2]: みかんスターズ,3
          - [2]: 7回ウラ,2アウト
          - [2]: あおぞらウェーブ,4
      - type: tabs
        tabs[3]:
          - label: 速報
            blocks[1]:
              - type: bubbles
                items[3]{who,text,side,reaction}:
                  7回ウラ,4番 木下、レフト前へ！ 三塁走者がかえって勝ち越し,,🎉
                  7回ウラ,3番 大野は空振り三振で2アウト,,
                  7回オモテ,みかんスターズは三者凡退,,
          - label: スコア
            blocks[1]:
              - type: table
                caption: 回ごとの得点
                headers[9]: チーム,1回,2回,3回,4回,5回,6回,7回,計
                rows[2]:
                  - [9]: みかん,0,1,0,2,0,0,0,3
                  - [9]: あおぞら,1,0,0,0,2,0,1,4
          - label: 成績
            blocks[1]:
              - type: table
                headers[3]: 打者,打数,安打
                rows[3]:
                  - [3]: 木下,3,2
                  - [3]: 大野,3,0
                  - [3]: 森,2,1
```

---

```toon
ui-mock:
  title: ゲームのランキング（携帯ゲーム機）
  chrome: handheld
  theme: dark
  parts[6]:
    - kind: text
      text: 🏆 ほしあつめ ランキング
      look: heading
    - kind: tabs
      selected: 2
      items[3]: きょう,今週,ぜんぶ
    - kind: table
      rows[6]:
        - [3]: 順位,なまえ,スコア
        - [3]: 👑 1,SORA,"98,400"
        - [3]: "2",MIKAN,"91,250"
        - [3]: "3",KUMA,"88,010"
        - [3]: "4",HANA,"76,300"
        - [3]: "5",YUKI,"70,120"
    - kind: divider
      text: あなた
    - kind: card
      title: 27位 PLAYER1
      text: スコア 41,800 ・ あと 1,200 で 26位
      tone: accent
    - kind: text
      text: Ⓐ もういちど　Ⓑ もどる
      look: muted
```

---

```toon
ui-mock:
  title: 釣果の記録
  chrome: phone
  theme: light
  parts[7]:
    - kind: appbar
      leading: ☰
      title: 釣りノート
      actions[2]: 🔍,📅
    - kind: image
      art: 🐟
      text: アジ 24cm ・ みなと堤防
    - kind: stats
      items[3]{label,value}:
        きょう,5匹
        最大,24cm
        今月,31匹
    - kind: select
      text: 場所と潮
      items[2]: みなと堤防,中潮
    - kind: table
      rows[5]:
        - [4]: 時刻,魚,大きさ,しかけ
        - [4]: "05:40",アジ,24cm,サビキ
        - [4]: "06:05",アジ,19cm,サビキ
        - [4]: "06:30",イワシ,14cm,サビキ
        - [4]: "07:10",カサゴ,18cm,ぶっこみ
    - kind: image
      lines[2]:
        - [4]: 0,0,180,0
        - [26]: 0,30,15,45,30,50,45,45,60,30,75,15,90,10,105,15,120,30,135,45,150,50,165,45,180,30
      dots[1]:
        - [3]: 75,15,5
      labels[6]{x,y,text}:
        30,60,満ち
        150,60,満ち
        114,4,引き
        62,4,いま
        30,-8,3時
        150,-8,15時
      text: 潮の動き（● がいま 7時半）
    - kind: fab
      icon: ＋
      label: 釣れた
      tone: accent
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 🎣 釣果の記録
    blocks[4]:
      - type: stats
        items[3]:
          - [2]: きょう,5匹
          - [2]: 最大,24cm
          - [2]: 今月,31匹
      - type: tally
        label: 🎣 釣れた数をかぞえる
        unit: 匹
        note: 釣れるたびに ＋ を押すと、合計が変わります（保存はされません）
        items[4]{icon,text,note,value,most,count}:
          🐟,アジ,サビキ,1,9,3
          🐟,イワシ,サビキ,1,9,1
          🐡,カサゴ,ぶっこみ,1,9,1
          🦑,イカ,エギ,1,9,
      - type: filter
        label: 魚でしぼる
        one: true
        tags[3]: アジ,イワシ,カサゴ
        items[5]{icon,text,note,tags}:
          🐟,アジ 24cm ・ サビキ,"05:40",アジ
          🐟,アジ 19cm ・ サビキ,"06:05",アジ
          🐟,イワシ 14cm ・ サビキ,"06:30",イワシ
          🐡,カサゴ 18cm ・ ぶっこみ,"07:10",カサゴ
          🐟,アジ 21cm ・ サビキ,"07:25",アジ
      - type: kv
        rows[3]:
          - [2]: 場所,みなと堤防
          - [2]: 潮,中潮
          - [2]: 天気,くもり
```

---

```toon
ui-mock:
  title: 町内会の回覧板
  chrome: phone
  theme: light
  parts[8]:
    - kind: appbar
      leading: ‹
      title: 回覧 12月号
      actions[1]: 📎
    - kind: card
      title: 年末のごみ収集について
      text: 燃やすごみは 12/30（水）が最終です。年始は 1/4（月）から。
      note: みどり町3丁目町内会 ・ 12/20
      tone: info
    - kind: image
      art: 📄
      text: 収集日の表.pdf（見本）
    - kind: divider
      text: 3班の回覧 4 / 6 軒
    - kind: checklist
      items[6]{text,checked}:
        1 山田,true
        2 佐藤,true
        3 鈴木,true
        4 高橋,true
        5 田中,false
        6 伊藤,false
    - kind: radio
      selected: 1
      items[3]: 見ました,質問あり,不在
    - kind: field
      label: ひとこと（任意）
      text: 了解しました
    - kind: buttons
      items[2]{label,tone,mark}:
        👀 見ました,accent,cursor
        次の家へ回す,neutral,
```

---

```toon
blocks[1]:
  - type: screen
    chrome: phone
    title: 📋 町内会の回覧板
    blocks[4]:
      - type: card
        title: 年末のごみ収集について
        text: 燃やすごみは 12/30（水）が最終です。年始は 1/4（月）から。
        note: みどり町3丁目町内会 ・ 12/20
      - type: progress
        shape: ticks
        label: 3班の回覧
        value: 4
        maximum: 6
      - type: checklist
        title: 見た家
        items[6]{text,checked,note}:
          1 山田,true,12/21
          2 佐藤,true,12/22
          3 鈴木,true,12/24
          4 高橋,true,12/26
          5 田中,,
          6 伊藤,,
      - type: accordion
        items[2]{text,note,open}:
          収集日の表,燃やすごみ 12/30 まで ・ 資源 12/28 まで ・ 年始は 1/4 から。,true
          前の号（11月号）,落ち葉そうじは 11/29 の朝8時から。,
```
:::
::::
