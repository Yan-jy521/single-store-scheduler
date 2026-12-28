<script setup lang="ts">
import { ref, watch } from "vue";

import { saveRequirements } from "../api/weeks";
import { ApiError } from "../api/http";
import type {
  RequirementInput,
  RequirementOut,
  ShiftTemplateOut,
  WeekWorkspaceOut,
} from "../types/api";

const props = defineProps<{
  weekId: number;
  weekStart: string;
  shifts: ShiftTemplateOut[];
  initial: RequirementOut[];
}>();

const emit = defineEmits<{
  saved: [workspace: WeekWorkspaceOut];
}>();

const counts = ref<Record<string, number>>({});
const errorMessage = ref("");
const pending = ref(false);

function key(date: string, shiftId: number) {
  return `${date}:${shiftId}`;
}

function addDays(isoDate: string, offset: number) {
  const [year, month, day] = isoDate.split("-").map(Number);
  const date = new Date(Date.UTC(year, month - 1, day + offset));
  return date.toISOString().slice(0, 10);
}

function resetFromProps() {
  const next: Record<string, number> = {};
  for (let offset = 0; offset < 7; offset += 1) {
    const date = addDays(props.weekStart, offset);
    for (const shift of props.shifts) {
      next[key(date, shift.id)] = 0;
    }
  }
  for (const item of props.initial) {
    const itemKey = key(item.work_date, item.shift_template_id);
    if (itemKey in next) {
      next[itemKey] = item.required_count;
    }
  }
  counts.value = next;
}

watch(
  () => [props.weekStart, props.shifts, props.initial],
  resetFromProps,
  { immediate: true, deep: true },
);

function clamp(value: number) {
  if (!Number.isFinite(value)) return 0;
  return Math.max(0, Math.min(25, Math.round(value)));
}

function setCount(date: string, shiftId: number, raw: string | number) {
  counts.value[key(date, shiftId)] = clamp(Number(raw));
}

function change(date: string, shiftId: number, delta: number) {
  setCount(
    date,
    shiftId,
    (counts.value[key(date, shiftId)] ?? 0) + delta,
  );
}

function payloadItems(): RequirementInput[] {
  const items: RequirementInput[] = [];
  for (let offset = 0; offset < 7; offset += 1) {
    const date = addDays(props.weekStart, offset);
    for (const shift of props.shifts) {
      items.push({
        work_date: date,
        shift_template_id: shift.id,
        required_count: counts.value[key(date, shift.id)] ?? 0,
      });
    }
  }
  return items;
}

async function save() {
  errorMessage.value = "";
  pending.value = true;
  try {
    const workspace = await saveRequirements(props.weekId, {
      items: payloadItems(),
    });
    emit("saved", workspace);
  } catch (error) {
    errorMessage.value =
      error instanceof ApiError ? error.message : "保存人数需求失败";
  } finally {
    pending.value = false;
  }
}
</script>

<template>
  <section class="section-card requirement-grid">
    <div class="section-heading">
      <div>
        <h2>每周人数需求</h2>
        <p>按日期和班次设置 0–25 人，保存后一次性生效。</p>
      </div>
      <button
        class="primary-button save-requirements"
        type="button"
        :disabled="pending"
        @click="save"
      >
        {{ pending ? "保存中…" : "保存人数需求" }}
      </button>
    </div>
    <p v-if="errorMessage" class="form-error" role="alert">{{ errorMessage }}</p>
    <div class="requirement-days">
      <article
        v-for="offset in 7"
        :key="offset"
        class="requirement-day"
      >
        <h3>{{ addDays(weekStart, offset - 1) }}</h3>
        <div
          v-for="shift in shifts"
          :key="shift.id"
          class="requirement-row"
        >
          <div>
            <strong>{{ shift.name }}</strong>
            <span v-if="!shift.is_active" class="badge muted">已停用</span>
            <span class="row-meta">
              {{ shift.start_time.slice(0, 5) }}–{{ shift.end_time.slice(0, 5) }}
            </span>
          </div>
          <div class="stepper">
            <button
              class="secondary-button minus"
              type="button"
              :data-date="addDays(weekStart, offset - 1)"
              :data-shift-id="shift.id"
              :aria-label="`${shift.name}减少一人`"
              @click="change(addDays(weekStart, offset - 1), shift.id, -1)"
            >
              −
            </button>
            <input
              type="number"
              min="0"
              max="25"
              :value="counts[key(addDays(weekStart, offset - 1), shift.id)] ?? 0"
              :data-date="addDays(weekStart, offset - 1)"
              :data-shift-id="shift.id"
              :aria-label="`${addDays(weekStart, offset - 1)} ${shift.name}人数`"
              @input="
                setCount(
                  addDays(weekStart, offset - 1),
                  shift.id,
                  ($event.target as HTMLInputElement).value,
                )
              "
            />
            <button
              class="secondary-button plus"
              type="button"
              :data-date="addDays(weekStart, offset - 1)"
              :data-shift-id="shift.id"
              :aria-label="`${shift.name}增加一人`"
              @click="change(addDays(weekStart, offset - 1), shift.id, 1)"
            >
              +
            </button>
          </div>
        </div>
      </article>
    </div>
  </section>
</template>
