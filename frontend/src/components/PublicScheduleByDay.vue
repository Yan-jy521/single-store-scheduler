<script setup lang="ts">
import type { PublicScheduleOut } from "../types/api";

defineProps<{
  schedule: PublicScheduleOut;
}>();
</script>

<template>
  <div class="public-days">
    <article
      v-for="day in schedule.days"
      :key="day.date"
      class="public-day-card"
    >
      <h3>{{ day.date }}</h3>
      <p v-if="!day.shifts.length" class="row-meta">当天暂无排班</p>
      <div
        v-for="shift in day.shifts"
        :key="shift.shift_template_id"
        class="public-shift-row"
      >
        <div>
          <strong>{{ shift.name }}</strong>
          <small>{{ shift.start_time }}–{{ shift.end_time }}</small>
        </div>
        <div class="public-employees">
          <span
            v-for="employee in shift.employees"
            :key="employee.employee_id"
            class="employee-name"
          >
            {{ employee.display_name }}
          </span>
          <span v-if="!shift.employees.length" class="row-meta">暂无安排</span>
        </div>
      </div>
    </article>
  </div>
</template>
