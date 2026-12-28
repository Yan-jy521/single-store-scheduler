<script setup lang="ts">
import { ref, watch } from "vue";

import type {
  AvailabilitySlot,
  PublicShift,
} from "../types/api";

const props = defineProps<{
  weekStart: string;
  shifts: PublicShift[];
  initial: AvailabilitySlot[];
  locked: boolean;
}>();

const emit = defineEmits<{
  "update:slots": [slots: AvailabilitySlot[]];
}>();

const slots = ref<AvailabilitySlot[]>([]);

function addDays(isoDate: string, offset: number) {
  const [year, month, day] = isoDate.split("-").map(Number);
  return new Date(Date.UTC(year, month - 1, day + offset))
    .toISOString()
    .slice(0, 10);
}

function slotKey(date: string, shiftId: number) {
  return `${date}:${shiftId}`;
}

function reset() {
  const incoming = new Map(
    props.initial.map((slot) => [
      slotKey(slot.date, slot.shift_template_id),
      slot.available,
    ]),
  );
  const next: AvailabilitySlot[] = [];
  for (let offset = 0; offset < 7; offset += 1) {
    const date = addDays(props.weekStart, offset);
    for (const shift of props.shifts) {
      next.push({
        date,
        shift_template_id: shift.id,
        available:
          incoming.get(slotKey(date, shift.id)) ?? false,
      });
    }
  }
  slots.value = next;
}

watch(
  () => [props.weekStart, props.shifts, props.initial],
  reset,
  { immediate: true, deep: true },
);

function publish() {
  emit(
    "update:slots",
    slots.value.map((slot) => ({ ...slot })),
  );
}

function setAll(available: boolean) {
  if (props.locked) return;
  slots.value = slots.value.map((slot) => ({
    ...slot,
    available,
  }));
  publish();
}

function setDay(date: string, available: boolean) {
  if (props.locked) return;
  slots.value = slots.value.map((slot) =>
    slot.date === date ? { ...slot, available } : slot,
  );
  publish();
}

function setSlot(date: string, shiftId: number, available: boolean) {
  if (props.locked) return;
  slots.value = slots.value.map((slot) =>
    slot.date === date && slot.shift_template_id === shiftId
      ? { ...slot, available }
      : slot,
  );
  publish();
}

function dayLabel(date: string) {
  const [year, month, day] = date.split("-").map(Number);
  const weekday = ["周日", "周一", "周二", "周三", "周四", "周五", "周六"][
    new Date(Date.UTC(year, month - 1, day)).getUTCDay()
  ];
  return `${month}月${day}日 ${weekday}`;
}

function getSlots() {
  return slots.value.map((slot) => ({ ...slot }));
}

defineExpose({ getSlots });
</script>

<template>
  <section class="availability-section">
    <div class="batch-actions">
      <button
        class="secondary-button select-all"
        type="button"
        :disabled="locked"
        @click="setAll(true)"
      >
        整周都能上
      </button>
      <button
        class="secondary-button select-none"
        type="button"
        :disabled="locked"
        @click="setAll(false)"
      >
        整周都不能上
      </button>
    </div>

    <div class="availability-grid">
      <article
        v-for="offset in 7"
        :key="offset"
        class="day-card"
      >
        <div class="day-heading">
          <h3>{{ dayLabel(addDays(weekStart, offset - 1)) }}</h3>
          <div class="day-actions">
            <button
              class="link-button day-all"
              type="button"
              :data-date="addDays(weekStart, offset - 1)"
              :disabled="locked"
              @click="setDay(addDays(weekStart, offset - 1), true)"
            >
              当天都行
            </button>
            <button
              class="link-button day-none"
              type="button"
              :data-date="addDays(weekStart, offset - 1)"
              :disabled="locked"
              @click="setDay(addDays(weekStart, offset - 1), false)"
            >
              当天不行
            </button>
          </div>
        </div>
        <label
          v-for="shift in shifts"
          :key="shift.id"
          class="toggle-row"
        >
          <span>
            <strong>{{ shift.name }}</strong>
            <small>
              {{ shift.start_time.slice(0, 5) }}–{{ shift.end_time.slice(0, 5) }}
            </small>
          </span>
          <input
            class="slot-toggle"
            type="checkbox"
            :data-date="addDays(weekStart, offset - 1)"
            :data-shift-id="shift.id"
            :checked="
              slots.find(
                (slot) =>
                  slot.date === addDays(weekStart, offset - 1) &&
                  slot.shift_template_id === shift.id,
              )?.available ?? false
            "
            :disabled="locked"
            @change="
              setSlot(
                addDays(weekStart, offset - 1),
                shift.id,
                ($event.target as HTMLInputElement).checked,
              )
            "
          />
        </label>
      </article>
    </div>
  </section>
</template>
