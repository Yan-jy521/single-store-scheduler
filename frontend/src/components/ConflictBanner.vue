<script setup lang="ts">
import { computed } from "vue";

import type { IssueOut } from "../types/api";

const props = defineProps<{
  issues: IssueOut[];
}>();

const blockingCodes = new Set([
  "DUPLICATE_ASSIGNMENT",
  "OVERLAPPING_ASSIGNMENT",
]);

const messages: Record<string, string> = {
  OVERLAPPING_ASSIGNMENT: "不能同时上两个重叠班次",
  DUPLICATE_ASSIGNMENT: "同一班次不能重复安排同一员工",
  EMPLOYEE_INACTIVE: "员工已停用",
  SHIFT_INACTIVE: "班次已停用",
  UNAVAILABLE_OR_UNSUBMITTED: "未提交或标记不可用",
  OVER_WEEKLY_HOURS: "超过员工周工时上限",
  UNDERSTAFFED: "班次人数不足",
  OVERSTAFFED: "班次人数超出需求",
};

function issueText(issue: IssueOut) {
  const prefix =
    issue.work_date && issue.shift_template_id
      ? `${issue.work_date} · `
      : issue.work_date
        ? `${issue.work_date} · `
        : "";
  return `${prefix}${messages[issue.code] ?? issue.message}`;
}

function uniqueIssues(issues: IssueOut[]) {
  const seen = new Set<string>();
  return issues.filter((issue) => {
    const key = [
      issue.code,
      issue.work_date,
      issue.shift_template_id,
      issue.employee_id,
    ].join(":");
    if (seen.has(key)) return false;
    seen.add(key);
    return true;
  });
}

const blocking = computed(() =>
  uniqueIssues(props.issues.filter((issue) => blockingCodes.has(issue.code))),
);
const warnings = computed(() =>
  uniqueIssues(props.issues.filter((issue) => !blockingCodes.has(issue.code))),
);
</script>

<template>
  <section v-if="issues.length" class="conflict-banner">
    <div
      v-if="blocking.length"
      class="issue-panel blocking-panel"
      data-severity="blocking"
    >
      <h2>必须处理</h2>
      <ul>
        <li v-for="issue in blocking" :key="issueText(issue)">
          {{ issueText(issue) }}
        </li>
      </ul>
    </div>
    <div
      v-if="warnings.length"
      class="issue-panel warning-panel"
      data-severity="warning"
    >
      <h2>发布前需确认</h2>
      <ul>
        <li v-for="issue in warnings" :key="issueText(issue)">
          {{ issueText(issue) }}
        </li>
      </ul>
    </div>
  </section>
  <section v-else class="conflict-banner clean-banner">
    当前没有冲突，可以继续调整或发布。
  </section>
</template>
