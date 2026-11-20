import type { DocumentationRole } from "@/lib/docs/catalog";

type HelpRule = {
  prefix: string;
  slug: string;
  label: string;
};

const roleRules: Record<DocumentationRole, HelpRule[]> = {
  student: [
    { prefix: "/app/dashboard", slug: "student-dashboard-and-search", label: "the student dashboard" },
    { prefix: "/app/search", slug: "student-dashboard-and-search", label: "student search" },
    { prefix: "/app/notifications", slug: "student-manage-notifications", label: "notifications" },
    { prefix: "/app/subscriptions", slug: "student-wallet-and-subscriptions", label: "wallet and subscriptions" },
    { prefix: "/app/wallet", slug: "student-wallet-and-subscriptions", label: "wallet and subscriptions" },
    { prefix: "/app/analytics", slug: "student-read-results-and-analytics", label: "results and analytics" },
    { prefix: "/app/results", slug: "student-read-results-and-analytics", label: "results and analytics" },
    { prefix: "/app/reports", slug: "student-read-results-and-analytics", label: "results and analytics" },
    { prefix: "/app/weak-areas", slug: "student-read-results-and-analytics", label: "results and analytics" },
    { prefix: "/app/exams", slug: "student-take-a-test", label: "tests and attempts" },
    { prefix: "/app/attempts", slug: "student-take-a-test", label: "tests and attempts" },
    { prefix: "/app/practice", slug: "student-take-a-test", label: "tests and attempts" },
    { prefix: "/app/profile", slug: "manage-profile-and-settings", label: "profile and settings" },
    { prefix: "/app/settings", slug: "manage-profile-and-settings", label: "profile and settings" },
  ],
  teacher: [
    { prefix: "/teacher/dashboard", slug: "teacher-dashboard-and-search", label: "the teacher dashboard" },
    { prefix: "/teacher/search", slug: "teacher-dashboard-and-search", label: "teacher search" },
    { prefix: "/teacher/reviews", slug: "teacher-review-responses", label: "the review queue" },
    { prefix: "/teacher/question-bank", slug: "teacher-manage-question-bank", label: "the question bank" },
    { prefix: "/teacher/exams", slug: "teacher-create-and-publish-an-exam", label: "exam creation" },
    { prefix: "/teacher/results", slug: "review-results-and-reports", label: "learner results and reports" },
    { prefix: "/teacher/reports", slug: "review-results-and-reports", label: "learner results and reports" },
  ],
  institute: [
    { prefix: "/institute/dashboard", slug: "institute-dashboard-and-search", label: "the institute dashboard" },
    { prefix: "/institute/search", slug: "institute-dashboard-and-search", label: "institute search" },
    { prefix: "/institute/economy", slug: "administer-economy-access", label: "economy oversight" },
    { prefix: "/institute/reviews", slug: "teacher-review-responses", label: "the review queue" },
    { prefix: "/institute/security", slug: "monitor-exam-security", label: "security oversight" },
    { prefix: "/institute/question-bank", slug: "teacher-manage-question-bank", label: "the question bank" },
    { prefix: "/institute/exams", slug: "teacher-create-and-publish-an-exam", label: "exam creation" },
    { prefix: "/institute/people", slug: "institute-manage-people-and-academics", label: "people and academic setup" },
    { prefix: "/institute/academic-setup", slug: "institute-manage-people-and-academics", label: "people and academic setup" },
    { prefix: "/institute/teacher-assignments", slug: "institute-manage-people-and-academics", label: "people and academic setup" },
    { prefix: "/institute/results", slug: "review-results-and-reports", label: "learner results and reports" },
    { prefix: "/institute/reports", slug: "review-results-and-reports", label: "learner results and reports" },
    { prefix: "/institute/settings", slug: "manage-profile-and-settings", label: "profile and settings" },
  ],
  parent: [
    { prefix: "/parent/settings", slug: "manage-profile-and-settings", label: "profile and settings" },
    { prefix: "/parent", slug: "parent-monitor-learning", label: "the parent workspace" },
  ],
  platform: [
    { prefix: "/admin/dashboard", slug: "platform-dashboard-and-search", label: "platform control" },
    { prefix: "/admin/search", slug: "platform-dashboard-and-search", label: "platform search" },
    { prefix: "/admin/economy", slug: "administer-economy-access", label: "economy governance" },
    { prefix: "/admin/reports", slug: "platform-review-reports", label: "platform reports" },
    { prefix: "/admin/security", slug: "monitor-exam-security", label: "platform security" },
    { prefix: "/admin/institutes", slug: "platform-govern-institutes", label: "institute governance" },
    { prefix: "/admin/people", slug: "platform-govern-institutes", label: "institute governance" },
    { prefix: "/admin/academic-setup", slug: "institute-manage-people-and-academics", label: "people and academic setup" },
    { prefix: "/admin/exams", slug: "teacher-create-and-publish-an-exam", label: "exam creation" },
    { prefix: "/admin/settings", slug: "manage-profile-and-settings", label: "profile and settings" },
    { prefix: "/admin", slug: "platform-dashboard-and-search", label: "platform control" },
  ],
};

const profileRoleToDocumentationRole: Record<string, DocumentationRole> = {
  student: "student",
  teacher: "teacher",
  institute_admin: "institute",
  parent: "parent",
  platform_admin: "platform",
};

function matchesPrefix(pathname: string, prefix: string) {
  return pathname === prefix || pathname.startsWith(`${prefix}/`);
}

export function resolveContextualHelp(pathname: string, profileRole: string) {
  const role = profileRoleToDocumentationRole[profileRole];
  if (!role) {
    return { href: "/doc", label: "Nexora documentation", coverage: "fallback" as const };
  }

  const match = roleRules[role].find((rule) => matchesPrefix(pathname, rule.prefix));
  if (match) {
    return {
      href: `/doc/${match.slug}`,
      label: match.label,
      coverage: "direct" as const,
    };
  }

  return {
    href: `/doc?role=${role}`,
    label: `${role.replaceAll("_", " ")} documentation`,
    coverage: "role-fallback" as const,
  };
}

export const contextualHelpRules = roleRules;
