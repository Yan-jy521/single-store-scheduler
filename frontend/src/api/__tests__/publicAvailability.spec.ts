import { afterEach, describe, expect, it, vi } from "vitest";

import {
  loadAvailability,
  saveAvailability,
} from "../publicAvailability";

function jsonResponse(body: unknown) {
  return {
    ok: true,
    status: 200,
    headers: new Headers({ "content-type": "application/json" }),
    json: vi.fn().mockResolvedValue(body),
  };
}

describe("public availability API", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("sends personal code only in POST and PUT JSON bodies", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ employee_id: 2 }))
      .mockResolvedValueOnce(jsonResponse({ employee_id: 2 }));
    vi.stubGlobal("fetch", fetchMock);

    await loadAvailability("tok_week_1", {
      employee_id: 2,
      personal_code: "1234",
    });
    await saveAvailability("tok_week_1", {
      employee_id: 2,
      personal_code: "1234",
      slots: [
        { date: "2026-12-21", shift_template_id: 1, available: true },
      ],
    });

    const urls = fetchMock.mock.calls.map(([url]) => String(url)).join(" ");
    expect(urls).not.toContain("1234");
    expect(fetchMock.mock.calls[0][0]).toBe(
      "/api/public/availability/tok_week_1/load",
    );
    expect(fetchMock.mock.calls[0][1]).toMatchObject({
      method: "POST",
      credentials: "same-origin",
    });
    expect(fetchMock.mock.calls[0][1].body).toContain('"personal_code":"1234"');
    expect(fetchMock.mock.calls[1][0]).toBe(
      "/api/public/availability/tok_week_1/responses",
    );
    expect(fetchMock.mock.calls[1][1]).toMatchObject({ method: "PUT" });
  });
});
