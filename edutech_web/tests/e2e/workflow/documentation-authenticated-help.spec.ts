import { expect, test } from "@playwright/test";
import { loginAsRole } from "../helpers/auth";
import type { PlaywrightRole } from "../fixtures/env";

const roleJourneys: Array<{
  role: PlaywrightRole;
  workspace: string;
  helpHref: string;
  articleHeading: string;
}> = [
  {
    role: "student",
    workspace: "/app/notifications",
    helpHref: "/doc/student-manage-notifications",
    articleHeading: "Review and manage notifications",
  },
  {
    role: "teacher",
    workspace: "/teacher/reviews",
    helpHref: "/doc/teacher-review-responses",
    articleHeading: "Review descriptive responses",
  },
  {
    role: "institute",
    workspace: "/institute/security",
    helpHref: "/doc/monitor-exam-security",
    articleHeading: "Monitor exam security and integrity",
  },
  {
    role: "parent",
    workspace: "/parent/progress",
    helpHref: "/doc/parent-monitor-learning",
    articleHeading: "Monitor a linked learner",
  },
  {
    role: "admin",
    workspace: "/admin/economy",
    helpHref: "/doc/administer-economy-access",
    articleHeading: "Administer economy and content access",
  },
];

test.describe("authenticated contextual documentation", () => {
  for (const journey of roleJourneys) {
    test(`${journey.role} opens contextual help and returns to the workspace`, async ({ page }) => {
      await loginAsRole(page, journey.role);
      await page.goto(journey.workspace, { waitUntil: "domcontentloaded" });
      await expect(page).toHaveURL(new RegExp(`${journey.workspace.replaceAll("/", "\\/")}(?:\\?|$)`));

      const help = page.getByRole("link", { name: /Help for/ });
      await expect(help).toHaveCount(1);
      await expect(help).toHaveAttribute("href", journey.helpHref);
      await help.click();

      await expect(page).toHaveURL(new RegExp(`${journey.helpHref.replaceAll("/", "\\/")}$`));
      await expect(page.getByRole("heading", { name: journey.articleHeading })).toBeVisible();
      await page.goBack();
      await expect(page).toHaveURL(new RegExp(`${journey.workspace.replaceAll("/", "\\/")}(?:\\?|$)`));

      await page.goto(journey.helpHref, { waitUntil: "domcontentloaded" });
      await page.reload();
      await expect(page).toHaveURL(new RegExp(`${journey.helpHref.replaceAll("/", "\\/")}$`));
      await expect(page.getByRole("heading", { name: journey.articleHeading })).toBeVisible();
    });
  }
});
