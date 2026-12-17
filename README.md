# TripSeek｜依機票預算探索目的地

提供給知道機票預算、尚未決定去哪個國家的旅客。整合目的地推薦、景點介紹、旅行收藏及 AI 旅遊諮詢，支援繁體中文與英文。


## 技術

- 前端：Vue 3、Pinia、Vue Router、Vue I18n、Tailwind CSS 4、Vite。
- 後端：Python Flask、SQLAlchemy、MySQL / MariaDB。
- 外部服務：SerpApi 取得 Google Flights 航班及必要的網路搜尋資料；OpenRouter 串接 LLM。

環境：Python 3.12、Node.js 22.12 以上。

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


## 線上展示與 AI 部署

GitHub Pages 使用 hybrid 建置：機票為展示資料，智慧助手與攻略優先呼叫後端 LLM；額度不足或服務離線時，切換已標示的範例回答。收藏可存於目前瀏覽器。

### 免費雲端部署

1. 在 Upstash 建立 **Free Redis** 資料庫，取得 REST URL 與 REST Token。不要把 Token 提交到 Git，也不要填入前端環境變數。確認所選方案為 Free；新增付款方式前先閱讀當時的升級規則。
2. 將程式與 `render.yaml` 推送 GitHub。在 Render 選 **New → Blueprint**，連接此儲存庫；確認 Web Service 為 **Free**。
3. 在 Render 私密環境變數填入 `OPENROUTER_API_KEY`、`UPSTASH_REDIS_REST_URL`、`UPSTASH_REDIS_REST_TOKEN`。模型預設為 `openrouter/free`，不需要提供機票服務金鑰。API Key 不可放進 GitHub Pages。
4. `AI_DAILY_LIMIT=50` 表示全站每日最多受理 50 次有效 AI 請求（國家推薦、助手與攻略共用），依台灣時間午夜換日。失敗請求也占次數；模型內部重試可能使實際供應商呼叫數更多，因此此數字不是金額上限。另在模型供應商設定可用的金額限制。
5. 部署完成後開啟 `https://你的服務.onrender.com/api/live`，應回傳 `{"status":"ok"}`。此探針不會呼叫 LLM 或 MySQL。
6. GitHub 儲存庫 **Settings → Secrets and variables → Actions → Variables**，新增 `VITE_API_BASE_URL`，值為 Render 網址，不加 `/api`。
7. **Actions → Deploy demo to GitHub Pages → Run workflow** 重新部署。`FRONTEND_ORIGINS` 必須是 Pages 的來源（例如 `https://iamabby0614.github.io`），不包含儲存庫路徑。
8. 在 Pages 問一個自訂問題，確認收到即時回答；設定 `AI_DAILY_LIMIT=0` 後測試會收到額度提示與展示回答，再還原上限。每次變更 Render 環境變數都要套用並重新部署。

每日計數由 Redis 原子操作維護，Render 重啟不會清零。Redis 故障時會阻擋新模型請求並使用前端備援，不改用本機空計數。免費 Render 閒置後首次喚醒可能較慢；免費模型也可能限流，無法保證每次都有即時回覆。雲端僅啟用 AI 不需要另外部署 MySQL。

首頁按下搜尋會由 OpenRouter 從符合機票展示預算的既有目的地推薦，卡片附推薦理由；所有票價仍為展示價，非即時查價。首次進站不呼叫模型。相同條件快取五分鐘，命中快取不消耗新的 AI 次數；額度不足或模型異常則回到展示推薦。
