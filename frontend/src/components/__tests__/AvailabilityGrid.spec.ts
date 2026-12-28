import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";

import AvailabilityGrid from "../AvailabilityGrid.vue";

const shifts = [
  {
    id: 1,
    name: "早班",
    start_time: "08:00:00",
    end_time: "16:00:00",
    crosses_midnight: false,
    duration_minutes: 480,
  },
  {
    id: 3,
    name: "晚班",
    start_time: "16:00:00",
    end_time: "22:00:00",
    crosses_midnight: false,
    duration_minutes: 360,
  },
];

function initialAllFalse() {
  const result = [];
  for (let offset = 0; offset < 7; offset += 1) {
    const date = new Date(Date.UTC(2026, 11, 21 + offset))
      .toISOString()
      .slice(0, 10);
    for (const shift of shifts) {
      result.push({
        date,
        shift_template_id: shift.id,
        available: false,
      });
    }
  }
  return result;
}

function currentSlots(wrapper: ReturnType<typeof mount>) {
  return (wrapper.vm as unknown as { getSlots: () => unknown[] }).getSlots();
}

describe("AvailabilityGrid", () => {
  it("applies whole-week availability then allows one slot override", async () => {
    const wrapper = mount(AvailabilityGrid, {
      props: {
        weekStart: "2026-12-21",
        shifts,
        initial: initialAllFalse(),
        locked: false,
      },
    });

    await wrapper.find("button.select-all").trigger("click");
    expect(currentSlots(wrapper).every((slot: any) => slot.available)).toBe(true);

    await wrapper
      .find(
        'input.slot-toggle[data-date="2026-12-22"][data-shift-id="3"]',
      )
      .setValue(false);
    expect(currentSlots(wrapper)).toContainEqual({
      date: "2026-12-22",
      shift_template_id: 3,
      available: false,
    });
  });

  it("supports per-day all and none actions", async () => {
    const wrapper = mount(AvailabilityGrid, {
      props: {
        weekStart: "2026-12-21",
        shifts,
        initial: initialAllFalse(),
        locked: false,
      },
    });
    await wrapper
      .find('button.day-all[data-date="2026-12-21"]')
      .trigger("click");
    expect(
      currentSlots(wrapper)
        .filter((slot: any) => slot.date === "2026-12-21")
        .every((slot: any) => slot.available),
    ).toBe(true);
    expect(
      currentSlots(wrapper)
        .filter((slot: any) => slot.date === "2026-12-22")
        .every((slot: any) => !slot.available),
    ).toBe(true);
  });

  it("disables every control when locked", () => {
    const wrapper = mount(AvailabilityGrid, {
      props: {
        weekStart: "2026-12-21",
        shifts,
        initial: initialAllFalse(),
        locked: true,
      },
    });
    expect(wrapper.find("button.select-all").attributes("disabled")).toBeDefined();
    expect(wrapper.find("input.slot-toggle").attributes("disabled")).toBeDefined();
  });
});
