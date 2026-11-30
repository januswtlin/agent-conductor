# 實驗：sandbox 裡的 lead 透過 sbx MCP gateway 派工

*English: [README.md](README.md)。兩份內容不一致時以英文版為準。*

**已結束。** 已在 Mac 上看過可以運作：sandbox 裡的 agent 透過 gateway 呼叫這個 server，並由它啟動了另一個 sandbox（設計第 10 節）。`dispatcher/` 中的 dispatcher 就建立在它之上。以下內容保留作為這次實驗的紀錄。

這是一次性的實驗。它只測一個問題：Docker Sandboxes VM 裡的 agent，能不能透過 sbx 的 MCP gateway 呼叫 Mac 上的程式，再經由它啟動另一個 sandbox？如果可以，在 sandbox 裡跑的 lead 就能派出工作者，而不必離開自己的 sandbox。

`dispatch_probe.py` 是一個 stdio 的 MCP server，有兩個工具。`ping` 會把訊息連同 host 的時間回傳。`run_check` 會在註冊 server 時指定的那一個 repo 裡執行 `agentctl check`。gateway 在 Mac 上、所有 sandbox 之外，以你的權限執行這個 server，所以呼叫端傳入的任何參數都不會進到指令列。每次呼叫都會記錄在 script 旁的 `dispatch_probe.log`。

## 步驟

把 `~/dev/...` 換成你自己的路徑。下面的 sbx 選項來自 Docker 的文件與教學，還沒實際試過；請先用 `--help` 核對。

1. 把 script 放到 Mac 上：

   ```bash
   git clone -b claude/mcp-gateway-experiment https://github.com/januswtlin/agent-conductor.git ~/dev/januswtlin/agent-conductor
   ```

2. 看 `sbx mcp` 如何註冊與載入 server：

   ```bash
   sbx mcp --help
   ```

   ```bash
   sbx mcp add --help
   ```

3. 用絕對路徑註冊 server（gateway 可能沒有你 shell 的 PATH）。`--args` 用逗號分隔的格式，取自 Docker 的一份教學頁面；請依 `--help` 的說明調整：

   ```bash
   sbx mcp add dispatch-probe --command /usr/bin/python3 --args "-I,$HOME/dev/januswtlin/agent-conductor/experiments/mcp-gateway/dispatch_probe.py,--repo,$HOME/dev/januswtlin/sandbox-playground,--agentctl,$HOME/.local/bin/agentctl"
   ```

4. 在拋棄式 repo 裡，啟動一個掛上這個 server 的普通 sandbox。這裡直接用 `sbx run`，不是 `agentctl run`，所以它沒有 GitHub token，也不會自動移除：

   ```bash
   cd ~/dev/januswtlin/sandbox-playground && sbx run claude --static-mcp dispatch-probe
   ```

5. 在 Claude Code 裡要求：「Call the ping tool of dispatch-probe with the message hello」。預期看到 `pong from the host at ...`。

6. 接著要求：「Call the run_check tool of dispatch-probe」。預期大約一分鐘後看到 `agentctl check exited 0` 與檢查結果。同時在另一個終端機執行 `sbx ls`，應該會看到第二個 sandbox `ag-...-check-...` 出現，然後消失。

7. 清理：離開 Claude Code，移除 `sbx run` 建立的 sandbox（名稱可從 `sbx ls` 看到），再取消註冊 server：

   ```bash
   sbx ls
   ```

   ```bash
   sbx rm --force NAME
   ```

   ```bash
   sbx mcp rm dispatch-probe
   ```

## 要記錄的事

| 步驟 | 問題 | 結果 |
|---|---|---|
| 5 | agent 看得到這個工具嗎？`ping` 有回應嗎？ | |
| 6 | 從一個 sandbox 裡呼叫，能不能在 Mac 上啟動另一個 sandbox？ | |
| 6 | 呼叫花了多久？agent 會等它完成嗎（MCP 工具的逾時）？ | |
| 任何一步 | 有沒有出現 PATH、權限或「unknown flag」的錯誤？請貼上 | |
| 任何一步 | `dispatch_probe.log` 裡記錄了什麼？ | |
