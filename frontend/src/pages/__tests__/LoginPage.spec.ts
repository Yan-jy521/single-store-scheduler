import { flushPromises, mount } from "@vue/test-utils";
import { createPinia } from "pinia";
import { createMemoryHistory, createRouter } from "vue-router";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { loginManager } from "../../api/auth";
import { ApiError } from "../../api/http";
import LoginPage from "../LoginPage.vue";

vi.mock("../../api/auth", () => ({
  loginManager: vi.fn(),
  registerManager: vi.fn(),
  getMe: vi.fn(),
  logoutManager: vi.fn(),
  updateStore: vi.fn(),
  getAuthConfig: vi.fn().mockResolvedValue({ require_invite: false }),
}));

const manager = {
  manager_id: 1,
  username: "owner",
  store_id: 1,
  store_name: "转角奶茶",
};

async function mountPage() {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/login", component: LoginPage },
      { path: "/weeks", component: { template: "<div>weeks</div>" } },
      { path: "/settings", component: { template: "<div>settings</div>" } },
      { path: "/register", component: { template: "<div>register</div>" } },
    ],
  });
  await router.push("/login?redirect=/settings");
  await router.isReady();
  const wrapper = mount(LoginPage, {
    global: { plugins: [createPinia(), router] },
  });
  return { wrapper, router };
}

describe("LoginPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("logs in and follows the redirect query", async () => {
    vi.mocked(loginManager).mockResolvedValue(manager);
    const { wrapper, router } = await mountPage();

    await wrapper.find('input[name="username"]').setValue("owner");
    await wrapper.find('input[name="password"]').setValue("StrongPass123!");
    await wrapper.find("form").trigger("submit.prevent");
    await flushPromises();

    expect(loginManager).toHaveBeenCalledWith({
      username: "owner",
      password: "StrongPass123!",
    });
    expect(router.currentRoute.value.path).toBe("/settings");
  });

  it("shows inline errors and re-enables submit after failure", async () => {
    vi.mocked(loginManager).mockRejectedValue(
      new ApiError(401, "INVALID_CREDENTIALS", "账号或密码错误"),
    );
    const { wrapper } = await mountPage();
    await wrapper.find('input[name="username"]').setValue("owner");
    await wrapper.find('input[name="password"]').setValue("wrong-pass");
    await wrapper.find("form").trigger("submit.prevent");
    await flushPromises();

    expect(wrapper.find('[role="alert"]').text()).toContain("账号或密码错误");
    expect(wrapper.find('button[type="submit"]').attributes("disabled")).toBeUndefined();
  });
});
