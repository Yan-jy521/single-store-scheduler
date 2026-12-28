<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useRoute } from "vue-router";

import { ApiError } from "../api/http";
import {
  getAvailabilityMeta,
  loadAvailability,
  saveAvailability,
} from "../api/publicAvailability";
import AvailabilityGrid from "../components/AvailabilityGrid.vue";
import type {
  AvailabilityForm,
  AvailabilitySlot,
  PublicAvailabilityMeta,
} from "../types/api";

const props = defineProps<{
  token?: string;
  locked?: boolean;
}>();

const route = useRoute();
const token = computed(
  () => props.token ?? String(route.params.token ?? ""),
);

const meta = ref<PublicAvailabilityMeta | null>(null);
const form = ref<AvailabilityForm | null>(null);
const slots = ref<AvailabilitySlot[]>([]);
const selectedEmployeeId = ref("");
const personalCode = ref("");
const linkError = ref("");
const accessError = ref("");
const saveError = ref("");
const successMessage = ref("");
const loading = ref(false);
const saving = ref(false);

const locked = computed(
  () =>
    props.locked === true ||
    meta.value?.locked === true ||
    form.value?.locked === true,
);

function messageFrom(error: unknown, fallback: string) {
  return error instanceof ApiError ? error.message : fallback;
}

function applyLocked() {
  if (meta.value) meta.value = { ...meta.value, locked: true };
  if (form.value) form.value = { ...form.value, locked: true };
}

onMounted(async () => {
  if (!token.value) {
    linkError.value = "链接无效或已失效";
    return;
  }
  loading.value = true;
  try {
    meta.value = await getAvailabilityMeta(token.value);
  } catch (error) {
    linkError.value = messageFrom(error, "链接无效或已失效");
  } finally {
    loading.value = false;
  }
});

async function enterForm() {
  accessError.value = "";
  successMessage.value = "";
  if (!selectedEmployeeId.value) {
    accessError.value = "请选择姓名";
    return;
  }
  if (!/^\d{4}$/.test(personalCode.value)) {
    accessError.value = "个人码必须是 4 位数字";
    return;
  }
  loading.value = true;
  try {
    const result = await loadAvailability(token.value, {
      employee_id: Number(selectedEmployeeId.value),
      personal_code: personalCode.value,
    });
    form.value = result;
    slots.value = result.slots.map((slot) => ({ ...slot }));
    if (meta.value) {
      meta.value = {
        ...meta.value,
        locked: result.locked,
        shifts: result.shifts,
      };
    }
  } catch (error) {
    const status = error instanceof ApiError ? error.status : 0;
    if (status === 401 || status === 429) {
      personalCode.value = "";
    }
    accessError.value = messageFrom(error, "进入填写失败");
  } finally {
    loading.value = false;
  }
}

function switchEmployee() {
  form.value = null;
  slots.value = [];
  personalCode.value = "";
  successMessage.value = "";
  saveError.value = "";
  accessError.value = "";
}

async function save() {
  if (!form.value) return;
  saveError.value = "";
  successMessage.value = "";
  if (locked.value) {
    saveError.value = "可用时间收集已锁定";
    return;
  }
  saving.value = true;
  try {
    const result = await saveAvailability(token.value, {
      employee_id: form.value.employee_id,
      personal_code: personalCode.value,
      slots: slots.value.map((slot) => ({ ...slot })),
    });
    form.value = {
      ...form.value,
      slots: result.slots,
      submitted: true,
      submitted_at: result.submitted_at,
    };
    slots.value = result.slots.map((slot) => ({ ...slot }));
    successMessage.value = "已提交，可在锁定前继续修改";
  } catch (error) {
    const status = error instanceof ApiError ? error.status : 0;
    if (status === 401 || status === 429) {
      personalCode.value = "";
    }
    if (status === 409) {
      applyLocked();
    }
    saveError.value = messageFrom(error, "保存可用时间失败");
  } finally {
    saving.value = false;
  }
}
</script>

<template>
  <main class="public-page availability-page">
    <section class="public-card">
      <p v-if="linkError" class="invalid-link" role="alert">
        <strong>无法打开收集页</strong>
        <span>{{ linkError }}</span>
      </p>
      <p v-else-if="loading && !meta" class="row-meta">正在加载…</p>
      <template v-else-if="meta">
        <header class="public-header">
          <div>
            <p class="eyebrow">可用时间收集</p>
            <h1>{{ meta.store_name }}</h1>
            <p class="row-meta">{{ meta.week_start }} 至 {{ meta.week_end }}</p>
          </div>
          <span class="badge" :class="{ muted: locked }">
            {{ locked ? "已锁定" : "收集中" }}
          </span>
        </header>

        <form
          v-if="!form"
          data-form="availability-access"
          class="stack access-form"
          @submit.prevent="enterForm"
        >
          <label>
            选择姓名
            <select v-model="selectedEmployeeId" name="employee_id" required>
              <option value="" disabled>请选择</option>
              <option
                v-for="employee in meta.employees"
                :key="employee.id"
                :value="String(employee.id)"
              >
                {{ employee.display_name }}
              </option>
            </select>
          </label>
          <label>
            个人码（4 位数字）
            <input
              v-model="personalCode"
              name="personal_code"
              type="password"
              inputmode="numeric"
              maxlength="4"
              autocomplete="off"
              required
            />
          </label>
          <p v-if="accessError" class="form-error" role="alert">
            {{ accessError }}
          </p>
          <button class="primary-button" type="submit" :disabled="loading">
            {{ loading ? "验证中…" : "进入填写" }}
          </button>
        </form>

        <template v-else>
          <div class="employee-banner">
            <div>
              <strong>{{ form.display_name }}</strong>
              <span class="badge" :class="{ muted: !form.submitted_at }">
                {{ form.submitted_at ? "已提交" : "尚未提交" }}
              </span>
            </div>
            <button class="link-button" type="button" @click="switchEmployee">
              切换员工
            </button>
          </div>

          <p v-if="locked" class="locked-notice">
            已锁定，当前内容为只读状态。
          </p>

          <AvailabilityGrid
            :week-start="form.week_start"
            :shifts="form.shifts"
            :initial="slots"
            :locked="locked"
            @update:slots="slots = $event"
          />

          <p v-if="saveError" class="form-error" role="alert">{{ saveError }}</p>
          <p v-if="successMessage" class="success-message">
            {{ successMessage }}
          </p>
          <div class="save-bar">
            <button
              class="primary-button save-availability"
              type="button"
              :disabled="locked || saving"
              @click="save"
            >
              {{
                locked
                  ? "已锁定，无法保存"
                  : saving
                    ? "保存中…"
                    : "保存可用时间"
              }}
            </button>
          </div>
        </template>
      </template>
    </section>
  </main>
</template>
