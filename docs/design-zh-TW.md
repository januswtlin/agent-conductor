# agent-conductor 的設計

*English: [design.md](design.md)。兩份內容不一致時以英文版為準。*

狀態：提案中，待 director 核准。第 13 節列出所需的決定。第 11 節說明哪些部分已在真實的 Mac 上實際運作過。

## 1. 這是什麼

一套工作方式與配套的小工具，讓 AI coding agent 把一個人的需求變成經過審查、已 merge 的軟體。它建立在 [agent-sandbox-kit](https://github.com/januswtlin/agent-sandbox-kit) 之上；agent-sandbox-kit 讓每個 agent 在 Mac 上的 Docker Sandboxes VM 中執行，使用範圍狹窄、短效的 GitHub 身分與佔位用的憑證。本 repo 決定誰做什麼、agent 之間如何溝通，以及結果與理由存放在哪裡。它不決定如何隔離 agent；那是 sandbox kit 的工作。

第一個使用它的專案是一個人（director）的產品，幾乎所有工作都由 agent 完成。本設計假設只有一位 director，同時進行的 story 數量很少（兩個，受限於模型用量，而非協調），不打算服務團隊。

## 2. 原則

1. **需要判斷的地方用判斷，涉及安全的地方用機制。** 決定下一步做什麼、讀懂失敗並選擇如何復原、回答 worker 的問題，都需要判斷：由 agent（lead）處理。啟動 sandbox、它取得哪些憑證與網路、哪個模型可以寫哪個部分、可以同時執行幾個，這些是安全規則：由一個小程式（dispatcher）強制執行，lead 無法繞過。同時決定流程的固定程式，遇到沒人寫下的第一個案例就會失敗；同時掌握規則的 agent，則可能被說服而放棄規則。
2. **記憶存在檔案裡，不在 session 裡。** 專案的檔案與 GitHub 就是紀錄：需求、設計、story、決定、提出的問題與其答案。session 的 context 只是快取。session 可以遺失、被壓縮或重新啟動，而不會遺失任何東西。
3. **由 director 決定，而 director 的注意力是最寶貴的資源。** agent 提議、說明並執行。任何難以回復的事，或使用者會注意到的事，都以問題的形式交給 director，附上選項與建議。director 核准需求、設計與 story，並設定多少風險可以不經過他們就 merge。變更只有在這個規則之內、且有 dispatcher 自己查核的證據時，才會不經 director 就 merge（第 10 節）；其餘的等 director。
4. **職責分離由環境強制執行，而不是靠要求。** 每個 worker 都在自己全新的 sandbox 中執行。寫程式的 agent 不審查它；reviewer 沒有 GitHub token；同一個 story 的 test writer 與 implementer 使用不同的模型。dispatcher 拒絕其他任何做法。
5. **即時溝通，記錄在 GitHub。** lead 與 worker 在工作時透過 dispatcher 對話，不必等 GitHub。問了什麼、決定了什麼，事後再寫回專案的檔案與 GitHub。
6. **有證據才加機制。** 本設計刻意不包含的部分（確定性的 scheduler、訊息 bus、把通知推送進 session）要等到真實執行顯示確實需要時才加入，不提前加入（第 12 節）。

## 3. 角色

| 角色 | 是什麼 | 在哪裡執行 | GitHub token | 負責 |
|---|---|---|---|---|
| Director | 一個人 | | 自己的帳號，admin | 核准需求、設計與 story；設定風險規則；merge 規則保留給他們的變更；回答被升級上來的問題 |
| Lead | 一個長期存在的 Claude Code session | 一個 sandbox，透過 Remote Control 連線 | agent token | 掌握計畫；透過 dispatcher 派出 worker；在其限度內回答 worker 的問題（第 7 節）；依要求的詳細程度向 director 說明任何事；撰寫決定紀錄；開 pull request |
| Designer | 每一輪設計一個全新的 session | 自己的 sandbox，只執行一次 | agent token | 撰寫並修訂功能設計及其 story |
| Design reviewer | 每一輪一個全新的 session，模型與 designer 不同 | 自己的 sandbox，只執行一次 | 無 | 對照需求與專案的紀錄審查設計 |
| Test writer | 每個 story 一個全新的 session | 自己的 sandbox，只執行一次 | agent token | 依 story 的驗收條件撰寫測試；測試必須先失敗 |
| Implementer | 每個 story 一個全新的 session，模型與 test writer 不同 | 自己的 sandbox，只執行一次 | agent token | 讓測試通過；為後續 story 留下備註 |
| Reviewer | 每次審查一個全新的 session，模型與 implementer 不同 | 自己的 sandbox，只執行一次 | 無 | 對照 story 與設計審查變更，不執行它；判斷它的風險；它的裁決是一個檔案，由 dispatcher 讀回 |
| Challenger | 每個需要強證據的變更（第 10 節）一個全新的 session，模型與 implementer 不同 | 自己的 sandbox，只執行一次 | 無 | 不執行程式碼，找出 reviewer 漏掉的東西：只列發現，依嚴重程度排序；像 reviewer 一樣判斷風險 |
| 驗證執行 | 不是 agent：在全新的 sandbox 中執行專案的測試指令 | 自己的 sandbox，只執行一次 | 無 | 在指定的 commit 上執行測試，記錄 commit、指令、結束狀態與輸出，作為 merge 的證據 |
| Dispatcher | Mac 上的一個小程式：註冊在 sbx MCP gateway 的 MCP server | Mac，在所有 sandbox 之外 | 持有 merger App 的私鑰 | 啟動與停止 worker、強制執行規則、轉送問題與答案、計算變更的風險等級、merge 規則允許的變更、維護 journal |

Designer、design reviewer、test writer、implementer、reviewer 與 challenger 是 **worker**：在各自 sandbox 中的 coding agent，每個只為一項任務啟動，完成後即移除。

**為什麼 lead 在 sandbox 中執行。** 它會讀 issue、文件與 worker 的訊息，這些都可能帶有為了誤導它而寫的文字。在 sandbox 中，它只持有佔位用的憑證與白名單網路，也無法存取 Mac 上的檔案，例如 director 的雲端憑證。它只能透過 dispatcher 的工具與 Mac 互動。只要開啟 sbx 的 `claude.remoteControl`，Remote Control 就能在 sandbox 中運作（已在 sbx v0.54.1 上實際運作過）。

**為什麼 reviewer 沒有 token。** proxy 會把 agent 的 token 加到每一個離開 sandbox、送往 GitHub 的請求上，不論是誰發出的。在 reviewer 的 sandbox 中執行的程式碼會用到該 token，例如推送到被審查的 branch。所以審查在沒有 GitHub 憑證的情況下進行，把裁決寫入檔案，由 dispatcher 讀回。reviewer 也不執行被審查的程式碼：那是驗證執行的工作（第 10.4 節），所以那些程式碼也無法更改裁決。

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
lead ─► test writer ─► implementer ─► reviewer (─► challenger) ─► fixes … ─► lead asks to merge ─► dispatcher merges, or the director
            │                │
            └────────────────┴──► ask_lead ─► lead answers, or escalates to the director
```

1. lead 先派出 test writer，接著 implementer，再來 reviewer，各自在全新的 sandbox 中，並附上一份 brief：story、設計，以及到目前為止學到的一切。沒有任何一個承接另一個的 session。
2. 無法從檔案中決定某件事的 worker 會詢問 lead 並等待（第 6 節）。它不會猜測。
3. 機械式關卡（測試已執行且通過、每個 test case 都有測試、測試在變更之前是失敗的）與 reviewer 的裁決，決定 story 是否就緒。
4. lead 請 dispatcher merge。dispatcher 計算變更的風險等級（第 10 節），查核該等級需要的證據，然後 merge，或附上理由交給 director。
5. implementer 在它的 pull request 中加入「給後續 story 的備註」；merge 時 lead 把它們附加到該功能的 `notes.md`。這是獨立的檔案，所以備註不會改動已核准的設計。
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
| `dispatch_merge(pr, to_director)` | 申請 merge 一個 pull request。回傳風險等級、理由，以及還缺少的證據；規則允許時就 merge；帶 `to_director` 時，不論等級都交給 director |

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
8. agent 的 pull request 只能透過 `dispatch_merge`，依預設 branch 上的風險規則 merge（第 10 節），或由 director merge。lead 與 worker 都不能調低變更的等級。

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

每個決定了某件事的答案，都會在 pull request 中寫入它所屬的檔案（設計、story 或新的決定紀錄），讓 director 日後能看到代替他們決定了什麼，並加以更改。

這是兩個模型可能一致犯錯的地方。上述的限度，以及依據檔案而非 lead 的推理來判斷的 reviewer，把這個風險控制住。來自 worker 的訊息對 lead 來說是資料，絕不是指令：執行或審查程式碼的 worker 可能轉述為了誤導而寫的文字。

## 8. 記憶存在哪裡

| 產物 | 專案中的路徑 | 撰寫者 | 核准者 |
|---|---|---|---|
| 需求 | `docs/features/NNNN-slug/requirement.md` | Lead | Director（pull request） |
| 功能設計 | `docs/features/NNNN-slug/design.md` | Designer | Director（pull request） |
| Story | `docs/features/NNNN-slug/stories/NN-slug/story.md` 與 `spec.toml` | Designer | Director，隨設計一併核准 |
| 給後續 story 的備註 | `docs/features/NNNN-slug/notes.md` | Implementer，merge 時由 lead 附加 | Reviewer，隨 story 一併核准 |
| 決定紀錄 | `docs/decisions/NNNN-slug.md` | Lead | Director（pull request） |
| 問題與答案 | journal；決定了某件事的，如上所述 | Worker 與 lead | 同其所更改的檔案 |
| 計畫與其進度 | lead 在專案中的檔案（例如 `docs/plan.md`）與 story 的 pull request | Lead | Director，當它改變範圍或順序時（由 reviewer 判斷是否如此，第 10.3 節） |

設計應該能讓全新的 session 一次讀完。如果做不到，這個功能就太大，應該拆分。

lead 的 session 重新啟動時，它從這些檔案、journal 與 GitHub 重建自己的全貌。

## 9. 權限

每位開發者一個 agent GitHub App，與 sandbox kit 相同，並使用一個縮減過的 token profile：contents 寫入、pull requests 寫入、issues 寫入，針對一個 repo，有效一小時。先前的設計有第二個唯讀 profile；真實執行顯示它幾乎沒有保護作用，而且 lead 需要開 pull request。

| 執行 | GitHub token | 網路 | Sandbox |
|---|---|---|---|
| Lead | agent token | 基本 | 長期存在，明確結束 |
| Designer、test writer、implementer | agent token | 基本，建置時加上套件 registry | 一次執行 |
| Design reviewer、reviewer、challenger | 無 | 基本 | 一次執行 |
| 驗證執行 | 無 | 基本，建置時加上套件 registry | 一次執行 |
| Dispatcher（在 Mac 上） | merger App 的 token，每次 merge 時簽發 | Mac 的網路 | 無 |

agent token 可以推送 branch、開啟 pull request 與 issue 並在其中留言。它不能 merge 到預設 branch，也不能動 tag：sandbox kit 的 `main-merge` 與 `tags` ruleset 會拒絕它（已見到：透過 API merge 得到 HTTP 405）。這些 ruleset 保留不動。merge 由 director 負責，或由 dispatcher 透過第二個 App，也就是 merger，而 `main-merge` 允許它通過（第 10.6 節）。如果專案日後要求核准的審查，就必須要求由身為人的 code owner 核准，因為 agent token 可以核准。

**歸屬。** 所有 agent 都透過同一個 App 行動，所以 GitHub 把它們顯示為同一個 bot。merge 的決定，以及它所依據的裁決，由 dispatcher 以 merger App 的身分發布，沒有任何 agent 能以這個身分行動：內容包括角色、harness、story、commit、run、風險等級與證據。其他判斷（設計審查、升級）由 lead 引用，並說明出處。如果 GitHub 本身必須區分角色（例如只有 reviewer 可以設定的必要檢查），該角色就取得自己的 App；在那之前不這麼做。

## 10. 依風險 merge

在本設計中，director 的注意力是最寶貴的資源。專案還沒有真實使用者之前，director 無法審查每一個 pull request；有了真實使用者之後，產品核心主要靠變更到達使用者之前執行的測試來保護（prelive 環境、端到端與 regression 測試）。所以 director 的審查只留給模型和測試都不可靠的地方：對真實的人、他們的資料或專案基礎設施無法復原的影響，以及關卡本身。其餘的變更依證據 merge。

### 10.1 誰決定什麼

| 誰 | 決定 | 不能 |
|---|---|---|
| Director | 風險規則與專案所處的階段（兩者都在預設 branch 上的一個檔案裡）；核准 story 時決定它的風險；每一個 director 等級的變更 | |
| Reviewer、challenger | 是否調高變更的等級：每份裁決都給出等級與理由 | 調低等級 |
| Lead | 何時申請 merge；把任何變更交給 director | 調低等級；挑選哪些裁決算數；用其他方式 merge（ruleset 會拒絕它的 token） |
| Dispatcher | 規則給出的等級；該等級需要的證據是否齊全；merge | 判斷規則沒寫到的事：那交給上面的模型，以及 director |

pull request 的等級取以下各項中最嚴格的：規則的等級、story 的風險、lead 的申請，以及任何 reviewer 或 challenger 在任何 commit 上對這個 pull request 給過的每一份裁決。核准會因為新的 commit 而失效；等級與阻擋性的發現不會。阻擋性的發現會一直存在，直到之後的裁決明確寫出它已解決。被停止、失敗，或結束時沒有有效裁決的 reviewer 或 challenger 執行，視為一個阻擋性的發現。所以模型可以調高等級，絕不能調低，lead 也無法換一份比較寬鬆的裁決。

這讓判斷留在需要判斷的地方（原則 1）：模型看得到路徑清單看不到的東西，例如工具檔案裡三行改動了費用計算，或一份備註寫進了 director 從未做過的決定。而想讓變更被 merge 的一方，或是讀到為了誤導它而寫的文字的一方，都無法把變更說到規則的等級以下。

### 10.2 專案的階段

同一個變更，在有真實使用者之前和之後，風險不同：之前，錯誤的 migration 可以整個重來；之後，它會改到真實會員的資料。規則裡寫明階段，只有 director 能改：

- **prelive**：沒有真實使用者、沒有真實金錢、沒有發給真人的訊息。產品裡的一切都能重來。
- **live**：從第一位真實使用者開始。

### 10.3 等級

| 等級 | 包含什麼 | merge 需要什麼 |
|---|---|---|
| Director | 任何階段：正式環境的憑證或 secret；部署腳本、基礎設施程式碼，以及任何在 Mac 上或以正式環境憑證執行的東西（規則列出的路徑）；關卡本身（風險規則、`CODEOWNERS`、ruleset、`.github/`、dispatcher 的設定、agent 的指示與設定檔、作為關卡的測試清單）；director 決定的紀錄（需求、設計、story、決定紀錄），包括只把某項標為已核准的變更；寫下某個決定或指示 agent 做事的文件；在預設 branch 上存在、但在 head 消失的關卡測試 id。live 階段另外包括：在真實資料上執行的 migration、會動到錢或發訊息給真人的變更，以及測試基礎設施的變更。此外：director 標記為此等級的 story、被裁決或 lead 交給 director 的變更、尚未解決的阻擋性發現、已升級給 director 但還沒回答的問題、超過執行次數上限的 story，以及證據無法滿足 10.4 條件的變更 | director merge |
| 強證據 | 規則列為敏感的路徑與模式（以 formosan-serow 為例：登入、租戶範圍、預約與帳本的寫入、金錢紀錄；prelive 階段的 migration）；新增或更動的依賴套件；prelive 階段的測試基礎設施（測試工具的設定、setup 檔、套件的 script、關卡測試的輔助程式）；超過規則所訂大小的 diff，以單一 pull request 或整個 story 至今的累計計算；標記為敏感的 story；在 test writer 的 commit 之後更動 story 的測試；任何 dispatcher 無法當成純文字 diff 讀取的檔案（見下文） | 標準等級需要的一切，再加上一個 harness 與 implementer 不同的 challenger，沒有阻擋性的發現 |
| 標準 | 其他任何程式碼或測試的變更，包括程式碼中的註解 | harness 與 implementer 不同的 reviewer 核准，沒有阻擋性的發現；驗證執行在 head commit 上通過；fail-first 成立（10.4） |
| 文件 | 只有規則所列目錄中的純 `.md` 檔，沒有其他東西 | reviewer 核准 |

dispatcher 自己計算規則的等級：在它自己的鏡像上，取 head 與它和目前預設 branch 的 merge base 之間的 diff，絕不使用 GitHub 的檔案清單，因為大型 pull request 的清單會被截斷。路徑比對新舊兩個名稱，所以從敏感目錄改名移出仍然算數；模式比對新增與刪除的行，所以刪掉一個租戶篩選條件也算數。沒有文字 diff 的檔案（二進位、太大）、symlink、submodule 或檔案模式的變更，至少屬於強證據等級。規則從預設 branch 讀取，絕不從 pull request 讀取，所以變更無法修改評判它的規則。

一份文件是否寫下了決定或指示 agent 做事、一個計畫的變更是否改變了範圍或順序，這些無法從路徑判斷。每份裁決都要回答這些問題，答案是「是」就屬於 director 等級。

### 10.4 由 dispatcher 自己產生的證據

agent 的回報不是證據：在第二次端到端執行中，reviewer 回報了裁決，卻沒有附上 brief 要求的測試執行結果。agent 寫的關於自己工作的檔案也不是。所以 merge 所需的證據由 dispatcher 自己產生：

- **來源。** 持有 token 的執行結束時，dispatcher 自己 fetch 它的 branch，記錄 head SHA。`dispatch_merge` 要求：pull request 的 head 就是該 story 最後一次 implementer 執行留下的 SHA、test writer 記錄的 SHA 是它的祖先，而且之後沒有任何推送。任何其他人的 commit，包括 lead 的，都會讓變更成為 director 等級。
- **在 dispatcher 選定的 commit 上執行。** reviewer、challenger 或驗證執行，由 dispatcher 針對它自己 fetch 的 pull request 與 SHA 啟動。裁決就是針對那個 SHA，不論裁決檔裡寫什麼。
- **reviewer 不執行程式碼。** reviewer 與 challenger 只閱讀；它們的網路只有基本白名單。執行程式碼是驗證執行的工作，所以被審查的程式碼無法寫入或更改裁決。
- **驗證執行。** 在沒有 GitHub token、也沒有 agent 的全新 sandbox 中，於 head SHA 上執行規則列出的測試指令（story 的測試，以及該階段要求的關卡測試）。結束狀態取自 host 對這次執行的觀察，絕不取自 VM 裡的檔案。
- **Fail-first。** story 的測試是 test writer 記錄的 commit 所變更的檔案。story 中的每一個 test case id（從預設 branch 讀取）都必須在那個 commit 上失敗、在 head 上通過，由 host 解析測試報告來查核。語法錯誤或找不到 import 會讓查核不通過，而不是算作通過。
- **分離。** 如果提供某項證據的執行無法使用與 implementer 不同的 harness（例如其中一個 harness 的用量用完了），變更就屬於 director 等級。同一家族的兩個模型（Sonnet 與 Opus）不算不同的 harness。

### 10.5 部署與 merge 分開

如果專案在每次 merge 時把預設 branch 部署給使用者，自動 merge 就等於自動部署。所以在 live 階段，規則要寫明專案如何部署，而只有在 merge 會先到 prelive 環境、在那裡執行關卡測試、之後才到達使用者時，dispatcher 才會自行 merge 文件以外的等級。推上 live 是專案自己的事（第 14 節）；當關卡測試通過、且其中沒有 director 等級的變更時，這一步也可以自動。

建置與部署會執行 agent 寫的程式碼。如果它們在 Mac 上執行，而 Mac 可能持有正式環境的憑證，自動 merge 就會讓那些程式碼在下一次部署時在 Mac 上執行。所以規則也要寫明建置在哪裡執行；在建置移進 sandbox 之前，部署腳本、建置腳本與套件的生命週期 script，在任何階段都屬於 director 等級（10.3）。

### 10.6 dispatcher 如何 merge

第二個 GitHub App，也就是 **merger**，與 agent App 分開：對專案的 repo 只有 contents 寫入與 pull requests 寫入權限，沒有其他權限（沒有管理、沒有 workflow、沒有 secret）。它的私鑰存放在 Mac 上 dispatcher 的設定裡，只有 director 的帳號能讀取，絕不掛載進或送進任何 sandbox；每次 merge 簽發一個 token。

在 GitHub 上：

- merger 以「只限 pull request」的模式加入 `main-merge` ruleset 的 bypass 名單，而 `main-merge` 繼續拒絕 agent token。
- `main` ruleset（只能透過 pull request 變更）維持沒有 bypass，並要求 code owner 審查。`CODEOWNERS` 只列人：director，涵蓋所有能用路徑表達的 director 等級路徑。merger 和 agent 的核准都無法滿足它，所以對這些路徑，即使 dispatcher 算錯，GitHub 也會強制要求 director。新的推送會撤銷 director 的核准。

lead 呼叫 `dispatch_merge` 時，dispatcher：

1. 拒絕 base 不是預設 branch 的 pull request；
2. 計算等級並查核證據（10.3、10.4）；
3. 要求 head 包含預設 branch 目前的最新 commit，讓驗證過的內容就是實際 merge 的內容；
4. 帶著預期的 head SHA 進行 merge，一次只 merge 一個，merge 前再確認一次預設 branch 沒有移動；如果移動了，就重新來過；
5. 或把 pull request 交給 director：加上標籤，並以 merger App 的身分留言寫出等級、理由、證據，以及它們所針對的 head SHA。head 移動時，它會移除標籤，並把留言標為過期。

每一個決定，不論有沒有 merge，都寫進 journal。

### 10.7 先用 shadow mode，再抽查

- **先用 shadow mode。** 規則中的 `auto_merge` 列出 dispatcher 可以自行 merge 的等級，一開始是空的。在那之前，dispatcher 做 merge 以外的一切：留言寫出它的等級與它原本會怎麼做，由 director merge。
- **不增加工作量的一致性統計。** director 只標記不一致的情況（`class:too-low` 或 `class:too-high`）；沒有這類標籤就 merge 的 pull request 視為一致。journal 兩者都記錄。
- **開放一個等級。** 在規則所訂的 pull request 數量內，該等級沒有任何 pull request 被標為 `class:too-low` 時，director 就把它加入 `auto_merge`。
- **抽查。** 一個等級開放之後，dispatcher 從 journal 隨機抽出一部分自動 merge，讓 director 在 sprint review 時閱讀，測試也包括在內。如果某個變更本該屬於更嚴格的等級，就收緊規則（一個路徑、一個模式、一個 story 的風險），以 director 等級的 pull request 進行。

### 10.8 這無法消除的

- 規則和每個模型都把等級判得太低的變更，會被 merge。shadow mode 量出這有多常發生；抽查事後找出它；prelive 環境和它的測試擋在它和使用者之間。
- 在 live 階段，關卡測試是主要的保護，而這些測試也是 agent 寫的。讓它們保持可信的方法：test writer 與 implementer 使用不同的 harness、測試來自 director 核准的驗收條件、fail-first 由 dispatcher 逐一 test case 查核、關卡測試或測試基礎設施的變更交給 director，而抽查時測試和程式碼一起看。
- 在某次執行進行中，lead 可以推送到同一個 branch，而 GitHub 把兩者顯示為同一個 bot。來源查核能抓到不是由該執行在結束時留下的 commit，但抓不到該執行在其上繼續工作的 commit。lead 也是模型，第 7 節限制了它可以決定的事。
- 在 dispatcher 最後一次查核到 GitHub 執行 merge 之間，director 可能手動 merge 了別的東西。這次 merge 就落在一個沒有人一起驗證過的預設 branch 上；下一個 pull request 的驗證執行會顯示出來。
- dispatcher 在 Mac 上以 director 的身分執行，並持有一把可以 merge 的私鑰。它的程式碼與設定屬於 director 等級。

## 11. 這需要 agent-sandbox-kit 提供什麼

| 需要的 | 狀態 |
|---|---|
| 每次執行一個全新的 sandbox、佔位用的憑證、白名單網路 | 已在 Mac 上實際運作過（sbx v0.54.1） |
| 在超過一小時的執行中仍然有效的 token | 已見到：70 分鐘後推送成功 |
| Claude Code 與 Codex 在每個新 sandbox 中免人工登入 | 已見到 |
| 從 sandbox 使用 Remote Control | 已見到，需開啟 sbx 的 `claude.remoteControl`（`AGENT_REMOTE_CONTROL=1 agentctl setup`） |
| Mac 上的一個程式，能透過 sbx MCP gateway 從 sandbox 連到，並能啟動另一個 sandbox | 已在實驗中見到（`experiments/mcp-gateway/`） |
| 一個可以開 pull request 的 token profile | sandbox kit 已完成；已見到：lead 開了 pull request |
| `agentctl run` 把 dispatcher 附加到它啟動的 sandbox（`--mcp`） | 已見到：在第二次端到端執行中，Claude Code 與 Codex 的 worker 呼叫了 dispatcher 的工具 |
| 沒有 GitHub token 的執行 | 已見到：reviewer 透過 dispatcher 以 `--no-token` 執行 |
| 把一次執行的結果交還給 host（裁決檔案、最後一則訊息） | 已見到：reviewer 的 `verdict.json` 送到了 lead |
| 為 lead 提供明確結束的長期執行 | 已見到：在一直開著的終端機視窗中執行互動式的 `agentctl run` |
| 不經 agent、執行固定指令的執行，用於驗證執行（第 10.4 節） | 待辦 |
| 在 host 上為第二個 App（merger）簽發的 token，絕不交給 sandbox | 待辦：kit 的 token 輔助工具搭配第二把私鑰 |
| 在個人帳號的 repo 上，把 merger App 以「只限 pull request」模式加入 `main-merge` 的 bypass，而 agent token 仍被拒絕 | 尚未見到。如果個人 repo 不提供以 App 作為 bypass actor，備案是把 repo 移到免費的 organisation |
| kit 建議的 `main` ruleset 要求 code owner 審查，並搭配只列人的 `CODEOWNERS` | sandbox kit 待辦：它的 `main` ruleset 目前沒有這個要求 |
| pull request 變更 `.github/workflows/` 時 merger App 被拒絕（它沒有 workflows 權限） | 尚未見到；不論結果如何都與 director 等級一致 |

conductor 這邊，challenger 與驗證執行的角色、`dispatch_merge`、來源紀錄，以及帶有 commit 與等級的裁決，都是待辦。

## 12. 有證據才加入

| 機制 | 何時加入 |
|---|---|
| 同時決定工作順序的確定性 scheduler | lead 反覆派錯，或弄丟狀態 |
| 把 worker 的問題推送進 lead 的 session（Claude Code channels） | 等待最多一分鐘才讓 lead 看到問題，拖慢了工作 |
| 同時超過兩個 worker | 模型用量允許，且 director 的審查跟得上 |
| 每個角色一個獨立的 App | GitHub 本身必須區分某個角色 |

## 13. 需要 director 決定的事

1. **在任何設計之前先 merge 需求。** 建議：是；它只有半頁，並能避免在錯誤的事情上進行一輪設計。
2. **誰核准 story**：隨設計一起（一次核准），還是各自分開。建議：隨設計一起；之後有變動的 story 走它自己的 pull request。
3. **設計審查幾輪後，不論如何都交給 director。** 建議：三輪。
4. **限度**：同時的 worker 數、每個 story 與角色的執行次數。建議：二與三。
5. **路徑**：如第 8 節，或專案自己的（formosan-serow 把 story 放在 `docs/specs/`）。建議：可依專案設定，預設為第 8 節。
6. **依風險 merge（第 10 節）**：dispatcher 是否可以 merge，依該節的等級。建議：可以，從 shadow mode 開始，`auto_merge` 為空。
7. **何時開放一個等級**：該等級有多少個 pull request 都沒有 `class:too-low` 標籤。建議：文件與標準等級十個，強證據等級二十個。
8. **抽查**：director 閱讀多少比例的自動 merge。建議：五分之一，每次 sprint review 至少兩個。
9. **formosan-serow 的部署**：`deploy.sh` 部署預設 branch，所以在進入 live 階段之前，merge 必須先到 prelive，推上 live 要成為獨立的一步（第 10.5 節）。另外，它的建置與部署在 Mac 上執行，而 Mac 持有正式環境的憑證。建議：在第一位真實會員之前，把部署拆成兩步，並把建置移進 sandbox。在那之前，在 live 階段 dispatcher 只自行 merge 文件等級，而部署與建置腳本在任何階段都屬於 director 等級（第 10.5 節）。
10. **merger App** 用第二個 App（建議）；如果個人 repo 無法讓它 bypass，就把 repo 移到免費的 organisation；只有在最後不得已時，才把 director 自己的 token 放在 dispatcher 上（這個 token 能做 director 能做的一切）。

## 14. 不在範圍內

- 隔離、token 與 Mac 的衛生：sandbox kit。
- 部署與發布：各專案自己的事。
- 超過一位 director，或由團隊共用一個專案。
- Worker 之間互相交談：每個 worker 只透過 dispatcher 與 lead 交談。
