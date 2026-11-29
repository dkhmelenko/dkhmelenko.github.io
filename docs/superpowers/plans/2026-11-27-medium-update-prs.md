# Medium Update PRs Implementation Plan

**Goal:** Import newly discovered Medium articles into a single reviewable PR,
run site and browser checks on that PR, and publish only after merge.

**Architecture:** A dedicated daily/manual sync workflow checks out the default
branch, retains additions from an existing automation PR, imports RSS, and opens
or updates `automation/medium-articles`. The normal PR workflow validates the
merge result with Python tests, a production Jekyll build, artifact verification,
and desktop/mobile browser checks. Per the owner's choice, use the built-in
GITHUB_TOKEN and approve PR workflow runs in GitHub; no extra token secret.

**Scope and constraints:** Keep Jekyll, GitHub Pages, the 06:23 UTC schedule,
existing article metadata, and manual merges. No direct default-branch content
pushes, auto-merges, or deployments from the sync workflow. Only public metadata
in `_data/articles.json` belongs in the automated PR. No live PR or remote setting
changes are part of local implementation.

## Task 1: Preserve pending article additions

- [x] Test that an open PR's articles survive even after they leave RSS, while
  default-branch curated values win on duplicate story IDs.
- [x] Extend `scripts/sync_medium.py` with an optional pending-archive input;
  validate it with the existing cache validator before network requests.
- [x] Cover repeated imports, failed RSS requests, and malformed pending data.

## Task 2: Browser checks and review artifacts

- [x] Add a pinned browser test dependency and a test runner that serves the
  generated site on an ephemeral loopback port.
- [x] Check public pages at desktop and phone widths for missing local assets,
  JavaScript errors, horizontal overflow, and broken article pagination.
- [x] Save screenshots for review; skip external embeds and services so their
  availability does not determine whether the site's own layout passes.
- [x] Exclude browser tooling/results from the public site.

## Task 3: PR automation and deployment boundaries

- [x] Separate daily/manual Medium sync from the build/publish workflow.
- [x] Reuse one automation branch and PR, retaining pending metadata before RSS
  import; create no PR when no new article is found.
- [x] Use GITHUB_TOKEN for PR creation and document the owner's workflow approval
  step and the repository setting allowing Actions to create PRs.
- [x] Run importer/site tests, production build, HTML/assets verification, and
  browser checks on every PR. Upload screenshots and a built preview artifact.
- [x] Keep publication restricted to the default branch after checks succeed.
- [x] Validate workflow syntax and job permissions, run local checks, update
  README, and save the implementation locally.

## Review focus

- Unmerged articles falling out of RSS must not disappear from the next PR.
- A later default-branch metadata edit must take precedence over pending data.
- An unchanged RSS feed must not produce a new daily PR or rewrite commit.
- Bot-created PR checks must clearly require the owner's chosen workflow approval.
- PRs and the sync workflow must never upload a Pages deployment artifact.
- Very long article titles must remain visible without horizontal page overflow.

## Verification

- 25 importer tests, nine site tests, and two browser tests pass. Browser tests
  exercise 20 desktop/phone page renders and save screenshots for inspection.
- Production Jekyll build and the complete generated-site verifier pass.
- actionlint 1.7.12 accepts both workflows. Independent code review found no
  material issues, including a follow-up review of merge-base filtering.
- A CLI fixture confirms pending additions survive and a second unchanged import
  leaves the archive untouched. The real 141-article archive was not modified.
- No remote workflow was run and no repository settings or remote branches were changed.
  Merge the implementation and enable Actions PR creation before using the flow.
