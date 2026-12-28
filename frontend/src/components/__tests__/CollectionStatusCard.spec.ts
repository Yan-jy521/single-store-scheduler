import { flushPromises, mount } from "@vue/test-utils";
import { beforeEach, describe, expect, it, vi } from "vitest";

import {
  lockCollection,
  openCollection,
  resetAvailabilityLink,
} from "../../api/weeks";
import { copyText } from "../../utils/clipboard";
import CollectionStatusCard from "../CollectionStatusCard.vue";

vi.mock("../../utils/clipboard", () => ({
  copyText: vi.fn(),
}));

vi.mock("../../api/weeks", () => ({
  lockCollection: vi.fn(),
  openCollection: vi.fn(),
  resetAvailabilityLink: vi.fn(),
}));

const baseProps = {
  weekId: 7,
  status: "open" as const,
  availabilityPath: "/availability/token-1",
  availability: [
    {
      employee_id: 1,
      display_name: "小王",
      submitted: true,
      submitted_at: "2026-12-20T10:00:00",
    },
    {
      employee_id: 2,
      display_name: "小李",
      submitted: false,
      submitted_at: null,
    },
    {
      employee_id: 3,
      display_name: "小周",
      submitted: false,
      submitted_at: null,
    },
  ],
};

describe("CollectionStatusCard", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(copyText).mockResolvedValue(undefined);
    vi.mocked(openCollection).mockResolvedValue({} as never);
    vi.mocked(lockCollection).mockResolvedValue({} as never);
    vi.mocked(resetAvailabilityLink).mockResolvedValue({} as never);
  });

  it("copies collection link with the full frontend origin", async () => {
    const wrapper = mount(CollectionStatusCard, { props: baseProps });
    await wrapper.find("button.copy-link").trigger("click");
    await flushPromises();

    expect(copyText).toHaveBeenCalledWith(
      new URL("/availability/token-1", window.location.origin).href,
    );
  });

  it("copies a reminder containing exactly the unsubmitted names", async () => {
    const wrapper = mount(CollectionStatusCard, { props: baseProps });
    await wrapper.find("button.copy-reminder").trigger("click");
    await flushPromises();

    expect(copyText).toHaveBeenCalledWith(expect.stringContaining("小李、小周"));
    expect(vi.mocked(copyText).mock.calls[0][0]).not.toContain("小王");
  });

  it("requires confirmation before resetting the collection link", async () => {
    const wrapper = mount(CollectionStatusCard, { props: baseProps });
    await wrapper.find("button.reset-link").trigger("click");
    expect(resetAvailabilityLink).not.toHaveBeenCalled();
    expect(wrapper.find('[role="dialog"]').text()).toContain("旧链接会立即失效");

    await wrapper.find("button.confirm-reset-link").trigger("click");
    await flushPromises();
    expect(resetAvailabilityLink).toHaveBeenCalledWith(7);
  });

  it("locks an open collection", async () => {
    const wrapper = mount(CollectionStatusCard, { props: baseProps });
    await wrapper.find("button.lock-collection").trigger("click");
    await flushPromises();
    expect(lockCollection).toHaveBeenCalledWith(7);
  });

  it("opens an open collection that does not have a link yet", async () => {
    const wrapper = mount(CollectionStatusCard, {
      props: { ...baseProps, availabilityPath: null },
    });
    expect(wrapper.find("button.lock-collection").exists()).toBe(false);
    await wrapper.find("button.open-collection").trigger("click");
    await flushPromises();
    expect(openCollection).toHaveBeenCalledWith(7);
  });
});
