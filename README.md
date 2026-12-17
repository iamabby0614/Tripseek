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

