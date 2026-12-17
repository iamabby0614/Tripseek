import { createApp } from "vue";
import { createPinia } from "pinia";
import App from "./App.vue";
import router from "./router";
import { i18n, translate } from "./i18n";
import "./style.css";
const app = createApp(App).use(createPinia()).use(i18n).use(router);
router
  .isReady()
  .then(() => app.mount("#app"))
  .catch(() => {
    document.getElementById("app").textContent = translate(
      "頁面載入失敗，請重新整理，並確認前端伺服器仍在運作。",
    );
  });
