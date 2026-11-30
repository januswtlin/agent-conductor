# agent-conductor 的設計

*English: [design.md](design.md)。兩份內容不一致時以英文版為準。*

狀態：已由 director 核准；透過 pull request 修改，每一個都在 director merge 時核准（第 8 節）。第 12 節記錄 director 已做的決定。第 10 節說明哪些部分已在真實的 Mac 上實際運作過。

## 1. 這是什麼

一套工作方式與配套的小工具，讓 AI coding agent 把一個人的 roadmap 變成經過審查、已 merge 的軟體。它建立在 [agent-sandbox-kit](https://github.com/januswtlin/agent-sandbox-kit) 之上；agent-sandbox-kit 讓每個 agent 在 Mac 上的 Docker Sandboxes VM 中執行，使用範圍狹窄、短效的 GitHub 身分與佔位用的憑證。本 repo 決定誰做什麼、agent 之間如何溝通，以及結果與理由存放在哪裡。它不決定如何隔離 agent；那是 sandbox kit 的工作。

第一個使用它的專案是一個人（director）的產品，幾乎所有工作都由 agent 完成。本設計假設只有一位 director，同時進行的 story 數量很少（兩個，受限於模型用量，而非協調），不打算服務團隊。

## 2. 原則

1. **需要判斷的地方用判斷，涉及安全的地方用機制。** 決定下一步做什麼、讀懂失敗並選擇如何復原、回答 worker 的問題，都需要判斷：由 agent（lead）處理。啟動 sandbox、它取得哪些憑證與網路、哪個模型可以寫哪個部分、可以同時執行幾個，這些是安全規則：由一個小程式（dispatcher）強制執行，lead 無法繞過。同時決定流程的固定程式，遇到沒人寫下的第一個案例就會失敗；同時掌握規則的 agent，則可能被說服而放棄規則。
2. **記憶存在檔案裡，不在 session 裡。** 專案的檔案與 GitHub 就是紀錄：roadmap、sprint、story、設計與決定、提出的問題與其答案。每一項事實只存在一個檔案裡。session 的 context 只是快取。session 可以遺失、被壓縮或重新啟動，而不會遺失任何東西。
3. **重要的事由 director 決定，也只有重要的事。** agent 提議、說明並執行。使用者會注意到、且回復成本超過約一天的事，high-risk story 的驗收條件，以及紀錄之間互相矛盾的事，以問題的形式交給 director，附上選項與建議；其餘由 lead 決定，並寫下它決定了什麼（第 7 節）。沒有多少價值的核准，耗費的是 director 的注意力，而那是整個系統中最稀缺的東西。預設 branch 不是正式環境：story 的審查與測試通過後，由 lead merge，而每一次 merge 都能 revert。什麼會到達正式環境，由 director 決定（第 9 節）。
4. **職責分離由環境強制執行，而不是靠要求。** 每個 worker 都在自己全新的 sandbox 中執行。寫程式的 agent 不審查它；reviewer 沒有 GitHub token；同一個 story 的 test writer 與 implementer 使用不同的模型。dispatcher 拒絕其他任何做法。
5. **即時溝通，記錄在 GitHub。** lead 與 worker 在工作時透過 dispatcher 對話，不必等 GitHub。問了什麼、決定了什麼，事後再寫回專案的檔案與 GitHub。
6. **有證據才加機制。** 本設計刻意不包含的部分（確定性的 scheduler、訊息 bus、把通知推送進 session）要等到真實執行顯示確實需要時才加入，不提前加入（第 11 節）。

## 3. 角色

| 角色 | 是什麼 | 在哪裡執行 | GitHub token | 負責 |
|---|---|---|---|---|
| Director | 一個人 | | 自己的帳號，admin | 排定 roadmap 的順序；挑選每個 sprint 並確認它的「完成條件」；確認 sprint 的風險清單；核准 high-risk story 的驗收條件；部署到正式環境；回答被升級上來的問題 |
| Lead | 一個長期存在的 Claude Code session | 一個 sandbox，透過 Remote Control 連線 | agent token | 維護 roadmap 與 sprint；把功能拆成 story；透過 dispatcher 派出 worker；在其限度內回答 worker 的問題（第 7 節）；依要求的詳細程度向 director 說明任何事；撰寫決定紀錄；開啟並 merge pull request |
| Designer | 當拆分功能需要先讀程式碼時，一個全新的 session | 自己的 sandbox，只執行一次 | agent token | 把功能拆成 story，並在第 4.1 節要求時撰寫它的設計 |
| Design reviewer | 預設不使用（第 12 節）；使用時，是一個全新的 session，模型與 designer 不同 | 自己的 sandbox，只執行一次 | 無 | 對照 roadmap 的那一行與專案的紀錄審查功能的設計 |
| Test writer | 每個 story 一個全新的 session | 自己的 sandbox，只執行一次 | agent token | 依 story 的驗收條件撰寫測試；測試必須先失敗 |
| Implementer | 每個 story 一個全新的 session，模型與 test writer 不同 | 自己的 sandbox，只執行一次 | agent token | 讓測試通過；為後續 story 留下備註 |
| Reviewer | 每次審查一個全新的 session，模型與 implementer 不同 | 自己的 sandbox，只執行一次 | 無 | 對照 story 與設計審查變更；它的裁決是一個檔案，由 dispatcher 發布 |
| Dispatcher | Mac 上的一個小程式：註冊在 sbx MCP gateway 的 MCP server | Mac，在所有 sandbox 之外 | 使用 kit 的輔助工具發布裁決 | 啟動與停止 worker、強制執行規則、轉送問題與答案、維護 journal |

Designer、design reviewer、test writer、implementer 與 reviewer 是 **worker**：在各自 sandbox 中的 coding agent，每個只為一項任務啟動，完成後即移除。

**為什麼 lead 在 sandbox 中執行。** 它會讀 issue、文件與 worker 的訊息，這些都可能帶有為了誤導它而寫的文字。在 sandbox 中，它只持有佔位用的憑證與白名單網路，也無法存取 Mac 上的檔案，例如 director 的雲端憑證。它只能透過 dispatcher 的工具與 Mac 互動。只要開啟 sbx 的 `claude.remoteControl`，Remote Control 就能在 sandbox 中運作（已在 sbx v0.54.1 上實際運作過）。

**為什麼 reviewer 沒有 token。** proxy 會把 agent 的 token 加到每一個離開 sandbox、送往 GitHub 的請求上，不論是誰發出的。如果 reviewer 執行被審查的程式碼，那些程式碼就能使用該 token，例如推送到被審查的 branch。所以審查在沒有 GitHub 憑證的情況下進行，把裁決寫入檔案，再由 dispatcher 發布。

## 4. 規劃與兩個工作流程

### 4.1 規劃與拆分：從 roadmap 到 story

```
director ─orders─► roadmap.md ─► sprint N.md ("done when") ─► lead cuts each feature into stories
                                         │                         │
                                         │      risk list ─► director confirms
                                         │                         │
                                         │      high-risk acceptance ─► director approves
                                         ▼                         ▼
                              daily status, review ◄──────── delivery (4.2), per story
```

**規劃。** lead 把計畫存在兩種檔案與一個 story 資料夾中。每一項事實只存在其中一處：功能是什麼（roadmap）、一個 sprint 要交付什麼、進行到哪裡（它的 sprint 檔案）、一個 story 要求什麼、如何測試（它的 story 檔案）。

- `docs/roadmap.md`，順序由 director 排定。一個**功能**就是其中的一行：它服務誰、帶給他們什麼、director 的原話，以及它來自哪些 issue。分為幾節：**Now**（目前 sprint 的功能）、**Next**（接下來幾個 sprint，每個功能一行，尚未拆成 story）、**Later**，以及 **Done**（每個 sprint 一行，連到它的 review）。這個檔案的 git 歷史就是它的變更紀錄。
- `docs/sprints/N.md`：一個 sprint。包含它的「完成條件」（done when）；一份**總覽**（overview），依交付順序每個 story 一列：連到 story 檔案的連結、作為那一句描述的 story 標題、它的風險與狀態；等待 director 的事與 lead 的下一步；每日狀態；以及結束時的 review。一次只進行一個 sprint。當 director 看到它的「完成條件」實際運作時，sprint 結束；director 接著挑選下一個。每個未完成的 story 要嘛完成、要嘛放棄、要嘛移到下一個 sprint 的總覽、要嘛移回 roadmap，並用一行說明原因；它的 story 檔案留在原處。
- `docs/stories/NNNN-NN-slug.md`：一個 story，以其功能的編號、它自己的編號與一個短名稱命名，整個專案放在同一個扁平的資料夾中。不論它在哪個 sprint，名稱都不變。

只有 lead 會修改 sprint 檔案。它在寫每日狀態時，於同一個 pull request 中更新總覽的狀態；正在進行的事每一次改變時，更新等待 director 的事與它的下一步，所以遺失一個 session 不會遺失任何東西。story 的 pull request 絕不修改 sprint 檔案：兩個 pull request 修改同一張表格中相鄰的列會產生衝突，而更新 pull request 會讓它的核准失效（sandbox kit 的 `main` ruleset），等於多一輪審查。所以總覽中的狀態可能落後一天；GitHub 上該 story 的 pull request 才是即時的。

GitHub issue 只承載人的輸入：使用者的回報與問題，以及與團隊以外的人的對話。團隊不為自己的工作開 issue。先前以 issue 寫下的工作，移到上述檔案中，並附上連結關閉該 issue。使用者的回報會一直開著，直到修正被看到確實運作，並由回報者或 director 關閉。

服務營運者或供應者、而非使用者的功能，只有在少了它 sprint 的實際使用就會出錯時，才進入 sprint。

**拆分。** 當一個功能的 sprint 開始時，lead 把它拆成 story，每個一個檔案；或在必須先讀程式碼時，派出一個 designer 來做。story 檔案說明它服務誰、它的驗收條件（WHEN ... THEN ...，盡可能每條一個測試）、它的 test case、不在範圍內的事、它相依的 story，以及（high-risk story 才有）director 核准其驗收條件的日期，寫在它所核准的驗收條件旁；之後由 implementer 加上給後續 story 的備註，修訂它的人在變更一節中加上一行。它的標題就是總覽中它那一行，一字不差。風險不寫在其中：lead 在 sprint 的總覽中提議風險。沒有需求文件、沒有設計審查，拆分也不需要 director 核准，high-risk story 除外（見下）。拆分由 lead 自行 merge。

只有當一個功能的 high-risk story 共用某個不變量或資料形狀時，該功能才有設計，即 `docs/designs/NNNN-slug.md`：一頁，寫明那個不變量或形狀，每個 story 的 reviewer 都對照它檢查。其他功能沒有設計；它們的 story 就是設計。

*為什麼每個 story 是一個扁平的檔案。* 先前的結構把每個 story 放在其功能底下的資料夾中，分成 `story.md` 與給機器讀的 `spec.toml`，正在進行的事則另外放在 `docs/plan.md`。沒有任何程式讀 `spec.toml`；它重複了驗收條件、test case 與風險，而 director 在這些資料夾之間找不到資訊。現在 sprint 檔案就是總覽，每個 story 是一個檔案，寫入時就是完整的：移到下一個 sprint 的 story 保留它的檔案，而每個 story 的 pull request 只修改那個檔案。

**風險。** 在 sprint 開始時，以及每次新增 story 時，lead 在 sprint 的總覽中提議每個 story 的風險，由 director 確認或修改。風險有兩種，其餘每個 story 都由 lead 決定：

| 風險 | 涵蓋什麼 | 增加什麼 |
|---|---|---|
| High | 效果無法完全撤回（把其他人也算進去）：記錄了金錢、改變了餘額或權益、發送訊息給真實的人、資料顯示給錯誤的人或租戶、資料被刪除、正式環境的憑證 | 在撰寫測試之前，director 閱讀並核准該 story 的驗收條件。它的 reviewer 使用該家族最頂級的模型 |
| Sensitive | 登入、租戶範圍、帳本與預約的寫入、migration、金錢紀錄、基礎設施 | 它的 reviewer 使用該家族最頂級的模型；不需要 director 核准 |

dispatcher 不挑選模型：每個 harness 使用它所設定的模型，而 director 把它設為該家族最頂級的模型。為其他角色選用較便宜的模型，等用量需要時才加入（第 11 節）。

難以回復的架構選擇（API 邊界、程式語言、UI 做法、登入模型、資料存取、repo 的結構），不論 story 的風險為何，都要在寫程式之前交給 director。

*為什麼這取代了每個功能一份需求與一次設計審查。* 在一個照舊流程跑了一天的專案中，七個小型、使用者看得到的修正向 director 要了十四次核准（每個一份需求、一份設計）與大約三十個回答，而設計審查發現的問題，幾乎都是每個 story 的審查與「測試先行」規則本來就會抓到的。現在核准只放在錯誤無法撤回的地方。

### 4.2 Delivery：從 story 到 merge 的程式碼

對每個 story，依 sprint 總覽的順序：

```
lead ─► test writer ─► implementer ─► reviewer ─► fixes … ─► lead merges ─► director deploys
            │                │
            └────────────────┴──► ask_lead ─► lead answers, or escalates to the director
```

1. lead 先派出 test writer，接著 implementer，再來 reviewer，各自在全新的 sandbox 中，並附上一份 brief：story 檔案、功能的設計（如果有的話），以及到目前為止學到的一切。測試依 story 分組，以其驗收條件的 id 命名，寫成白話的英文句子。修正 bug 從一個在預設 branch 上會失敗的測試開始。沒有任何一個承接另一個的 session。
2. 無法從檔案中決定某件事的 worker 會詢問 lead 並等待（第 6 節）。它不會猜測。
3. 機械式關卡（測試已執行且通過、每個 test case 都有測試、測試在變更之前是失敗的）與 reviewer 的裁決，決定 story 是否就緒。
4. 當 reviewer 核准了 head commit、測試在其上通過，而且沒有已升級給 director 仍未回答的問題時，由 lead merge。director 保留給自己的變更（第 7 節）則交給 director。預設 branch 何時進入正式環境，由 director 決定。
5. implementer 在它自己的 pull request 中，把「給後續 story 的備註」寫進 story 檔案，所以 story 在 merge 時就是完整的（第 8 節）。
6. 如果實作顯示 story 或其功能的設計是錯的，該 story 就停止，並在它自己的 pull request 中修訂；high-risk 的驗收條件則回到 director。story 絕不會悄悄偏離它所寫的內容。
7. 審查發現超出 story 驗收條件的工作，成為一個獨立的 story，而不是再多一輪審查。

**當某個 harness 用量用完時。** lead 告訴 director，由 director 決定是否重設。如果無法重設，director 以 `--harnesses claude`（或 `--harnesses codex`）重新啟動 dispatcher。只有一個 harness 時，分離規則無法適用，dispatcher 會把它關閉（第 5 節規則 3）；這時每個角色都在該 harness 上、以其最頂級的模型執行，而每個 pull request 都要註明這一點。工作不會因為一個 harness 的額度而停擺好幾天。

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
3. 對同一個 story，test writer 與 implementer 在不同的 harness 上執行，而 reviewer 在與 implementer 不同的 harness 上執行，前提是兩個 harness 都可用。以單一 harness 啟動時（`--harnesses claude`），dispatcher 不套用這條規則：這是另一個 harness 用量用完時 director 的備案（第 4.2 節）。
4. 同時最多執行 N 個 worker（預設 2），每個 story 與角色最多 M 次執行（預設 3）；超過就拒絕並回報「需要 director」。
5. worker 只能提問、回報與讀取自己的訊息：它不能啟動、停止或接觸其他 worker。
6. 每個 sandbox 取得一次性的通行憑證，把它的呼叫綁定到它的 run。
7. 每一次呼叫、問題與答案都附加到 Mac 上的 journal，lead 可以讀取但不能更改。

**worker 從哪個 repo 開始。** sandbox kit 以 Mac 上的一個 repo 建立 worker 的 sandbox：sandbox 在 `/run/sandbox/source` 唯讀地看到它，並在它的一份 clone 上工作；這份 clone 從該 repo 的 HEAD 開始，並取得它的 remote，本地路徑的 remote 除外。dispatcher 不交出 director 的 clone。它可能落後 GitHub 或停在別的 branch，它的 `origin` 可能是在 sandbox 中無法使用的 SSH URL，而 sandbox 也會看到它被忽略的檔案。dispatcher 改為在每次執行時，先 fetch 它為了查找 story 而維護的 GitHub origin bare mirror，再從中做出一個 repo：

- 一份本地 clone，其 object 以 hardlink 指向 mirror，所以不論 repo 多大，都只花很少的時間與磁碟空間；
- 位於 GitHub 上的預設 branch，並帶有每個 pull request 的 head，即 `refs/pull/N/head`；
- `origin` 設為該 repo 的 https URL，所以持有 token 的 worker 以 https fetch 與 push；
- 執行結束時移除。

沒有 token 的 worker（例如 reviewer）從 `/run/sandbox/source` fetch 它要審查的 pull request，不經過網路。dispatcher 的前言告訴每個 worker 它從哪個 commit 開始，以及如何 fetch pull request 的 head。執行之間只保留 mirror：每次執行一個 repo，所以任何啟動都不必等待、也不會更動另一個執行的 sandbox 所依據的 repo。

**lead 如何處理事件**：所有不屬於規則的事。啟動失敗、測試紅燈、一個問題、worker 沒有動靜：dispatcher 把它回報為事件，由 lead 決定是重試、更改 brief、拆分 story，還是詢問 director。流程中沒有任何寫死的部分，所以不會因為程式沒預見的案例而停滯。

## 6. 溝通

| 之間 | 管道 | 紀錄 |
|---|---|---|
| Director 與 lead | Remote Control，可從任何裝置 | 決定寫入檔案與 pull request |
| Lead 與 worker | dispatcher 的工具，即時 | journal；決定了某件事的答案會成為決定紀錄，或在 pull request 中成為對設計或 story 的修改 |
| Dispatcher 與 director | 當 dispatcher 拒絕某件事或某次執行需要 director 時發出通知 | journal |
| 所有人與專案 | GitHub：pull request 與檔案；issue 只用於人的輸入（第 4.1 節） | GitHub 是紀錄，不是管道 |

lead 以迴圈運作：派出、等待下一個事件（最多約一分鐘）、處理、重複。因為等待時間很短，director 的訊息約一分鐘內就會到達 lead。

## 7. 問題，以及誰可以回答

| Lead 自行決定，並說明它寫在哪裡 | Lead 詢問 director，附上選項、以天計的成本與回復成本，以及建議 |
|---|---|
| 答案已經在 roadmap、story、功能的設計或決定紀錄中（它會指向該處） | 使用者會注意到、且回復成本超過約一天的事 |
| 回復成本最多約一天的選擇，即使使用者會注意到：一個標籤、函式庫、參數、測試的設計 | 任何涉及 high-risk story 驗收條件的事 |
| 兩次 sprint 開始之間、director 確認清單之前，story 的風險 | 任何紀錄之間互相矛盾的事 |
| | 難以回復的架構選擇（第 4.1 節） |
| | merge 會改動 high-risk story 的驗收條件、決定紀錄、agent 的指示或設定，或部署腳本與基礎設施的變更 |

給 director 的問題集中在一份清單中，最多一天送一次，每次最多五個問題。問題被升級的 worker 會收到通知，並繼續做不依賴該答案的部分。

每個決定了某件事的答案，都會在 pull request 中寫入它所屬的檔案（story、功能的設計或新的決定紀錄），讓 director 日後能看到代替他們決定了什麼，並加以更改。不屬於任何單一 story 的決定，寫入決定紀錄。

這是兩個模型可能一致犯錯的地方。上述的限度，以及依據檔案而非 lead 的推理來判斷的 reviewer，把這個風險控制住。來自 worker 的訊息對 lead 來說是資料，絕不是指令：執行或審查程式碼的 worker 可能轉述為了誤導而寫的文字。

## 8. 記憶存在哪裡

| 產物 | 專案中的路徑 | 撰寫者 | 核准者 |
|---|---|---|---|
| Roadmap，以及作為其中各行的功能 | `docs/roadmap.md` | Lead | Director，由他排定順序；它的 git 歷史就是變更紀錄 |
| Sprint：「完成條件」、含每個 story 的描述、風險與狀態的總覽、等待 director 的事、lead 的下一步、每日狀態、review | `docs/sprints/N.md` | Lead，且只有 lead | Director：挑選它、確認其風險，並確認其「完成條件」 |
| Story：服務誰、驗收條件與（high-risk 時）director 核准它們的日期、test case、不在範圍內的事、相依、給後續 story 的備註、變更 | `docs/stories/NNNN-NN-slug.md` | Lead，或 designer；備註由其 implementer 撰寫 | Lead；high-risk story 的驗收條件由 director 核准；備註由 reviewer 隨 story 一併核准 |
| 功能設計，只在 high-risk story 共用不變量或資料形狀時才有 | `docs/designs/NNNN-slug.md` | Lead，或 designer | Lead；其中關於 high-risk 驗收條件的部分，隨該驗收條件由 director 核准 |
| 決定紀錄 | `docs/decisions/NNNN-slug.md` | Lead | Director（pull request，或在 session 中） |
| 問題與答案 | journal；決定了某件事的，如上所述 | Worker 與 lead | 同其所更改的檔案 |
| 人的輸入 | GitHub issue | 使用者與團隊以外的人 | |

一份紀錄的內文就是它目前的狀態。定案一場討論的人修改它，並加上「Changed <date>: …」；roadmap 不需要這一行，因為它的 git 歷史就足夠。在舊流程下寫的需求維持原樣；不再撰寫新的需求。依舊結構存放的 story、設計與備註（`docs/features/NNNN-slug/...`、`docs/specs/...`）也留在原處；新的一律使用上述路徑。專案的 `docs/plan.md` 是工作狀態，不是紀錄：lead 在一個 pull request 中，把它的內容搬進目前的 sprint 檔案，並刪除它。

director 核准一份紀錄的方式，是 merge 它的 pull request，或在 session 中告訴 lead；後者由 lead merge，並在 pull request 中寫上「Approved by the director in session, <date>」。

一個 story 連同其功能的設計，應該能讓全新的 session 一次讀完。如果做不到，這個功能就太大，應該拆分。

lead 的 session 重新啟動時，它從這些檔案（先讀目前的 sprint 檔案）、journal 與 GitHub 重建自己的全貌。

## 9. 權限

每位開發者一個 agent GitHub App，與 sandbox kit 相同，並使用一個縮減過的 token profile：contents 寫入、pull requests 寫入、issues 寫入，針對一個 repo，有效一小時。先前的設計有第二個唯讀 profile；真實執行顯示它幾乎沒有保護作用，而且 lead 需要開 pull request。

| 執行 | GitHub token | 網路 | Sandbox |
|---|---|---|---|
| Lead | agent token | 基本 | 長期存在，明確結束 |
| Designer | agent token | 基本 | 一次執行 |
| Test writer、implementer | agent token | 基本，加上套件 registry | 一次執行 |
| Design reviewer | 無 | 基本 | 一次執行 |
| Reviewer | 無 | 基本，加上套件 registry | 一次執行 |

**套件 registry。** 會建置與執行測試的角色（預設為 test writer、implementer 與 reviewer）取得 sandbox kit 的 `agentctl run --build-network`；它只為該 sandbox 開放 kit 的 `sandbox/allowlist-build.txt` 中的 host：npm、PyPI、Go module proxy 與其 checksum 資料庫，以及 crates.io。Designer 與 design reviewer 只讀寫文件，維持基本網路。這由 dispatcher 依角色決定，而不是由 lead 決定：網路是安全規則（原則 1）。專案以 dispatcher 的 `--build-network-roles` 選項改變哪些角色取得它（`none` 對所有角色關閉），並在 kit 的清單中刪去自己用不到的 registry。這個選項只給網路存取：它不安裝任何工具鏈。harness 的 sandbox image 裡沒有的 runtime（例如 Node），由 worker 依 lead 的 brief，從每個 sandbox 本來就連得到的 apt repo 安裝。dispatcher 的前言告訴每個要執行測試的角色，在安裝套件之前先執行 `sudo apt-get update`：Codex 的 sandbox 少了這一步就無法安裝任何套件。每個 sandbox 都是全新的，所以每個要執行測試的角色的 brief 都要寫明要安裝什麼，而不只是 test writer 的（第 10 節）。這不會讓 sandbox 多連到任何 host。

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
| worker 的 sandbox 中有專案需要的工具鏈（例如 Node） | 不在 image 裡；由專案在 brief 中安裝。已見到：在 sandbox 中執行 `sudo apt-get install -y nodejs-24` 裝好了 Node v24，來源是每個 sandbox 都連得到的 Docker Hardened Images apt repo。在 Codex 的 sandbox 中，`sudo apt-get install -y nodejs-24 npm-12` 在執行 `sudo apt-get update` 之前會失敗（issue #10）。內含工具鏈的 template（`agentctl run --template`）已在 kit 中，並已在 Mac 上以 Claude Code 看過；dispatcher 還沒有傳入 template |
| worker 的 sandbox 以 dispatcher 維護的 repo 建立，而非 director 的 clone | 尚未見到。Docker 的文件說 sandbox 的 clone 會取得該 repo 的 remote，本地路徑的除外；它取得哪些 ref、大型 repo 要花多久，尚不清楚 |
| 在 kit 建議的 ruleset 中，`main-merge` 改為選用 | 已在 kit 中（`agentctl rulesets --main-merge`） |

## 11. 有證據才加入

| 機制 | 何時加入 |
|---|---|
| 同時決定工作順序的確定性 scheduler | lead 反覆派錯，或弄丟狀態 |
| 把 worker 的問題推送進 lead 的 session（Claude Code channels） | 等待最多一分鐘才讓 lead 看到問題，拖慢了工作 |
| 同時超過兩個 worker | 模型用量允許，且 director 的審查跟得上 |
| 每個角色一個獨立的 App | GitHub 本身必須區分某個角色 |
| 為 high-risk 與 sensitive 審查以外的角色選用較便宜的模型 | 模型用量在 sprint 的 story 完成之前就用完 |
| 設計審查輪次，或拆分之前先寫需求 | merge 之後的審查一再在同一功能的 story 中發現相同的共同錯誤，而那是在寫測試之前讀一頁設計就能抓到的 |

## 12. 需要 director 決定的事

director 已於 2026-11-29 決定：

1. **在任何設計之前先 merge 需求：否。** 一個功能就是 roadmap 上的一行，用 director 的原話；lead 在它的 sprint 開始時把它拆成 story（第 4.1 節）。
2. **誰核准 story：lead，但 high-risk story 的驗收條件除外**，由 director 在撰寫測試之前核准。director 確認每個 sprint 的風險清單。
3. **設計審查輪次：預設沒有。** 每個 story 的審查與「測試先行」規則，能抓到設計審查抓到的問題。設計審查有證據才加入（第 11 節）。
4. **限度：同時兩個 worker，每個 story 與角色三次執行**，維持不變。
5. **路徑：每個專案可以自行設定**，預設為第 8 節。dispatcher 以 `docs/stories/<id>.md` 尋找 story，以 `docs/designs/<id>.md` 或 roadmap 中列出的功能（`**<id>**`）尋找功能；較早開始的專案，也在 `docs/features/` 與 `docs/specs/` 下尋找。等有專案需要時，才加入設定其他路徑的選項。
6. **由 lead merge**（第 4.2 節），不套用 `main-merge`，在第 9 節的兩個條件下。
7. **還沒有 story 的功能：只要預設 branch 上的 roadmap 列出它，就可以派 designer。** Changed 2026-11-30：功能不再有資料夾（第 4.1 節），所以 dispatcher 接受 roadmap 中列出的功能，不再要求 lead 先 merge 它第一個 story 的骨架。

## 13. 不在範圍內

- 隔離、token 與 Mac 的衛生：sandbox kit。
- 部署與發布：各專案自己的事。
- 超過一位 director，或由團隊共用一個專案。
- Worker 之間互相交談：每個 worker 只透過 dispatcher 與 lead 交談。
