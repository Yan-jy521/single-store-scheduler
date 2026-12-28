import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";

import ConflictBanner from "../ConflictBanner.vue";

describe("ConflictBanner", () => {
  it("shows blocking errors separately from warning codes with actionable text", () => {
    const wrapper = mount(ConflictBanner, {
      props: {
        issues: [
          {
            code: "OVERLAPPING_ASSIGNMENT",
            message: "same",
            work_date: "2026-12-21",
            shift_template_id: 1,
            employee_id: 1,
          },
          {
            code: "UNAVAILABLE_OR_UNSUBMITTED",
            message: "same",
            work_date: "2026-12-21",
            shift_template_id: 1,
            employee_id: 2,
          },
        ],
      },
    });

    expect(wrapper.find('[data-severity="blocking"]').text()).toContain(
      "不能同时上两个重叠班次",
    );
    expect(wrapper.find('[data-severity="warning"]').text()).toContain(
      "未提交或标记不可用",
    );
  });

  it("shows a clean state when there are no issues", () => {
    const wrapper = mount(ConflictBanner, { props: { issues: [] } });
    expect(wrapper.text()).toContain("当前没有冲突");
  });
});
