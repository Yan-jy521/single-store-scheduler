import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { createMemoryHistory, createRouter } from "vue-router";
import { beforeEach, describe, expect, it, vi } from "vitest";

import {
  addAssignment,
  copyPrevious,
  generateDraft,
  getWeek,
  removeAssignment,
} from "../../api/weeks";
import { ApiError } from "../../api/http";
import { useAuthStore } from "../../stores/auth";
import { makeWorkspace } from "../../test/workspaceFixture";
import WeekWorkspacePage from "../WeekWorkspacePage.vue";

vi.mock("../../api/auth", () => ({
  registerManager: vi.fn(),
  loginManager: vi.fn(),
  logoutManager: vi.fn(),
  getMe: vi.fn(),
  updateStore: vi.fn(),
  getAuthConfig: vi.fn().mockResolvedValue({ require_invite: false }),
}));

vi.mock("../../api/weeks", () => ({
  listWeeks: vi.fn(),
  createWeek: vi.fn(),
  getWeek: vi.fn(),
  saveRequirements: vi.fn(),
  openCollection: vi.fn(),
  lockCollection: vi.fn(),
  resetAvailabilityLink: vi.fn(),
  generateDraft: vi.fn(),
  addAssignment: vi.fn(),
  removeAssignment: vi.fn(),
  copyPrevious: vi.fn(),
}));

async function mountPage(workspace = makeWorkspace()) {
  vi.mocked(getWeek).mockResolvedValue(workspace);
  vi.mocked(generateDraft).mockResolvedValue(workspace);
  vi.mocked(addAssignment).mockResolvedValue(workspace);
  vi.mocked(removeAssignment).mockResolvedValue(undefined);
  vi.mocked(copyPrevious).mockResolvedValue(workspace);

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
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/weeks/:id", component: WeekWorkspacePage },
      { path: "/weeks", component: { template: "<div>weeks</div>" } },
      { path: "/settings", component: { template: "<div>settings</div>" } },
      { path: "/login", component: { template: "<div>login</div>" } },
    ],
  });
  await router.push("/weeks/7");
  await router.isReady();
  const wrapper = mount(WeekWorkspacePage, {
    global: { plugins: [pinia, router] },
  });
  await flushPromises();
  return { wrapper, router };
}

describe("WeekWorkspacePage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("requires explicit confirmation before replace generation sends mode=replace", async () => {
    const { wrapper } = await mountPage();
    await wrapper.find("button.generate-replace").trigger("click");
    expect(generateDraft).not.toHaveBeenCalled();
    await wrapper.find('[role="dialog"] button.confirm-replace').trigger("click");
    await flushPromises();
    expect(generateDraft).toHaveBeenCalledWith(7, { mode: "replace" });
  });

  it("fills gaps directly and copies the previous published week", async () => {
    const { wrapper } = await mountPage();
    await wrapper.find("button.generate-fill").trigger("click");
    await flushPromises();
    expect(generateDraft).toHaveBeenCalledWith(7, { mode: "fill_gaps" });

    await wrapper.find("button.copy-previous").trigger("click");
    await flushPromises();
    expect(copyPrevious).toHaveBeenCalledWith(7);
  });

  it("shows the specific empty-history message from copy-previous 409", async () => {
    const { wrapper } = await mountPage();
    vi.mocked(copyPrevious).mockRejectedValue(
      new ApiError(
        409,
        "NO_PREVIOUS_PUBLISHED_WEEK",
        "没有可复制的已发布周",
      ),
    );
    await wrapper.find("button.copy-previous").trigger("click");
    await flushPromises();
    expect(wrapper.find('[role="alert"]').text()).toContain(
      "没有可复制的已发布周",
    );
  });

  it("adds a selected employee and reloads after deleting an assignment", async () => {
    const { wrapper } = await mountPage();
    await wrapper
      .find(
        'button.add-assignment[data-date="2026-12-21"][data-shift-id="1"]',
      )
      .trigger("click");
    expect(wrapper.find('[role="dialog"]').exists()).toBe(true);
    await wrapper
      .find('button.employee-option[data-employee-id="1"]')
      .trigger("click");
    await flushPromises();
    expect(addAssignment).toHaveBeenCalledWith(7, {
      work_date: "2026-12-21",
      shift_template_id: 1,
      employee_id: 1,
    });

    const callsBefore = vi.mocked(getWeek).mock.calls.length;
    await wrapper
      .find('button.remove-assignment[data-assignment-id="11"]')
      .trigger("click");
    await wrapper
      .find('button.confirm-remove[data-assignment-id="11"]')
      .trigger("click");
    await flushPromises();
    expect(removeAssignment).toHaveBeenCalledWith(7, 11);
    expect(vi.mocked(getWeek).mock.calls.length).toBe(callsBefore + 1);
  });

  it("shows referenced inactive shifts in the requirement grid for correction", async () => {
    const workspace = makeWorkspace();
    workspace.shift_templates.push({
      id: 4,
      name: "旧班",
      start_time: "18:00:00",
      end_time: "20:00:00",
      crosses_midnight: false,
      is_active: false,
      sort_order: 4,
      duration_minutes: 120,
    });
    workspace.requirements.push({
      work_date: "2026-12-21",
      shift_template_id: 4,
      required_count: 1,
    });
    const { wrapper } = await mountPage(workspace);

    const row = wrapper
      .findAll(".requirement-row")
      .find((item) => item.text().includes("旧班"));
    expect(row).toBeTruthy();
    expect(row!.text()).toContain("已停用");
  });
});
