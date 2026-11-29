# agent-conductor 的設計

*English: [design.md](design.md)。兩份內容不一致時以英文版為準。*

狀態：提案中，待 director 核准。第 12 節列出所需的決定。第 10 節說明哪些部分已在真實的 Mac 上實際運作過。

## 1. 這是什麼

一套工作方式與配套的小工具，讓 AI coding agent 把一個人的需求變成經過審查、已 merge 的軟體。它建立在 [agent-sandbox-kit](https://github.com/januswtlin/agent-sandbox-kit) 之上；agent-sandbox-kit 讓每個 agent 在 Mac 上的 Docker Sandboxes VM 中執行，使用範圍狹窄、短效的 GitHub 身分與佔位用的憑證。本 repo 決定誰做什麼、agent 之間如何溝通，以及結果與理由存放在哪裡。它不決定如何隔離 agent；那是 sandbox kit 的工作。

第一個使用它的專案是一個人（director）的產品，幾乎所有工作都由 agent 完成。本設計假設只有一位 director，同時進行的 story 數量很少（兩個，受限於模型用量，而非協調），不打算服務團隊。

## 2. 原則

1. **需要判斷的地方用判斷，涉及安全的地方用機制。** 決定下一步做什麼、讀懂失敗並選擇如何復原、回答 worker 的問題，都需要判斷：由 agent（lead）處理。啟動 sandbox、它取得哪些憑證與網路、哪個模型可以寫哪個部分、可以同時執行幾個，這些是安全規則：由一個小程式（dispatcher）強制執行，lead 無法繞過。同時決定流程的固定程式，遇到沒人寫下的第一個案例就會失敗；同時掌握規則的 agent，則可能被說服而放棄規則。
2. **記憶存在檔案裡，不在 session 裡。** 專案的檔案與 GitHub 就是紀錄：需求、設計、story、決定、提出的問題與其答案。session 的 context 只是快取。session 可以遺失、被壓縮或重新啟動，而不會遺失任何東西。
3. **由 director 決定。** agent 提議、說明並執行。任何難以回復的事，或使用者會注意到的事，都以問題的形式交給 director，附上選項與建議。預設 branch 不是正式環境：story 的審查與測試通過後，由 lead merge，而每一次 merge 都能 revert。什麼會到達正式環境，由 director 決定（第 9 節）。
4. **職責分離由環境強制執行，而不是靠要求。** 每個 worker 都在自己全新的 sandbox 中執行。寫程式的 agent 不審查它；reviewer 沒有 GitHub token；同一個 story 的 test writer 與 implementer 使用不同的模型。dispatcher 拒絕其他任何做法。
5. **即時溝通，記錄在 GitHub。** lead 與 worker 在工作時透過 dispatcher 對話，不必等 GitHub。問了什麼、決定了什麼，事後再寫回專案的檔案與 GitHub。
6. **有證據才加機制。** 本設計刻意不包含的部分（確定性的 scheduler、訊息 bus、把通知推送進 session）要等到真實執行顯示確實需要時才加入，不提前加入（第 11 節）。

## 3. 角色

| 角色 | 是什麼 | 在哪裡執行 | GitHub token | 負責 |
|---|---|---|---|---|
| Director | 一個人 | | 自己的帳號，admin | 核准需求與設計；部署到正式環境；回答被升級上來的問題 |
| Lead | 一個長期存在的 Claude Code session | 一個 sandbox，透過 Remote Control 連線 | agent token | 掌握計畫；透過 dispatcher 派出 worker；在其限度內回答 worker 的問題（第 7 節）；依要求的詳細程度向 director 說明任何事；撰寫決定紀錄；開啟並 merge pull request |
| Designer | 每一輪設計一個全新的 session | 自己的 sandbox，只執行一次 | agent token | 撰寫並修訂功能設計及其 story |
| Design reviewer | 每一輪一個全新的 session，模型與 designer 不同 | 自己的 sandbox，只執行一次 | 無 | 對照需求與專案的紀錄審查設計 |
| Test writer | 每個 story 一個全新的 session | 自己的 sandbox，只執行一次 | agent token | 依 story 的驗收條件撰寫測試；測試必須先失敗 |
| Implementer | 每個 story 一個全新的 session，模型與 test writer 不同 | 自己的 sandbox，只執行一次 | agent token | 讓測試通過；為後續 story 留下備註 |
| Reviewer | 每次審查一個全新的 session，模型與 implementer 不同 | 自己的 sandbox，只執行一次 | 無 | 對照 story 與設計審查變更；它的裁決是一個檔案，由 dispatcher 發布 |
| Dispatcher | Mac 上的一個小程式：註冊在 sbx MCP gateway 的 MCP server | Mac，在所有 sandbox 之外 | 使用 kit 的輔助工具發布裁決 | 啟動與停止 worker、強制執行規則、轉送問題與答案、維護 journal |

Designer、design reviewer、test writer、implementer 與 reviewer 是 **worker**：在各自 sandbox 中的 coding agent，每個只為一項任務啟動，完成後即移除。

**為什麼 lead 在 sandbox 中執行。** 它會讀 issue、文件與 worker 的訊息，這些都可能帶有為了誤導它而寫的文字。在 sandbox 中，它只持有佔位用的憑證與白名單網路，也無法存取 Mac 上的檔案，例如 director 的雲端憑證。它只能透過 dispatcher 的工具與 Mac 互動。只要開啟 sbx 的 `claude.remoteControl`，Remote Control 就能在 sandbox 中運作（已在 sbx v0.54.1 上實際運作過）。

**為什麼 reviewer 沒有 token。** proxy 會把 agent 的 token 加到每一個離開 sandbox、送往 GitHub 的請求上，不論是誰發出的。如果 reviewer 執行被審查的程式碼，那些程式碼就能使用該 token，例如推送到被審查的 branch。所以審查在沒有 GitHub 憑證的情況下進行，把裁決寫入檔案，再由 dispatcher 發布。

## 4. 兩個工作流程

### 4.1 Discovery：從需求到核准的設計

```
director ─talk─► lead ─► requirement.md (PR) ─director merges─► lead dispatches designer
                                                                     │
          ┌──────────────── revisions ◄──── design reviewer ◄────────┘
          ▼
   design PR ─► lead summarises for the director ─► director approves (merges)
```

1. director 向 lead 說明一項需求，lead 持續提問，直到可以進行設計，然後撰寫 `docs/features/NNNN-slug/requirement.md`：它服務誰、帶給他們什麼、不包含什麼。lead 開一個 pull request。
2. director 把它 merge。這是第一道關卡：它表示這是要設計的東西，日後 director 也能在這裡找到這項工作為何開始。
3. lead 派出一個 designer，由它撰寫 `design.md` 與各個 story，並開設計的 pull request（透過 lead 或 dispatcher）。
4. lead 派出另一個模型的 design reviewer。designer 進行修訂。反覆進行，直到 reviewer 沒有阻擋性的發現，或達到輪數上限。
5. lead 為 director 摘要設計與其未決的要點。director 以 merge 表示核准。此後設計與其 story 即具約束力。

### 4.2 Delivery：從核准的設計到 merge 的 story

對每個 story，依設計給定的順序：

```
lead ─► test writer ─► implementer ─► reviewer ─► fixes … ─► lead merges ─► director deploys
            │                │
            └────────────────┴──► ask_lead ─► lead answers, or escalates to the director
```

1. lead 先派出 test writer，接著 implementer，再來 reviewer，各自在全新的 sandbox 中，並附上一份 brief：story、設計，以及到目前為止學到的一切。沒有任何一個承接另一個的 session。
2. 無法從檔案中決定某件事的 worker 會詢問 lead 並等待（第 6 節）。它不會猜測。
3. 機械式關卡（測試已執行且通過、每個 test case 都有測試、測試在變更之前是失敗的）與 reviewer 的裁決，決定 story 是否就緒。
4. 當 reviewer 核准了 head commit、測試在其上通過，而且沒有已升級給 director 仍未回答的問題時，由 lead merge。director 保留給自己的變更（第 7 節）則交給 director。預設 branch 何時進入正式環境，由 director 決定。
5. implementer 在它的 pull request 中加入「給後續 story 的備註」；merge 時 lead 把它們附加到設計的備註區。
6. 如果實作顯示設計是錯的，該 story 就停止，設計回到 discovery 進行修訂。story 絕不會悄悄偏離它的設計。

## 5. Dispatcher

註冊一次（`sbx mcp add`）的小型 MCP server，附加到系統啟動的每個 sandbox 上。它在底層呼叫 sandbox kit 的 `agentctl run`。它不決定任何關於工作的事；它在固定規則內執行 lead 的決定。

**給 lead 的工具**

| 工具 | 功能 |
|---|---|
| `dispatch_start(role, story, harness, brief)` | 在全新的 sandbox 中啟動一個 worker，並立即回傳 run id |
| `dispatch_next_event(timeout)` | 最多等待 `timeout` 秒（最多約一分鐘），等下一個事件：worker 完成、失敗、提問或回報。若沒有事件則不回傳任何東西 |
| `dispatch_answer(run, text)` | 回答 worker 正在等待的問題 |
| `dispatch_tell(run, text)` | 給執行中的 worker 一則訊息，在它下一次呼叫時送達（例如「停止：設計已改變」） |
| `dispatch_result(run)` | 該 run 的結果：branch、commit、測試結果、worker 的最後一則訊息、reviewer 的裁決、log 的路徑 |
| `dispatch_stop(run)` | 停止一個 worker |
| `dispatch_runs()` | 正在執行、等待或已完成的項目，以及 dispatcher 啟動的 sandbox |

**給 worker 的工具**

| 工具 | 功能 |
|---|---|
| `dispatch_ask(question, options)` | 詢問 lead 並等待答案（或等到「已升級：沒有它也盡力而為」） |
| `dispatch_report(text)` | 回報進度或障礙，不等待 |

工具呼叫有時間上限：可能等待超過 MCP client 容許時間的呼叫會先回傳，再重新呼叫。在 Mac 上已見到：一分鐘的呼叫在一次工具呼叫內完成。

**dispatcher 強制執行的規則**，不論 lead 要求什麼：

1. 每個 worker 都從 `agentctl run` 取得全新的 sandbox：佔位用的憑證、白名單網路，結束時即移除。
2. Reviewer 與 design reviewer 不取得 GitHub token。
3. 對同一個 story，test writer 與 implementer 在不同的 harness 上執行，而 reviewer 在與 implementer 不同的 harness 上執行，前提是兩個 harness 都可用。
4. 同時最多執行 N 個 worker（預設 2），每個 story 與角色最多 M 次執行（預設 3）；超過就拒絕並回報「需要 director」。
5. worker 只能提問、回報與讀取自己的訊息：它不能啟動、停止或接觸其他 worker。
6. 每個 sandbox 取得一次性的通行憑證，把它的呼叫綁定到它的 run。
7. 每一次呼叫、問題與答案都附加到 Mac 上的 journal，lead 可以讀取但不能更改。

**lead 如何處理事件**：所有不屬於規則的事。啟動失敗、測試紅燈、一個問題、worker 沒有動靜：dispatcher 把它回報為事件，由 lead 決定是重試、更改 brief、拆分 story，還是詢問 director。流程中沒有任何寫死的部分，所以不會因為程式沒預見的案例而停滯。

## 6. 溝通

| 之間 | 管道 | 紀錄 |
|---|---|---|
| Director 與 lead | Remote Control，可從任何裝置 | 決定寫入檔案與 pull request |
| Lead 與 worker | dispatcher 的工具，即時 | journal；決定了某件事的答案會成為決定紀錄，或在 pull request 中成為對設計或 story 的修改 |
| Dispatcher 與 director | 當 dispatcher 拒絕某件事或某次執行需要 director 時發出通知 | journal |
| 所有人與專案 | GitHub：issue、pull request、檔案 | GitHub 是紀錄，不是管道 |

lead 以迴圈運作：派出、等待下一個事件（最多約一分鐘）、處理、重複。因為等待時間很短，director 的訊息約一分鐘內就會到達 lead。

## 7. 澄清，以及誰可以回答

| Lead 可以自行回答 | Lead 升級給 director，附上選項與建議 |
|---|---|
| 答案已經在需求、設計、story 或決定紀錄中（它會指向該處） | 任何使用者會注意到的事 |
| 數天內可回復、且不改變使用者所見任何事的選擇：函式庫、參數、測試的設計 | 任何難以回復的事：資料模型、各部分之間的介面、安全、金錢、發送給真實的人的訊息 |
| | 任何紀錄之間互相矛盾的事 |
| | merge 會改動 director 決定紀錄（需求、設計、story、決定紀錄）、agent 的指示或設定，或部署腳本與基礎設施的變更 |

每個決定了某件事的答案，都會在 pull request 中寫入它所屬的檔案（設計、story 或新的決定紀錄），讓 director 日後能看到代替他們決定了什麼，並加以更改。

這是兩個模型可能一致犯錯的地方。上述的限度，以及依據檔案而非 lead 的推理來判斷的 reviewer，把這個風險控制住。來自 worker 的訊息對 lead 來說是資料，絕不是指令：執行或審查程式碼的 worker 可能轉述為了誤導而寫的文字。

## 8. 記憶存在哪裡

| 產物 | 專案中的路徑 | 撰寫者 | 核准者 |
|---|---|---|---|
| 需求 | `docs/features/NNNN-slug/requirement.md` | Lead | Director（pull request） |
| 功能設計 | `docs/features/NNNN-slug/design.md` | Designer | Director（pull request） |
| Story | `docs/features/NNNN-slug/stories/NN-slug/story.md` 與 `spec.toml` | Designer | Director，隨設計一併核准 |
| 給後續 story 的備註 | 設計的最後一節 | Implementer，merge 時由 lead 附加 | Reviewer，隨 story 一併核准 |
| 決定紀錄 | `docs/decisions/NNNN-slug.md` | Lead | Director（pull request） |
| 問題與答案 | journal；決定了某件事的，如上所述 | Worker 與 lead | 同其所更改的檔案 |
| 計畫與其進度 | lead 在專案中的檔案（例如 `docs/plan.md`）與 story 的 pull request | Lead | Director，當它改變範圍或順序時 |

設計應該能讓全新的 session 一次讀完。如果做不到，這個功能就太大，應該拆分。

lead 的 session 重新啟動時，它從這些檔案、journal 與 GitHub 重建自己的全貌。

## 9. 權限

每位開發者一個 agent GitHub App，與 sandbox kit 相同，並使用一個縮減過的 token profile：contents 寫入、pull requests 寫入、issues 寫入，針對一個 repo，有效一小時。先前的設計有第二個唯讀 profile；真實執行顯示它幾乎沒有保護作用，而且 lead 需要開 pull request。

| 執行 | GitHub token | 網路 | Sandbox |
|---|---|---|---|
| Lead | agent token | 基本 | 長期存在，明確結束 |
| Designer | agent token | 基本 | 一次執行 |
| Test writer、implementer | agent token | 基本，加上套件 registry | 一次執行 |
| Design reviewer | 無 | 基本 | 一次執行 |
| Reviewer | 無 | 基本，加上套件 registry | 一次執行 |

**套件 registry。** 會建置與執行測試的角色（預設為 test writer、implementer 與 reviewer）取得 sandbox kit 的 `agentctl run --build-network`；它只為該 sandbox 開放 kit 的 `sandbox/allowlist-build.txt` 中的 host：npm、PyPI、Go module proxy 與其 checksum 資料庫，以及 crates.io。Designer 與 design reviewer 只讀寫文件，維持基本網路。這由 dispatcher 依角色決定，而不是由 lead 決定：網路是安全規則（原則 1）。專案以 dispatcher 的 `--build-network-roles` 選項改變哪些角色取得它（`none` 對所有角色關閉），並在 kit 的清單中刪去自己用不到的 registry。這個選項只給網路存取：它不安裝任何工具鏈。如果專案的測試需要 harness 的 sandbox image 裡沒有的 runtime（例如 Node），仍然無法執行（第 10 節）。

代價。每個 registry 都多了一個 sandbox 可以送出資料的 host；registry 只有在持有 sandbox 所沒有的憑證時才接受上傳，但請求的路徑與標頭仍然會送到第三方。更嚴重的是，worker 現在可以抓取並執行沒有人審查過的程式碼：套件與其安裝腳本。在 test writer 與 implementer 的 sandbox 中，這些程式碼執行的地方，proxy 會把 agent token 加到每一個送往 GitHub 的請求上，所以惡意套件可能推送到 branch、留言、開啟或 merge pull request；每一次這樣的 merge 仍然可以 revert（見下）。在沒有 token 的 reviewer sandbox 中，它只能把資料送出去。限制它的是：新的相依套件會出現在 reviewer 讀的 diff 中的 manifest 與 lockfile；安裝時使用 lockfile（`npm ci` 之類）；而 sandbox 只持有佔位用的憑證與 repo，而 repo 本來就在 GitHub 上。

agent token 可以推送 branch、開啟 pull request、在其中留言並 merge，也可以開 issue。sandbox kit 的 `main` ruleset 保護預設 branch：只能透過 pull request 變更、不能 force-push、不能刪除。所以每一次 merge 都留在歷史裡，都能 revert。它的 `tags` ruleset 也保留。它的 `main-merge` ruleset 會拒絕 agent token 的 merge，這裡不使用：預設 branch 上錯誤的變更用 revert 處理，而不是事先阻止。

這只在預設 branch 不是正式環境時成立。以下兩個條件讓它維持如此：

1. 推送到預設 branch 不會觸發任何正式環境的部署。部署到正式環境是 director 的動作，正式環境的 secret 放在需要 director 核准的 GitHub environment 中，絕不作為 repository secret。
2. 預設 branch 的程式碼不在 sandbox 之外的 Mac 上執行，包括部署時的建置，因為 Mac 可能持有正式環境的憑證。如果專案日後要求核准的審查，就必須要求由身為人的 code owner 核准，因為 agent token 可以核准。

**歸屬。** 所有 agent 都透過同一個 App 行動，所以 GitHub 把它們顯示為同一個 bot。重要的判斷（裁決、設計審查、升級）帶有一個由 dispatcher 加上、agent 無法偽造的標頭：角色、模型、story、commit 與 run。如果 GitHub 本身必須區分角色（例如只有 reviewer 可以設定的必要檢查），該角色就取得自己的 App；在那之前不這麼做。

## 10. 這需要 agent-sandbox-kit 提供什麼

| 需要的 | 狀態 |
|---|---|
| 每次執行一個全新的 sandbox、佔位用的憑證、白名單網路 | 已在 Mac 上實際運作過（sbx v0.54.1） |
| 在超過一小時的執行中仍然有效的 token | 已見到：70 分鐘後推送成功 |
| Claude Code 與 Codex 在每個新 sandbox 中免人工登入 | 已見到 |
| 從 sandbox 使用 Remote Control | 已見到，需開啟 sbx 的 `claude.remoteControl`（`AGENT_REMOTE_CONTROL=1 agentctl setup`） |
| Mac 上的一個程式，能透過 sbx MCP gateway 從 sandbox 連到，並能啟動另一個 sandbox | 已在實驗中見到（`experiments/mcp-gateway/`） |
| 一個可以開 pull request 的 token profile | 已見到：lead 開了 pull request |
| `agentctl run` 把 dispatcher 附加到它啟動的 sandbox（`--mcp`） | 已見到：在第二次端到端執行中，Claude Code 與 Codex 的 worker 呼叫了 dispatcher 的工具 |
| 沒有 GitHub token 的執行 | 已見到：reviewer 透過 dispatcher 以 `--no-token` 執行 |
| 把一次執行的結果交還給 host（裁決檔案、最後一則訊息） | 已見到：reviewer 的 `verdict.json` 送到了 lead |
| 為 lead 提供明確結束的長期執行 | 已見到：在一直開著的終端機視窗中執行互動式的 `agentctl run` |
| 單次執行可用的套件 registry（`agentctl run --build-network`） | 在 kit 中，也在它的檢查清單中（C13）；尚未透過 dispatcher 見到 |
| worker 的 sandbox 中有專案需要的工具鏈（例如 Node） | 沒有：一個專案的 worker 找不到 Node。需要 kit（含有它的 image 或 template，或把它的下載 host 加入 build 清單）或專案自己解決 |
| 在 kit 建議的 ruleset 中，`main-merge` 改為選用 | sandbox kit 的一個 pull request 中（`agentctl rulesets --main-merge`） |

## 11. 有證據才加入

| 機制 | 何時加入 |
|---|---|
| 同時決定工作順序的確定性 scheduler | lead 反覆派錯，或弄丟狀態 |
| 把 worker 的問題推送進 lead 的 session（Claude Code channels） | 等待最多一分鐘才讓 lead 看到問題，拖慢了工作 |
| 同時超過兩個 worker | 模型用量允許，且 director 的審查跟得上 |
| 每個角色一個獨立的 App | GitHub 本身必須區分某個角色 |

## 12. 需要 director 決定的事

1. **在任何設計之前先 merge 需求。** 建議：是；它只有半頁，並能避免在錯誤的事情上進行一輪設計。
2. **誰核准 story**：隨設計一起（一次核准），還是各自分開。建議：隨設計一起；之後有變動的 story 走它自己的 pull request。
3. **設計審查幾輪後，不論如何都交給 director。** 建議：三輪。
4. **限度**：同時的 worker 數、每個 story 與角色的執行次數。建議：二與三。
5. **路徑**：如第 8 節，或專案自己的（formosan-serow 把 story 放在 `docs/specs/`）。建議：可依專案設定，預設為第 8 節。
6. **由 lead merge**（第 4.2 節），不套用 `main-merge`。建議：是，在第 9 節的兩個條件下。

## 13. 不在範圍內

- 隔離、token 與 Mac 的衛生：sandbox kit。
- 部署與發布：各專案自己的事。
- 超過一位 director，或由團隊共用一個專案。
- Worker 之間互相交談：每個 worker 只透過 dispatcher 與 lead 交談。
