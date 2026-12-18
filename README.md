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



首頁依真實來回機票參考價篩選目的地，未完成查詢時維持骨架屏；機票查詢有短期快取。航班額度不足時切換整批展示資料並標示「額度不足，此為展示資料。」，不混入未標示的假票價。景點介紹與照片為既有內容，並非即時開放資訊。助手及攻略使用 OpenRouter，共用每日 50 次網站額度；SerpApi 額度另外計算。免費 API 或後端故障時也會使用明確標示的展示備援。
