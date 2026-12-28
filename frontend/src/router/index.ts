import { defineComponent } from "vue";
import {
  createRouter,
  createWebHistory,
  type RouteRecordRaw,
  type RouterHistory,
} from "vue-router";

import LoginPage from "../pages/LoginPage.vue";
import RegisterPage from "../pages/RegisterPage.vue";
import SettingsPage from "../pages/SettingsPage.vue";
import WeeksPage from "../pages/WeeksPage.vue";
import AvailabilityPage from "../pages/AvailabilityPage.vue";
import WeekWorkspacePage from "../pages/WeekWorkspacePage.vue";
import PublicSchedulePage from "../pages/PublicSchedulePage.vue";
import { useAuthStore } from "../stores/auth";

const ProtectedPlaceholder = defineComponent({
  template: "<section class=\"page-card\"><h1>功能建设中</h1></section>",
});

const PublicPlaceholder = defineComponent({
  template: "<main class=\"public-page\"><section class=\"page-card\"><h1>公开页面</h1></section></main>",
});

export const routes: RouteRecordRaw[] = [
  { path: "/", redirect: "/weeks" },
  { path: "/login", name: "login", component: LoginPage },
  { path: "/register", name: "register", component: RegisterPage },
  {
    path: "/settings",
    name: "settings",
    component: SettingsPage,
    meta: { requiresAuth: true },
  },
  {
    path: "/weeks",
    name: "weeks",
    component: WeeksPage,
    meta: { requiresAuth: true },
  },
  {
    path: "/weeks/:id",
    name: "week-workspace",
    component: WeekWorkspacePage,
    meta: { requiresAuth: true },
  },
  {
    path: "/availability/:token",
    name: "availability",
    component: AvailabilityPage,
  },
  {
    path: "/s/:token",
    name: "public-schedule",
    component: PublicSchedulePage,
  },
  { path: "/:pathMatch(.*)*", redirect: "/weeks" },
];

export function createAppRouter(history: RouterHistory = createWebHistory()) {
  const router = createRouter({ history, routes });

  router.beforeEach(async (to) => {
    const auth = useAuthStore();
    if (!to.meta.requiresAuth) {
      if (to.name === "login" || to.name === "register") {
        if (!auth.initialized) {
          try {
            await auth.loadMe();
          } catch {
            auth.manager = null;
            auth.initialized = true;
          }
        }
        if (auth.isAuthenticated) {
          return { name: "weeks" };
        }
      }
      return true;
    }
    if (!auth.initialized) {
      try {
        await auth.loadMe();
      } catch {
        auth.manager = null;
        auth.initialized = true;
      }
    }
    if (!auth.isAuthenticated) {
      return { name: "login", query: { redirect: to.fullPath } };
    }
    return true;
  });

  return router;
}

const router = createAppRouter();
export default router;
