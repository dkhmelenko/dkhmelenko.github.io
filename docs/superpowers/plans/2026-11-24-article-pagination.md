# Article pagination implementation plan

**Goal:** Paginate the stored Medium archive, preserving automatic RSS updates
and direct links to the original stories. Backfill older published articles once
the owner supplies a Medium export; no export is currently in the workspace.

**Design:** Ten previews per page, newest first. `/articles/` is page one;
`/articles/page/2/` and subsequent routes are generated during every Jekyll build.
Previous/Next links and page numbers are keyboard accessible. Homepage selection
remains three entries. An empty archive renders an empty state, with no pager.

**Approaches:** A small Jekyll generator is selected so plain `jekyll serve` and
the existing Actions build work without a preparation command. Browser-only
pagination adds JavaScript dependence, while the existing `jekyll-paginate`
plugin handles blog posts rather than this JSON archive. No new gem is needed.

**Spec:** Owner approved the proposed archive backfill + pagination + continuing
RSS synchronization. Existing site constraints in
`../specs/2026-11-18-professional-site-design.md` remain applicable.

## Tasks

- [x] Write integration tests using real Jekyll builds and isolated article data.
  Verify zero, one, exact-full, and multiple pages; no duplicate/missing articles;
  stable ordering; correct URLs, navigation boundaries, baseurl, and page metadata.
  Watch the multi-page test fail before implementing.
- [x] Add `_plugins/article_pagination.rb`, shared pager, and article list data
  selection. Configure `article_pagination.per_page: 10`. Avoid copying full article
  text or generating local article detail pages.
- [x] Update artifact verification to check all article pages and direct story
  links. Add the integration suite after Ruby setup in the build job, without
  making the Python-only sync job require Ruby.
- [x] Document page-size configuration, historical import requirement, and unchanged
  automatic archive preservation. Run full suites, production build, artifact and
  workflow checks, independent review, and commit on the current branch.

## Review focus

- Full final pages do not create an empty extra page.
- Equal publication dates have a stable ordering across all pages.
- Pager URLs respect Jekyll baseurl; page one has only `/articles/` as its route.
- Rebuilding after archive shrinkage does not leave stale generated pages.
- Metadata and homepage counts remain accurate as new RSS entries accumulate.

## External input

Complete historical backfill is pending the owner's published-story export.
Do not infer private/unlisted/draft publication status from an unknown ZIP format,
and do not claim the recent RSS snapshot contains the full archive.

## Verification and delivery

- Seven real Jekyll integration tests cover boundaries, stable ties, homepage
  selection, baseurl, page titles/canonicals, empty states, and stale-page cleanup.
- Twenty existing importer tests remain green.
- Production build and artifact verification pass. A separate full-theme QA build
  with page size three generated four pages from the ten real records; artifact
  checks passed across all pages. Production remains ten previews per page.
- actionlint validates the updated workflow. Python-only sync tests remain
  independent of the Ruby-dependent site integration suite.
- Independent review found no important defects. Its two minor suggestions
  (homepage coverage and completion tracking) were addressed.
- Browser rendering and hosted Actions were not verified. No remote publish.
- Historical backfill is still pending the owner's export; no synthetic or
  private records were added to the published data.
