import { expect, test } from "@playwright/test";

import {
  okJson,
  personalCodes,
  registerViaUi,
  uniqueSuffix,
} from "./helpers";

test("spoofed X-Forwarded-For cannot bypass personal-code rate limiting", async ({
  page,
}) => {
  const suffix = uniqueSuffix();
  await registerViaUi(
    page,
    `E2E 安全门店 ${suffix}`,
    `security_${suffix}`,
    2,
  );
  const employee = await okJson(
    await page.request.post("/api/v1/employees", {
      data: {
        display_name: "安全甲",
        personal_code: personalCodes[0],
      },
    }),
  );
  const shift = await okJson(
    await page.request.post("/api/v1/shift-templates", {
      data: {
        name: "早班",
        start_time: "08:00:00",
        end_time: "16:00:00",
        crosses_midnight: false,
        sort_order: 1,
      },
    }),
  );
  const week = await okJson(
    await page.request.post("/api/v1/weeks", {
      data: { week_start: "2027-01-18" },
    }),
  );
  await okJson(
    await page.request.put(`/api/v1/weeks/${week.id}/requirements`, {
      data: {
        items: [
          {
            work_date: "2027-01-18",
            shift_template_id: shift.id,
            required_count: 1,
          },
        ],
      },
    }),
  );
  const opened = await okJson(
    await page.request.post(`/api/v1/weeks/${week.id}/collection/open`),
  );
  const token = opened.week.availability_path.split("/").pop();

  for (let attempt = 1; attempt <= 5; attempt += 1) {
    const response = await page.request.post(
      `/api/public/availability/${token}/load`,
      {
        headers: { "X-Forwarded-For": `10.0.0.${attempt}` },
        data: {
          employee_id: employee.id,
          personal_code: "0000",
        },
      },
    );
    expect(response.status()).toBe(401);
  }

  const blocked = await page.request.post(
    `/api/public/availability/${token}/load`,
    {
      headers: { "X-Forwarded-For": "203.0.113.99" },
      data: {
        employee_id: employee.id,
        personal_code: personalCodes[0],
      },
    },
  );
  expect(blocked.status()).toBe(429);
});
