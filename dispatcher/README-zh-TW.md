# Dispatcher

*English: [README.md](README.md)。兩份內容不一致時以英文版為準。*

[設計](../docs/design-zh-TW.md)第 5 節的 dispatcher：一個在 Mac 上的 MCP server，替在 sandbox 裡執行的 lead 把工作者啟動在全新的 sandbox 中，強制執行 lead 無法繞過的規則，並轉送問題與答案。程式是 `dispatcher.py`，只用 Python 標準函式庫。`lead-guide.md` 是 lead 在每個 session 開始時讀的說明（透過 `dispatch_guide` 工具）。

狀態：目前只用模擬的 `agentctl` 測試過。它需要 sandbox kit 的 `agentctl run` 選項 `--prompt-file`、`--no-token`、`--mcp` 與 `--json`，這些還沒 merge。story 或 feature 的 id 必須是專案預設 branch 上的目錄。dispatcher 在自己的狀態目錄裡保留一份 GitHub origin 的 bare 鏡像，並在其中查找，從不使用專案自己的 clone；第一次查找時會先 clone，可能需要一分鐘。尚未完成：從主機發布 reviewer 的判定，並加上 agent 無法偽造的標頭（設計第 9 節）；目前由 lead 用 `dispatch_result` 讀取判定。

## 各部分如何組合

- 它在 sbx MCP gateway 註冊兩次：`conductor-lead`（lead 的工具）只掛在 lead 的 sandbox 上，`conductor-worker`（提問與回報）掛在每個工作者的 sandbox 上。
- 它的狀態是 `~/.local/state/agent-conductor/<project hash>/` 底下的檔案，在鎖之下變更：執行、問題與答案、lead 的訊息、事件佇列、prompt，以及一份只能附加的 `journal.jsonl`，記錄每次呼叫與拒絕。
- 每個工作者由一個脫離的 runner 程序執行，它在專案裡呼叫 `agentctl run HARNESS --prompt-file … --json --mcp conductor-worker [--no-token]` 並記錄結果，所以工作者能活得比啟動它的 server 久。
- 它在 Mac 上、所有 sandbox 之外，以你的權限執行。lead 或工作者送來的一切都是資料：只會被儲存與顯示，唯一進到指令列的方式，是作為 prompt 檔案的內容。

## 在 Mac 上設定

把 `REPO` 換成專案的 clone，`CONDUCTOR` 換成本 repo 的 clone。首先，開啟 Remote Control 的 sandbox kit：

```bash
AGENT_REMOTE_CONTROL=1 agentctl setup
```

註冊兩個 server：

```bash
sbx mcp add conductor-lead --command /usr/bin/python3 --args "-I,CONDUCTOR/dispatcher/dispatcher.py,--role,lead,--project,REPO"
```

```bash
sbx mcp add conductor-worker --command /usr/bin/python3 --args "-I,CONDUCTOR/dispatcher/dispatcher.py,--role,worker,--project,REPO"
```

在 tmux 裡啟動 lead，讓它在終端機關閉後仍然存在：

```bash
tmux new -d -s lead "cd REPO && agentctl run --agent --mcp conductor-lead --label lead"
```

```bash
tmux attach -t lead
```

在 lead 的 Claude Code 裡執行 `/remote-control`，並請它用 `dispatch_guide` 工具讀它的說明。按 Ctrl-B 再按 D 離開 tmux；之後就從手機跟它對話。

server 的選項（加進 `--args`）：`--harnesses claude,codex`（預設兩者；只有一個時，分開模型的規則無法適用）、`--max-workers 2`、`--max-runs 3`。

## 測試

```bash
make test
```
