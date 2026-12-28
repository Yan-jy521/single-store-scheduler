import { expect, type Page } from "@playwright/test";

export const testPassword =
  process.env.E2E_PASSWORD ?? "E2eStrongPass123!";
export const personalCodes = ["7419", "8520"] as const;

export function inviteCode(slot: 0 | 1 | 2 = 0) {
  const values = [
    process.env.E2E_INVITE_CODE,
    process.env.E2E_INVITE_CODE_TWO,
    process.env.E2E_INVITE_CODE_THREE,
  ];
  const value = values[slot];
  if (!value) {
    throw new Error(`E2E invite ${slot + 1} is required`);
  }
  return value;
}

export function uniqueSuffix() {
  return `${Date.now()}_${Math.floor(Math.random() * 10000)}`;
}

export async function registerViaUi(
  page: Page,
  storeName: string,
  username: string,
  inviteSlot: 0 | 1 | 2 = 0,
) {
  await page.goto("/register");
  const inviteInput = page.locator('input[name="invite_code"]');
  if (await inviteInput.count()) {
    await inviteInput.fill(inviteCode(inviteSlot));
  }
  await page.locator('input[name="username"]').fill(username);
  await page.locator('input[name="password"]').fill(testPassword);
  await page.locator('input[name="store_name"]').fill(storeName);
  await page.getByRole("button", { name: "开通", exact: true }).click();
  await page.waitForURL(/\/weeks$/);
}

export async function createEmployeeViaUi(
  page: Page,
  name: string,
  code: string,
) {
  await page.getByRole("button", { name: "新增员工" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.locator('input[name="display_name"]').fill(name);
  await dialog.locator('input[name="personal_code"]').fill(code);
  await dialog.getByRole("button", { name: "保存员工" }).click();
  await expect(dialog).toHaveCount(0);
}

export async function createShiftViaUi(
  page: Page,
  name: string,
  start: string,
  end: string,
  order: number,
) {
  await page.getByRole("button", { name: "新增班次" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.locator('input[name="name"]').fill(name);
  await dialog.locator('input[name="start_time"]').fill(start);
  await dialog.locator('input[name="end_time"]').fill(end);
  await dialog.locator('input[name="sort_order"]').fill(String(order));
  await dialog.getByRole("button", { name: "保存班次" }).click();
  await expect(dialog).toHaveCount(0);
}

export async function okJson(response: {
  ok(): boolean;
  status(): number;
  json(): Promise<unknown>;
}) {
  expect(response.ok(), `HTTP ${response.status()}`).toBeTruthy();
  return response.json();
}
