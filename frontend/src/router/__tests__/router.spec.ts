import { createPinia, setActivePinia } from "pinia";
import { createMemoryHistory } from "vue-router";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { getMe } from "../../api/auth";
import { ApiError } from "../../api/http";
import { createAppRouter } from "../index";

vi.mock("../../api/auth", () => ({
  loginManager: vi.fn(),
  registerManager: vi.fn(),
  getMe: vi.fn(),
  logoutManager: vi.fn(),
  updateStore: vi.fn(),
  getAuthConfig: vi.fn().mockResolvedValue({ require_invite: false }),
}));

describe("router authentication guard", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    setActivePinia(createPinia());
  });

  it("redirects unauthenticated manager routes to login", async () => {
    vi.mocked(getMe).mockRejectedValue(new ApiError(401, "AUTH_REQUIRED", "请先登录"));
    const router = createAppRouter(createMemoryHistory());
    await router.push("/weeks");
    await router.isReady();
    expect(router.currentRoute.value.path).toBe("/login");
    expect(router.currentRoute.value.query.redirect).toBe("/weeks");
  });

  it("keeps public token routes open without calling /me", async () => {
    const router = createAppRouter(createMemoryHistory());
    await router.push("/s/public-token");
    await router.isReady();
    expect(router.currentRoute.value.path).toBe("/s/public-token");
    expect(getMe).not.toHaveBeenCalled();
  });
});
