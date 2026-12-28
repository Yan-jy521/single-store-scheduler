import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiError, apiFetch } from "../http";

function jsonResponse(status: number, body: unknown) {
  return {
    ok: status >= 200 && status < 300,
    status,
    headers: new Headers({ "content-type": "application/json" }),
    json: vi.fn().mockResolvedValue(body),
    text: vi.fn().mockResolvedValue(JSON.stringify(body)),
  };
}

describe("apiFetch", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("maps FastAPI errors to ApiError without leaking raw response text", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        jsonResponse(409, { code: "CONFLICT", message: "已存在" }),
      ),
    );

    await expect(apiFetch("/api/v1/test")).rejects.toMatchObject({
      status: 409,
      code: "CONFLICT",
      message: "已存在",
    });
  });

  it("uses a generic message for non-JSON errors", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: false,
        status: 502,
        headers: new Headers({ "content-type": "text/html" }),
        text: vi.fn().mockResolvedValue("<html>secret upstream details</html>"),
      }),
    );
    await expect(apiFetch("/api/v1/test")).rejects.toEqual(
      expect.objectContaining({
        status: 502,
        code: "HTTP_ERROR",
        message: "请求失败，请稍后重试",
      }),
    );
  });

  it("sends same-origin credentials and returns parsed JSON", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(200, { ok: true }));
    vi.stubGlobal("fetch", fetchMock);

    await expect(apiFetch("/api/v1/me")).resolves.toEqual({ ok: true });
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/v1/me",
      expect.objectContaining({ credentials: "same-origin" }),
    );
  });

  it("returns undefined for 204 responses", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        status: 204,
        headers: new Headers(),
        json: vi.fn(),
      }),
    );
    await expect(apiFetch("/api/v1/auth/logout", { method: "POST" })).resolves.toBeUndefined();
  });

  it("exposes ApiError fields", () => {
    const error = new ApiError(400, "BAD", "参数错误");
    expect(error).toBeInstanceOf(Error);
    expect(error.status).toBe(400);
    expect(error.code).toBe("BAD");
    expect(error.message).toBe("参数错误");
  });
});
