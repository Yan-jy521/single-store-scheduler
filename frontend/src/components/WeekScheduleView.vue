<script setup lang="ts">
import { computed, ref } from "vue";

import type {
  DraftAssignmentOut,
  ShiftTemplateOut,
  WeekWorkspaceOut,
} from "../types/api";
import { formatDuration } from "../utils/duration";

const props = defineProps<{
  workspace: WeekWorkspaceOut;
}>();

const emit = defineEmits<{
  pick: [
    payload: {
      workDate: string;
      shiftTemplate: ShiftTemplateOut;
    },
  ];
  remove: [assignmentId: number];
}>();

const confirmingAssignmentId = ref<number | null>(null);

function addDays(isoDate: string, offset: number) {
  const [year, month, day] = isoDate.split("-").map(Number);
  return new Date(Date.UTC(year, month - 1, day + offset))
    .toISOString()
    .slice(0, 10);
}

const days = computed(() =>
  Array.from({ length: 7 }, (_, offset) => {
    const date = addDays(props.workspace.week.week_start, offset);
    const requirements = props.workspace.requirements
      .filter((item) => item.work_date === date)
      .map((requirement) => {
        const shift = props.workspace.shift_templates.find(
          (item) => item.id === requirement.shift_template_id,
        );
        if (!shift) return null;
        return {
          shift,
          requiredCount: requirement.required_count,
          assignments: props.workspace.draft_assignments.filter(
            (item) =>
              item.work_date === date &&
              item.shift_template_id === shift.id,
          ),
        };
      })
      .filter((item): item is NonNullable<typeof item> => item !== null)
      .sort((a, b) => a.shift.sort_order - b.shift.sort_order);
    return { date, requirements };
  }),
);

function employeeName(employeeId: number) {
  return (
    props.workspace.employees.find((item) => item.id === employeeId)
      ?.display_name ?? `员工 #${employeeId}`
  );
}

function employeeActive(employeeId: number) {
  return (
    props.workspace.employees.find((item) => item.id === employeeId)
      ?.is_active ?? false
  );
}

function employeeMinutes(employeeId: number) {
  const raw =
    props.workspace.validation?.employee_minutes[String(employeeId)] ?? 0;
  return Number(raw) || 0;
}

function confirmRemove(assignment: DraftAssignmentOut) {
  confirmingAssignmentId.value = assignment.id;
}

function finishRemove(assignmentId: number) {
  confirmingAssignmentId.value = null;
  emit("remove", assignmentId);
}
</script>

<template>
  <div class="week-schedule">
    <section class="hours-summary">
      <h2>员工预计工时</h2>
      <div class="hours-list">
        <span
          v-for="employee in workspace.employees"
          :key="employee.id"
          class="hours-pill"
          :class="{ muted: !employee.is_active }"
        >
          {{ employee.display_name }} · {{ formatDuration(employeeMinutes(employee.id)) }}
        </span>
      </div>
    </section>

    <section class="schedule-days">
      <article
        v-for="day in days"
        :key="day.date"
        class="day-card schedule-day"
      >
        <h2>{{ day.date }}</h2>
        <p v-if="!day.requirements.length" class="row-meta">
          当天暂无班次需求
        </p>
        <div
          v-for="row in day.requirements"
          :key="row.shift.id"
          class="schedule-shift"
        >
          <div class="shift-heading">
            <div>
              <strong>{{ row.shift.name }}</strong>
              <small>
                {{ row.shift.start_time.slice(0, 5) }}–{{ row.shift.end_time.slice(0, 5) }}
              </small>
            </div>
            <span class="requirement-count">
              {{ row.assignments.length }}/{{ row.requiredCount }} 人
            </span>
          </div>

          <div class="assignment-chips">
            <div
              v-for="assignment in row.assignments"
              :key="assignment.id"
              class="assignment-chip"
              :class="{ pending: confirmingAssignmentId === assignment.id }"
            >
              <span
                class="chip-name"
                :class="{ inactive: !employeeActive(assignment.employee_id) }"
              >
                {{ employeeName(assignment.employee_id) }}
              </span>
              <template v-if="confirmingAssignmentId === assignment.id">
                <button
                  class="link-button"
                  type="button"
                  @click="confirmingAssignmentId = null"
                >
                  取消
                </button>
                <button
                  class="link-button danger-text confirm-remove"
                  type="button"
                  :data-assignment-id="assignment.id"
                  @click="finishRemove(assignment.id)"
                >
                  确认移除
                </button>
              </template>
              <button
                v-else
                class="icon-button remove-assignment"
                type="button"
                :data-assignment-id="assignment.id"
                :aria-label="`移除${employeeName(assignment.employee_id)}`"
                @click="confirmRemove(assignment)"
              >
                ×
              </button>
            </div>

            <button
              class="secondary-button add-assignment"
              type="button"
              :data-date="day.date"
              :data-shift-id="row.shift.id"
              @click="
                emit('pick', {
                  workDate: day.date,
                  shiftTemplate: row.shift,
                })
              "
            >
              + 添加员工
            </button>
          </div>
        </div>
      </article>
    </section>
  </div>
</template>
