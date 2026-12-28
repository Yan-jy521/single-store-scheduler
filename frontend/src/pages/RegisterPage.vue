<script setup lang="ts">
import { onMounted, ref } from "vue";
import { useRouter } from "vue-router";

import { ApiError } from "../api/http";
import { getAuthConfig } from "../api/auth";
import { useAuthStore } from "../stores/auth";
import type { RegisterPayload } from "../types/api";

const auth = useAuthStore();
const router = useRouter();
const inviteCode = ref("");
const username = ref("");
const password = ref("");
const storeName = ref("");
const errorMessage = ref("");
const pending = ref(false);
const requireInvite = ref(false);

onMounted(async () => {
  try {
    requireInvite.value = (await getAuthConfig()).require_invite;
  } catch {
    requireInvite.value = false;
  }
});

async function submit() {
  errorMessage.value = "";
  pending.value = true;
  try {
    const payload: RegisterPayload = {
      username: username.value.trim(),
      password: password.value,
      store_name: storeName.value.trim(),
    };
    if (requireInvite.value) {
      payload.invite_code = inviteCode.value.trim();
    }
    await auth.register(payload);
    await router.push("/weeks");
  } catch (error) {
    errorMessage.value =
      error instanceof ApiError ? error.message : "开通失败，请稍后重试";
  } finally {
    pending.value = false;
  }
}
</script>

<template>
  <main class="auth-page">
    <section class="auth-showcase register-showcase" aria-hidden="true">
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
      <p class="showcase-kicker">ONE STORE, ONE FLOW</p>
      <h2>把每周排班，<br />变成<em>三分钟的事</em>。</h2>
      <p class="showcase-copy">
        每家门店独立空间。员工免注册填时间，店长在手机上完成确认与发布。
      </p>
      <div class="showcase-points">
        <span>独立门店数据</span>
        <span>无需安装 App</span>
        <span>班表直接发群</span>
      </div>
    </section>
    <section class="auth-card">
      <div class="auth-card-heading">
        <p class="eyebrow">自助开通</p>
        <h1>开通门店</h1>
        <p>填写基础信息，马上开始第一张班表。</p>
      </div>
      <form class="stack" @submit.prevent="submit">
        <label v-if="requireInvite">
          邀请码
          <input
            v-model="inviteCode"
            name="invite_code"
            autocomplete="off"
            required
          />
        </label>
        <label>
          登录账号
          <input
            v-model="username"
            name="username"
            autocomplete="username"
            minlength="3"
            required
          />
        </label>
        <label>
          密码
          <input
            v-model="password"
            name="password"
            type="password"
            autocomplete="new-password"
            minlength="8"
            required
          />
        </label>
        <label>
          门店名称
          <input v-model="storeName" name="store_name" required />
        </label>
        <p v-if="errorMessage" class="form-error" role="alert">
          {{ errorMessage }}
        </p>
        <button class="primary-button" type="submit" :disabled="pending">
          {{ pending ? "开通中…" : "开通" }}
        </button>
      </form>
      <p class="auth-switch">
        已经有账号？<RouterLink to="/login">直接登录</RouterLink>
      </p>
    </section>
  </main>
</template>
