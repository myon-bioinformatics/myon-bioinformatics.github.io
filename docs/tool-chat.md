# 💬 横断チャット

Markdown・ASCII アート・圧縮・索引・🧯 triage・🔌 MCP・🧾 テスト結果を、Python と 🤖 LLM で相談します。`/help` でコマンドの一覧が出ます。

```toon
app: chat
```

コマンドの名前・引数・説明・例は `docs/chat.md` の原稿にあります。

## ❓ 使い方

| 操作 | できること |
| --- | --- |
| 💬 | サイドの 💬 から話しかける。`/help` でコマンドの一覧 |
| 📇 道具 | Markdown・ASCII アート・圧縮・MCP・JSON・オントロジーなどの例を選んで試す |
| 🧾 テスト結果 | JUnit XML を貼るか選ぶと、前の回と比べて相談できる |
| 💾 📂 | やりとりの記録を JSON で保存・読み込み |

## 💡 ヒント

```toon
hints[2]{target,title,text}:
  "#runbook-chat-index-choice",📇 道具,試したい道具を選ぶと、そのまま打てる例が並びます。
  "#report-input",🧾 テスト結果,テスト結果の XML を貼ると、前の回と比べて相談できます。
```
