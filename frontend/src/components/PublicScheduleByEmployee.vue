<script setup lang="ts">
import type { PublicScheduleOut } from "../types/api";
import { formatDuration } from "../utils/duration";

defineProps<{
  schedule: PublicScheduleOut;
}>();
</script>

<template>
  <div class="public-employees-view">
    <article
      v-for="employee in schedule.employees"
      :key="employee.employee_id"
      class="public-employee-card"
    >
      <div class="section-heading">
        <h3>{{ employee.display_name }}</h3>
        <span class="badge">
          预计 {{ formatDuration(employee.total_minutes) }}
        </span>
      </div>
      <p v-if="!employee.assignments.length" class="row-meta">
        本周暂无排班
      </p>
      <ul v-else class="employee-assignment-list">
        <li v-for="assignment in employee.assignments" :key="`${assignment.date}:${assignment.shift_template_id}`">
          <strong>{{ assignment.date }}</strong>
          <span>
            {{ assignment.shift_name }} · {{ assignment.start_time }}–{{ assignment.end_time }}
          </span>
        </li>
      </ul>
    </article>
  </div>
</template>
