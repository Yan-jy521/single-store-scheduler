import { flushPromises, mount } from "@vue/test-utils";
import { createPinia } from "pinia";
import { createMemoryHistory, createRouter } from "vue-router";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { getAuthConfig, registerManager } from "../../api/auth";
import RegisterPage from "../RegisterPage.vue";

vi.mock("../../api/auth", () => ({
  loginManager: vi.fn(),
  registerManager: vi.fn(),
  getMe: vi.fn(),
  logoutManager: vi.fn(),
  updateStore: vi.fn(),
  getAuthConfig: vi.fn(),
}));

const payload = {
  username: "owner",
  password: "StrongPass123!",
  store_name: "转角奶茶",
};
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
      { path: "/register", component: RegisterPage },
      { path: "/weeks", component: { template: "<div>weeks</div>" } },
      { path: "/login", component: { template: "<div>login</div>" } },
    ],
  });
  await router.push("/register");
  await router.isReady();
  const wrapper = mount(RegisterPage, {
    global: { plugins: [createPinia(), router] },
  });
  await flushPromises();
  return { wrapper, router };
}

async function fillRegistration(wrapper: ReturnType<typeof mount>) {
  await wrapper.find('input[name="invite_code"]').setValue("INVITE-1");
  await wrapper.find('input[name="username"]').setValue(payload.username);
  await wrapper.find('input[name="password"]').setValue(payload.password);
  await wrapper.find('input[name="store_name"]').setValue(payload.store_name);
}

describe("RegisterPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(getAuthConfig).mockResolvedValue({ require_invite: false });
  });

  it("submits open registration without an invite field", async () => {
    let resolveRequest!: (value: typeof manager) => void;
    vi.mocked(registerManager).mockReturnValue(
      new Promise((resolve) => {
        resolveRequest = resolve;
      }),
    );
    const { wrapper, router } = await mountPage();
    expect(getAuthConfig).toHaveBeenCalled();
    expect(wrapper.find('input[name="invite_code"]').exists()).toBe(false);
    await wrapper.find('input[name="username"]').setValue(payload.username);
    await wrapper.find('input[name="password"]').setValue(payload.password);
    await wrapper.find('input[name="store_name"]').setValue(payload.store_name);

    await wrapper.find("form").trigger("submit.prevent");
    expect(wrapper.find('button[type="submit"]').attributes("disabled")).toBeDefined();

    resolveRequest(manager);
    await flushPromises();

    expect(registerManager).toHaveBeenCalledWith(payload);
    expect(router.currentRoute.value.path).toBe("/weeks");
  });

  it("shows and submits the invite field when invite-only mode is enabled", async () => {
    vi.mocked(getAuthConfig).mockResolvedValue({ require_invite: true });
    vi.mocked(registerManager).mockResolvedValue(manager);
    const { wrapper } = await mountPage();
    await fillRegistration(wrapper);
    await wrapper.find("form").trigger("submit.prevent");
    await flushPromises();
    expect(registerManager).toHaveBeenCalledWith({
      ...payload,
      invite_code: "INVITE-1",
    });
  });
});
