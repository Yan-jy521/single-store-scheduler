<script setup lang="ts">
import { ref } from "vue";

import type {
  EmployeeCreatePayload,
  EmployeeOut,
  EmployeeUpdatePayload,
} from "../types/api";

const props = defineProps<{
  initial: EmployeeOut | null;
  errorMessage?: string;
  pending?: boolean;
}>();

const emit = defineEmits<{
  submit: [payload: EmployeeCreatePayload | EmployeeUpdatePayload];
  cancel: [];
}>();

const displayName = ref(props.initial?.display_name ?? "");
const personalCode = ref("");
const maxWeeklyHours = ref<number | string>(
  props.initial?.max_weekly_hours ?? "",
);
const localError = ref("");

function submit() {
  localError.value = "";
  const name = displayName.value.trim();
  if (!name) {
    localError.value = "请输入员工显示名";
    return;
  }
  if (!props.initial && !/^\d{4}$/.test(personalCode.value)) {
    localError.value = "个人码必须是 4 位数字";
    return;
  }
  const rawLimit = maxWeeklyHours.value;
  const limit =
    rawLimit === "" || rawLimit === null ? null : Number(rawLimit);
  if (limit !== null && (!Number.isInteger(limit) || limit < 1 || limit > 80)) {
    localError.value = "周工时上限必须是 1–80 的整数";
    return;
  }

  if (props.initial) {
    emit("submit", {
      display_name: name,
      max_weekly_hours: limit,
    } satisfies EmployeeUpdatePayload);
  } else {
    emit("submit", {
      display_name: name,
      personal_code: personalCode.value,
      max_weekly_hours: limit,
    } satisfies EmployeeCreatePayload);
  }
}
</script>

<template>
  <form data-form="employee" class="stack" @submit.prevent="submit">
    <h2>{{ initial ? "编辑员工" : "新增员工" }}</h2>
    <label>
      显示名
      <input
        v-model="displayName"
        name="display_name"
        maxlength="80"
        required
      />
    </label>
    <label v-if="!initial">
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
    <label>
      每周最多工时（1–80 小时，可留空）
      <input
        v-model="maxWeeklyHours"
        name="max_weekly_hours"
        type="number"
        min="1"
        max="80"
        step="1"
      />
    </label>
    <p v-if="localError || errorMessage" class="form-error" role="alert">
      {{ localError || errorMessage }}
    </p>
    <div class="dialog-actions">
      <button class="secondary-button" type="button" @click="emit('cancel')">
        取消
      </button>
      <button class="primary-button" type="submit" :disabled="pending">
        {{ pending ? "保存中…" : "保存员工" }}
      </button>
    </div>
  </form>
</template>
