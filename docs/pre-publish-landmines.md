# 💣 AI開発の公開前チェック 12

ローカルで動いたコードをそのまま GitHub へ出す前に見直す 12 か所です。きっかけは sora_biz さんの動きのあるまとめ（[元の投稿](https://x.com/sora_biz/status/2133000933554729426)）です。図と文面はこのページで静止のカード盤に組み直したもので、動画の写しではありません。

確かめたものから印を付けます。理由と流れは、下のカード盤の同じ番号にあります。印は保存されません。

```toon
blocks[1]:
  - type: checklist
    title: 公開前の確認
    items[12]{text,note}:
      一度 push した鍵は履歴に残る,1. .env後からignore
      消す前にまずキー即時無効化,2. 削除だけで放置
      設定フォルダやログも ignore 必須,3. エージェント設定ごと公開
      公開変数はブラウザへ届く,4. NEXT_PUBLIC_露出
      RLSオフはDB全開放と同じ,5. DBのRLSオフ
      許可はドメイン限定にする,6. CORS * 放置
      権限確認は必ずサーバ側で行う,7. UIだけ隠す認証
      初回 commit 前に ignore を置く,8. node_modules混入
      共有ブランチは --force 禁止,9. 焦って --force
      push 前に git diff 全行確認,10. 検証用抜け道残存
      初見ライブラリは公式DL数確認,11. AI幻覚パッケージ
      注意力でなくフックで自動停止,12. 監視なしで直push
```

```toon
card-board:
  title: AI開発の公開前地雷 12選
  caption: 動きは使わず、番号・流れ図・要約だけで同じ確認項目を並べています。
  numbered: true
  columns: 3
  legend[5]{key,label,tone,mark}:
    danger,危険・漏れ,danger,■
    safe,安全・遮断,success,✓
    gate,境界・判定,warning,◇
    path,経路,neutral,→
    note,注意,info,●
  footer: 要約は公開前の確認用の目安です。組織の規程や監査手順の代わりにはしません。
  cards[12]:
    - id: env-late-ignore
      title: .env後からignore
      badge: History
      lines[2]{text,tone}:
        ignore を後から足しても履歴に鍵が残る,plain
        **一度 push した鍵は履歴に残る**,warn
      diagram:
        layout: strip
        nodes[3]{id,label,tone,icon}:
          c1,C1 .env,danger,🔑
          c2,C2 ignore,warning,
          gh,GitHub,neutral,📦
        rows[3]:
          - [1]: c1
          - [1]: c2
          - [1]: gh
        edges[2]{source,target}:
          c1,c2
          c2,gh
    - id: delete-only
      title: 削除だけで放置
      badge: Rotate
      lines[2]{text,tone}:
        削除コミットより先にボットが拾う,plain
        **消す前にまずキー即時無効化**,warn
      diagram:
        layout: strip
        nodes[3]{id,label,tone,icon}:
          del,削除commit,warning,
          bot,Bot先取り,danger,🤖
          gh,GitHub,neutral,📦
        rows[3]:
          - [1]: del
          - [1]: bot
          - [1]: gh
        edges[2]{source,target}:
          del,bot
          bot,gh
    - id: agent-settings
      title: エージェント設定ごと公開
      badge: Ignore
      lines[2]{text,tone}:
        .env 以外に .claude/ やログも漏れる,plain
        **設定フォルダやログも ignore 必須**,warn
      diagram:
        layout: strip
        nodes[3]{id,label,tone,icon}:
          env,.env除外,success,✓
          cfg,.claude/,danger,📁
          log,logs,danger,📄
        rows[3]:
          - [1]: env
          - [1]: cfg
          - [1]: log
        edges[2]{source,target}:
          env,cfg
          cfg,log
    - id: next-public
      title: NEXT_PUBLIC_露出
      badge: Client
      lines[2]{text,tone}:
        公開変数はビルド後にブラウザへ届く,plain
        **公開変数はブラウザへ届く**,warn
      diagram:
        layout: strip
        nodes[3]{id,label,tone,icon}:
          secret,SECRET,danger,🔑
          build,Build,warning,
          browser,Browser,danger,🌐
        rows[3]:
          - [1]: secret
          - [1]: build
          - [1]: browser
        edges[2]{source,target}:
          secret,build
          build,browser
    - id: rls-off
      title: DBのRLSオフ
      badge: DB
      lines[2]{text,tone}:
        RLSオフだと外部から全行が読める,plain
        **RLSオフはDB全開放と同じ**,warn
      diagram:
        layout: strip
        nodes[3]{id,label,tone,icon}:
          user,外部ユーザー,danger,👤
          gate,RLSオフ,danger,◇
          all,全行,danger,📦
        rows[3]:
          - [1]: user
          - [1]: gate
          - [1]: all
        edges[2]{source,target}:
          user,gate
          gate,all
    - id: cors-star
      title: CORS * 放置
      badge: CORS
      lines[2]{text,tone}:
        ワイルド許可だと偽サイトからも API に届く,plain
        **許可はドメイン限定にする**,warn
      diagram:
        layout: strip
        nodes[3]{id,label,tone,icon}:
          bad,罠サイト,danger,■
          star,ワイルド許可,danger,◇
          api,API,warning,
        rows[3]:
          - [1]: bad
          - [1]: star
          - [1]: api
        edges[2]{source,target}:
          bad,star
          star,api
    - id: ui-only-auth
      title: UIだけ隠す認証
      badge: Auth
      lines[2]{text,tone}:
        画面を隠しても API 直叩きは通る,plain
        **権限確認は必ずサーバ側で行う**,warn
      diagram:
        layout: strip
        nodes[3]{id,label,tone,icon}:
          ui,画面隠し,warning,
          call,直叩き,danger,→
          api,未検証API,danger,
        rows[3]:
          - [1]: ui
          - [1]: call
          - [1]: api
        edges[2]{source,target}:
          ui,call
          call,api
    - id: node-modules
      title: node_modules混入
      badge: Ignore
      lines[2]{text,tone}:
        git add . で数万ファイルが PR に入る,plain
        **初回 commit 前に ignore を置く**,warn
      diagram:
        layout: strip
        nodes[2]{id,label,tone,icon}:
          add,git add .,danger,
          pr,PR +5万件,danger,📦
        rows[2]:
          - [1]: add
          - [1]: pr
        edges[1]{source,target}:
          add,pr
    - id: force-push
      title: 焦って --force
      badge: Force
      lines[2]{text,tone}:
        共有ブランチの force は他人の履歴を消す,plain
        **共有ブランチは --force 禁止**,warn
      diagram:
        layout: strip
        nodes[3]{id,label,tone,icon}:
          b,force B',danger,
          c,同僚C消失,danger,■
          main,共有,warning,
        rows[3]:
          - [1]: b
          - [1]: c
          - [1]: main
        edges[2]{source,target}:
          b,c
          c,main
    - id: debug-bypass
      title: 検証用抜け道残存
      badge: Diff
      lines[2]{text,tone}:
        検証用 if(dev) が本番ログインをすり抜ける,plain
        **push 前に git diff 全行確認**,warn
      diagram:
        layout: strip
        nodes[3]{id,label,tone,icon}:
          login,本番ログイン,neutral,
          bypass,dev分岐,danger,◇
          into,侵入,danger,■
        rows[3]:
          - [1]: login
          - [1]: bypass
          - [1]: into
        edges[2]{source,target}:
          login,bypass
          bypass,into
    - id: fake-package
      title: AI幻覚パッケージ
      badge: npm
      lines[2]{text,tone}:
        初見名のまま入れると偽パッケージになり得る,plain
        **初見ライブラリは公式DL数確認**,warn
      diagram:
        layout: strip
        nodes[3]{id,label,tone,icon}:
          ai,AI提案,warning,🤖
          npm,npm i,danger,
          fake,Fake Pkg,danger,⚠
        rows[3]:
          - [1]: ai
          - [1]: npm
          - [1]: fake
        edges[2]{source,target}:
          ai,npm
          npm,fake
    - id: no-hook
      title: 監視なしで直push
      badge: Hook
      lines[2]{text,tone}:
        注意力よりフックで鍵を止める,plain
        **注意力でなくフックで自動停止**,warn
      diagram:
        layout: strip
        nodes[3]{id,label,tone,icon}:
          key,鍵つきcommit,danger,🔑
          hook,pre-commit,success,🛡
          gh,GitHub,neutral,📦
        rows[3]:
          - [1]: key
          - [1]: hook
          - [1]: gh
        edges[2]{source,target}:
          key,hook
          hook,gh
```

## 11 の確かめ方

AI が挙げた名前を入れると、npm の公式サイトで探せます。

```toon
blocks[1]:
  - type: search
    label: 📦 npm で探す
    action: "https://www.npmjs.com/search"
    name: q
    placeholder: パッケージ名
```

## 確認していないこと

- 元の動画のタイミングやアイコン形状は再現していません。残したのは確認項目・流れ・要約です。
- 図は動きのない静止画です。自動再生・tween・スクリプトは使いません。
- 組織固有の秘密管理や監査手順は、このページの範囲外です。
