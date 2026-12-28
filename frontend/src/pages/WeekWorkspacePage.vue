<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { useRoute } from "vue-router";

import { ApiError } from "../api/http";
import AppShell from "../components/AppShell.vue";
import AssignmentPicker from "../components/AssignmentPicker.vue";
import CollectionStatusCard from "../components/CollectionStatusCard.vue";
import ConflictBanner from "../components/ConflictBanner.vue";
import PublishPanel from "../components/PublishPanel.vue";
import RequirementGrid from "../components/RequirementGrid.vue";
import WeekScheduleView from "../components/WeekScheduleView.vue";
import { useWeekWorkspaceStore } from "../stores/weekWorkspace";
import type { ShiftTemplateOut } from "../types/api";

const route = useRoute();
const store = useWeekWorkspaceStore();
const weekId = computed(() => Number(route.params.id));
const actionError = ref("");
const replaceConfirmOpen = ref(false);
const picker = ref<{
  workDate: string;
  shiftTemplate: ShiftTemplateOut;
} | null>(null);

const workspace = computed(() => store.workspace);
const issues = computed(() => {
  const validation = workspace.value?.validation;
  return validation
    ? [...validation.blocking_errors, ...validation.warnings]
    : [];
});

function messageFrom(error: unknown, fallback: string) {
  if (error instanceof ApiError) {
    if (error.code === "NO_PREVIOUS_PUBLISHED_WEEK") {
      return "没有可复制的已发布周";
    }
    return error.message;
  }
  return fallback;
}

async function loadWorkspace() {
  actionError.value = "";
  try {
    await store.load(weekId.value);
  } catch (error) {
    actionError.value = messageFrom(error, "加载排班工作台失败");
  }
}

async function generateFill() {
  actionError.value = "";
  try {
    await store.generate(weekId.value, "fill_gaps");
  } catch (error) {
    actionError.value = messageFrom(error, "自动补齐失败");
  }
}

async function confirmReplace() {
  actionError.value = "";
  replaceConfirmOpen.value = false;
  try {
    await store.generate(weekId.value, "replace");
  } catch (error) {
    actionError.value = messageFrom(error, "清空重排失败");
  }
}

async function copyLastWeek() {
  actionError.value = "";
  try {
    await store.copyPrevious(weekId.value);
  } catch (error) {
    actionError.value = messageFrom(error, "复制上一周失败");
  }
}

async function selectEmployee(employeeId: number) {
  if (!picker.value) return;
  const context = picker.value;
  actionError.value = "";
  try {
    await store.addAssignment(weekId.value, {
      work_date: context.workDate,
      shift_template_id: context.shiftTemplate.id,
      employee_id: employeeId,
    });
    picker.value = null;
  } catch (error) {
    actionError.value = messageFrom(error, "添加员工失败");
  }
}

async function removeSelected(assignmentId: number) {
  actionError.value = "";
  try {
    await store.removeAssignment(weekId.value, assignmentId);
  } catch (error) {
    actionError.value = messageFrom(error, "移除员工失败");
  }
}

onMounted(loadWorkspace);
watch(weekId, () => {
  picker.value = null;
  void loadWorkspace();
});
</script>

<template>
  <AppShell>
    <div class="workspace-topline">
      <div>
        <RouterLink class="back-link" to="/weeks">← 返回排班周</RouterLink>
        <h1 class="page-title">
          {{
            workspace
              ? `${workspace.week.week_start} 排班工作台`
              : "排班工作台"
          }}
        </h1>
      </div>
    </div>

    <p v-if="actionError" class="form-error" role="alert">{{ actionError }}</p>
    <p v-if="store.loading && !workspace" class="row-meta">正在加载…</p>

    <template v-if="workspace">
      <section class="section-card workspace-actions">
        <div class="action-row">
          <button
            class="primary-button generate-fill"
            type="button"
            @click="generateFill"
          >
            自动补齐空缺
          </button>
          <button
            class="secondary-button danger-button generate-replace"
            type="button"
            @click="replaceConfirmOpen = true"
          >
            清空并重排
          </button>
          <button
            class="secondary-button copy-previous"
            type="button"
            @click="copyLastWeek"
          >
            复制上一周
          </button>
        </div>
        <p class="row-meta">
          当前版本：{{
            workspace.week.published_version > 0
              ? `已发布第 ${workspace.week.published_version} 版`
              : "尚未发布"
          }}
          <span v-if="workspace.week.is_dirty" class="dirty-badge">
            有未发布修改
          </span>
        </p>
      </section>

      <ConflictBanner :issues="issues" />

      <PublishPanel
        :workspace="workspace"
        @updated="store.replaceWorkspace"
      />

      <CollectionStatusCard
        :week-id="workspace.week.id"
        :status="workspace.week.collection_status"
        :availability-path="workspace.week.availability_path"
        :availability="workspace.availability"
        @updated="store.replaceWorkspace"
      />

      <section class="section-card">
        <div class="section-heading">
          <div>
            <h2>周排班草稿</h2>
            <p>在手机上点选员工，不需要拖拽。</p>
          </div>
        </div>
        <WeekScheduleView
          :workspace="workspace"
          @pick="picker = $event"
          @remove="removeSelected"
        />
      </section>

      <RequirementGrid
        :week-id="workspace.week.id"
        :week-start="workspace.week.week_start"
        :shifts="workspace.shift_templates"
        :initial="workspace.requirements"
        @saved="store.replaceWorkspace"
      />

      <div v-if="replaceConfirmOpen" class="modal-backdrop">
        <section class="modal-card" role="dialog" aria-modal="true">
          <h2>确认清空并重排</h2>
          <p>当前草稿中的手工调整会被清空，系统将重新生成整周排班。</p>
          <div class="dialog-actions">
            <button
              class="secondary-button"
              type="button"
              @click="replaceConfirmOpen = false"
            >
              取消
            </button>
            <button
              class="primary-button danger-button confirm-replace"
              type="button"
              @click="confirmReplace"
            >
              确认清空重排
            </button>
          </div>
        </section>
      </div>

      <AssignmentPicker
        :open="picker !== null"
        :work-date="picker?.workDate ?? ''"
        :shift-template="picker?.shiftTemplate ?? null"
        :employees="workspace.employees"
        :availability="workspace.availability"
        :minutes="workspace.validation?.employee_minutes ?? {}"
        :assignments="workspace.draft_assignments"
        :shifts="workspace.shift_templates"
        @select="selectEmployee"
        @close="picker = null"
      />
    </template>
  </AppShell>
</template>
