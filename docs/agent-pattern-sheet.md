# 🧭 エージェント運用パターン12（早見表）

AI エージェントの動かし方を 12 の型に分けて、1 枚のカード盤と早見表にまとめました。きっかけは sora_biz さんの 12 パターンのシート（[元の投稿](https://x.com/sora_biz/status/2130984887331238248)）です。図と文面はこのページで独自に組み直したもので、元のシートの写しではありません。

```toon
card-board:
  title: AIエージェント設計パターン 12
  caption: 1体で足りる場面から、人の承認が要る場面まで。色と記号は凡例のとおり。
  legend[6]{key,label,tone,mark}:
    agent,エージェント,accent,🤖
    running,処理中,success,●
    done,完了,neutral,✓
    stop,停止・却下,danger,■
    cond,条件・分岐,warning,◇
    human,人間,info,👤
  cards[12]:
    - id: single
      title: 単一実行
      badge: Single
      lines[2]{text,tone}:
        1体が最初から最後まで担当,plain
        小さい修正はこれが最速,warn
      diagram:
        layout: strip
        nodes[2]{id,label,tone,icon}:
          a,担当,success,🤖
          d,完了,neutral,✓
        rows[2]:
          - [1]: a
          - [1]: d
        edges[1]{source,target}:
          a,d
    - id: parallel
      title: 並列実行
      badge: Parallel
      lines[2]{text,tone}:
        3体へ同時に切って実行,plain
        独立した調査をまとめて時短,warn
      diagram:
        layout: strip
        nodes[5]{id,label,tone,icon}:
          q,依頼,neutral,
          a,A,success,🤖
          b,B,success,🤖
          c,C,success,🤖
          s,集約,accent,
        rows[3]:
          - [1]: q
          - [3]: a,b,c
          - [1]: s
        edges[6]{source,target}:
          q,a
          q,b
          q,c
          a,s
          b,s
          c,s
    - id: pipeline
      title: 直列実行
      badge: Pipeline
      lines[2]{text,tone}:
        調査→実装→検証を順に送る,plain
        前の結果が次の入力になる,warn
      diagram:
        layout: strip
        nodes[3]{id,label,tone,icon}:
          r,調査,success,🤖
          i,実装,success,🤖
          v,検証,success,🤖
        rows[3]:
          - [1]: r
          - [1]: i
          - [1]: v
        edges[2]{source,target}:
          r,i
          i,v
    - id: precheck
      title: 事前判定
      badge: Precheck
      lines[2]{text,tone}:
        軽い判定で空振りを防ぐ,plain
        重い処理の無駄な起動を減らす,warn
      diagram:
        layout: strip
        nodes[4]{id,label,tone,icon,shape}:
          q,依頼,neutral,,
          j,判定,warning,,decision
          m,本処理,success,🤖,
          x,却下,danger,■,
        rows[3]:
          - [1]: q
          - [1]: j
          - [2]: m,x
        edges[3]{source,target,label}:
          q,j,依頼
          j,m,通す
          j,x,止める
    - id: blind
      title: 盲検2本
      badge: Blind Review
      lines[2]{text,tone}:
        結果を見せず2体が別々に監視,plain
        同じ見落としを重ねない,warn
      diagram:
        layout: strip
        nodes[4]{id,label,tone,icon,shape,note}:
          a,監視A,success,🤖,,OK
          w,見せない,danger,,barrier,
          b,監視B,success,🤖,,NG
          r,結果,accent,,,
        rows[2]:
          - [3]: a,w,b
          - [1]: r
        edges[2]{source,target}:
          a,r
          b,r
    - id: worktree
      title: 分割作業
      badge: Worktree
      lines[2]{text,tone}:
        別フォルダで同時に実装,plain
        同じファイルを取り合わない,warn
      diagram:
        layout: strip
        nodes[2]{id,label,tone,shape,value}:
          a,フォルダA,success,meter,70
          b,フォルダB,success,meter,40
        rows[1]:
          - [2]: a,b
    - id: bounded
      title: 上限停止
      badge: Bounded Loop
      lines[2]{text,tone}:
        同じ失敗が2回で自動停止,plain
        堂々巡りで枠を使い切らない,warn
      diagram:
        layout: strip
        nodes[3]{id,label,tone,icon}:
          r,実行,success,🤖
          f,失敗,warning,
          x,停止,danger,■
        rows[3]:
          - [1]: r
          - [1]: f
          - [1]: x
        edges[3]{source,target,label,return,limit}:
          r,f,,false,
          f,x,2回目,false,
          f,r,再試行,true,2
    - id: hook
      title: フック遮断
      badge: Hook Guard
      lines[2]{text,tone}:
        違反はフックで即拒否,plain
        注意書きより確実に止まる,warn
      diagram:
        layout: strip
        nodes[4]{id,label,tone,icon,shape}:
          q,依頼,neutral,,
          h,フック,warning,,decision
          r,実行,success,🤖,
          x,拒否,danger,■,
        rows[3]:
          - [1]: q
          - [1]: h
          - [2]: r,x
        edges[3]{source,target,label}:
          q,h,依頼
          h,r,適合
          h,x,違反
    - id: compact
      title: 文脈圧縮
      badge: Compact
      lines[2]{text,tone}:
        膨らんだ文脈を要点へ圧縮,plain
        古い文脈は思い出せなくなる,warn
      diagram:
        layout: strip
        nodes[4]{id,label,tone,shape,value}:
          a,使用量,success,meter,45
          b,使用量,warning,meter,74
          c,使用量,danger,meter,99
          d,圧縮後,success,meter,23
        rows[4]:
          - [1]: a
          - [1]: b
          - [1]: c
          - [1]: d
        edges[3]{source,target,label}:
          a,b,
          b,c,
          c,d,圧縮
    - id: gate
      title: 承認ゲート
      badge: Human Gate
      lines[2]{text,tone}:
        公開・課金の前だけ人が確認,plain
        ほかは止めずに自動で進む,warn
      diagram:
        layout: strip
        nodes[3]{id,label,tone,icon}:
          a,自動,success,🤖
          h,承認,info,👤
          p,公開,neutral,✓
        rows[3]:
          - [1]: a
          - [1]: h
          - [1]: p
        edges[3]{source,target,label,skip}:
          a,h,,false
          h,p,,false
          a,p,確認不要なものは直接,true
    - id: split
      title: 決定論分離
      badge: Code vs LLM
      lines[2]{text,tone}:
        計算はコード、判断だけLLM,plain
        数字で嘘をつかせない,warn
      diagram:
        layout: strip
        nodes[4]{id,label,tone,icon}:
          i,入力,neutral,
          c,コード計算,success,⚙
          l,LLM判断,accent,🤖
          r,結果,neutral,✓
        rows[3]:
          - [1]: i
          - [2]: c,l
          - [1]: r
        edges[4]{source,target}:
          i,c
          i,l
          c,r
          l,r
    - id: feedback
      title: 記録還流
      badge: Feedback Loop
      lines[2]{text,tone}:
        指摘をルールに書いて次へ,plain
        同じ指摘を二度受けない,warn
      diagram:
        layout: strip
        nodes[3]{id,label,tone,icon}:
          r,実行,success,🤖
          n,記録,neutral,
          u,ルール+1,accent,
        rows[3]:
          - [1]: r
          - [1]: n
          - [1]: u
        edges[3]{source,target,label,return}:
          r,n,,false
          n,u,,false
          u,r,次の実行へ,true
```

## 早見表（目安）

コストとリスクの札で、合う型だけに絞れます。⚠️ は気をつける点です。

```toon
blocks[1]:
  - type: filter
    label: 使う場面から選ぶ
    one: true
    tags[5]: コスト低,コスト中,コスト高,リスク低,リスク中
    items[12]{text,note,tags}:
      単一実行（Single）,コスト低・リスク低。小さな修正・1ファイルで済む作業 ⚠️ 見落としが1体ぶんしか防げない,コスト低|リスク低
      並列実行（Parallel）,コスト中・リスク中。互いに依存しない調査・テスト ⚠️ 集約の段で結果の食い違いを直す必要がある,コスト中|リスク中
      直列実行（Pipeline）,コスト中・リスク中。前の段の結果が次の段に必要な作業 ⚠️ 前の段の誤りがそのまま後ろへ伝わる,コスト中|リスク中
      事前判定（Precheck）,コスト低・リスク中。重い処理が空振りに終わりやすいとき ⚠️ 判定を誤ると必要な処理まで止まる,コスト低|リスク中
      盲検2本（Blind Review）,コスト高・リスク低。見落としが許されない確認・レビュー ⚠️ 2体ぶんの費用がかかり、結果が割れたら判断役が要る,コスト高|リスク低
      分割作業（Worktree）,コスト中・リスク中。別々のファイルを同時に実装したいとき ⚠️ 最後に統合するとき衝突することがある,コスト中|リスク中
      上限停止（Bounded Loop）,コスト低・リスク中。失敗しても再試行で直ることがある作業 ⚠️ 上限が低すぎると、直せたはずの作業を止める,コスト低|リスク中
      フック遮断（Hook Guard）,コスト低・リスク低。破ってはいけない規則があるとき ⚠️ フックに書かなかった違反は止まらない,コスト低|リスク低
      文脈圧縮（Compact）,コスト中・リスク中。会話や作業履歴が長くなったとき ⚠️ 要点から落ちた情報は戻らない,コスト中|リスク中
      承認ゲート（Human Gate）,コスト低・リスク低。公開・課金・削除など取り消しにくい操作 ⚠️ 承認が多すぎると確認が形だけになる,コスト低|リスク低
      決定論分離（Code vs LLM）,コスト低・リスク低。数値の計算や検証と、文章の判断が混ざる作業 ⚠️ コードとLLMの境目を決めないと責任が曖昧になる,コスト低|リスク低
      記録還流（Feedback Loop）,コスト低・リスク中。同じ指摘が何度も繰り返されるとき ⚠️ 誤ったルールも積み上がるので見直しが要る,コスト低|リスク中
```

> **注記:** 早見表の「コスト（目安）」「リスク（目安）」と「気をつける点」は、このページで付けた主観の目安です。元のシートにも他の資料にも出典はなく、測った値でもありません。

## 既存のノートとの対応

[AI エージェントの設計パターン](https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/main/docs/ai-agent-design-patterns.md) の 4 つの名前は、この 12 の型と次のように重なります。

| 設計パターンのノート | この早見表 |
| --- | --- |
| prompt chain | 直列実行（Pipeline） |
| evaluation loop | 上限停止（Bounded Loop）＋記録還流（Feedback Loop） |
| human confirmation | 承認ゲート（Human Gate） |
| HarnessMM | 事前判定（Precheck）＋決定論分離（Code vs LLM） |

## 用語集との対応

[エージェント開発の用語集](https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/main/docs/agent-terms-glossary.md) の語は、次の型として読めます。Retry は上限停止（Bounded Loop）、Hook はフック遮断（Hook Guard）、Dispatch は事前判定（Precheck）や並列実行（Parallel）に当たります。

## 確認していないこと

- 元の投稿の図と動画そのものは見ていません。型の名前と並びは、依頼のときに受け取った説明に基づいています。
- 早見表のコスト・リスク・気をつける点は、上の注記のとおり出典のない目安です。
- 図は動きのない静止画です。元のシートにあった動きは、矢印と「↺ 戻り」「↷ 迂回」の印で表しています。

```toon
blocks[1]:
  - type: pager
    prev: 📖 エージェント開発の用語集
    prev_href: "https://myon-bioinformatics.github.io/tools/#better-than-word?edit=agent-terms-glossary"
```
