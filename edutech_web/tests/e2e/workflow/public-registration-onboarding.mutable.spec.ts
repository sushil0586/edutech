import { expect, test } from "@playwright/test";
import { expectStudentWorkspace } from "../helpers/navigation";
import {
  completeStudentProfile,
  registerBaseRole,
} from "../helpers/registration";

test.describe("Public registration onboarding completion", () => {
  test("@workflow @mutable public student signup can complete onboarding and enter the student workspace", async ({
    page,
  }) => {
    test.setTimeout(180000);

    const identity = await registerBaseRole(page, "student");

    await expect(page).toHaveURL(/\/complete-profile/);
    await expect(page.getByText(/complete profile|class level|exam interest/i).first()).toBeVisible();
    await completeStudentProfile(page);

    await expect
      .poll(() => /\/app(\/|$)/.test(new URL(page.url()).pathname), { timeout: 30000 })
      .toBe(true);
    await expectStudentWorkspace(page);

    await page.goto("/app/profile");
    await expect(page.getByRole("heading", { name: /profile/i }).first()).toBeVisible();
    await expect(page.getByText(identity.email).first()).toBeVisible();
  });

  test("@workflow teacher signup link offers student registration and administrator guidance", async ({ page }) => {
    await page.goto("/signup?role=teacher");
    await expect(page.locator('input[name="role"]')).toHaveValue("student");
    await expect(page.getByText(/teacher, parent, or institute accounts, contact your institute administrator/i)).toBeVisible();
  });
});
