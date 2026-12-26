# 📖 エージェント開発の用語集（似た言葉の違い）

頻出の 12 語を「その言葉で頼むと何が起きるか」で並べます。札を押すと、その仲間だけになります。似た言葉の違いは、下の図の矢印で見分けます。

## 用語 → 起きること

```toon
blocks[1]:
  - type: filter
    label: 用語 12
    tags[3]: 呼ぶ,出来事,試す・戻す
    items[12]{icon,text,note,tags}:
      📞,Invoke,関数やツールを呼び、終わるまで待つ。戻り値が呼び出し元へ返る。,呼ぶ
      🚀,Spawn,新しいタスクやプロセスを起動する。呼び出し元は待たずに先へ進む。,呼ぶ
      🍴,Fork,いまの状態の複製を作る。元と複製の両方が、そこから別々に進む。,呼ぶ
      🪝,Hook,決まった場面（保存の前、送信の後など）に、自分の側のプログラムが差し込まれて呼ばれる。,出来事
      🌐,Webhook,出来事が起きたとき、相手のサーバーが決めた URL へ HTTP で知らせてくる。,出来事
      🧪,Dry-run,実際には何も変えず、「やったらこうなる」という結果だけを表示する。,試す・戻す
      🎯,Trigger,ある条件や出来事を引き金にして、決めておいた処理を始める。,出来事
      🔭,Poll,一定の間隔で自分から様子を見に行き、変わっていたら処理する。,出来事
      ↩️,Callback,処理の終わりに呼んでもらう関数を、あらかじめ渡しておく。,呼ぶ|出来事
      📮,Dispatch,内容を見て、担当の処理へ振り分けて渡す。,呼ぶ
      🔁,Retry,失敗した処理を、同じ内容でもう一度やる。回数と間隔に上限を置く。,試す・戻す
      ⏪,Rollback,途中までの変更を取り消し、始める前の状態に戻す。,試す・戻す
```

## 似た言葉の違い（矢印）

```toon
graph:
  nodes[9]: parent,invoke,spawn,fork,event,hook,webhook,pad_top,pad_bottom
  edges[5]:
    - [2]: parent,invoke
    - [2]: parent,spawn
    - [2]: parent,fork
    - [2]: event,hook
    - [2]: event,webhook
  positions:
    parent[2]: 0.6,2.2
    invoke[2]: 5.2,3.8
    spawn[2]: 5.2,3
    fork[2]: 5.2,2.2
    event[2]: 0.6,0.4
    hook[2]: 5.2,1.4
    webhook[2]: 5.2,0.4
    pad_top[2]: 0.6,4.6
    pad_bottom[2]: 0.6,-0.4
  node_labels:
    parent: 呼ぶ側
    invoke: 待って戻り値
    spawn: 待たずに別タスク
    fork: 複製して両方進む
    event: 出来事
    hook: 自分の中で呼ぶ
    webhook: 外から HTTP
    pad_top: ​
    pad_bottom: ​
  edge_labels[5]: Invoke,Spawn,Fork,Hook,Webhook
  directed: true
  node_colors[9]: "#1f9e89","#1f9e89","#1f9e89","#1f9e89","#1f9e89","#1f9e89","#1f9e89","#E5ECF6","#E5ECF6"
  margin:
    l: 72
    r: 72
    t: 96
    b: 72
  title: Invoke / Spawn / Fork と Hook / Webhook の違い
```

- 上の 3 本は、呼ぶ側が相手とどう付き合うかの違い（待つ・待たない・複製する）。
- 下の 2 本は、出来事を誰が受け取るかの違い（自分のプログラムの中か、外のサーバーからか）。

```toon
blocks[1]:
  - type: pager
    prev: 🤖 AI エージェントの設計パターン
    prev_href: "https://myon-bioinformatics.github.io/tools/#better-than-word?edit=ai-agent-design-patterns"
    next: 🧭 エージェント運用パターン12・早見表
    next_href: "https://myon-bioinformatics.github.io/tools/#better-than-word?edit=agent-pattern-sheet"
```
