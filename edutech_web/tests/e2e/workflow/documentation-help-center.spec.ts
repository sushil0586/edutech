import { expect, test } from "@playwright/test";

test.describe("documentation help center", () => {
  test("supports search, role filtering, deep links, and history", async ({ page }) => {
    await page.goto("/doc");
    await expect(page).toHaveTitle(/Help and documentation/);
    await expect(page.getByRole("heading", { name: "Find the answer. Complete the task." })).toBeVisible();
    await expect(page.getByRole("heading", { name: "21 guides" })).toBeVisible();

    const search = page.getByRole("searchbox", { name: "Search documentation" });
    await search.fill("question bank");
    await expect(page).toHaveURL(/q=question\+bank/);
    await expect(page.getByRole("link", { name: /Manage the question bank/ })).toBeVisible();
    await expect(page.getByRole("heading", { name: "3 guides" })).toBeVisible();

    await page.getByRole("button", { name: "Clear filters" }).click();
    await page.getByRole("button", { name: "Parent" }).click();
    await expect(page).toHaveURL(/role=parent/);
    await expect(page.getByRole("link", { name: /Monitor a linked learner/ })).toBeVisible();
    await expect(page.getByRole("link", { name: /Create and publish an exam/ })).toHaveCount(0);

    await page.getByRole("link", { name: /Monitor a linked learner/ }).click();
    await expect(page).toHaveURL(/\/doc\/parent-monitor-learning$/);
    await expect(page).toHaveTitle(/Monitor a linked learner/);
    await expect(page.getByRole("heading", { name: "Steps" })).toBeVisible();
    await expect(page.getByRole("heading", { name: "Expected result" })).toBeVisible();

    await page.goBack();
    await expect(page).toHaveURL(/role=parent/);
    await expect(page.getByRole("button", { name: "Parent", pressed: true })).toBeVisible();
  });

  test("article is keyboard usable and contains complete task guidance", async ({ page }) => {
    await page.goto("/doc/student-take-a-test");
    await expect(page.getByRole("heading", { name: "Take and submit a test" })).toBeVisible();
    await expect(page.getByRole("listitem")).toHaveCount(8);

    const firstProblem = page.getByText("A test is missing", { exact: true });
    await firstProblem.focus();
    await page.keyboard.press("Enter");
    await expect(page.getByText(/Check its schedule and your active subject context/)).toBeVisible();

    await page.reload();
    await expect(page.getByRole("link", { name: /Open this workspace/ })).toHaveAttribute("href", "/app/exams");
  });

  test("contains content at 320px without horizontal page overflow", async ({ page }) => {
    await page.setViewportSize({ width: 320, height: 800 });
    await page.goto("/doc");
    await expect(page.getByRole("heading", { name: "Find the answer. Complete the task." })).toBeVisible();

    const dimensions = await page.evaluate(() => ({
      scrollWidth: document.documentElement.scrollWidth,
      clientWidth: document.documentElement.clientWidth,
    }));
    expect(dimensions.scrollWidth).toBeLessThanOrEqual(dimensions.clientWidth);

    await page.goto("/doc/teacher-create-and-publish-an-exam");
    const articleDimensions = await page.evaluate(() => ({
      scrollWidth: document.documentElement.scrollWidth,
      clientWidth: document.documentElement.clientWidth,
    }));
    expect(articleDimensions.scrollWidth).toBeLessThanOrEqual(articleDimensions.clientWidth);
  });
});
