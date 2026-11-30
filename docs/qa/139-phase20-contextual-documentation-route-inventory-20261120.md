# Phase 20 - Contextual Documentation Route Inventory

Date: 20 Nov 2026
Candidate base: `cc7ac0e3018644135bc114f6add1350c2bcc8188` plus the uncommitted Phase 19 documentation foundation
Inventory status: PASS for authorized local implementation and verification

## Inventory Method

The inventory counts every authenticated App Router `page.tsx` under the five role route groups. API routes, public marketing/authentication pages, and the documentation routes themselves are excluded. Dynamic detail routes count as individual rendered surfaces.

Contextual coverage has two honest states:

- **Direct workflow guide**: the current route family resolves to a tested `/doc/[slug]` article.
- **Role library fallback**: the route resolves to `/doc?role=...` because a dedicated workflow article does not yet exist.

## Coverage Summary

| Portal | Pages | Direct workflow guide | Role fallback | Direct coverage |
| --- | ---: | ---: | ---: | ---: |
| Student | 32 | 27 | 5 | 84.4% |
| Teacher | 28 | 25 | 3 | 89.3% |
| Institute admin | 37 | 32 | 5 | 86.5% |
| Parent | 6 | 6 | 0 | 100% |
| Platform admin | 16 | 10 | 6 | 62.5% |
| **Total** | **119** | **100** | **19** | **84.0%** |

These percentages measure route-to-guide routing coverage, not full functional certification or article completeness.

## Route Families

| Portal | Direct workflow families | Role-library fallback families |
| --- | --- | --- |
| Student | analytics (14), attempts (4), exams (3), practice, profile, reports, results, settings, weak areas | dashboard, notifications, search, subscriptions, wallet |
| Teacher | exams (5), question bank (7), reports (8), results (5) | dashboard, reviews, search |
| Institute admin | academic setup, exams (6), people, question bank (9), reports (8), results (5), settings, teacher assignments | dashboard, economy, reviews, search, security |
| Parent | alerts, children, dashboard, progress, search, settings | none |
| Platform admin | academic setup, exams (6), institutes, people, settings | dashboard aliases (2), economy, reports, search, security |

## Implementation Contract

- One Help action is rendered by the shared `WorkspaceTopbar`, covering all authenticated portals.
- The current pathname and authenticated profile role determine the destination.
- More-specific prefixes are evaluated before broad route families.
- Unrecognized roles fail safely to the general `/doc` library.
- The Help action has a visible label, accessible contextual name, familiar `?` symbol, and hover title.
- No authorization or backend boundary is bypassed; documentation links are navigational only.

## Next Content Priorities

1. Platform economy and security operations.
2. Institute reviews, economy, and security.
3. Teacher review workflow.
4. Student wallet/subscription and notification workflows.
5. Role dashboards and search semantics.

The route resolver should be updated to direct coverage only when the corresponding article has been written and verified.

## Verification Results

| Check | Result |
| --- | --- |
| TypeScript and Next route generation | PASS |
| Scoped ESLint | PASS, zero warnings |
| Production build | PASS, 169 static/dynamic pages generated |
| Contextual resolver contracts | 15/15 PASS |
| Rendered synthetic role shells | 5/5 PASS, exactly one expected Help link per role |
| Student desktop topbar visual review | PASS |
| Student 320px topbar visual review | PASS, no horizontal document overflow |
| Authenticated student shell AXE WCAG A/AA | PASS, zero violations |
| Phase 19 docs regression: Chromium | 3/3 PASS |
| Phase 19 docs regression: Firefox | 3/3 PASS |
| Phase 19 docs regression: WebKit | 3/3 PASS |

Rendered role-shell verification used synthetic, read-only session snapshots and did not create or modify backend records. No deployment, commit, or external action was performed.
