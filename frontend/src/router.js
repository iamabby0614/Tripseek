import { createRouter, createWebHashHistory } from "vue-router";
import HomePage from "./views/HomePage.vue";
export default createRouter({
  history: createWebHashHistory(),
  routes: [
    { path: "/", name: "home", component: HomePage },
    {
      path: "/assistant",
      name: "assistant",
      component: () => import("./views/AssistantPage.vue"),
    },
    {
      path: "/trip/:id",
      name: "trip",
      component: () => import("./views/TripDetail.vue"),
    },
    {
      path: "/guides",
      name: "guides",
      component: () => import("./views/GuidesPage.vue"),
    },
    {
      path: "/favorites",
      name: "favorites",
      component: () => import("./views/FavoritesPage.vue"),
    },
    { path: "/:pathMatch(.*)*", redirect: "/" },
  ],
  scrollBehavior(to, from, savedPosition) {
    return savedPosition || (to.hash ? { el: to.hash, top: 90 } : { top: 0 });
  },
});
