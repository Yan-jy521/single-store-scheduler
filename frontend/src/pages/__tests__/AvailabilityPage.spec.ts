import { flushPromises, mount } from "@vue/test-utils";
import { createMemoryHistory, createRouter } from "vue-router";
import { beforeEach, describe, expect, it, vi } from "vitest";

import {
  getAvailabilityMeta,
  loadAvailability,
  saveAvailability,
} from "../../api/publicAvailability";
import { ApiError } from "../../api/http";
import AvailabilityPage from "../AvailabilityPage.vue";

vi.mock("../../api/publicAvailability", () => ({
  getAvailabilityMeta: vi.fn(),
  loadAvailability: vi.fn(),
  saveAvailability: vi.fn(),
}));

const shift = {
  id: 1,
  name: "早班",
  start_time: "08:00:00",
  end_time: "16:00:00",
  crosses_midnight: false,
  duration_minutes: 480,
};

const meta = {
  store_name: "转角奶茶",
  week_start: "2026-12-21",
  week_end: "2026-12-27",
  locked: false,
  shifts: [shift],
  employees: [{ id: 2, display_name: "小王" }],
};

function allSlots(available: boolean) {
  return Array.from({ length: 7 }, (_, offset) => ({
    date: new Date(Date.UTC(2026, 11, 21 + offset)).toISOString().slice(0, 10),
    shift_template_id: 1,
    available,
  }));
}

const form = {
  store_name: "转角奶茶",
  week_start: "2026-12-21",
  week_end: "2026-12-27",
  locked: false,
  employee_id: 2,
  display_name: "小王",
  shifts: [shift],
  slots: allSlots(false),
  submitted: false,
  submitted_at: null,
};

async function mountPage() {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/availability/:token", component: AvailabilityPage },
    ],
  });
  await router.push("/availability/tok_week_1");
  await router.isReady();
  const wrapper = mount(AvailabilityPage, {
    global: { plugins: [router] },
  });
  await flushPromises();
  return { wrapper, router };
}

async function chooseEmployeeAndCode(
  wrapper: ReturnType<typeof mount>,
  code = "1234",
) {
  await wrapper
    .find('select[name="employee_id"]')
    .setValue("2");
  await wrapper
    .find('input[name="personal_code"]')
    .setValue(code);
  await wrapper
    .find('form[data-form="availability-access"]')
    .trigger("submit.prevent");
  await flushPromises();
}

describe("AvailabilityPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(getAvailabilityMeta).mockResolvedValue(meta);
    vi.mocked(loadAvailability).mockResolvedValue(form);
    vi.mocked(saveAvailability).mockResolvedValue({
      employee_id: 2,
      display_name: "小王",
      submitted_at: "2026-12-20T12:00:00",
      slots: form.slots,
    });
  });

  it("loads with personal code in the JSON body and never persists it", async () => {
    const { wrapper, router } = await mountPage();
    await chooseEmployeeAndCode(wrapper);

    expect(loadAvailability).toHaveBeenCalledWith("tok_week_1", {
      employee_id: 2,
      personal_code: "1234",
    });
    expect(window.localStorage?.length ?? 0).toBe(0);
    expect(window.sessionStorage?.length ?? 0).toBe(0);
    expect(router.currentRoute.value.fullPath).toBe("/availability/tok_week_1");
    expect(wrapper.text()).toContain("小王");
  });

  it("saves all slots and shows a submitted state", async () => {
    const { wrapper } = await mountPage();
    await chooseEmployeeAndCode(wrapper);
    await wrapper.find("button.select-all").trigger("click");
    await wrapper.find("button.save-availability").trigger("click");
    await flushPromises();

    expect(saveAvailability).toHaveBeenCalledWith("tok_week_1", {
      employee_id: 2,
      personal_code: "1234",
      slots: allSlots(true),
    });
    expect(wrapper.text()).toContain("已提交");
  });

  it("clears the personal code after 401 and 429 failures", async () => {
    vi.mocked(loadAvailability).mockRejectedValueOnce(
      new ApiError(401, "INVALID_EMPLOYEE_CODE", "姓名或个人码错误"),
    );
    const { wrapper } = await mountPage();
    await chooseEmployeeAndCode(wrapper);
    expect(
      (wrapper.find('input[name="personal_code"]').element as HTMLInputElement)
        .value,
    ).toBe("");
    expect(wrapper.find('[role="alert"]').text()).toContain("姓名或个人码错误");

    vi.mocked(loadAvailability).mockRejectedValueOnce(
      new ApiError(429, "RATE_LIMITED", "尝试次数过多，请稍后再试"),
    );
    await chooseEmployeeAndCode(wrapper, "9999");
    expect(
      (wrapper.find('input[name="personal_code"]').element as HTMLInputElement)
        .value,
    ).toBe("");
    expect(wrapper.text()).toContain("尝试次数过多");
  });

  it("shows an invalid-link state for 404", async () => {
    vi.mocked(getAvailabilityMeta).mockRejectedValue(
      new ApiError(404, "PUBLIC_LINK_NOT_FOUND", "链接无效或已失效"),
    );
    const { wrapper } = await mountPage();
    expect(wrapper.text()).toContain("链接无效或已失效");
  });

  it("makes a locked form read-only and disables save", async () => {
    vi.mocked(loadAvailability).mockResolvedValue({
      ...form,
      locked: true,
    });
    const { wrapper } = await mountPage();
    await chooseEmployeeAndCode(wrapper);

    expect(wrapper.text()).toContain("已锁定");
    expect(
      wrapper.find("button.save-availability").attributes("disabled"),
    ).toBeDefined();
    expect(wrapper.find("input.slot-toggle").attributes("disabled")).toBeDefined();
  });

  it("switches to locked when a save returns 409", async () => {
    vi.mocked(saveAvailability).mockRejectedValue(
      new ApiError(409, "COLLECTION_LOCKED", "可用时间收集已锁定"),
    );
    const { wrapper } = await mountPage();
    await chooseEmployeeAndCode(wrapper);
    await wrapper.find("button.save-availability").trigger("click");
    await flushPromises();

    expect(wrapper.find('[role="alert"]').text()).toContain("已锁定");
    expect(
      wrapper.find("button.save-availability").attributes("disabled"),
    ).toBeDefined();
  });
});
