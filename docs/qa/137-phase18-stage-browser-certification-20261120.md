# Phase 18 - Stage Browser Certification

Date: 2026-11-20
Target: `https://learn.accerio.in`
Verdict: **PASS for the authorized stage browser scope**

## Candidate

- Deployed commit: `cc7ac0e3018644135bc114f6add1350c2bcc8188`
- Release: `phase17-20261120T100829Z`
- Artifact SHA-256: `5b40056e3633bf5faed79df13c09000cc3f83c9979766f34147c79cd14845b7a`
- Browser engines: Chromium, Firefox and WebKit
- Synthetic scope: one receipt-owned tenant and five role accounts

Every authenticated landing response exposed the expected build and artifact headers. Source and deployment identity did not drift during execution.

## Results

| Scenario | Result |
| --- | --- |
| Five-role authenticated landing across three engines | PASS, 15/15 |
| Cross-role protected-route denial and role redirect | PASS, 15/15 |
| Deployed build and artifact header identity | PASS, 15/15 |
| WCAG A/AA AXE checks on authenticated role landings | PASS, zero violations |
| Login page at 320 x 800 in three engines | PASS, no horizontal overflow |
| Privacy, Terms and Support separation | PASS, three distinct links in each engine |
| Keyboard focus entry on authenticated pages | PASS, 15/15 |
| Browser console errors | PASS, zero |
| Unexpected network failures | PASS, zero |
| Successful logout, cookie clearing and `/login` return | PASS, 3/3 |
| Post-logout access-token replay | PASS, HTTP 401 in all engines |
| Post-logout refresh-token replay | PASS, HTTP 401 in all engines |
| Exact synthetic cleanup | PASS, zero tenant/user/profile/audit residue |
| Shared-host health after cleanup | PASS |

The raw browser capture retains 144 `net::ERR_ABORTED` requests. All are Next.js speculative `_rsc` prefetch cancellations during full navigation; they were retained but excluded from the unexpected-failure count. No non-prefetch request failure was observed.

## Visual Review

All 15 authenticated role/engine screenshots and all six final login/logout screenshots were inspected. Platform administrator, institute administrator, teacher, student and parent dashboards rendered without incoherent overlap, clipping or blank content. Chromium, Firefox and WebKit remained consistent. The 320px login layout is long by design but contained, readable and free of horizontal overflow. Visible focus outlines in several captures are expected keyboard-focus evidence.

## Failed Attempts

Two non-product harness failures are preserved:

1. Attempt 1 looked for the desktop sidebar logout button while the page remained 320px wide. The rerun preserved the mobile login check and expanded the same session before exercising logout.
2. Attempt 2 called the nonexistent `/api/v1/auth/token/refresh/` path and received HTTP 404. The focused rerun used the frozen `/api/v1/auth/refresh/` contract and received HTTP 401 after logout in every engine.

No acceptance assertion was removed. Speculative prefetch cancellation is reported separately from unexpected transport failure.

## Data Custody

- Tenant: exact receipt-owned `P18S01` fixture.
- Users: exact receipt-owned IDs `59` through `63` for platform admin, institute admin, teacher, student and parent.
- Cleanup revalidated tenant metadata, user IDs and profile campaign ownership before deletion.
- Post-cleanup inspection found zero campaign tenants, users, profiles and audit events.
- The campaign throttle cache key was deleted.
- No real user, provider delivery, DNS, deployment configuration or sibling application data was touched.

## Evidence

Evidence is retained under `docs/qa/evidence/phase18-stage-browser-certification-20261120/`. The package contains 49 files, including fixture receipts, failed attempts, final browser results, screenshots, health readbacks and `SHA256SUMS`. Credentials, cookies and raw token values are excluded.

## Scope Boundary

This is same-agent stage verification of the deployed candidate, not independent final certification of every Nexora workflow. It covers role entry, RBAC redirect behavior, responsive login presentation, accessibility, console/network health and logout/session invalidation. Deep feature workflows, load qualification, backup restoration and the outstanding npm advisories remain separate phases.

## Verdict

**PASS** for Phase 18 stage browser certification. No P0, P1 or P2 acceptance defect was observed in the authorized scope. Exact cleanup and shared-host preservation passed. Independent certification has not been claimed.
