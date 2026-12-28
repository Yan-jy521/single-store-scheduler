import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { createMemoryHistory, createRouter } from "vue-router";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { createWeek, listWeeks } from "../../api/weeks";
import { useAuthStore } from "../../stores/auth";
import WeeksPage from "../WeeksPage.vue";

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
}));

const summary = {
  id: 7,
  week_start: "2026-12-21",
  collection_status: "open" as const,
  has_draft: false,
  published_version: 0,
  published_at: null,
  draft_updated_at: null,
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
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/weeks", component: WeeksPage },
      { path: "/weeks/:id", component: { template: "<div>workspace</div>" } },
      { path: "/settings", component: { template: "<div>settings</div>" } },
      { path: "/login", component: { template: "<div>login</div>" } },
    ],
  });
  await router.push("/weeks");
  await router.isReady();
  const wrapper = mount(WeeksPage, {
    global: { plugins: [pinia, router] },
  });
  await flushPromises();
  return { wrapper, router };
}

describe("WeeksPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(listWeeks).mockResolvedValue([summary]);
  });

  it("lists weeks and rejects non-Monday dates before calling the API", async () => {
    const { wrapper } = await mountPage();
    expect(wrapper.text()).toContain("2026-12-21");

    await wrapper.find('input[name="week_start"]').setValue("2026-12-16");
    await wrapper.find("form[data-form='create-week']").trigger("submit.prevent");

    expect(createWeek).not.toHaveBeenCalled();
    expect(wrapper.find('[role="alert"]').text()).toContain(
      "排班周必须从星期一开始",
    );
  });

  it("creates or opens a Monday week and navigates to the workspace", async () => {
    vi.mocked(createWeek).mockResolvedValue({
      id: 9,
      week_start: "2026-12-28",
      collection_status: "open",
      availability_path: null,
      schedule_path: null,
      published_version: 0,
      published_at: null,
      draft_updated_at: null,
      is_dirty: false,
    });
    const { wrapper, router } = await mountPage();

    await wrapper.find('input[name="week_start"]').setValue("2026-12-28");
    await wrapper.find("form[data-form='create-week']").trigger("submit.prevent");
    await flushPromises();

    expect(createWeek).toHaveBeenCalledWith("2026-12-28");
    expect(router.currentRoute.value.path).toBe("/weeks/9");
  });
});
