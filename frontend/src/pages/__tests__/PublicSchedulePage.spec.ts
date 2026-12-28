import { flushPromises, mount } from "@vue/test-utils";
import { createMemoryHistory, createRouter } from "vue-router";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { getPublicSchedule } from "../../api/publishing";
import { ApiError } from "../../api/http";
import PublicScheduleByEmployee from "../../components/PublicScheduleByEmployee.vue";
import PublicSchedulePage from "../PublicSchedulePage.vue";

vi.mock("../../api/publishing", async (importOriginal) => {
  const original = await importOriginal<
    typeof import("../../api/publishing")
  >();
  return {
    ...original,
    getPublicSchedule: vi.fn(),
  };
});

const schedule = {
  store_name: "转角奶茶",
  week_start: "2026-12-21",
  version: 2,
  published_at: "2026-12-20T18:30:00+08:00",
  days: [
    {
      date: "2026-12-21",
      shifts: [
        {
          shift_template_id: 1,
          name: "早班",
          start_time: "08:00",
          end_time: "16:00",
          crosses_midnight: false,
          employees: [{ employee_id: 2, display_name: "小王" }],
        },
      ],
    },
  ],
  employees: [
    {
      employee_id: 2,
      display_name: "小王",
      total_minutes: 480,
      assignments: [
        {
          date: "2026-12-21",
          shift_template_id: 1,
          shift_name: "早班",
          start_time: "08:00",
          end_time: "16:00",
          crosses_midnight: false,
        },
      ],
    },
  ],
};

async function mountPage() {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/s/:token", component: PublicSchedulePage },
    ],
  });
  await router.push("/s/token-1");
  await router.isReady();
  const wrapper = mount(PublicSchedulePage, {
    global: { plugins: [router] },
  });
  await flushPromises();
  return wrapper;
}

describe("PublicSchedulePage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(getPublicSchedule).mockResolvedValue(schedule);
  });

  it("switches between accessible day and employee tabs without private fields", async () => {
    const wrapper = await mountPage();
    expect(wrapper.text()).toContain("转角奶茶");
    expect(wrapper.text()).toContain("第 2 版");
    expect(wrapper.find("a.public-download-image").attributes("href")).toBe(
      "/api/public/schedules/token-1/image",
    );

    const tabs = wrapper.findAll("[role='tab']");
    expect(tabs).toHaveLength(2);
    await tabs[1].trigger("click");
    expect(wrapper.findComponent(PublicScheduleByEmployee).exists()).toBe(true);
    expect(JSON.stringify(wrapper.vm.$data)).not.toMatch(
      /personal_code|password|session|manager_id/i,
    );
  });

  it("shows the plain invalid or unpublished message for 404", async () => {
    vi.mocked(getPublicSchedule).mockRejectedValue(
      new ApiError(404, "PUBLIC_SCHEDULE_NOT_FOUND", "没有权限"),
    );
    const wrapper = await mountPage();
    expect(wrapper.text()).toContain("链接已失效或班表尚未发布");
  });
});
