<script setup lang="ts">
import { computed, ref } from "vue";

import { ApiError } from "../api/http";
import {
  lockCollection,
  openCollection,
  resetAvailabilityLink,
} from "../api/weeks";
import type {
  AvailabilityStatusOut,
  CollectionStatus,
  WeekWorkspaceOut,
} from "../types/api";
import CopyTextButton from "./CopyTextButton.vue";

const props = defineProps<{
  weekId: number;
  status: CollectionStatus;
  availabilityPath: string | null;
  availability: AvailabilityStatusOut[];
}>();

const emit = defineEmits<{
  updated: [workspace: WeekWorkspaceOut];
}>();

const errorMessage = ref("");
const pending = ref(false);
const showResetConfirm = ref(false);

const missingNames = computed(() =>
  props.availability
    .filter((item) => !item.submitted)
    .map((item) => item.display_name),
);

const shareUrl = computed(() =>
  props.availabilityPath
    ? new URL(props.availabilityPath, window.location.origin).href
    : "",
);

const reminderText = computed(() =>
  missingNames.value.length
    ? `各位同事好，请以下同事尽快填写本周可用时间：${missingNames.value.join("、")}。谢谢！`
    : "",
);

async function run(action: () => Promise<WeekWorkspaceOut>) {
  errorMessage.value = "";
  pending.value = true;
  try {
    const workspace = await action();
    emit("updated", workspace);
  } catch (error) {
    errorMessage.value =
      error instanceof ApiError ? error.message : "操作失败，请稍后重试";
  } finally {
    pending.value = false;
  }
}

function open() {
  return run(() => openCollection(props.weekId));
}

function lock() {
  return run(() => lockCollection(props.weekId));
}

async function confirmReset() {
  await run(() => resetAvailabilityLink(props.weekId));
  showResetConfirm.value = false;
}
</script>

<template>
  <section class="section-card collection-card">
    <div class="section-heading">
      <div>
        <h2>可用时间收集</h2>
        <p>
          {{
            status === "open"
              ? "正在收集，员工可在锁定前反复修改。"
              : "已锁定，员工仍可查看但不能保存。"
          }}
        </p>
      </div>
      <span class="badge" :class="{ muted: status === 'locked' }">
        {{ status === "open" ? "收集中" : "已锁定" }}
      </span>
    </div>

    <p v-if="errorMessage" class="form-error" role="alert">{{ errorMessage }}</p>

    <div class="collection-actions">
      <CopyTextButton
        v-if="availabilityPath"
        :text="shareUrl"
        label="复制收集链接"
        button-class="copy-link"
      />
      <CopyTextButton
        v-if="missingNames.length"
        :text="reminderText"
        label="复制催填文案"
        button-class="copy-reminder"
      />
      <button
        v-if="status === 'open' && !availabilityPath"
        class="primary-button open-collection"
        type="button"
        :disabled="pending"
        @click="open"
      >
        开启收集
      </button>
      <button
        v-else-if="status === 'open'"
        class="primary-button lock-collection"
        type="button"
        :disabled="pending"
        @click="lock"
      >
        锁定收集
      </button>
      <button
        v-else
        class="primary-button open-collection"
        type="button"
        :disabled="pending"
        @click="open"
      >
        重新开放收集
      </button>
      <button
        v-if="availabilityPath"
        class="secondary-button danger-button reset-link"
        type="button"
        :disabled="pending"
        @click="showResetConfirm = true"
      >
        重置收集链接
      </button>
    </div>

    <div class="submission-summary">
      <span>已提交 {{ availability.length - missingNames.length }} 人</span>
      <span>未提交 {{ missingNames.length }} 人</span>
      <span v-if="missingNames.length">未提交：{{ missingNames.join("、") }}</span>
    </div>

    <div v-if="showResetConfirm" class="modal-backdrop">
      <section class="modal-card" role="dialog" aria-modal="true">
        <h2>确认重置收集链接</h2>
        <p>旧链接会立即失效，已提交的可用时间记录会保留。</p>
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
