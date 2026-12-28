import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";

import ShiftTemplateEditor from "../ShiftTemplateEditor.vue";

describe("ShiftTemplateEditor", () => {
  it("previews a 22:00-02:00 overnight shift as 4 hours", async () => {
    const wrapper = mount(ShiftTemplateEditor, {
      props: { initial: null },
    });
    await wrapper.find('input[name="start_time"]').setValue("22:00");
    await wrapper.find('input[name="end_time"]').setValue("02:00");
    await wrapper
      .find('input[name="crosses_midnight"]')
      .setValue(true);

    expect(wrapper.text()).toContain("4 小时");
  });

  it("blocks an invalid overnight definition before emitting", async () => {
    const wrapper = mount(ShiftTemplateEditor, {
      props: { initial: null },
    });
    await wrapper.find('input[name="name"]').setValue("晚班");
    await wrapper.find('input[name="start_time"]').setValue("22:00");
    await wrapper.find('input[name="end_time"]').setValue("23:00");
    await wrapper
      .find('input[name="crosses_midnight"]')
      .setValue(true);
    await wrapper.find("form").trigger("submit.prevent");

    expect(wrapper.emitted("submit")).toBeUndefined();
    expect(wrapper.text()).toContain("跨日班次");
  });
});
