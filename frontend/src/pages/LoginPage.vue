<script setup lang="ts">
import { ref } from "vue";
import { useRoute, useRouter } from "vue-router";

import { ApiError } from "../api/http";
import { useAuthStore } from "../stores/auth";

const auth = useAuthStore();
const route = useRoute();
const router = useRouter();
const username = ref("");
const password = ref("");
const errorMessage = ref("");
const pending = ref(false);

async function submit() {
  errorMessage.value = "";
  pending.value = true;
  try {
    await auth.login({
      username: username.value.trim(),
      password: password.value,
    });
    const redirect =
      typeof route.query.redirect === "string" &&
      route.query.redirect.startsWith("/")
        ? route.query.redirect
        : "/weeks";
    await router.push(redirect);
  } catch (error) {
    errorMessage.value =
      error instanceof ApiError ? error.message : "登录失败，请稍后重试";
  } finally {
    pending.value = false;
  }
}
</script>

<template>
  <main class="auth-page">
    <section class="auth-showcase" aria-hidden="true">
      <div class="showcase-orbit orbit-one"></div>
      <div class="showcase-orbit orbit-two"></div>
      <div class="showcase-brand">
        <span class="auth-logo-mark">
          <svg viewBox="0 0 24 24" fill="none">
            <rect x="3.5" y="5" width="17" height="15" rx="3.5" />
            <path d="M7.5 3.5v3M16.5 3.5v3M3.5 9.5h17" />
            <path d="M8 13.5h3M8 17h7" />
          </svg>
        </span>
        <span>小店周排班</span>
      </div>
      <p class="showcase-kicker">THE WEEK, SIMPLIFIED</p>
      <h2>排班，不再从<br /><em>群里问一圈</em>开始。</h2>
      <p class="showcase-copy">
        发一个链接收集时间，自动生成草稿，手机上点选调整，再把班表发回群里。
      </p>
      <div class="showcase-points">
        <span>免注册收集</span>
        <span>自动排班草稿</span>
        <span>一键生成班表</span>
      </div>
    </section>
    <section class="auth-card">
      <div class="auth-card-heading">
        <p class="eyebrow">店长工作台</p>
        <h1>欢迎回来</h1>
        <p>登录后继续处理本周的排班。</p>
      </div>
      <form class="stack" @submit.prevent="submit">
        <label>
          账号
          <input
            v-model="username"
            name="username"
            autocomplete="username"
            required
          />
        </label>
        <label>
          密码
          <input
            v-model="password"
            name="password"
            type="password"
            autocomplete="current-password"
            required
          />
        </label>
        <p v-if="errorMessage" class="form-error" role="alert">
          {{ errorMessage }}
        </p>
        <button class="primary-button" type="submit" :disabled="pending">
          {{ pending ? "登录中…" : "登录" }}
        </button>
      </form>
      <p class="auth-switch">
        还没有门店账号？<RouterLink to="/register">现在开通门店</RouterLink>
      </p>
    </section>
  </main>
</template>
