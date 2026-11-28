# agent-conductor 的設計

*English: [design.md](design.md)。兩份內容不一致時以英文版為準。*

狀態：提案中，待 director 核准。此處所述皆尚未建置。第 11 節列出所需的決定。

## 1. 這是什麼

一種工作方式，之後再加上配套工具：由 AI coding agent 把一個人的需求轉成經過審查並 merge 的軟體。它建立在
[agent-sandbox-kit](https://github.com/januswtlin/agent-sandbox-kit) 之上，該 kit 讓每個 agent 在 Mac 上的
sandbox 內執行，並使用範圍狹窄、短效的 GitHub 身分。本 repository 決定誰做什麼、依什麼順序，以及成果與理由存放在哪裡。
它不決定如何隔離 agent，那是 sandbox kit 的工作。

第一個使用它的專案是一個人（director）的產品，幾乎所有工作都由 agent 完成。本設計假設只有一位 director，不打算服務團隊。

## 2. 原則

1. **Agent 可以是機率性的；管理它們的機制必須是確定性的。** 派發工作、把 story 從一個狀態推進到下一個、判斷檢查是否通過、
   發送通知，都由程式完成，而不是由遵循 prompt 的 agent 完成。
2. **記憶存在檔案裡，不存在 session 裡。** 專案的檔案與 GitHub 才是紀錄：設計、story、決定、釐清。
   session 的 context 只是加速用的快取。session 隨時可以遺失、被壓縮或重新啟動，而不會有任何東西因此遺失。
3. **由 director 決定。** Agent 負責提案、說明與執行。凡是難以回復的事，或使用者會注意到的事，都以附有選項與建議的問題交給 director。
   除第 6 節的限度之外，沒有任何 agent 可以代 director 回答另一個 agent 的問題。
4. **職責分離由環境強制執行，而不是靠要求。** 寫程式的 agent 不審查該程式，審查者也不能修改它：兩者在不同的 sandbox 中執行，權限不同。
5. **探索與交付是不同的工作。** 釐清要做什麼是互動且反覆的；建造已經同意的東西則是照程序進行。
   兩者使用不同的 workflow（第 4 節）與不同種類的 session。

## 3. 角色

| 角色 | 它是什麼 | 存續期間 | GitHub token（sandbox kit profile） | 負責 |
|---|---|---|---|---|
| Director（負責人） | 一個人 | | 其本人的帳號 | 做決定；核准設計與 merge |
| Tech lead and PM（技術主管兼專案管理） | 一個 Claude Code session | 長期存在的 sandbox，可恢復，以 Remote Control 連線 | Write：可以 push branch 與開 pull request，不能 merge | 掌握進度；依 director 要求的詳細程度向其說明任何事項；在其限度內回答問題（第 6 節）；起草設計的審查摘要與 decision record；其餘上報 |
| Designer（設計者） | 每一輪設計一個全新的 session | 執行一次 | Write | 撰寫並修訂功能設計 |
| Design reviewer（設計審查者） | 每一輪一個全新的 session，盡可能使用不同的模型 | 執行一次，無 token | 無 | 對照需求與專案紀錄審查設計；審查結果由 sandbox 之外發布 |
| Test writer（測試撰寫者） | 每個 story 一個全新的 session | 執行一次 | Write | 依 story 的驗收條件撰寫測試；測試必須先失敗 |
| Implementer（實作者） | 每個 story 一個全新的 session，盡可能使用與 test writer 不同的模型 | 執行一次 | Write | 讓測試通過；為後續的 story 留下備註 |
| Reviewer（審查者） | 每次審查一個全新的 session，盡可能使用與 implementer 不同的模型 | 執行一次，無 token | 無 | 對照 story 與設計審查變更；其結論由 sandbox 之外發布 |
| Conductor（調度程式） | director 的 Mac 上的一支程式 | 一個 process | 它自己的 GitHub App | 派發執行、開 pull request、追蹤狀態、上報、發送通知 |

沒有獨立的 product owner，也沒有負責設計的 lead：由 designer 做設計，tech lead and PM 是 director 在提問與說明上的對口。

**為什麼 reviewer 沒有 token。** sandbox kit 的 proxy 會在每一個離開 sandbox 前往 GitHub 的請求上加上該 agent 的 token，不論是誰發出的請求。
若 reviewer 執行被審查的程式碼，該程式碼就能使用這個 token，例如核准它自己的 pull request。因此審查在沒有任何 GitHub 憑證的情況下進行，
把結論寫入檔案，再由主機上的程式發布（第 7 節）。

## 4. 兩個 workflow

### 4.1 Discovery：從需求到核准的設計

```
requirement ─► designer drafts the design ─► design reviewer ─► revisions ...
                                    ▲                               │
                                    └───────── director ◄───────────┘
                                         approves, or asks for another round
```

1. Director 向 tech lead and PM 說明需求，由它記錄為一項功能的起點（第 5 節），並提出釐清問題，直到可以進行設計為止。
2. Designer 在 branch 上撰寫功能設計（範本：`templates/feature-design.md`）並開 pull request。設計也提出該功能如何拆成 story。
3. Design reviewer 審查設計，designer 修訂。這個循環重複進行，直到 reviewer 沒有阻擋性的發現，
   或 tech lead and PM 判斷剩下的發現應由 director 決定。
4. Tech lead and PM 為 director 總結設計與未決的要點。
5. Director 核准該 pull request。這項核准使設計具有約束力。

Discovery 由 director 與 tech lead and PM 推動，不由 conductor 推動：它是一場以交付物收尾的對話，節奏由 director 決定。

### 4.2 Delivery：從核准的設計到 merge 的 story

對核准設計中的每個 story，依設計給定的順序：

```
story ─► test writer ─► implementer ─► reviewer ─► fixes ... ─► director merges
              │              │
              └──────────────┴──► clarification (section 6) when something is unclear
```

1. Story 的檔案（範本：`templates/story.md`、`templates/spec.toml`）是核准設計之 pull request 的一部分，或另以各自的 pull request 接續其後。
2. Conductor 依序派發 test writer、implementer、reviewer，各在全新的 sandbox 中執行，各自閱讀核准的設計、story 與程式碼。
   沒有任何一個繼承另一個的 session。
3. 機械式的 gate（測試已執行且通過、每個 test case 都有測試、測試在變更之前會失敗）與 reviewer 的結論都是必要的檢查。
4. 由 director merge。低風險變更的自動 merge 可以之後再做，前提是這些 gate 已有一段時間與 director 自己的判斷一致。
5. Implementer 在其 pull request 中加入「後續 story 的備註」：任何下一個 story 的 implementer 應該知道的事（某個 library 的怪癖、發現的邊界情況）。
   merge 時這些備註會附加到設計的備註區。
6. 若實作顯示設計本身有誤，該 story 即停止，設計回到 discovery 進行修訂。Story 絕不會悄悄偏離它的設計。

## 5. 記憶存放在哪裡

| 產物 | 在專案中的路徑 | 撰寫者 | 核准者 |
|---|---|---|---|
| 功能設計 | `docs/features/NNNN-slug/design.md` | Designer | Director（pull request） |
| 後續 story 的備註 | 設計的最後一節 | Implementer，merge 時附加 | Reviewer，連同該 story |
| Story | `docs/features/NNNN-slug/stories/NN-slug/story.md` 與 `spec.toml` | Designer | Director，連同設計 |
| Decision record | `docs/decisions/NNNN-slug.md` | Tech lead and PM | Director（pull request） |
| 釐清 | 該 story 的 issue，之後寫回設計、story 或 decision record | 提問者；回答者 | 同其所修改的檔案 |
| 執行期狀態 | 每個 story 一個 GitHub issue：由 conductor 寫入的 label 與標記 | Conductor | 無 |

設計是長期存在的，並且全新的 session 能一次讀完。若不能（粗略的判斷方式：讀完它與它所指向的程式碼後，agent 幾乎沒有餘裕工作），
就表示該功能太大，應拆成兩份設計。

Tech lead and PM 的 session 在多次對話之間保有自己的 context，但它所知道的重要事項都必須寫在這些檔案裡。重新啟動時，它從這些檔案重建自己的認知。

## 6. 釐清，以及誰可以回答

當 designer、test writer 或 implementer 發現有事無法從檔案判斷時，它不猜測。它以固定格式在該 story 的 issue 上寫一則釐清
（問題、它發現了什麼、它看到的選項、每個選項對使用者意味著什麼），然後停止。Conductor 把該 story 標記為等待中。

Tech lead and PM 接手，若不是自行回答，就是上報：

| 可自行回答 | 上報 director，附選項與建議 |
|---|---|
| 答案已經在設計、story 或 decision record 中（它指向該處） | 任何使用者會注意到的事 |
| 數日內可回復、且不改變使用者所見的選擇：library、參數、測試的設計 | 任何難以回復的事：資料模型、各部分之間的介面、安全、金錢、發給真人的訊息 |
| | 任何紀錄之間彼此矛盾的事 |

每一個答案都要以 pull request 寫入它所屬的檔案（設計、story 或新的 decision record），讓 director 日後能看到代他做了哪些決定，並且能更改。
該 pull request merge 之後，story 才繼續進行。

這正是兩個模型可能對同一個錯誤達成共識的地方。上述限度，以及 reviewer 依檔案而非依 tech lead and PM 的推理來判斷，是把這種風險控制住的做法。

## 7. 通知與歸屬

**通知由 conductor 發送。** 當 story 被上報、卡住或可以 merge 時，conductor 向 director 發送訊息（email、Slack，或透過 webhook 的其他管道）。
它不依賴 agent 記得去做。Director 想問通知的意思時，就去找 tech lead and PM。

**每一項判斷都標明是誰做的。** 所有 agent 都透過同一個 GitHub App 行動，因此 GitHub 把每則留言都顯示為同一個 bot。
重要的判斷（reviewer 的結論、設計審查、上報）因此由 agent 寫入檔案，再由主機上的程式發布，並加上 agent 無法偽造的標頭：
角色、模型、story、commit 與執行。其他留言依慣例帶有相同的標頭。若 GitHub 本身必須區分角色（例如要求某項檢查只能來自 reviewer、不能來自其他人），
該角色就取得自己的 App；在那之前不做。

## 8. 權限

與 sandbox kit 相同，每位開發者一個 agent GitHub App，並針對每次執行縮小其 token：

| 執行 | Token | 網路 | Sandbox |
|---|---|---|---|
| Tech lead and PM | write | base | 長期存在 |
| Designer、test writer、implementer | write | base，建置時另加 registry | 執行一次 |
| Design reviewer、reviewer | none | base，執行測試時另加 registry | 執行一次 |

「Write」可以 push branch 與留言，不能開、審查或 merge pull request：開 pull request 是 conductor 的工作（透過它自己的 App），merge 是 director 的工作。
不論 token 能做什麼，預設 branch 與 tag 上的 GitHub ruleset 都守住這條界線。

## 9. 這需要 agent-sandbox-kit 提供什麼

| 需求 | 狀態 |
|---|---|
| 每次執行一個全新的 sandbox，附縮小範圍的 token | 已完成；尚未在真實的 Mac 上看過運作 |
| 在超過一小時的執行中仍保持有效的 token | 已在 agent-sandbox-kit#1 修正，審查中 |
| 沒有 GitHub token 的執行 | 待辦 |
| 執行結束時，把 sandbox 內寫入的檔案交還給主機 | 待辦 |
| 以明確方式結束的長期執行，供 tech lead and PM 使用 | 待辦 |
| Claude Code 的 Remote Control 能在 sandbox 內運作 | Checklist A27，尚未嘗試 |

## 10. 從 agent-dev-kit 沿用什麼，改變什麼

先前的 repository（`januswtlin/agent-dev-kit`，commit `e7a2e61`）已有可運作且經過測試的程式碼，涵蓋交付面的大部分：
conductor 的排程、核對 test case 與測試結果並檢查測試在變更之前會失敗的 gate，以及風險分級。它不原樣重用：

- **設計上移。** 在那裡，每個 story 都有自己的設計 stage。在這裡，一份設計產生多個 story，而設計是 discovery workflow，不是 delivery 的 stage。
- **Product owner agent 取消。** 需求經由 director 與 tech lead and PM 傳給 designer。
- **Reviewer 在沒有 token 的情況下執行**，其結論由主機發布。
- **釐清**成為有固定格式的一等狀態，取代泛用的 `needs-human` label。

其程式碼會一段一段接收，每段附帶其測試，待 sandbox kit 在真實的 Mac 上運作之後進行。

## 11. 待 director 決定的事項

1. **每個專案一個 tech lead and PM session**，而不是每個功能一個。建議：每個專案一個，因為它是 director 唯一的對口，而且它的記憶本來就在檔案裡。
2. **誰核准 story**：連同設計一起核准（一次核准），或每個 story 各自核准。建議：連同設計；之後有變動的 story 走它自己的 pull request。
3. **設計審查最多幾輪，之後不論如何都交給 director。** 建議：三輪。
4. **通知管道**：email、Slack、LINE 或其他。它只決定 webhook。
5. **設計與 story 的路徑**：依第 5 節，或採用專案自己的（formosan-serow 把 story 放在 `docs/specs/`）。建議：可依專案設定，預設為第 5 節。

## 12. 不在範圍內

- 隔離、token 與 Mac 的衛生：屬於 sandbox kit。
- 部署與發行：各專案自己的事。
- 多於一位 director，或團隊共用一個專案。
- Agent 之間直接對話（訊息匯流排、A2A）：每一次交接都經由檔案與 GitHub，而且每個重要的問題都有 director 在迴圈中。
