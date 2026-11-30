# Dispatcher

*English: [README.md](README.md)。兩份內容不一致時以英文版為準。*

[設計](../docs/design-zh-TW.md)第 5 節的 dispatcher：一個在 Mac 上的 MCP server，替在 sandbox 裡執行的 lead 把工作者啟動在全新的 sandbox 中，強制執行 lead 無法繞過的規則，並轉送問題與答案。程式是 `dispatcher.py`，只用 Python 標準函式庫。`lead-guide.md` 是 lead 在每個 session 開始時讀的說明（透過 `dispatch_guide` 工具）。

狀態：已在 Mac 上的兩次端到端執行中看過可以運作：一個 designer，接著 test writer、在 Codex 上的 implementer，以及不帶 token 的 reviewer，問題有得到回答，裁決也讀回來了。story 或 feature 的 id 必須存在於專案的預設 branch 上：story 檔案 `docs/stories/<id>.md`、feature 設計 `docs/designs/<id>.md`、roadmap 中以 `**<id>**` 列出的 feature，或舊結構的資料夾（`docs/features/…`、`docs/specs/…`）。dispatcher 在自己的狀態目錄裡保留一份 GitHub origin 的 bare 鏡像，並在其中查找，從不使用專案自己的 clone；第一次查找時會先 clone，可能需要一分鐘。worker 從以這份鏡像為每次執行做出的 repo 開始（見下），尚未在 Mac 上看過。尚未完成：從主機發布 reviewer 的判定，並加上 agent 無法偽造的標頭（設計第 9 節）；目前由 lead 用 `dispatch_result` 讀取判定。

## 各部分如何組合

- 它在 sbx MCP gateway 註冊兩次：`conductor-lead`（lead 的工具）只掛在 lead 的 sandbox 上，`conductor-worker`（提問與回報）掛在每個工作者的 sandbox 上。
- 它的狀態是 `~/.local/state/agent-conductor/<project hash>/` 底下的檔案，在鎖之下變更：執行、問題與答案、lead 的訊息、事件佇列、prompt，以及一份只能附加的 `journal.jsonl`，記錄每次呼叫與拒絕。
- 每個工作者由一個脫離的 runner 程序執行，它呼叫 `agentctl run HARNESS --prompt-file … --json --mcp conductor-worker [--no-token] [--build-network]` 並記錄結果，所以工作者能活得比啟動它的 server 久。
- runner 不在專案自己的 clone 裡呼叫它：那份 clone 可能落後 GitHub、origin 可能是在 sandbox 中無法使用的 SSH，也可能有 sandbox 會看到的被忽略檔案。它先 fetch 鏡像，再在狀態目錄的 `checkouts/<run>/` 下為這次執行做出一個 repo：一份本地 clone，其 object 以 hardlink 指向鏡像，位於預設 branch，帶有每個 pull request 的 head（`refs/pull/N/head`），`origin` 是 https URL。sandbox 以它建立，執行結束時移除。沒有 token 的 worker 用 `git fetch /run/sandbox/source refs/pull/N/head` 讀取 pull request，不需要網路；prompt 會說明這一點，並寫出這次執行從哪個 commit 開始。`--no-token` 給 reviewer 與 design reviewer；`--build-network`（kit 的 `sandbox/allowlist-build.txt` 中的套件 registry）給 test writer、implementer 與 reviewer，讓它們能安裝相依套件並執行測試。它只開放 registry；sandbox 的 image 裡沒有的 runtime（例如 Node），由 worker 在 brief 要求時用 apt 安裝（例如 `sudo apt-get install -y nodejs-24 npm-12`）。每個要執行測試的角色，prompt 都會要它先執行 `sudo apt-get update`：Codex 的 sandbox 少了這一步就無法安裝任何套件。它暴露了什麼，見設計第 9 節。
- 它在 Mac 上、所有 sandbox 之外，以你的權限執行。lead 或工作者送來的一切都是資料：只會被儲存與顯示，唯一進到指令列的方式，是作為 prompt 檔案的內容。

## 在 Mac 上設定

把 `REPO` 換成專案的 clone，`CONDUCTOR` 換成本 repo 的 clone。dispatcher 只讀取 `REPO` 的 GitHub origin；worker 從不從 `REPO` 本身開始。首先，開啟 Remote Control 的 sandbox kit：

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

在一個終端機視窗中啟動 lead，lead 要存活多久，就讓視窗開著多久；關閉視窗會結束 lead 並移除它的 sandbox：

```bash
cd REPO && agentctl run --agent --mcp conductor-lead --label lead
```

如果要讓 lead 使用 Opus，在 lead 的 Claude Code 裡先執行 `/model opus`，再執行 `/remote-control`，並請它用 `dispatch_guide` 工具讀它的說明。之後就從手機跟它對話。

server 的選項（加進 `--args`）：`--harnesses claude,codex`（預設兩者；只有一個時，分開模型的規則無法適用）、`--max-workers 2`、`--max-runs 3`、`--build-network-roles test-writer,implementer,reviewer`（預設值；`none` 表示沒有任何角色取得 registry）。當某個 harness 用量用完又無法重設時，在 `conductor-lead` 的 `--args` 中加上 `--harnesses claude`（或 `codex`）重新註冊，並重新啟動 lead；這些選項只對啟動 worker 的那個 server 有作用；這時分開模型的規則關閉，每個 pull request 都要註明這一點。

## 測試

```bash
make test
```
