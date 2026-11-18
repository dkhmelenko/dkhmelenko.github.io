# Professional Site Implementation Plan

> **For agentic workers:** Use superpowers:subagent-driven-development or
> superpowers:executing-plans. Track completion below.

**Goal:** Deliver a maintainable multipage professional Jekyll site with automatic
Medium previews and preserved products.

**Architecture:** Minimal Mistakes 4.28.1 with small local styles/templates, static
pages, talks collection, and JSON data for external articles and products. Python
RSS synchronization persists article metadata; GitHub Actions builds/deploys
Jekyll to the existing GitHub Pages destination.

**Tech stack:** Jekyll, Liquid, Sass, Python standard library, GitHub Actions.

**Spec:** ../specs/2026-11-18-professional-site-design.md

## Global constraints

- English, Jekyll, existing domain/hosting, all six existing products.
- Article previews link to Medium; automatically refreshed without runtime fetch.
- Source public claims; keep unknown achievements out of public copy.
- No push, merge, or deployment during implementation.

## Review focus

- A broken Medium response must not erase the archive or prevent a cached build.
- Repeated URLs and limited recent feeds must not duplicate or remove records.
- Untrusted RSS markup/URLs must not become executable page content.
- Nested pages and dated product redirects must work with absolute asset paths.
- Scheduling, persistence, and deployment must function without recursive runs.

## Tasks

- [x] 1. Theme foundation and pages. Add Gemfile/build configuration, navigation,
  homepage, About/Services/Products/Articles/Talks pages, sourced data, small styles,
  redirects; remove obsolete Agency runtime and generated files. Run Jekyll build
  and artifact checks for pages, links, product inventory and chronological feed.
- [x] 2. Medium importer. Create scripts/sync_medium.py and tests/test_sync_medium.py.
  Public interface: sync(feed_url, data_path, timeout=20) returns changed boolean;
  CLI exits successfully on recoverable remote errors with cached valid data,
  fails when no valid data can be served. JSON schema: id, title, date (ISO), url,
  excerpt, optional image/publication. Test before implementation; verify all
  listed failure classes. Agent owns importer/tests only.
- [x] 3. Automation/documentation. Build/test/deploy workflow with Ruby 3.3, locked
  dependencies, scheduled/manual sync with persisted metadata and no empty commit;
  least privilege, PR verification without deployment. README explains local
  preview, content editing, sync/failures, Actions Pages setting, rollback.
- [x] 4. Verification/review. Full importer suite, real production Jekyll build,
  rendered HTML link/content checks; independent code review then verified fixes.
  Commit verified work on the requested branch and report remaining limits.

## Implementation evidence

- 20 Python behavioral tests pass, including regressions for malformed embedded
  HTML and removal of Medium RSS promotional boilerplate.
- Real production Jekyll build passes with Minimal Mistakes 4.28.1.
- Built artifact checks pass: public pages, navigation, article ordering, six
  products, legacy redirects, feed, local links/assets, IDs, headings, form labels.
- Live RSS import populated ten articles; repeated import reported unchanged.
- actionlint 1.7.12 validates the workflow.
- Independent review found skip propagation into deploy and malformed RSS HTML
  bypassing cached fallback. Both were fixed; the importer regression went
  RED to GREEN, and the full suite/build were rerun. Minor heading levels and
  cache ignore configuration were also corrected.
- Browser automation was unavailable; native Chrome access timed out. Local
  HTTP serving was verified, but visual desktop/mobile QA remains unverified.
- No remote workflow or deployment was run. Pages source must be set to Actions
  when publishing. Existing Formspree was preserved, without sending a message.

## Implementation decisions

- Work in the requested new branch in the existing clean checkout, rather than
  introduce another worktree.
- Use the supported Jekyll 3.10 series with a locked theme and dependencies;
  Actions specifies Ruby 3.3. Local verification used available system Ruby 2.6.
- Preserve the native contact form and email alternative rather than introduce
  another contact provider.
- Ship the verified recent RSS archive; historical completeness beyond that
  feed is not claimed and can be expanded with persistent curated records.
