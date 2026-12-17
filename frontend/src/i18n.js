import { createI18n } from "vue-i18n";
import { watch } from "vue";

// Original phrases are stable translation keys. API identifiers stay unchanged.
export const english = {
  展示模式: "Demo mode",
  來回機票展示價: "Example round-trip airfare",
  "展示收藏僅保存在此瀏覽器。":
    "Demo favorites are saved only in this browser.",
  "部分目的地查詢失敗，請重新搜尋。":
    "Some destination searches failed. Please search again.",
  "查詢狀態不完整，請重新搜尋。":
    "The search status is incomplete. Please search again.",
  "每人來回機票預算（NT$）": "Round-trip airfare budget per person (TWD)",
  "輸入來回機票預算，探索符合票價條件的目的地與景點。":
    "Enter your round-trip airfare budget to explore destinations and attractions within your fare limit.",
  "額度不足，暫時無法確認機票參考價。":
    "Quota exhausted. Airfare reference prices cannot be confirmed right now.",
  "機票資料不完整，請重新搜尋。":
    "Airfare data is incomplete. Please search again.",
  來回機票參考價: "Round-trip airfare reference price",
  "每人・來回": "Per person · Round trip",

  適合你預算的國家: "Countries that fit your budget",

  墨西哥: "Mexico",
  墨西哥城: "Mexico City",
  中國: "China",
  北京: "Beijing",
  希臘: "Greece",
  雅典: "Athens",
  沙烏地阿拉伯: "Saudi Arabia",
  利雅德: "Riyadh",
  波蘭: "Poland",
  華沙: "Warsaw",
  丹麥: "Denmark",
  哥本哈根: "Copenhagen",
  摩洛哥: "Morocco",
  馬拉喀什: "Marrakesh",
  克羅埃西亞: "Croatia",
  杜布羅夫尼克: "Dubrovnik",
  俄羅斯: "Russia",
  莫斯科: "Moscow",
  中東: "Middle East",
  歷史廣場與藝術文化之旅: "Historic squares and arts",
  古都宮殿與城市歷史探索: "Imperial palaces and city history",
  古希臘遺跡與山城散步: "Ancient Greek sites and hillside walks",
  沙漠城市與歷史文化之旅: "Desert city and cultural heritage",
  重建古城與音樂文化漫遊: "Historic reconstruction and music",
  彩色港灣與北歐城市散步: "Colourful harbour and Nordic city walks",
  紅色古城與庭園市集探索: "Red city, gardens and markets",
  亞得里亞海岸與古城漫步: "Adriatic coast and old-town walks",
  歷史廣場與藝術建築探索: "Historic squares, art and architecture",

  六個精選景點: "Six featured attractions",

  "回程日期須晚於出發日期。": "The return date must be after departure.",
  "旅行日期範圍須為 2 至 60 天。": "Choose a trip between 2 and 60 days.",
  "出發日期不可早於今天。": "Departure cannot be before today.",

  狀態: "Status",
  國家: "Country",
  "知道預算，還沒決定去哪裡？": "Know your budget, but not where to go?",

  每日平均: "Daily average",

  來回機票: "Return airfare",

  "我是 TripSeek 智慧旅遊助手。告訴我喜歡的景點、旅行天數與風格，一起規劃你的下一趟旅行。":
    "I’m your TripSeek travel assistant. Tell me your interests, trip length and travel style to plan your next adventure.",
  "第一次自由行適合去哪裡？":
    "Where should I go for my first independent trip?",
  "例如：想去日本五天，喜歡美食和歷史景點":
    "For example: five days in Japan, with food and historic places",

  旅行主題: "Travel themes",
  美食: "Food",
  自然: "Nature",
  海灘: "Beaches",
  文化: "Culture",
  購物: "Shopping",

  "目前沒有符合條件的目的地，請調整搜尋條件。":
    "No destinations match. Adjust your search.",
  "旅行天數須為 1 至 60 天。": "Trip length must be between 1 and 60 days.",
  景點靈感: "Places to explore",
  探索景點與攻略: "Explore places & guides",

  旅遊日期已過: "Travel date has passed",
  "旅遊日期已過，無法加入收藏。":
    "The travel date has passed. This trip cannot be saved.",

  "航班供應商回傳的日期或機場與搜尋條件不符，請重新查詢。":
    "The provider returned dates or airports that do not match your search. Please search again.",

  "正在回覆…": "Writing your answer…",
  "回覆尚未完整，請稍後重試。":
    "This answer is incomplete. Please try again later.",
  "智慧助手暫時無法回覆，請稍後重試。":
    "The assistant is temporarily unavailable. Please try again later.",
  "OpenRouter 回覆中斷，請稍後重試。":
    "The AI response was interrupted. Please try again later.",
  "後端或資料庫暫時無法連線，收藏已改存此瀏覽器，恢復連線後會自動同步。":
    "The server or database is unavailable. Favorites are saved in this browser and will sync when the connection returns.",
  "收藏已儲存後端，但瀏覽器備份失敗。":
    "Favorites are saved on the server, but a browser backup could not be created.",
  "本機收藏資料無法讀取，請勿清除瀏覽器資料。":
    "Local favorites could not be read. Keep your browser data so they can be recovered.",
  "瀏覽器無法儲存收藏，請檢查儲存空間與隱私設定。":
    "Favorites could not be saved in this browser. Check storage space and privacy settings.",
  "缺少可儲存的旅程資料，請重新搜尋。":
    "Trip information is missing. Please search again.",
  "本機收藏資料過大，無法同步。": "This local favorite is too large to sync.",
  "本機收藏資料格式不正確。": "This local favorite has an invalid format.",
  "本機收藏日期格式不正確。": "This local favorite contains invalid dates.",
  重試後端連線: "Reconnect to server",

  切換語言: "Change language",
  選擇語言: "Choose your language",
  "不支援這個語言設定。": "This language is not supported.",
  開啟日曆: "Open calendar",
  "請使用 YYYY-MM-DD 格式輸入有效日期。":
    "Enter a valid date in YYYY-MM-DD format.",
  "請選擇允許範圍內的日期。": "Choose a date within the allowed range.",
  天旅行攻略: "day travel guide",

  旅行筆記: "TRAVEL NOTES",
  "請選擇有效的出發地。": "Choose a valid departure airport.",
  "請提供有效的出發與回程日期。": "Enter valid departure and return dates.",
  "回程日期不可早於出發日期。": "The return date cannot be before departure.",
  "預算必須是 1 至 10,000,000 元的整數。":
    "Enter a whole-number budget between TWD 1 and 10,000,000.",
  "國家格式不正確。": "The destination format is invalid.",

  "找不到本次搜尋的目的地。":
    "This destination was not found in the current search.",
  "問題須為 1 至 500 字。": "Enter a question between 1 and 500 characters.",
  "安全查核選項格式不正確。": "The safety-check option is invalid.",

  "請輸入國家或城市，最多 60 字。":
    "Enter a country or city, up to 60 characters.",
  "旅行偏好最多 300 字。": "Travel preferences must be within 300 characters.",

  "日期格式不正確。": "Enter a valid date.",
  "請選擇今天或以後的日期。": "Choose today or a future date.",
  "請先搜尋航班。": "Please search for flights first.",
  "搜尋資料已過期或後端已重啟，請重新搜尋。":
    "Your search has expired. Please search again.",
  "回傳幣別不符，已停止顯示價格。":
    "The provider returned an unexpected currency. Prices cannot be displayed.",
  "目前沒有支援這個目的地，請從國家清單選擇。":
    "This destination is not supported. Choose one from the destination list.",

  本次: "This search:",

  "天）": "days)",

  首頁: "Home",
  探索目的地: "Explore destinations",
  我的收藏: "Favorites",
  智慧行程規劃: "AI travel guides",
  智慧旅遊助手: "AI travel assistant",
  "TripSeek 首頁": "TripSeek home",

  "TripSeek 智慧助手": "TripSeek assistant",
  主選單: "Main navigation",

  出發地: "Departure airport",
  "台北 (TPE)": "Taipei (TPE)",
  "高雄 (KHH)": "Kaohsiung (KHH)",
  出發日期: "Departure date",
  回程日期: "Return date",

  目的地: "Destination",
  所有目的地: "All destinations",
  尋找目的地: "Find destinations",

  目的地分頁: "Destination pages",

  詳情: "details",
  查看: "View ",
  移除收藏: "Remove from favorites",
  收藏: "Save",

  照片暫時無法載入: "Photo unavailable",
  我的旅行收藏: "My saved trips",
  繼續探索: "Keep exploring",
  重試資料庫連線: "Retry connection",
  "正在讀取收藏…": "Loading favorites…",
  "你的下一趟旅程，還等著被發現":
    "Your next adventure is waiting to be discovered",

  機票: "Flights",
  住宿: "Accommodation",
  餐飲: "Food",
  交通: "Transport",

  其他: "Other",
  "分析逾時，請稍後重試。": "Analysis timed out. Please try again later.",
  清除對話: "Clear conversation",

  安排很多大自然的國家: "Which destinations are great for nature?",
  適合女生獨旅的國家: "Which destinations suit solo female travelers?",
  旅遊對話: "Travel conversation",
  你: "You",
  示範助手: "Demo assistant",
  官方旅遊警示: "Official travel advisories",
  "Google Search 搜尋建議": "Google Search suggestions",
  "正在查詢資料…": "Preparing your answer…",
  你的問題: "Your question",

  送出: "Send",
  "國家／城市": "Country / city",
  旅行天數: "Trip length (days)",
  "出發日期（選填）": "Departure date (optional)",
  旅行偏好: "Travel preferences",
  "例如：第一次自由行、喜歡海邊、喜歡大自然的景點":
    "For example: first independent trip, beaches, and nature",
  "正在撰寫攻略…": "Creating your travel guide…",
  "產生我的 AI 攻略": "Create my AI travel guide",
  "正在搜尋中...": "Searching…",
  返回目的地搜尋: "Back to destinations",

  目前沒有這筆旅程資料: "This trip is unavailable",

  旅行日期: "Travel dates",

  經濟艙: "Economy",

  停留: "Duration",

  未提供: "Unavailable",

  分鐘: "minutes",
  小時: "hours",
  分: "min",
  天: "days",

  "額度不足，請稍後再試。": "Quota reached. Please try again later.",
  "AI 體驗額度已用完或暫時達到使用上限，請稍後再試。您仍可瀏覽目的地與使用收藏功能。":
    "The AI quota or rate limit has been reached. Please try again later. You can still browse destinations and use favorites.",
  "航班供應商暫時忙碌，請稍後再試。":
    "The flight provider is temporarily busy. Please try again later.",
  "航班服務連線失敗或逾時，請稍後再試。":
    "The flight service could not be reached or timed out. Please try again.",
  "航班供應商回傳資料不完整，請稍後再試。":
    "The flight provider returned incomplete data. Please try again.",
  "供應商未成功完成查詢，請稍後再試或調整日期。":
    "The provider could not complete this search. Try again or change the dates.",
  "查詢逾時，請稍後重試。": "The request timed out. Please try again.",

  "無法連接後端，請確認 Flask 已啟動。":
    "Cannot connect to the server. Check that Flask is running.",
  "後端服務未就緒，請確認 Flask 與 MySQL 已啟動。":
    "The server is unavailable. Check Flask and the database.",
  "資料庫尚未就緒，請確認 MySQL 設定並執行 init-db。":
    "The database is unavailable. Check its configuration and run init-db.",
  "搜尋失敗。": "Search failed.",

  "攻略分析失敗，請重試。": "Travel guide generation failed. Please try again.",
  "攻略分析逾時，請稍後重試。":
    "Travel guide generation timed out. Please try again later.",
  "未取得有效的 AI 攻略。": "A valid AI travel guide was not received.",
  已加入收藏: " saved to favorites",
  已移除收藏: " removed from favorites",
  "頁面載入失敗，請重新整理，並確認前端伺服器仍在運作。":
    "The page could not load. Refresh and check that the frontend server is running.",
};

