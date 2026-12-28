import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";

import { makeWorkspace } from "../../test/workspaceFixture";
import AssignmentPicker from "../AssignmentPicker.vue";

function mountPicker() {
  const workspace = makeWorkspace();
  return mount(AssignmentPicker, {
    props: {
      open: true,
      workDate: "2026-12-21",
      shiftTemplate: workspace.shift_templates[0],
      employees: workspace.employees,
      availability: workspace.availability,
      minutes: workspace.validation!.employee_minutes,
      assignments: workspace.draft_assignments,
      shifts: workspace.shift_templates,
    },
  });
}

describe("AssignmentPicker", () => {
  it("separates active and inactive employees and shows availability, hours and warnings", () => {
    const wrapper = mountPicker();
    expect(wrapper.text()).toContain("在职员工");
    expect(wrapper.text()).toContain("已停用员工");
    expect(wrapper.text()).toContain("未提交");
    expect(wrapper.text()).toContain("已提交");
    expect(wrapper.text()).toContain("将超过周工时上限");
    expect(wrapper.text()).toContain("已停用");
  });

  it("blocks overlapping candidates and emits select for allowed choices", async () => {
    const wrapper = mountPicker();
    const overlapRow = wrapper.find(
      'button.employee-option[data-employee-id="3"]',
    );
    expect(overlapRow.attributes("disabled")).toBeDefined();
    expect(overlapRow.text()).toContain("时间重叠");

    const allowedRow = wrapper.find(
      'button.employee-option[data-employee-id="1"]',
    );
    await allowedRow.trigger("click");
    expect(wrapper.emitted("select")?.[0]).toEqual([1]);
  });
});
