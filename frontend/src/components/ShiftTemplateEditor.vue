<script setup lang="ts">
import { computed, ref } from "vue";

import type {
  ShiftTemplateOut,
  ShiftTemplatePayload,
} from "../types/api";
import {
  calculateShiftDuration,
  formatDuration,
} from "../utils/duration";

const props = defineProps<{
  initial: ShiftTemplateOut | null;
  errorMessage?: string;
  pending?: boolean;
}>();

const emit = defineEmits<{
  submit: [payload: ShiftTemplatePayload];
  cancel: [];
}>();

const name = ref(props.initial?.name ?? "");
const startTime = ref(
  (props.initial?.start_time ?? "09:00").slice(0, 5),
);
const endTime = ref((props.initial?.end_time ?? "17:00").slice(0, 5));
const crossesMidnight = ref(props.initial?.crosses_midnight ?? false);
const sortOrder = ref(props.initial?.sort_order ?? 1);
const localError = ref("");

const duration = computed(() =>
  calculateShiftDuration(
    startTime.value,
    endTime.value,
    crossesMidnight.value,
  ),
);

const durationPreview = computed(() =>
  duration.value === null
    ? crossesMidnight.value
      ? "跨日班次的结束时刻必须早于开始时刻"
      : "结束时间必须晚于开始时间"
    : formatDuration(duration.value),
);

function submit() {
  localError.value = "";
  if (!name.value.trim()) {
    localError.value = "请输入班次名称";
    return;
  }
  if (duration.value === null) {
    localError.value = durationPreview.value;
    return;
  }
  emit("submit", {
    name: name.value.trim(),
    start_time: `${startTime.value}:00`,
    end_time: `${endTime.value}:00`,
    crosses_midnight: crossesMidnight.value,
    sort_order: Number(sortOrder.value),
  });
}
</script>

<template>
  <form data-form="shift" class="stack" @submit.prevent="submit">
    <h2>{{ initial ? "编辑班次" : "新增班次" }}</h2>
    <label>
      班次名称
      <input v-model="name" name="name" maxlength="80" required />
    </label>
    <div class="field-grid">
      <label>
        开始时间
        <input v-model="startTime" name="start_time" type="time" required />
      </label>
      <label>
        结束时间
        <input v-model="endTime" name="end_time" type="time" required />
      </label>
    </div>
    <label class="check-row">
      <input
        v-model="crossesMidnight"
        name="crosses_midnight"
        type="checkbox"
      />
      跨午夜
    </label>
    <label>
      显示顺序
      <input
        v-model.number="sortOrder"
        name="sort_order"
        type="number"
        min="0"
        step="1"
      />
    </label>
    <p
      class="duration-preview"
      :class="{ 'form-error': duration === null }"
      data-testid="duration-preview"
    >
      {{ durationPreview }}
    </p>
    <p v-if="localError || errorMessage" class="form-error" role="alert">
      {{ localError || errorMessage }}
    </p>
    <div class="dialog-actions">
      <button class="secondary-button" type="button" @click="emit('cancel')">
        取消
      </button>
      <button class="primary-button" type="submit" :disabled="pending">
        {{ pending ? "保存中…" : "保存班次" }}
      </button>
    </div>
  </form>
</template>