const destinations = {
  日本: "Japan",
  大阪: "Osaka",
  韓國: "South Korea",
  首爾: "Seoul",
  泰國: "Thailand",
  曼谷: "Bangkok",
  越南: "Vietnam",
  峴港: "Da Nang",
  新加坡: "Singapore",
  馬來西亞: "Malaysia",
  吉隆坡: "Kuala Lumpur",
  菲律賓: "Philippines",
  馬尼拉: "Manila",
  印尼: "Indonesia",
  峇里島: "Bali",
  香港: "Hong Kong",
  澳洲: "Australia",
  雪梨: "Sydney",
  法國: "France",
  巴黎: "Paris",
  英國: "United Kingdom",
  倫敦: "London",
  美國: "United States",
  洛杉磯: "Los Angeles",
  加拿大: "Canada",
  溫哥華: "Vancouver",
  埃及: "Egypt",
  開羅: "Cairo",
  南非: "South Africa",
  開普敦: "Cape Town",
  德國: "Germany",
  法蘭克福: "Frankfurt",
  義大利: "Italy",
  羅馬: "Rome",
  西班牙: "Spain",
  馬德里: "Madrid",
  荷蘭: "Netherlands",
  阿姆斯特丹: "Amsterdam",
  瑞士: "Switzerland",
  蘇黎世: "Zurich",
  奧地利: "Austria",
  維也納: "Vienna",
  捷克: "Czechia",
  布拉格: "Prague",
  紐西蘭: "New Zealand",
  奧克蘭: "Auckland",
  印度: "India",
  新德里: "New Delhi",
  土耳其: "Türkiye",
  伊斯坦堡: "Istanbul",
  阿拉伯聯合大公國: "United Arab Emirates",
  杜拜: "Dubai",
  葡萄牙: "Portugal",
  里斯本: "Lisbon",
  非洲: "Africa",
  "城市、美食與購物": "City sights, food and shopping",
  "美食、潮流與咖啡文化": "Food, trends and café culture",
  "市集、寺廟與城市探索": "Markets, temples and city walks",
  海灘與放鬆假期: "Beaches and relaxation",
  花園城市的小旅行: "A garden city escape",
  多元文化與城市美食: "Culture and city food",
  開啟你的菲律賓旅程: "Discover the Philippines",
  慢下來的海島時光: "Slow island days",
  "港灣、街景與美食": "Harbor views, streets and food",
  探索南半球的城市生活: "Explore city life down south",
  "散步、藝術與咖啡時光": "Walks, art and cafés",
  從街角開始的城市探索: "Discover the city one street at a time",
  展開美西城市冒險: "A West Coast city adventure",
  城市與山海之間的旅行: "City, mountains and ocean",
  探索尼羅河畔的歷史城市: "History along the Nile",
  山海交會的南方旅程: "Where mountains meet the ocean",
  博物館與河畔散步: "Museums and riverside walks",
  古城建築與義式美食: "Ancient architecture and Italian food",
  "藝術、美食與廣場生活": "Art, food and lively squares",
  運河與博物館之旅: "Canals and museums",
  湖畔城市與自然風景: "Lakeside scenery and nature",
  "音樂、宮殿與咖啡館": "Music, palaces and cafés",
  老城街道與歷史建築: "Old town streets and historic buildings",
  港灣與戶外風景: "Harbor views and the outdoors",
  "古蹟、文化與城市探索": "Heritage, culture and city walks",
  "海峽、市集與歷史城區": "The strait, bazaars and historic streets",
  現代建築與沙漠行程: "Modern architecture and desert trips",
  丘陵街道與海港風光: "Hillside streets and harbor views",
};
Object.assign(english, destinations);
Object.assign(english, {
  資料年份: "Data year",
  "更新暫未完成，沿用上一份有效名單。":
    "The update is not ready; the last valid list is shown.",
  "依同一完整年度的國際旅客入境人次排序，並檢查國家涵蓋率；每國搭配一個代表城市，統計仍可能修訂，並非旅遊安全評估。":
    "Ranked by international tourist arrivals for the same completed year, with country coverage checks. One representative city per country; figures remain subject to revision and are not a safety assessment.",
});
const chinese = Object.fromEntries(
  Object.keys(english).map((key) => [key, key]),
);
let initialLocale = "zh-TW";
try {
  if (localStorage.getItem("tripseek-locale") === "en") initialLocale = "en";
} catch {
  /* Language switching also works without storage. */
}

