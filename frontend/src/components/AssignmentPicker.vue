<script setup lang="ts">
import { computed } from "vue";

import type {
  AvailabilityStatusOut,
  DraftAssignmentOut,
  EmployeeOut,
  ShiftTemplateOut,
} from "../types/api";
import { formatDuration } from "../utils/duration";

const props = defineProps<{
  open: boolean;
  workDate: string;
  shiftTemplate: ShiftTemplateOut | null;
  employees: EmployeeOut[];
  availability: AvailabilityStatusOut[];
  minutes: Record<string, number>;
  assignments: DraftAssignmentOut[];
  shifts: ShiftTemplateOut[];
}>();

const emit = defineEmits<{
  select: [employeeId: number];
  close: [];
}>();

function parseClock(value: string) {
  const [hours, minutes] = value.split(":").map(Number);
  return hours * 60 + minutes;
}

function dayOrdinal(dateText: string) {
  const [year, month, day] = dateText.split("-").map(Number);
  return Math.floor(Date.UTC(year, month - 1, day) / 86400000);
}

function intervalFor(dateText: string, shift: ShiftTemplateOut) {
  const start = dayOrdinal(dateText) * 1440 + parseClock(shift.start_time);
  return { start, end: start + shift.duration_minutes };
}

function overlaps(a: { start: number; end: number }, b: { start: number; end: number }) {
  return a.start < b.end && b.start < a.end;
}

const availabilityMap = computed(
  () => new Map(props.availability.map((item) => [item.employee_id, item])),
);

function candidateWarnings(employee: EmployeeOut) {
  const labels: string[] = [];
  let blocking = false;
  if (!employee.is_active) {
    labels.push("已停用");
    return { labels, blocking };
  }
  const status = availabilityMap.value.get(employee.id);
  if (!status?.submitted) {
    labels.push("未提交");
  }
  const currentMinutes = Number(props.minutes[String(employee.id)] ?? 0);
  if (
    props.shiftTemplate &&
    employee.max_weekly_hours !== null &&
    currentMinutes + props.shiftTemplate.duration_minutes >
      employee.max_weekly_hours * 60
  ) {
    labels.push("将超过周工时上限");
  }
  if (!props.shiftTemplate) return { labels, blocking };

  const duplicate = props.assignments.some(
    (item) =>
      item.work_date === props.workDate &&
      item.shift_template_id === props.shiftTemplate!.id &&
      item.employee_id === employee.id,
  );
  if (duplicate) {
    labels.push("已在本班次");
    blocking = true;
  }

  const candidateInterval = intervalFor(props.workDate, props.shiftTemplate);
  const overlap = props.assignments.some((assignment) => {
    if (assignment.employee_id !== employee.id) return false;
    const shift = props.shifts.find(
      (item) => item.id === assignment.shift_template_id,
    );
    if (!shift) return false;
    return overlaps(
      candidateInterval,
      intervalFor(assignment.work_date, shift),
    );
  });
  if (overlap) {
    labels.push("时间重叠");
    blocking = true;
  }
  return { labels, blocking };
}

const activeEmployees = computed(() =>
  props.employees.filter((employee) => employee.is_active),
);
const inactiveEmployees = computed(() =>
  props.employees.filter((employee) => !employee.is_active),
);

function statusText(employee: EmployeeOut) {
  if (!employee.is_active) return "已停用";
  return availabilityMap.value.get(employee.id)?.submitted
    ? "已提交"
    : "未提交";
}

function weeklyHours(employee: EmployeeOut) {
  return formatDuration(Number(props.minutes[String(employee.id)] ?? 0));
}

function select(employee: EmployeeOut) {
  if (candidateWarnings(employee).blocking) return;
  emit("select", employee.id);
}
</script>

<template>
  <div v-if="open" class="modal-backdrop">
    <section class="modal-card picker-card" role="dialog" aria-modal="true">
      <div class="section-heading">
        <div>
          <h2>
            {{ workDate }} · {{ shiftTemplate?.name }}
          </h2>
          <p>按可用时间、工时和冲突点选员工。</p>
        </div>
        <button class="icon-button" type="button" aria-label="关闭" @click="emit('close')">
          ×
        </button>
      </div>

      <div class="picker-section">
        <h3>在职员工</h3>
        <button
          v-for="employee in activeEmployees"
          :key="employee.id"
          class="employee-option"
          :data-employee-id="employee.id"
          type="button"
          :disabled="candidateWarnings(employee).blocking"
          @click="select(employee)"
        >
          <span class="option-main">
            <strong>{{ employee.display_name }}</strong>
            <small>
              可用时间：{{ statusText(employee) }} · 本周：{{ weeklyHours(employee) }}
            </small>
          </span>
          <span class="option-warnings">
            <span
              v-for="warning in candidateWarnings(employee).labels"
              :key="warning"
              class="warning-tag"
            >
              {{ warning }}
            </span>
            <span
              v-if="!candidateWarnings(employee).labels.length"
              class="ok-tag"
            >
              可安排
            </span>
          </span>
        </button>
      </div>

      <div v-if="inactiveEmployees.length" class="picker-section inactive-section">
        <h3>已停用员工</h3>
        <button
          v-for="employee in inactiveEmployees"
          :key="employee.id"
          class="employee-option"
          :data-employee-id="employee.id"
          type="button"
          :disabled="candidateWarnings(employee).blocking"
          @click="select(employee)"
        >
          <span class="option-main">
            <strong>{{ employee.display_name }}</strong>
            <small>已停用员工 · 可手动排入但需确认</small>
          </span>
          <span class="option-warnings">
            <span
              v-for="warning in candidateWarnings(employee).labels"
              :key="warning"
              class="warning-tag"
            >
              {{ warning }}
            </span>
          </span>
        </button>
      </div>
    </section>
  </div>
</template>
