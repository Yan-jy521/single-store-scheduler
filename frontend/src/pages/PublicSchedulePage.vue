<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { useRoute } from "vue-router";

import { ApiError } from "../api/http";
import {
  getPublicSchedule,
  publicScheduleImageUrl,
} from "../api/publishing";
import PublicScheduleByDay from "../components/PublicScheduleByDay.vue";
import PublicScheduleByEmployee from "../components/PublicScheduleByEmployee.vue";
import type { PublicScheduleOut } from "../types/api";

const props = defineProps<{
  token?: string;
}>();

const route = useRoute();
const token = computed(
  () => props.token ?? String(route.params.token ?? ""),
);
const schedule = ref<PublicScheduleOut | null>(null);
const loading = ref(false);
const errorMessage = ref("");
const activeView = ref<"day" | "employee">("day");

const weekEnd = computed(() => {
  if (!schedule.value) return "";
  return (
    schedule.value.days.at(-1)?.date ?? schedule.value.week_start
  );
});
const publishedAt = computed(() => {
  const raw = schedule.value?.published_at ?? "";
  return raw.length >= 16 ? raw.slice(0, 16).replace("T", " ") : raw;
});

async function loadSchedule() {
  loading.value = true;
  errorMessage.value = "";
  try {
    schedule.value = await getPublicSchedule(token.value);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) {
      errorMessage.value = "链接已失效或班表尚未发布";
    } else {
      errorMessage.value =
        error instanceof ApiError ? error.message : "加载班表失败";
    }
  } finally {
    loading.value = false;
  }
}

function setView(view: "day" | "employee") {
  activeView.value = view;
}

onMounted(loadSchedule);
watch(token, loadSchedule);
</script>

<template>
  <main class="public-page public-schedule-page">
    <section class="public-card public-schedule-card">
      <p v-if="loading && !schedule" class="row-meta">正在加载班表…</p>
      <div v-else-if="errorMessage" class="invalid-link" role="alert">
        <strong>无法查看班表</strong>
        <span>{{ errorMessage }}</span>
      </div>
      <template v-else-if="schedule">
        <header class="public-header">
          <div>
            <p class="eyebrow">已发布班表</p>
            <h1>{{ schedule.store_name }}</h1>
            <p class="row-meta">
              {{ schedule.week_start }} 至 {{ weekEnd }} · 第 {{ schedule.version }} 版
            </p>
            <p class="row-meta">更新时间：{{ publishedAt }}</p>
          </div>
          <a
            class="secondary-button public-download-image"
            :href="publicScheduleImageUrl(token)"
            target="_blank"
            rel="noopener"
          >
            下载班表图片
          </a>
        </header>

        <div class="public-tabs" role="tablist" aria-label="班表查看方式">
          <button
            role="tab"
            type="button"
            :aria-selected="activeView === 'day'"
            :class="{ active: activeView === 'day' }"
            @click="setView('day')"
          >
            按天查看
          </button>
          <button
            role="tab"
            type="button"
            :aria-selected="activeView === 'employee'"
            :class="{ active: activeView === 'employee' }"
            @click="setView('employee')"
          >
            按员工查看
          </button>
        </div>

        <div role="tabpanel">
          <PublicScheduleByDay
            v-if="activeView === 'day'"
            :schedule="schedule"
          />
          <PublicScheduleByEmployee
            v-else
            :schedule="schedule"
          />
        </div>
      </template>
    </section>
  </main>
</template>
