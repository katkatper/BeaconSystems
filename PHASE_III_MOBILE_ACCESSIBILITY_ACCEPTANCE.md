# Phase III mobile and accessibility acceptance

## Status

**Release sign-off: pending.** Scoped browser and live staging checks passed, but
physical-device and screen-reader acceptance is not yet recorded. A passing
automated scan is not a substitute for those checks.

Automated lint, build and contract checks are prerequisites, not proof of browser
or assistive-technology acceptance. Complete this matrix against a production-like
PostgreSQL staging deployment with representative, non-production case data.

## Verified staging baseline

Baseline: `454fa29`. Local Docker/PostgreSQL staging on Windows with synthetic
records only. The following results are limited to the screens and states tested.

| Check | Result |
| --- | --- |
| Investigator and role-access browser regression suites | 60 passed across Playwright desktop Chromium, Firefox, WebKit, and emulated phone and tablet projects; these suites mock API responses |
| Investigator Workspace and Case Overview at 320 CSS pixels | No page-level horizontal scrolling; no automated axe violations on the tested screens |
| Supervisor view at 810 and 1080 CSS pixels; BOLO form at 1080 | No page-level horizontal scrolling; no automated axe violations after correcting form control labels |
| Investigator keyboard navigation | Skip link moved focus to main content; case tabs could be activated by keyboard and retained a visible focus indicator with forced colors |
| Reduced motion | Investigator Workspace and Case Overview were exercised with reduced motion enabled; checks did not cover animation-dependent behavior app-wide |
| Two-role BOLO walkthrough | Investigator drafted and edited; supervisor activated; an unauthorized activation was rejected by the API |

Synthetic staging references: `MP-2027-000036` for the responsive walkthrough
and `MP-2027-000038` for the two-role BOLO walkthrough. Test accounts were disabled
and test BOLOs were closed. The BOLO walkthrough is functional evidence, not a
screen-reader or keyboard-only result.

### Windows staging follow-up

| Check | Result |
| --- | --- |
| Keyboard navigation, synthetic case `MP-2027-000039` | Passed for in-page controls in Chromium on Windows: Tab/Enter reached the investigator draft link, form fields and Save, and the supervisor Drafts and Approve & Activate buttons. Staging verified draft and active states. The harness supplied authenticated sessions and accepted the native confirmation programmatically, so sign-in and keyboard operation of the native dialog remain unverified. |
| NVDA | Not run. NVDA was not found running or in the Windows app inventory or standard installation locations. No screen-reader announcements were verified. |
| 200% native browser zoom — BOLO Board | Passed in Windows Chrome staging, as reported by the product owner. The case number was readable in both roles; the investigator could reach Save BOLO Draft and the supervisor could reach Approve & Activate without sideways scrolling. This was a layout and control access check, not a second submission or activation test. |

The internal-only test BOLO was closed and the temporary accounts were disabled.
This follow-up does not constitute final Windows accessibility sign-off.

In a subsequent hands-on session, the product owner opened temporary NVDA and
Speech Viewer and reported that NVDA announced the Draft a BOLO link. The
product owner confirmed that the staging BOLO workflow worked and closed this
focused check. Draft and active BOLO cards were independently verified to show
the case number. The subsequent 200% browser zoom check passed for both BOLO
roles as recorded above. Detailed NVDA announcements for draft save and
supervisor approval and the remaining device matrix were not separately
recorded as passing. The temporary NVDA processes were stopped.

MFA enrollment shows a browser-generated QR code centered on the setup card;
both desktop and phone browser placement checks passed.

## Remaining hands-on sign-off

- [ ] Complete the required device and assistive-technology matrix below. Use a
  synthetic supervisor and a synthetic investigator; do not use real case data.
- [x] Verify 200% **browser zoom** for the BOLO Board in both roles in Windows Chrome.
- [ ] Check 200% browser zoom on the other critical workflows and required
  environments, including error states.
- [ ] With keyboard and screen reader, check sign-in/MFA, focus order and visible
  focus, case tabs, form names, errors, and save or confirmation announcements.
- [ ] Verify that an investigator can draft a BOLO and that the supervisor can
  review and activate it. Check focus and announcements when canceling and
  confirming. Also run the investigator critical flows below.
- [ ] Record results, test date, browser/OS and assistive technology versions,
  and any blocking defects. Obtain product owner and accessibility reviewer
  approval once the required checks pass.

## Required environments

| Environment | Minimum acceptance target |
| --- | --- |
| Windows | Current Chrome, Edge, Firefox; keyboard-only; NVDA with Chrome or Firefox |
| macOS | Current Safari and Chrome; keyboard-only; VoiceOver with Safari |
| iOS | Current Safari on an iPhone-sized viewport; VoiceOver |
| Android | Current Chrome on a phone-sized viewport; TalkBack |
| Tablet | Current Safari or Chrome in portrait and landscape |

Record browser, operating-system and assistive-technology versions with the test
date. A failed critical workflow blocks Phase III release acceptance.

## Investigator critical-flow checks

- Sign in, reach Investigator Workspace and sign out without a pointer.
- Use the skip link and confirm focus enters the main workspace.
- Open an assigned case and move through case tabs in a predictable order.
- Review an urgent alert and return to the originating case.
- Open, read and mark an investigator notification read; confirm the unread count
  changes and remains read after signing in on another browser.
- Review a generated match, enter a disposition reason and confirm the decision.
- Upload evidence using labels, validation messages and keyboard controls.
- At 320 CSS pixels wide, complete each flow without page-level horizontal loss;
  data tables may scroll inside their own region.
- At 200% browser zoom, content and controls remain available without overlap.
- With reduced motion enabled, no essential status depends on animation.
- With forced colors or increased contrast enabled, focus and unread states remain
  distinguishable without color alone.

## Acceptance evidence

For every environment, record pass/fail, tester, date, defects and links to captured
evidence. Critical and high-severity findings must be resolved and retested. Medium
findings require a documented release decision; low findings may enter the backlog.

Phase III is accepted only when all critical flows pass in every required environment
and the product owner and accessibility reviewer approve the recorded evidence.
