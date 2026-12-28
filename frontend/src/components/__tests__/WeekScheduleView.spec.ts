import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";

import { makeWorkspace } from "../../test/workspaceFixture";
import WeekScheduleView from "../WeekScheduleView.vue";

describe("WeekScheduleView", () => {
  it("renders mobile day cards with no draggable controls", () => {
    const wrapper = mount(WeekScheduleView, {
      props: { workspace: makeWorkspace() },
    });
    expect(wrapper.findAll(".day-card")).toHaveLength(7);
    expect(wrapper.find("[draggable='true']").exists()).toBe(false);
    expect(wrapper.text()).toContain("早班");
    expect(wrapper.text()).toContain("丙");
    expect(wrapper.text()).toContain("8 小时");
  });

  it("emits pick for an empty slot and remove only after inline confirmation", async () => {
    const wrapper = mount(WeekScheduleView, {
      props: { workspace: makeWorkspace() },
    });

    await wrapper
      .find(
        'button.add-assignment[data-date="2026-12-21"][data-shift-id="1"]',
      )
      .trigger("click");
    expect(wrapper.emitted("pick")?.[0]?.[0]).toMatchObject({
      workDate: "2026-12-21",
      shiftTemplate: { id: 1 },
    });

    await wrapper
      .find('button.remove-assignment[data-assignment-id="11"]')
      .trigger("click");
    expect(wrapper.emitted("remove")).toBeUndefined();
    await wrapper
      .find('button.confirm-remove[data-assignment-id="11"]')
      .trigger("click");
    expect(wrapper.emitted("remove")?.[0]).toEqual([11]);
  });
});
