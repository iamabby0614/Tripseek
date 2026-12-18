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


首頁國家推薦與機票價格均使用展示資料，依展示票價篩選預算，搜尋不呼叫 OpenRouter、不消耗 AI 額度。智慧旅遊助手與 AI 攻略保留真正 LLM，兩者共用全站每日 50 次請求上限，服務異常或額度不足時切換標示清楚的範例回答。
