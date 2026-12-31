# 🌿 Git の合流と巻き戻し（merge commit / squash / rebase / reset / worktree）

同じ変更を取り込んでも、履歴に残る形が違います。ここでは 5 つを **静的な ASCII 図** で並べ、最後にそのまま打てるコマンドを置きます。`A---B---C` の `C` が main の先頭、`D---E` が作業ブランチです。

## 用語と、指定したときに起きること

```toon
blocks[1]:
  - type: gallery
    label: 合流の用語 8
    items[8]{art,title,note}:
      🔀,merge commit,親が 2 つのコミットができる。グラフに「ひし形」の合流が残り、M^2 が作業ブランチの先頭を指す。
      🗜️,squash,作業ブランチの変更を 1 つの新コミットにまとめる。親は 1 つで、D・E へのつながりは残らない。
      🪜,rebase,作業ブランチの土台を C の先に付け替える。内容は同じでも SHA が新しくなり（D'・E'）、履歴は 1 本の直線になる。
      ⏪,reset,ブランチの指す先を動かす。--soft は先頭だけ、--mixed は先頭とステージ、--hard は作業ツリーまで戻す。
      🗂️,worktree,同じリポジトリの別ブランチを、別ディレクトリに同時に開く。履歴のデータベースは 1 つのまま共有する。
      📏,first-parent,各合流の「第 1 親」だけをたどる見方。main の合流コミットだけが一直線に並ぶ。
      📌,pin,「ここまで取り込んだ」と固定する目印の SHA。first-parent の merge commit を指す。squash の SHA は pin にできない。
      🛑,match-head-commit,確認した先頭と違うコミットなら、合流を止める。確認後に追加された変更を巻き込まない。
```

## 1. merge commit

```text
        D---E            feature
       /     \
  A---B---C---M          main      M = merge commit
                                   M^1 = C, M^2 = E
```

- `D`・`E` はそのまま残り、`M` から第 2 親でたどれる。
- 合流の事実が履歴に残るので、あとから「いつ・どの先頭を取り込んだか」を追える。

## 2. squash

```text
        D---E            feature (main から合流の線がない)
       /
  A---B---C---S          main   S = D+E を 1 つにした新コミット
                                S の親は C だけ
```

- 履歴は短くなるが、`E` は main から到達できない。
- `S` の親は `C` の 1 つだけで、`M^2` のように合流した先頭 `E` をたどれない。

## 3. rebase

```text
  前:            D---E             feature
                /
           A---B---C               main

  後:                D'--E'        feature   (SHA が新しい)
                    /
           A---B---C               main
```

- そのあと `main` を `E'` まで早送り（fast-forward）すれば、合流コミットのない 1 本の履歴になる。
- すでに共有したブランチに使うと、他の人の `D`・`E` と食い違う。

## 4. reset

```text
  前:   A---B---C---D            main  ← HEAD は D

  git reset --hard B

  後:   A---B                    main  ← HEAD は B
                  C---D    どこからも指されない (reflog に残る)
```

| 種類 | 先頭 (HEAD) | ステージ | 作業ツリー |
| --- | --- | --- | --- |
| `--soft` | 動く | そのまま | そのまま |
| `--mixed` | 動く | 戻る | そのまま |
| `--hard` | 動く | 戻る | 戻る |

## 5. worktree

```text
  .git/                 履歴の置き場は 1 つ
   ├─ ~/work/repo          main    (元のディレクトリ)
   ├─ ~/work/repo-fix      fix/x   (git worktree add)
   └─ ~/work/repo-review   pr-12   (git worktree add)
```

- ブランチを切り替えずに、別の作業を並べて進められる。
- 同じブランチは、ふつう 2 つの worktree で同時に開けない（`--force` を付けたときだけ開ける）。

## pin は first-parent の merge commit を指す

```text
  main の first-parent の線だけをたどる

  A---B---C---------M---N     M = merge commit => pin にできる
       \           /          M^1 = C, M^2 = E
        D---------E

  squash の場合

  A---B---C---S               S = squash の SHA => pin にできない
       \                      S から E は逆算できない
        D---E                 E は main から届かない
```

- **pin は first-parent の merge commit を指す。squash の SHA は pin にできない。**
- merge commit なら `M^2` が合流した先頭を返すので、「確認した先頭」と pin を結び付けられる。
- squash の `S` は履歴をさかのぼっても `E` に届かないので、pin にできない。

## そのまま打てるコマンド

変数だけ入れ替えれば動きます（`N` は PR 番号）。

:::cards コマンド（7）
```bash
# 準備: PR の先頭 SHA を確認する
N=123
HEAD=$(gh pr view $N --json headRefOid -q .headRefOid)
```
---
```bash
# 1. merge commit
git switch main && git merge --no-ff feature -m "Merge feature"
gh pr merge $N --merge --match-head-commit $HEAD
```
---
```bash
# 2. squash
git switch main && git merge --squash feature && git commit -m "feature をまとめて取り込む"
gh pr merge $N --squash --match-head-commit $HEAD
```
---
```bash
# 3. rebase（共有前のブランチだけ）
git switch feature && git rebase origin/main
git switch main && git merge --ff-only feature
# 共有済みなら rebase せず、origin/main を取り込む
git switch feature && git merge origin/main
```
---
```bash
# 4. reset と、戻したあとの取り消し
git reset --soft HEAD~1
git reset --mixed HEAD~1
git reset --hard origin/main
git reflog
git reset --hard HEAD@{1}
```
---
```bash
# 5. worktree
git worktree add ../repo-fix -b fix/x origin/main
git worktree list
git worktree remove ../repo-fix
git worktree prune
```
---
```bash
# pin の確認（M は合流コミットの SHA、E は PR の先頭）
git log --first-parent --merges --oneline main
git rev-parse M^1 M^2
git merge-base --is-ancestor E main && echo "E は main から届く"
```
:::
