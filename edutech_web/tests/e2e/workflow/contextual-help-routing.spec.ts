import { expect, test } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";
import { resolveContextualHelp } from "@/lib/docs/contextual-help";

const authenticatedRouteGroups = [
  { directory: "(student)/app", routeBase: "/app", role: "student" },
  { directory: "(teacher)/teacher", routeBase: "/teacher", role: "teacher" },
  { directory: "(institute)/institute", routeBase: "/institute", role: "institute_admin" },
  { directory: "(parent)/parent", routeBase: "/parent", role: "parent" },
  { directory: "(admin)/admin", routeBase: "/admin", role: "platform_admin" },
] as const;

function findPages(directory: string): string[] {
  return fs.readdirSync(directory, { withFileTypes: true }).flatMap((entry) => {
    const target = path.join(directory, entry.name);
    if (entry.isDirectory()) return findPages(target);
    return entry.name === "page.tsx" ? [target] : [];
  });
}

function discoveredAuthenticatedRoutes() {
  const appRoot = path.resolve(process.cwd(), "src/app");
  return authenticatedRouteGroups.flatMap((group) => {
    const groupRoot = path.join(appRoot, group.directory);
    return findPages(groupRoot).map((pagePath) => {
      const relative = path.relative(groupRoot, path.dirname(pagePath));
      const suffix = relative ? `/${relative}` : "";
      return { pathname: `${group.routeBase}${suffix}`, role: group.role };
    });
  });
}

const directCases = [
  ["/app/exams/abc", "student", "/doc/student-take-a-test"],
  ["/app/attempts/abc/review", "student", "/doc/student-take-a-test"],
  ["/app/analytics/topics/algebra", "student", "/doc/student-read-results-and-analytics"],
  ["/app/settings", "student", "/doc/manage-profile-and-settings"],
  ["/teacher/question-bank/import", "teacher", "/doc/teacher-manage-question-bank"],
  ["/teacher/exams/new", "teacher", "/doc/teacher-create-and-publish-an-exam"],
  ["/institute/people", "institute_admin", "/doc/institute-manage-people-and-academics"],
  ["/institute/teacher-assignments", "institute_admin", "/doc/institute-manage-people-and-academics"],
  ["/institute/results/live", "institute_admin", "/doc/review-results-and-reports"],
  ["/parent/children", "parent", "/doc/parent-monitor-learning"],
  ["/parent/settings", "parent", "/doc/manage-profile-and-settings"],
  ["/admin/institutes", "platform_admin", "/doc/platform-govern-institutes"],
  ["/admin/exams/new", "platform_admin", "/doc/teacher-create-and-publish-an-exam"],
  ["/app/notifications", "student", "/doc/student-manage-notifications"],
  ["/app/wallet", "student", "/doc/student-wallet-and-subscriptions"],
  ["/teacher/reviews", "teacher", "/doc/teacher-review-responses"],
  ["/institute/economy", "institute_admin", "/doc/administer-economy-access"],
  ["/institute/security", "institute_admin", "/doc/monitor-exam-security"],
  ["/admin", "platform_admin", "/doc/platform-dashboard-and-search"],
  ["/admin/reports", "platform_admin", "/doc/platform-review-reports"],
] as const;

test.describe("contextual help route resolver", () => {
  for (const [pathname, role, expectedHref] of directCases) {
    test(`${role} ${pathname} resolves to its workflow guide`, () => {
      expect(resolveContextualHelp(pathname, role)).toEqual(
        expect.objectContaining({ href: expectedHref, coverage: "direct" }),
      );
    });
  }

  test("all inventoried route families now resolve directly", () => {
    const routes = discoveredAuthenticatedRoutes();
    expect(routes).toHaveLength(119);
    for (const route of routes) {
      expect(
        resolveContextualHelp(route.pathname, route.role),
        `${route.role} ${route.pathname}`,
      ).toEqual(expect.objectContaining({ coverage: "direct" }));
    }
  });

  test("unknown roles receive the general documentation library", () => {
    expect(resolveContextualHelp("/unknown", "unknown_role")).toEqual({
      href: "/doc",
      label: "Nexora documentation",
      coverage: "fallback",
    });
  });
});
