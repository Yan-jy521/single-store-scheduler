<script setup lang="ts">
import { computed, ref } from "vue";

import {
  publishWeek,
  resetScheduleLink,
  weekImageUrl,
} from "../api/publishing";
import { ApiError } from "../api/http";
import type { IssueOut, WeekWorkspaceOut } from "../types/api";
import CopyTextButton from "./CopyTextButton.vue";

const props = defineProps<{
  workspace: WeekWorkspaceOut;
}>();

const emit = defineEmits<{
  updated: [workspace: WeekWorkspaceOut];
}>();

const warningMessages: Record<string, string> = {
  EMPLOYEE_INACTIVE: "员工已停用",
  SHIFT_INACTIVE: "班次已停用",
  UNAVAILABLE_OR_UNSUBMITTED: "未提交或标记不可用",
  OVER_WEEKLY_HOURS: "超过员工周工时上限",
  UNDERSTAFFED: "班次人数不足",
  OVERSTAFFED: "班次人数超出需求",
};

const pending = ref(false);
const errorMessage = ref("");
const successMessage = ref("");
const showWarningConfirm = ref(false);
const showResetConfirm = ref(false);

const blockingErrors = computed(
  () => props.workspace.validation?.blocking_errors ?? [],
);
const warnings = computed(() => props.workspace.validation?.warnings ?? []);
const published = computed(
  () =>
    props.workspace.week.published_version > 0 &&
    Boolean(props.workspace.week.schedule_path),
);
const scheduleUrl = computed(() =>
  props.workspace.week.schedule_path
    ? new URL(
        props.workspace.week.schedule_path,
        window.location.origin,
      ).href
    : "",
);
const groupMessage = computed(() =>
  published.value
    ? `【${props.workspace.store.name}】${props.workspace.week.week_start} 周班表已发布，请查看：${scheduleUrl.value}`
    : "",
);
const imageUrl = computed(() =>
  weekImageUrl(props.workspace.week.id),
);

function issueText(issue: IssueOut) {
  const text = warningMessages[issue.code] ?? issue.message;
  const context = issue.work_date
    ? `${issue.work_date}${issue.shift_template_id ? ` · 班次 ${issue.shift_template_id}` : ""}：`
    : "";
  return `${context}${text}`;
}

function messageFrom(error: unknown, fallback: string) {
  return error instanceof ApiError ? error.message : fallback;
}

async function doPublish(acknowledge: boolean) {
  errorMessage.value = "";
  successMessage.value = "";
  pending.value = true;
  try {
    const updated = await publishWeek(props.workspace.week.id, {
      acknowledge_warnings: acknowledge,
    });
    successMessage.value = `已发布第 ${updated.week.published_version} 版`;
    emit("updated", updated);
  } catch (error) {
    errorMessage.value = messageFrom(error, "发布班表失败");
  } finally {
    pending.value = false;
  }
}

async function requestPublish() {
  errorMessage.value = "";
  successMessage.value = "";
  if (blockingErrors.value.length) {
    errorMessage.value = "请先处理阻断错误，再发布班表";
    return;
  }
  if (warnings.value.length) {
    showWarningConfirm.value = true;
    return;
  }
  await doPublish(false);
}

async function confirmWarnings() {
  showWarningConfirm.value = false;
  await doPublish(true);
}

async function confirmReset() {
  errorMessage.value = "";
  successMessage.value = "";
  pending.value = true;
  try {
    const updated = await resetScheduleLink(props.workspace.week.id);
    showResetConfirm.value = false;
    successMessage.value = "班表链接已重置，旧链接已失效";
    emit("updated", updated);
  } catch (error) {
    errorMessage.value = messageFrom(error, "重置班表链接失败");
  } finally {
    pending.value = false;
  }
}
</script>

<template>
  <section class="section-card publish-panel">
    <div class="section-heading">
      <div>
        <h2>发布班表</h2>
        <p>
          {{
            workspace.week.published_version > 0
              ? `已发布第 ${workspace.week.published_version} 版`
              : "尚未发布"
          }}
          <span v-if="workspace.week.is_dirty" class="dirty-badge">
            有未发布修改
          </span>
        </p>
      </div>
      <button
        class="primary-button publish"
        type="button"
        :disabled="pending || blockingErrors.length > 0"
        @click="requestPublish"
      >
        {{
          pending
            ? "处理中…"
            : workspace.week.published_version > 0
              ? "重新发布"
              : "发布班表"
        }}
      </button>
    </div>

    <div v-if="blockingErrors.length" class="publish-alert blocking-panel">
      <strong>存在 {{ blockingErrors.length }} 项阻断错误</strong>
      <ul>
        <li v-for="issue in blockingErrors" :key="issueText(issue)">
          {{ issueText(issue) }}
        </li>
      </ul>
    </div>
    <div v-else-if="warnings.length" class="publish-alert warning-panel">
      <strong>有 {{ warnings.length }} 项警告，发布前需要确认</strong>
      <ul>
        <li v-for="issue in warnings" :key="issueText(issue)">
          {{ issueText(issue) }}
        </li>
      </ul>
    </div>

    <p v-if="errorMessage" class="form-error" role="alert">{{ errorMessage }}</p>
    <p v-if="successMessage" class="success-message">{{ successMessage }}</p>

    <div v-if="published" class="published-actions">
      <RouterLink class="secondary-button view-public-link" :to="workspace.week.schedule_path!">
        查看已发布班表
      </RouterLink>
      <a
        class="secondary-button download-image"
        :href="imageUrl"
        target="_blank"
        rel="noopener"
      >
        下载班表图片
      </a>
      <CopyTextButton
        :text="scheduleUrl"
        label="复制班表链接"
        button-class="copy-schedule-link"
      />
      <CopyTextButton
        :text="groupMessage"
        label="复制群消息文案"
        button-class="copy-group-text"
      />
      <button
        class="secondary-button danger-button reset-schedule-link"
        type="button"
        :disabled="pending"
        @click="showResetConfirm = true"
      >
        重置班表链接
      </button>
    </div>

    <div v-if="showWarningConfirm" class="modal-backdrop">
      <section class="modal-card" role="dialog" aria-modal="true">
        <h2>确认警告并发布</h2>
        <p>以下警告将在确认后一并发布：</p>
        <ul class="confirmation-list">
          <li v-for="issue in warnings" :key="issueText(issue)">
            {{ issueText(issue) }}
          </li>
        </ul>
        <div class="dialog-actions">
          <button
            class="secondary-button"
            type="button"
            @click="showWarningConfirm = false"
          >
            返回检查
          </button>
          <button
            class="primary-button confirm-warnings"
            type="button"
            :disabled="pending"
            @click="confirmWarnings"
          >
            确认警告并发布
          </button>
        </div>
      </section>
    </div>

    <div v-if="showResetConfirm" class="modal-backdrop">
      <section class="modal-card" role="dialog" aria-modal="true">
        <h2>确认重置班表链接</h2>
        <p>旧链接会立即失效，新的链接会继续展示最新已发布版本。</p>
        <div class="dialog-actions">
          <button
            class="secondary-button"
            type="button"
            @click="showResetConfirm = false"
          >
            取消
          </button>
          <button
            class="primary-button danger-button confirm-reset-link"
            type="button"
            :disabled="pending"
            @click="confirmReset"
          >
            确认重置
          </button>
        </div>
      </section>
    </div>
  </section>
</template>