export const i18n = createI18n({
  legacy: false,
  locale: initialLocale,
  fallbackLocale: "zh-TW",
  messages: { "zh-TW": chinese, en: english },
  keyResolver: (messages, key) => messages[key] ?? null,
  missingWarn: false,
  fallbackWarn: false,
});

export function setLanguage(value) {
  if (value === "en" || value === "zh-TW") i18n.global.locale.value = value;
}

watch(
  i18n.global.locale,
  (value) => {
    try {
      localStorage.setItem("tripseek-locale", value);
    } catch {
      /* optional storage */
    }
    if (typeof document !== "undefined") document.documentElement.lang = value;
  },
  { immediate: true, flush: "sync" },
);

const phrases = Object.keys(english).sort((a, b) => b.length - a.length);
let phrasePattern = new RegExp(
  phrases
    .map((value) => value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"))
    .join("|"),
  "g",
);

export function registerTranslations(entries) {
  const safe = Object.fromEntries(
    Object.entries(entries).filter(
      ([key, value]) =>
        key &&
        typeof value === "string" &&
        value &&
        !Object.hasOwn(english, key),
    ),
  );
  Object.assign(english, safe);
  i18n.global.mergeLocaleMessage("en", safe);
  i18n.global.mergeLocaleMessage(
    "zh-TW",
    Object.fromEntries(Object.keys(safe).map((key) => [key, key])),
  );
  phrasePattern = new RegExp(
    Object.keys(english)
      .sort((a, b) => b.length - a.length)
      .map((value) => value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"))
      .join("|"),
    "g",
  );
}

export function translate(value) {
  if (value === undefined || value === null) return "";
  const original = String(value);
  if (i18n.global.locale.value !== "en") return original;
  const normalized = original.replace(/\s+/g, " ").trim();
  if (Object.hasOwn(english, normalized)) return i18n.global.t(normalized);
  return normalized.replace(phrasePattern, (key) => i18n.global.t(key));
}
