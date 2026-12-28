<script setup lang="ts">
import { onMounted, ref } from "vue";
import { useRouter } from "vue-router";

import { ApiError } from "../api/http";
import { createWeek, listWeeks } from "../api/weeks";
import AppShell from "../components/AppShell.vue";
import type { WeekSummary } from "../types/api";

const router = useRouter();
const weeks = ref<WeekSummary[]>([]);
const weekStart = ref("");
const loading = ref(false);
const creating = ref(false);
const errorMessage = ref("");
const weekdayError = ref("");

function isMonday(isoDate: string) {
  const parts = isoDate.split("-").map(Number);
  if (parts.length !== 3 || parts.some((part) => !Number.isFinite(part))) {
    return false;
  }
  const date = new Date(Date.UTC(parts[0], parts[1] - 1, parts[2]));
  return date.getUTCDay() === 1;
}

function mondayOfCurrentWeek() {
  const now = new Date();
  const day = now.getDay();
  const distance = day === 0 ? -6 : 1 - day;
  const monday = new Date(
    now.getFullYear(),
    now.getMonth(),
    now.getDate() + distance,
  );
  const year = monday.getFullYear();
  const month = String(monday.getMonth() + 1).padStart(2, "0");
  const dayOfMonth = String(monday.getDate()).padStart(2, "0");
  return `${year}-${month}-${dayOfMonth}`;
}

async function loadWeeks() {
  loading.value = true;
  errorMessage.value = "";
  try {
    weeks.value = await listWeeks();
  } catch (error) {
    errorMessage.value =
      error instanceof ApiError ? error.message : "加载排班周失败";
  } finally {
    loading.value = false;
  }
}

async function submitWeek() {
  weekdayError.value = "";
  errorMessage.value = "";
  if (!weekStart.value || !isMonday(weekStart.value)) {
    weekdayError.value = "排班周必须从星期一开始";
    return;
  }
  creating.value = true;
  try {
    const week = await createWeek(weekStart.value);
    await router.push(`/weeks/${week.id}`);
  } catch (error) {
    errorMessage.value =
      error instanceof ApiError ? error.message : "创建或打开排班周失败";
  } finally {
    creating.value = false;
  }
}

onMounted(() => {
  weekStart.value = mondayOfCurrentWeek();
  void loadWeeks();
});
</script>

<template>
  <AppShell>
    <header class="page-hero">
      <div>
        <p class="hero-kicker">WEEKLY PLANNING</p>
        <h1 class="page-title">排班周</h1>
        <p class="hero-copy">从一周的可用时间开始，把班表顺畅地排完、发出去。</p>
      </div>
      <div class="hero-stamp" aria-hidden="true">
        <span>本周</span>
        <strong>{{ weeks.length }}</strong>
        <small>个排班周</small>
      </div>
    </header>

    <section class="section-card create-week-card">
      <div class="section-heading">
        <div>
          <h2>创建或打开一周</h2>
          <p>选择周一日期，系统会自动带入上一周的人数需求。</p>
        </div>
      </div>
      <form
        data-form="create-week"
        class="inline-form"
        @submit.prevent="submitWeek"
      >
        <label>
          周一日期
          <input
            v-model="weekStart"
            name="week_start"
            type="date"
            :class="{ 'input-error': weekdayError }"
            required
          />
        </label>
        <button class="primary-button" type="submit" :disabled="creating">
          {{ creating ? "打开中…" : "创建或打开" }}
        </button>
      </form>
      <p v-if="weekdayError" class="form-error" role="alert">{{ weekdayError }}</p>
      <p v-if="errorMessage" class="form-error" role="alert">{{ errorMessage }}</p>
    </section>

    <section class="section-card weeks-list-card">
      <div class="section-heading">
        <div>
          <h2>已有排班周</h2>
          <p>按日期倒序排列。</p>
        </div>
      </div>
      <p v-if="loading" class="row-meta">正在加载…</p>
      <p v-else-if="!weeks.length" class="empty-state">还没有排班周。</p>
      <div v-else class="entity-list">
        <article v-for="week in weeks" :key="week.id" class="entity-row week-row">
          <div>
            <strong>{{ week.week_start }}</strong>
            <span class="badge" :class="{ muted: week.collection_status === 'locked' }">
              {{ week.collection_status === "open" ? "收集中" : "已锁定" }}
            </span>
            <span class="badge" :class="{ muted: !week.has_draft }">
              {{ week.has_draft ? "已有草稿" : "暂无草稿" }}
            </span>
            <p class="row-meta">
              {{
                week.published_version > 0
                  ? `已发布第 ${week.published_version} 版`
                  : "尚未发布"
              }}
            </p>
          </div>
          <RouterLink class="primary-button link-button-primary" :to="`/weeks/${week.id}`">
            打开排班
          </RouterLink>
        </article>
      </div>
    </section>
  </AppShell>
</template>
