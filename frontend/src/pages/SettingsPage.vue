<script setup lang="ts">
import { onMounted, ref } from "vue";

import {
  activateEmployee,
  createEmployee,
  deactivateEmployee,
  listEmployees,
  resetPersonalCode,
  updateEmployee,
} from "../api/employees";
import { ApiError } from "../api/http";
import {
  activateShiftTemplate,
  createShiftTemplate,
  deactivateShiftTemplate,
  listShiftTemplates,
  updateShiftTemplate,
} from "../api/shiftTemplates";
import AppShell from "../components/AppShell.vue";
import EmployeeEditor from "../components/EmployeeEditor.vue";
import ShiftTemplateEditor from "../components/ShiftTemplateEditor.vue";
import { useAuthStore } from "../stores/auth";
import type {
  EmployeeCreatePayload,
  EmployeeOut,
  EmployeeUpdatePayload,
  ShiftTemplateOut,
  ShiftTemplatePayload,
} from "../types/api";
import { formatDuration } from "../utils/duration";

const auth = useAuthStore();
const storeName = ref(auth.manager?.store_name ?? "");
const storeError = ref("");
const storeMessage = ref("");
const employees = ref<EmployeeOut[]>([]);
const shifts = ref<ShiftTemplateOut[]>([]);
const loadError = ref("");

const employeeDialogOpen = ref(false);
const editingEmployee = ref<EmployeeOut | null>(null);
const employeeError = ref("");
const employeePending = ref(false);

const shiftDialogOpen = ref(false);
const editingShift = ref<ShiftTemplateOut | null>(null);
const shiftError = ref("");
const shiftPending = ref(false);

const confirmTarget = ref<
  | { kind: "employee" | "shift"; id: number; name: string; active: boolean }
  | null
>(null);
const confirmError = ref("");
const actionPending = ref(false);

const resetTarget = ref<EmployeeOut | null>(null);
const resetCode = ref("");
const resetError = ref("");
const resetPending = ref(false);

function messageFrom(error: unknown, fallback: string) {
  return error instanceof ApiError ? error.message : fallback;
}

async function loadAll() {
  loadError.value = "";
  try {
    const [employeeData, shiftData] = await Promise.all([
      listEmployees(true),
      listShiftTemplates(true),
    ]);
    employees.value = employeeData;
    shifts.value = shiftData;
  } catch (error) {
    loadError.value = messageFrom(error, "加载设置失败");
  }
}

async function saveStoreName() {
  storeError.value = "";
  storeMessage.value = "";
  try {
    await auth.renameStore(storeName.value.trim());
    storeName.value = auth.manager?.store_name ?? storeName.value;
    storeMessage.value = "门店名称已更新";
  } catch (error) {
    storeError.value = messageFrom(error, "保存门店名称失败");
  }
}

function openCreateEmployee() {
  editingEmployee.value = null;
  employeeError.value = "";
  employeeDialogOpen.value = true;
}

function openEditEmployee(employee: EmployeeOut) {
  editingEmployee.value = employee;
  employeeError.value = "";
  employeeDialogOpen.value = true;
}

async function saveEmployee(
  payload: EmployeeCreatePayload | EmployeeUpdatePayload,
) {
  employeeError.value = "";
  employeePending.value = true;
  try {
    if (editingEmployee.value) {
      await updateEmployee(
        editingEmployee.value.id,
        payload as EmployeeUpdatePayload,
      );
    } else {
      await createEmployee(payload as EmployeeCreatePayload);
    }
    employeeDialogOpen.value = false;
    await loadAll();
  } catch (error) {
    employeeError.value = messageFrom(error, "保存员工失败");
  } finally {
    employeePending.value = false;
  }
}

function openResetCode(employee: EmployeeOut) {
  resetTarget.value = employee;
  resetCode.value = "";
  resetError.value = "";
}

