import { expect, test } from "@playwright/test";

import {
  okJson,
  personalCodes,
  registerViaUi,
  uniqueSuffix,
} from "./helpers";

test.use({ viewport: { width: 390, height: 844 } });

test("mobile workspace and public schedule avoid horizontal scrolling", async ({
  page,
  context,
  baseURL,
}) => {
  const suffix = uniqueSuffix();
  const storeName = `E2E 手机门店 ${suffix}`;
  await registerViaUi(page, storeName, `mobile_${suffix}`, 1);

  const employeeOne = await okJson(
    await page.request.post("/api/v1/employees", {
      data: {
        display_name: "移动甲",
        personal_code: personalCodes[0],
      },
    }),
  );
  const employeeTwo = await okJson(
    await page.request.post("/api/v1/employees", {
      data: {
        display_name: "移动乙",
        personal_code: personalCodes[1],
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
      data: { week_start: "2027-01-11" },
    }),
  );
  await okJson(
    await page.request.put(`/api/v1/weeks/${week.id}/requirements`, {
      data: {
        items: [
          {
            work_date: "2027-01-11",
            shift_template_id: shift.id,
            required_count: 1,
          },
        ],
      },
    }),
  );
  const opened = await okJson(
    await page.request.post(
      `/api/v1/weeks/${week.id}/collection/open`,
    ),
  );
  const token = opened.week.availability_path.split("/").pop();
  const allSlots = Array.from({ length: 7 }, (_, offset) => ({
    date: new Date(Date.UTC(2027, 0, 11 + offset))
      .toISOString()
      .slice(0, 10),
    shift_template_id: shift.id,
    available: true,
  }));
  await okJson(
    await page.request.put(`/api/public/availability/${token}/responses`, {
      data: {
        employee_id: employeeOne.id,
        personal_code: personalCodes[0],
        slots: allSlots,
      },
    }),
  );
  await okJson(
    await page.request.post(`/api/v1/weeks/${week.id}/assignments`, {
      data: {
        work_date: "2027-01-11",
        shift_template_id: shift.id,
        employee_id: employeeOne.id,
      },
    }),
  );
  const published = await okJson(
    await page.request.post(`/api/v1/weeks/${week.id}/publish`, {
      data: { acknowledge_warnings: true },
    }),
  );

  await page.goto(`/weeks/${week.id}`);
  await expect(
    page.getByRole("heading", { name: "2027-01-11 排班工作台" }),
  ).toBeVisible();
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(391);

  await page.locator("button.add-assignment").first().click();
  const picker = page.getByRole("dialog");
  const added = page.waitForResponse(
    (response) =>
      response
        .url()
        .endsWith(`/api/v1/weeks/${week.id}/assignments`) &&
      response.request().method() === "POST" &&
      response.status() === 200,
  );
  await picker
    .locator("button.employee-option")
    .filter({ hasText: "移动乙" })
    .click();
  await added;

  await page.getByRole("button", { name: /移除移动乙/ }).first().click();
  const reloaded = page.waitForResponse(
    (response) =>
      response.url().endsWith(`/api/v1/weeks/${week.id}`) &&
      response.request().method() === "GET" &&
      response.status() === 200,
  );
  await page.getByRole("button", { name: "确认移除" }).click();
  await reloaded;
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(391);

  const publicPage = await context.newPage();
  await publicPage.goto(published.week.schedule_path);
  await expect(publicPage.getByText("按天查看")).toBeVisible();
  expect(
    await publicPage.evaluate(
      () => document.documentElement.scrollWidth,
    ),
  ).toBeLessThanOrEqual(391);
});
