import { test, expect } from "@playwright/test";
import { registerBaseRole } from "../helpers/registration";

test.describe("Registration smoke journeys", () => {
  test("@smoke student registration can reach profile completion flow", async ({ page }) => {
    await registerBaseRole(page, "student");

    await expect(page).toHaveURL(/\/complete-profile/);
    await expect(page.getByText(/complete profile|class level|exam interest/i).first()).toBeVisible();
  });

  test("@smoke teacher signup link does not offer teacher self-registration", async ({ page }) => {
    await page.goto("/signup?role=teacher");
    await expect(page.locator('input[name="role"]')).toHaveValue("student");
    await expect(page.getByText(/teacher, parent, or institute accounts, contact your institute administrator/i)).toBeVisible();
  });
});
