import { flushPromises, mount } from "@vue/test-utils";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { saveRequirements } from "../../api/weeks";
import RequirementGrid from "../RequirementGrid.vue";

vi.mock("../../api/weeks", () => ({
  saveRequirements: vi.fn(),
}));

const shift = {
  id: 1,
  name: "早班",
  start_time: "08:00:00",
  end_time: "16:00:00",
  crosses_midnight: false,
  is_active: true,
  sort_order: 1,
  duration_minutes: 480,
};

describe("RequirementGrid", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(saveRequirements).mockResolvedValue({
      requirements: [],
    } as never);
  });

  it("saves all seven days of requirement counts in one PUT", async () => {
    const wrapper = mount(RequirementGrid, {
      props: {
        weekId: 7,
        weekStart: "2026-12-21",
        shifts: [shift],
        initial: [],
      },
    });
    await wrapper
      .find('input[data-date="2026-12-21"][data-shift-id="1"]')
      .setValue("3");
    await wrapper.find("button.save-requirements").trigger("click");
    await flushPromises();

    expect(saveRequirements).toHaveBeenCalledWith(7, {
      items: [
        { work_date: "2026-12-21", shift_template_id: 1, required_count: 3 },
        { work_date: "2026-12-22", shift_template_id: 1, required_count: 0 },
        { work_date: "2026-12-23", shift_template_id: 1, required_count: 0 },
        { work_date: "2026-12-24", shift_template_id: 1, required_count: 0 },
        { work_date: "2026-12-25", shift_template_id: 1, required_count: 0 },
        { work_date: "2026-12-26", shift_template_id: 1, required_count: 0 },
        { work_date: "2026-12-27", shift_template_id: 1, required_count: 0 },
      ],
    });
  });

  it("clamps steppers to the zero-to-25 range", async () => {
    const wrapper = mount(RequirementGrid, {
      props: {
        weekId: 7,
        weekStart: "2026-12-21",
        shifts: [shift],
        initial: [
          {
            work_date: "2026-12-21",
            shift_template_id: 1,
            required_count: 25,
          },
        ],
      },
    });
    await wrapper
      .find('button.plus[data-date="2026-12-21"][data-shift-id="1"]')
      .trigger("click");
    expect(
      (
        wrapper.find(
          'input[data-date="2026-12-21"][data-shift-id="1"]',
        ).element as HTMLInputElement
      ).value,
    ).toBe("25");
    await wrapper
      .find('button.minus[data-date="2026-12-21"][data-shift-id="1"]')
      .trigger("click");
    expect(
      (
        wrapper.find(
          'input[data-date="2026-12-21"][data-shift-id="1"]',
        ).element as HTMLInputElement
      ).value,
    ).toBe("24");
  });
});
