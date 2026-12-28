import { expect, test } from "@playwright/test";

import {
  createEmployeeViaUi,
  createShiftViaUi,
  personalCodes,
  registerViaUi,
  uniqueSuffix,
} from "./helpers";

test("manager and employee complete the full weekly scheduling flow", async ({
  page,
  browser,
  baseURL,
}) => {
  const suffix = uniqueSuffix();
  const storeName = `E2E 转角奶茶 ${suffix}`;
  const employeeOne = "E2E甲";
  const employeeTwo = "E2E乙";

  await registerViaUi(page, storeName, `owner_${suffix}`);
  await page.goto("/settings");
  await createEmployeeViaUi(page, employeeOne, personalCodes[0]);
  await createEmployeeViaUi(page, employeeTwo, personalCodes[1]);
  await createShiftViaUi(page, "早班", "08:00", "16:00", 1);
  await createShiftViaUi(page, "晚班", "16:00", "22:00", 2);

  await page.goto("/weeks");
  await page.locator('input[name="week_start"]').fill("2027-01-04");
  await page.getByRole("button", { name: "创建或打开" }).click();
  await page.waitForURL(/\/weeks\/\d+$/);
  const weekId = Number(page.url().split("/").pop());
  await expect(
    page.getByRole("heading", { name: "2027-01-04 排班工作台" }),
  ).toBeVisible();

  const firstDayRows = page
    .locator(".requirement-day")
    .first()
    .locator(".requirement-row");
  await firstDayRows.nth(0).locator('input[type="number"]').fill("1");
  await firstDayRows.nth(1).locator('input[type="number"]').fill("0");
  const requirementsSaved = page.waitForResponse(
    (response) =>
      response.url().endsWith(`/api/v1/weeks/${weekId}/requirements`) &&
      response.request().method() === "PUT" &&
      response.status() === 200,
  );
  await page.getByRole("button", { name: "保存人数需求" }).click();
  await requirementsSaved;

  const opened = page.waitForResponse(
    (response) =>
      response.url().endsWith(`/api/v1/weeks/${weekId}/collection/open`) &&
      response.status() === 200,
  );
  await page.getByRole("button", { name: "开启收集" }).click();
  const openWorkspace = await (await opened).json();
  const availabilityPath = openWorkspace.week.availability_path as string;

  const employeeContext = await browser.newContext({ baseURL });
  const employeePage = await employeeContext.newPage();
  await employeePage.goto(availabilityPath);
  await employeePage
    .locator('select[name="employee_id"]')
    .selectOption({ label: employeeOne });
  await employeePage
    .locator('input[name="personal_code"]')
    .fill(personalCodes[0]);
  await employeePage.getByRole("button", { name: "进入填写" }).click();
  await employeePage.getByRole("button", { name: "整周都能上" }).click();
  const availabilitySaved = employeePage.waitForResponse(
    (response) =>
      response.url().endsWith("/responses") &&
      response.request().method() === "PUT" &&
      response.status() === 200,
  );
  await employeePage.getByRole("button", { name: "保存可用时间" }).click();
  await availabilitySaved;
  await expect(
    employeePage.getByText("已提交，可在锁定前继续修改"),
  ).toBeVisible();
  await employeeContext.close();

  const locked = page.waitForResponse(
    (response) =>
      response.url().endsWith(`/api/v1/weeks/${weekId}/collection/lock`) &&
      response.status() === 200,
  );
  await page.getByRole("button", { name: "锁定收集" }).click();
  await locked;

  const generated = page.waitForResponse(
    (response) =>
      response
        .url()
        .endsWith(`/api/v1/weeks/${weekId}/schedule/generate`) &&
      response.status() === 200,
  );
  await page.getByRole("button", { name: "自动补齐空缺" }).click();
  const generatedWorkspace = await (await generated).json();
  expect(generatedWorkspace.draft_assignments.length).toBeGreaterThan(0);

  const filledRow = page
    .locator(".schedule-shift")
    .filter({ hasText: "1/1" })
    .first();
  await filledRow.locator("button.remove-assignment").click();
  const reloadedAfterDelete = page.waitForResponse(
    (response) =>
      response.url().endsWith(`/api/v1/weeks/${weekId}`) &&
      response.request().method() === "GET" &&
      response.status() === 200,
  );
  await filledRow.locator("button.confirm-remove").click();
  await reloadedAfterDelete;

  const emptyRow = page
    .locator(".schedule-shift")
    .filter({ hasText: "0/1" })
    .first();
  await emptyRow.locator("button.add-assignment").click();
  const picker = page.getByRole("dialog");
  const assignmentAdded = page.waitForResponse(
    (response) =>
      response
        .url()
        .endsWith(`/api/v1/weeks/${weekId}/assignments`) &&
      response.request().method() === "POST" &&
      response.status() === 200,
  );
  await picker
    .locator("button.employee-option")
    .filter({ hasText: employeeTwo })
    .click();
  await assignmentAdded;

  await page.getByRole("button", { name: "发布班表" }).click();
  await expect(page.getByRole("dialog")).toContainText("确认警告并发布");
  const published = page.waitForResponse(
    (response) =>
      response.url().endsWith(`/api/v1/weeks/${weekId}/publish`) &&
      response.status() === 200,
  );
  await page.getByRole("button", { name: "确认警告并发布" }).click();
  const publishedWorkspace = await (await published).json();
  const schedulePath = publishedWorkspace.week.schedule_path as string;

  const publicContext = await browser.newContext({ baseURL });
  const publicPage = await publicContext.newPage();
  await publicPage.goto(schedulePath);
  await expect(
    publicPage.getByRole("heading", { name: storeName }),
  ).toBeVisible();
  await publicPage.getByRole("tab", { name: "按员工查看" }).click();
  await expect(publicPage.getByText(employeeTwo).first()).toBeVisible();
  const imageHref = await publicPage
    .locator("a.public-download-image")
    .getAttribute("href");
  const imageResponse = await publicPage.request.get(imageHref!);
  expect(imageResponse.ok()).toBeTruthy();
  expect(imageResponse.headers()["content-type"]).toContain("image/png");
  const imageBytes = await imageResponse.body();
  expect(imageBytes[0]).toBe(0x89);
  await publicContext.close();
});
