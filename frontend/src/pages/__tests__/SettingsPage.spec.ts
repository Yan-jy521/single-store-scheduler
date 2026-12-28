import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { createMemoryHistory, createRouter } from "vue-router";
import { beforeEach, describe, expect, it, vi } from "vitest";

import {
  createEmployee,
  deactivateEmployee,
  listEmployees,
  resetPersonalCode,
  updateEmployee,
} from "../../api/employees";
import {
  createShiftTemplate,
  listShiftTemplates,
  updateShiftTemplate,
} from "../../api/shiftTemplates";
import { updateStore } from "../../api/auth";
import { ApiError } from "../../api/http";
import { useAuthStore } from "../../stores/auth";
import SettingsPage from "../SettingsPage.vue";

vi.mock("../../api/auth", () => ({
  registerManager: vi.fn(),
  loginManager: vi.fn(),
  logoutManager: vi.fn(),
  getMe: vi.fn(),
  updateStore: vi.fn(),
  getAuthConfig: vi.fn().mockResolvedValue({ require_invite: false }),
}));

vi.mock("../../api/employees", () => ({
  listEmployees: vi.fn(),
  createEmployee: vi.fn(),
  updateEmployee: vi.fn(),
  resetPersonalCode: vi.fn(),
  activateEmployee: vi.fn(),
  deactivateEmployee: vi.fn(),
}));

vi.mock("../../api/shiftTemplates", () => ({
  listShiftTemplates: vi.fn(),
  createShiftTemplate: vi.fn(),
  updateShiftTemplate: vi.fn(),
  activateShiftTemplate: vi.fn(),
  deactivateShiftTemplate: vi.fn(),
}));

const employee = {
  id: 7,
  display_name: "小王",
  is_active: true,
  max_weekly_hours: 40,
};
const shift = {
  id: 3,
  name: "早班",
  start_time: "08:00:00",
  end_time: "16:00:00",
  crosses_midnight: false,
  is_active: true,
  sort_order: 1,
  duration_minutes: 480,
};

async function mountPage() {
  const pinia = createPinia();
  setActivePinia(pinia);
  const auth = useAuthStore();
  auth.manager = {
    manager_id: 1,
    username: "owner",
    store_id: 1,
    store_name: "转角奶茶",
  };
  auth.initialized = true;
  vi.mocked(listEmployees).mockResolvedValue([employee]);
  vi.mocked(listShiftTemplates).mockResolvedValue([shift]);

  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/settings", component: SettingsPage },
      { path: "/weeks", component: { template: "<div>weeks</div>" } },
    ],
  });
  await router.push("/settings");
  await router.isReady();
  const wrapper = mount(SettingsPage, {
    global: { plugins: [pinia, router] },
  });
  await flushPromises();
  return { wrapper, auth };
}

describe("SettingsPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("shows server duplicate errors next to the employee editor and keeps the dialog open", async () => {
    vi.mocked(createEmployee).mockRejectedValue(
      new ApiError(409, "DISPLAY_NAME_TAKEN", "员工显示名已存在"),
    );
    const { wrapper } = await mountPage();

    await wrapper.find("button.add-employee").trigger("click");
    await wrapper.find('input[name="display_name"]').setValue("小王");
    await wrapper.find('input[name="personal_code"]').setValue("1234");
    await wrapper.find('form[data-form="employee"]').trigger("submit.prevent");
    await flushPromises();

    expect(wrapper.text()).toContain("员工显示名已存在");
    expect(wrapper.find('[role="dialog"]').exists()).toBe(true);
  });

  it("renames the store and updates the shell-visible store name", async () => {
    vi.mocked(updateStore).mockResolvedValue({ id: 1, name: "新店名" });
    const { wrapper, auth } = await mountPage();

    await wrapper.find('input[name="store_name"]').setValue("新店名");
    await wrapper.find("button.save-store").trigger("click");
    await flushPromises();

    expect(updateStore).toHaveBeenCalledWith({ name: "新店名" });
    expect(auth.manager?.store_name).toBe("新店名");
  });

  it("confirms before deactivation and resets a personal code explicitly", async () => {
    vi.mocked(resetPersonalCode).mockResolvedValue(employee);
    vi.mocked(deactivateEmployee).mockResolvedValue({
      ...employee,
      is_active: false,
    });
    const { wrapper } = await mountPage();

    await wrapper.find("button.deactivate-employee").trigger("click");
    expect(deactivateEmployee).not.toHaveBeenCalled();
    expect(wrapper.find('[role="dialog"]').text()).toContain("确认停用");
    await wrapper.find("button.confirm-action").trigger("click");
    await flushPromises();
    expect(deactivateEmployee).toHaveBeenCalledWith(employee.id);

    await wrapper.find("button.reset-code").trigger("click");
    await wrapper
      .find('input[name="reset_personal_code"]')
      .setValue("4321");
    await wrapper.find('form[data-form="reset-code"]').trigger("submit.prevent");
    await flushPromises();
    expect(resetPersonalCode).toHaveBeenCalledWith(employee.id, {
      personal_code: "4321",
    });
  });

  it("creates and edits shifts through the editor dialog", async () => {
    vi.mocked(createShiftTemplate).mockResolvedValue(shift);
    const { wrapper } = await mountPage();

    await wrapper.find("button.add-shift").trigger("click");
    await wrapper.find('input[name="name"]').setValue("早班");
    await wrapper.find('input[name="start_time"]').setValue("08:00");
    await wrapper.find('input[name="end_time"]').setValue("16:00");
    await wrapper.find('form[data-form="shift"]').trigger("submit.prevent");
    await flushPromises();

    expect(createShiftTemplate).toHaveBeenCalledWith({
      name: "早班",
      start_time: "08:00:00",
      end_time: "16:00:00",
      crosses_midnight: false,
      sort_order: 1,
    });
    expect(wrapper.find('[role="dialog"]').exists()).toBe(false);
  });
});
