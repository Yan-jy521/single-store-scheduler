<script setup lang="ts">
import { useRouter } from "vue-router";

import { useAuthStore } from "../stores/auth";

const auth = useAuthStore();
const router = useRouter();

async function logout() {
  await auth.logout();
  await router.push("/login");
}
</script>

<template>
  <div class="app-frame">
    <aside class="app-header">
      <div class="header-row">
        <RouterLink class="brand" to="/weeks">
          <span class="brand-mark" aria-hidden="true">
            <svg viewBox="0 0 24 24" fill="none">
              <rect x="3.5" y="5" width="17" height="15" rx="3.5" />
              <path d="M7.5 3.5v3M16.5 3.5v3M3.5 9.5h17" />
              <path d="M8 13.5h3M8 17h7" />
            </svg>
          </span>
          <span class="brand-copy">
            <small>小店周排班</small>
            <strong>{{ auth.manager?.store_name ?? "门店工作台" }}</strong>
          </span>
        </RouterLink>
        <button class="link-button logout-button" type="button" @click="logout">
          退出
        </button>
      </div>
      <nav class="header-nav" aria-label="主导航">
        <RouterLink to="/weeks">
          <span class="nav-icon" aria-hidden="true">
            <svg viewBox="0 0 24 24" fill="none">
              <rect x="4" y="5" width="16" height="15" rx="3" />
              <path d="M8 3.5v3M16 3.5v3M4 9.5h16M8 13h3M8 16.5h6" />
            </svg>
          </span>
          <span>排班周</span>
        </RouterLink>
        <RouterLink to="/settings">
          <span class="nav-icon" aria-hidden="true">
            <svg viewBox="0 0 24 24" fill="none">
              <path d="M5 7h14M5 12h14M5 17h14" />
              <circle cx="9" cy="7" r="2" />
              <circle cx="15" cy="12" r="2" />
              <circle cx="10" cy="17" r="2" />
            </svg>
          </span>
          <span>门店设置</span>
        </RouterLink>
      </nav>
      <div class="sidebar-foot">
        <span>WEEKLY RHYTHM</span>
        <p>把一周排班，收进一个清晰的工作流。</p>
      </div>
    </aside>
    <main class="content-shell">
      <div class="content-inner">
        <slot />
      </div>
    </main>
  </div>
</template>
