import { flushPromises, mount } from "@vue/test-utils";
import { beforeEach, describe, expect, it, vi } from "vitest";

import {
  publishWeek,
  resetScheduleLink,
} from "../../api/publishing";
import { makeWorkspace } from "../../test/workspaceFixture";
import { copyText } from "../../utils/clipboard";
import PublishPanel from "../PublishPanel.vue";
import type { IssueOut, WeekWorkspaceOut } from "../../types/api";

vi.mock("../../utils/clipboard", () => ({
  copyText: vi.fn(),
}));

vi.mock("../../api/publishing", async (importOriginal) => {
  const original = await importOriginal<
    typeof import("../../api/publishing")
  >();
  return {
    ...original,
    publishWeek: vi.fn(),
    resetScheduleLink: vi.fn(),
  };
});

const understaffed: IssueOut = {
  code: "UNDERSTAFFED",
  message: "班次人数不足",
  work_date: "2026-12-21",
  shift_template_id: 1,
  employee_id: null,
};

function publishState({
  warnings = [],
  publishedVersion = 0,
  isDirty = false,
  schedulePath = null as string | null,
}: {
  warnings?: IssueOut[];
  publishedVersion?: number;
  isDirty?: boolean;
  schedulePath?: string | null;
} = {}): WeekWorkspaceOut {
  const workspace = makeWorkspace();
  workspace.week.published_version = publishedVersion;
  workspace.week.is_dirty = isDirty;
  workspace.week.schedule_path = schedulePath;
  workspace.validation!.warnings = warnings;
  return workspace;
}

function mountPanel(workspace: WeekWorkspaceOut) {
  return mount(PublishPanel, {
    props: { workspace },
    global: {
      stubs: {
        RouterLink: { template: "<a><slot /></a>" },
      },
    },
  });
}

describe("PublishPanel", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(copyText).mockResolvedValue(undefined);
    vi.mocked(resetScheduleLink).mockResolvedValue(
      publishState({
        publishedVersion: 2,
        schedulePath: "/s/new-token",
      }),
    );
  });

  it("publishes clean drafts without warning acknowledgement", async () => {
    const workspace = publishState();
    const updated = publishState({
      publishedVersion: 1,
      schedulePath: "/s/token-1",
    });
    vi.mocked(publishWeek).mockResolvedValue(updated);
    const wrapper = mountPanel(workspace);

    await wrapper.find("button.publish").trigger("click");
    await flushPromises();

    expect(publishWeek).toHaveBeenCalledWith(7, {
      acknowledge_warnings: false,
    });
    expect(wrapper.emitted("updated")?.[0]).toEqual([updated]);
  });

  it("lists warnings and requires explicit acknowledgement", async () => {
    const workspace = publishState({ warnings: [understaffed] });
    vi.mocked(publishWeek).mockResolvedValue(
      publishState({
        publishedVersion: 1,
        schedulePath: "/s/token-1",
      }),
    );
    const wrapper = mountPanel(workspace);

    await wrapper.find("button.publish").trigger("click");
    expect(publishWeek).not.toHaveBeenCalled();
    expect(wrapper.find('[role="dialog"]').text()).toContain("班次人数不足");
    await wrapper.find("button.confirm-warnings").trigger("click");
    await flushPromises();

    expect(publishWeek).toHaveBeenCalledWith(7, {
      acknowledge_warnings: true,
    });
  });

  it("shows unpublished changes, copies link/text and exposes image download", async () => {
    const workspace = publishState({
      publishedVersion: 2,
      isDirty: true,
      schedulePath: "/s/token-2",
    });
    const wrapper = mountPanel(workspace);

    expect(wrapper.text()).toContain("有未发布修改");
    expect(wrapper.text()).toContain("查看已发布班表");
    expect(wrapper.find("a.download-image").attributes("href")).toBe(
      "/api/v1/weeks/7/image",
    );

    await wrapper.find("button.copy-schedule-link").trigger("click");
    await flushPromises();
    expect(copyText).toHaveBeenCalledWith(
      new URL("/s/token-2", window.location.origin).href,
    );

    await wrapper.find("button.copy-group-text").trigger("click");
    await flushPromises();
    const groupText = vi.mocked(copyText).mock.calls[1][0];
    expect(groupText).toContain("2026-12-21");
    expect(groupText).toContain(
      new URL("/s/token-2", window.location.origin).href,
    );
  });

  it("requires confirmation before resetting the published schedule link", async () => {
    const workspace = publishState({
      publishedVersion: 1,
      schedulePath: "/s/token-1",
    });
    const wrapper = mountPanel(workspace);
    await wrapper.find("button.reset-schedule-link").trigger("click");
    expect(resetScheduleLink).not.toHaveBeenCalled();
    expect(wrapper.find('[role="dialog"]').text()).toContain("旧链接会立即失效");
    await wrapper.find("button.confirm-reset-link").trigger("click");
    await flushPromises();
    expect(resetScheduleLink).toHaveBeenCalledWith(7);
  });
});
