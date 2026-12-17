# TripSeek｜依機票預算探索目的地

提供給知道機票預算、尚未決定去哪個國家的旅客。整合目的地推薦、景點介紹、旅行收藏及 AI 旅遊諮詢，支援繁體中文與英文。

## 網站功能

- 首頁搜尋：輸入出發機場、出發日、回程日與每人來回機票預算，依查得的票價篩選目的地。預算不含住宿、餐飲及當地活動。
- 搜尋體驗：進站自動查詢；完整搜尋結束前維持骨架屏，成功後一次顯示卡片與分頁。有效快取與同條件請求共用結果，背景進度讀取不重複向供應商查價。
- 國家詳細頁：以「國家 - 城市」呈現目的地，提供六個精選景點的照片與長篇介紹，前三個加圓形序號。序號為編輯推薦順序，不是官方人氣排名；卡片不提供外部連結。
- 收藏：點擊愛心立即更新畫面。後端正常時保存資料庫並備份至 localStorage，離線時保存在該瀏覽器，恢復後補同步。依出發日清理過期收藏，今天出發的保留。
- 智慧旅遊助手：支援串流旅遊問答；需要最新資訊時以搜尋摘要輔助回答。一般推薦與安全問題使用不同提示規則。
- 智慧行程規劃：依國家或城市、天數、選填日期與偏好產生攻略。
- 中英文：介面及景點資料提供雙語版本；即時 AI 回答依當次語言設定生成。

## 展示備援

正常模式優先使用真實 API；額度不足、未設定金鑰或後端無法連線時，整批改用前端內建範例，顯示「展示模式」及「來回機票展示價」。不混用真實與範例票價，已確認查無航班不會被當成額度不足。

範例金額是人工準備的操作資料，不是歷史查價、平均費用或所選機場與日期的即時報價。展示版仍可依預算搜尋、瀏覽景點與收藏。展示收藏僅存瀏覽器，不將範例票價上傳資料庫。

AI 問答與攻略在服務無法使用時提供明確標示的預設內容，並非即時 LLM 生成，也不具備完整自由問答能力。安全、簽證、天氣等現況不會以預設內容冒充最新查核結果。照片仍需網路載入。

固定使用展示模式、不使用航班或模型額度：

```bat
cd frontend
npm ci
npm run build:demo
```

輸出位於 `frontend/dist/`，不需要 Flask、資料庫或供應商金鑰。也可用前端設定 `VITE_DATA_MODE=demo` 切換；前端環境變數不得放 API 金鑰。GitHub 儲存庫本身不會啟動後端，真正的 LLM 功能需要另外部署後端服務。

## 技術

- 前端：Vue 3、Pinia、Vue Router、Vue I18n、Tailwind CSS 4、Vite。
- 後端：Python Flask、SQLAlchemy、MySQL / MariaDB。
- 外部服務：SerpApi 取得 Google Flights 航班及必要的網路搜尋資料；OpenRouter 串接 LLM。
- 收藏資料表：`live_favorites`，以目的地 ID 為主鍵，TEXT 欄位保存 JSON 快照。目前沒有會員或使用者資料隔離，後端收藏為共用清單。

## 本機啟動

環境：Python 3.12、Node.js 22.12 以上。後端與資料庫未啟動時，可使用展示備援。

1. 將 `backend/.env.example` 複製為 `backend/.env`，填入自己的資料庫與 API 設定。不要提交 `.env`。
2. 啟動 MySQL / MariaDB，建立資料庫及專用帳號；`database/create.sql` 只建立空資料庫，不包含私人帳密或範例價格。
3. 啟動後端：

```bat
cd backend
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m flask --app app init-db
.venv\Scripts\python.exe -m flask --app app run --host 127.0.0.1 --port 5001
```

另開終端機啟動前端：

```bat
cd frontend
npm ci
npm run dev
```

開啟 `http://127.0.0.1:5175/`。供應商金鑰只放後端環境；公開展示請設定帳戶額度限制。

## 資料來源與更新

首頁使用 30 個國家，每國一個代表城市，並非查詢整個國家所有機場的最低價。機票採本次 API 有效回傳結果中的最低來回參考價，有效快取可能沿用先前查詢，不保證最後售價。

內建名單以 UN Tourism《World Tourism Barometer》2025 年 11 月版附錄 A-7 的 2024 年暫定入境人次排名為基礎，排除另列香港及澳門。統計來源、年份與原始名次保留於 `shared/popular_countries.json`；不是安全評估或最終統計。`shared/explore.json` 額外保留七個舊目的地，供歷史收藏及詳細頁使用。

後端最多每日在背景檢查一次 Our World in Data 的 UN Tourism 年度資料。只接受已結束且報告涵蓋率足夠的同一年度，並要求新增國家的機場、雙語景點及照片完整。所有資料通過驗證後才整批發布；失敗則保留上一份有效名單，不使用私人航班或模型金鑰進行年度名單更新。純靜態展示版使用內建名單，不會自行執行後端更新。

手動檢查年度名單：

```bat
cd backend
.venv\Scripts\python.exe -m flask --app app refresh-catalog
```

景點種子與來源中繼資料保存在 `shared/`；長篇介紹按目的地分檔並延遲載入。照片及文字的來源、作者與授權資料保留供維護與查核。`refresh_attraction_photos.py`、`refresh_attraction_descriptions.py` 為網站內容維護工具；文字更新所需額外套件列於 `backend/requirements-content.txt`。維護工具的原始回應快取只保存在被 Git 忽略的 `backend/instance/`。

## 驗證

```bat
cd frontend
npm test
npm run build
npm run build:demo
```

```bat
cd backend
.venv\Scripts\python.exe -m unittest discover -p "test_*.py"
```

測試涵蓋目前保留的搜尋、完整結果發布、輸入驗證、快取、年度資料更新、收藏、雙語、AI 串流及展示備援；以模擬資料驗證，不需消耗供應商額度。

## 限制

沒有付款、出票、會員、航班挑選、Google Flights 導流或預算分配圖表。AI 內容可能出錯；即時安全、入境及開放資訊仍須查核官方公告。API 額度與費用取決於供應商帳戶設定，前端展示備援不代表後端 API 可以無限制使用。

本機收藏只屬於該瀏覽器，清除網站資料或換裝置後不會保留尚未同步的收藏。請勿將 `.env`、私人快取、金鑰與資料庫匯出檔提交到 Git。