async function submitResetCode() {
  if (!resetTarget.value) return;
  if (!/^\d{4}$/.test(resetCode.value)) {
    resetError.value = "个人码必须是 4 位数字";
    return;
  }
  resetError.value = "";
  resetPending.value = true;
  try {
    await resetPersonalCode(resetTarget.value.id, {
      personal_code: resetCode.value,
    });
    resetTarget.value = null;
    resetCode.value = "";
    await loadAll();
  } catch (error) {
    resetError.value = messageFrom(error, "重置个人码失败");
  } finally {
    resetPending.value = false;
  }
}

function askToggleEmployee(employee: EmployeeOut) {
  confirmTarget.value = {
    kind: "employee",
    id: employee.id,
    name: employee.display_name,
    active: employee.is_active,
  };
  confirmError.value = "";
}

function askToggleShift(shift: ShiftTemplateOut) {
  confirmTarget.value = {
    kind: "shift",
    id: shift.id,
    name: shift.name,
    active: shift.is_active,
  };
  confirmError.value = "";
}

async function confirmToggle() {
  if (!confirmTarget.value) return;
  const target = confirmTarget.value;
  actionPending.value = true;
  confirmError.value = "";
  try {
    if (target.kind === "employee") {
      if (target.active) {
        await deactivateEmployee(target.id);
      } else {
        await activateEmployee(target.id);
      }
    } else if (target.active) {
      await deactivateShiftTemplate(target.id);
    } else {
      await activateShiftTemplate(target.id);
    }
    confirmTarget.value = null;
    await loadAll();
  } catch (error) {
    confirmError.value = messageFrom(error, "操作失败");
  } finally {
    actionPending.value = false;
  }
}

function openCreateShift() {
  editingShift.value = null;
  shiftError.value = "";
  shiftDialogOpen.value = true;
}

function openEditShift(shift: ShiftTemplateOut) {
  editingShift.value = shift;
  shiftError.value = "";
  shiftDialogOpen.value = true;
}

async function saveShift(payload: ShiftTemplatePayload) {
  shiftError.value = "";
  shiftPending.value = true;
  try {
    if (editingShift.value) {
      await updateShiftTemplate(editingShift.value.id, payload);
    } else {
      await createShiftTemplate(payload);
    }
    shiftDialogOpen.value = false;
    await loadAll();
  } catch (error) {
    shiftError.value = messageFrom(error, "保存班次失败");
  } finally {
    shiftPending.value = false;
  }
}

onMounted(loadAll);
</script>

<template>
  <AppShell>
    <h1 class="page-title">门店设置</h1>
    <p v-if="loadError" class="form-error" role="alert">{{ loadError }}</p>

    <section class="section-card store-settings">
      <h2>门店名称</h2>
      <div class="inline-form">
        <label>
          门店名称
          <input v-model="storeName" name="store_name" maxlength="120" />
        </label>
        <button class="primary-button save-store" type="button" @click="saveStoreName">
          保存门店名称
        </button>
      </div>
      <p v-if="storeError" class="form-error" role="alert">{{ storeError }}</p>
      <p v-if="storeMessage" class="success-message">{{ storeMessage }}</p>
    </section>

    <section class="section-card">
      <div class="section-heading">
        <div>
          <h2>员工</h2>
          <p>最多 25 名在职员工；停用记录仍保留历史。</p>
        </div>
        <button class="primary-button add-employee" type="button" @click="openCreateEmployee">
          新增员工
        </button>
      </div>
      <div class="entity-list">
        <article
          v-for="employee in employees"
          :key="employee.id"
          class="entity-row"
        >
          <div>
            <strong>{{ employee.display_name }}</strong>
            <span
              class="badge"
              :class="{ muted: !employee.is_active }"
            >
              {{ employee.is_active ? "在职" : "已停用" }}
            </span>
            <p class="row-meta">
              周工时上限：{{ employee.max_weekly_hours ?? "不限" }}
            </p>
          </div>
          <div class="row-actions">
            <button class="secondary-button edit-employee" type="button" @click="openEditEmployee(employee)">
              编辑
            </button>
            <button class="secondary-button reset-code" type="button" @click="openResetCode(employee)">
              重置个人码
            </button>
            <button
              class="secondary-button"
              :class="employee.is_active ? 'deactivate-employee danger-button' : 'activate-employee'"
              type="button"
              @click="askToggleEmployee(employee)"
            >
              {{ employee.is_active ? "停用" : "启用" }}
            </button>
          </div>
        </article>
      </div>
    </section>

    <section class="section-card">
      <div class="section-heading">
        <div>
          <h2>班次模板</h2>
          <p>最多 10 个启用班次，支持跨午夜。</p>
        </div>
        <button class="primary-button add-shift" type="button" @click="openCreateShift">
          新增班次
        </button>
      </div>
      <div class="entity-list">
        <article v-for="shift in shifts" :key="shift.id" class="entity-row">
          <div>
            <strong>{{ shift.name }}</strong>
            <span class="badge" :class="{ muted: !shift.is_active }">
              {{ shift.is_active ? "启用" : "已停用" }}
            </span>
            <p class="row-meta">
              {{ shift.start_time.slice(0, 5) }}–{{ shift.end_time.slice(0, 5) }}
              · {{ formatDuration(shift.duration_minutes) }}
            </p>
          </div>
          <div class="row-actions">
            <button class="secondary-button edit-shift" type="button" @click="openEditShift(shift)">
              编辑
            </button>
            <button
              class="secondary-button"
              :class="shift.is_active ? 'deactivate-shift danger-button' : 'activate-shift'"
              type="button"
              @click="askToggleShift(shift)"
            >
              {{ shift.is_active ? "停用" : "启用" }}
            </button>
          </div>
        </article>
      </div>
    </section>

    <div v-if="employeeDialogOpen" class="modal-backdrop">
      <section class="modal-card" role="dialog" aria-modal="true">
        <EmployeeEditor
          :initial="editingEmployee"
          :error-message="employeeError"
          :pending="employeePending"
          @submit="saveEmployee"
          @cancel="employeeDialogOpen = false"
        />
      </section>
    </div>

    <div v-if="shiftDialogOpen" class="modal-backdrop">
      <section class="modal-card" role="dialog" aria-modal="true">
        <ShiftTemplateEditor
          :initial="editingShift"
          :error-message="shiftError"
          :pending="shiftPending"
          @submit="saveShift"
          @cancel="shiftDialogOpen = false"
        />
      </section>
    </div>

    <div v-if="resetTarget" class="modal-backdrop">
      <section class="modal-card" role="dialog" aria-modal="true">
        <h2>重置 {{ resetTarget.display_name }} 的个人码</h2>
        <form data-form="reset-code" class="stack" @submit.prevent="submitResetCode">
          <label>
            新个人码（4 位数字）
            <input
              v-model="resetCode"
              name="reset_personal_code"
              type="password"
              inputmode="numeric"
              maxlength="4"
              autocomplete="off"
              required
            />
          </label>
          <p v-if="resetError" class="form-error" role="alert">{{ resetError }}</p>
          <div class="dialog-actions">
            <button class="secondary-button" type="button" @click="resetTarget = null">
              取消
            </button>
            <button class="primary-button confirm-reset-code" type="submit" :disabled="resetPending">
              确认重置
            </button>
          </div>
        </form>
      </section>
    </div>

    <div v-if="confirmTarget" class="modal-backdrop">
      <section class="modal-card" role="dialog" aria-modal="true">
        <h2>
          {{ confirmTarget.active ? "确认停用" : "确认启用" }}
          {{ confirmTarget.name }}
        </h2>
        <p>
          {{ confirmTarget.active ? "停用后不会出现在自动排班候选中，历史数据仍保留。" : "启用后重新进入排班候选，并计入启用数量上限。" }}
        </p>
        <p v-if="confirmError" class="form-error" role="alert">{{ confirmError }}</p>
        <div class="dialog-actions">
          <button class="secondary-button" type="button" @click="confirmTarget = null">
            取消
          </button>
          <button
            class="primary-button confirm-action"
            :class="{ 'danger-button': confirmTarget.active }"
            type="button"
            :disabled="actionPending"
            @click="confirmToggle"
          >
            {{ confirmTarget.active ? "确认停用" : "确认启用" }}
          </button>
        </div>
      </section>
    </div>
  </AppShell>
</template>
