# Professional Jekyll site

## Intent and agreed scope

Replace the Agency landing page with an English professional home for Dmytro
Khmelenko. Engineering experience, technical leadership, reliable systems,
knowledge sharing, and community participation form one story. Keep Jekyll,
dkhmelenko.com, and GitHub Pages hosting. Retain all six existing products.

User authorized implementation and branch creation after the theme comparison.
Implementation uses the recommended Minimal Mistakes theme, pinned to 4.28.1.
This is the implementer's selection from the recommended shortlist; the user
did not separately name the theme. Keep custom overrides small and top navigation
prominent; omit a persistent author sidebar.

## Alternatives considered

- Minimal Mistakes: reusable collections/layouts and versioned theme updates;
  selected for maintenance and expansion.
- Beautiful Jekyll: simpler defaults, more custom archive composition needed.
- Scriptor: appealing editorial base, but copied theme ownership and adaptation.

## Pages and content

- Home: professional introduction, selected engineering themes and real work,
  selected talks/articles, links to the rest of the site.
- About: sourced professional biography, links, contact.
- Talks & conferences: dated public appearances with available abstracts/slides.
- Articles: newest-first previews linking directly to Medium, no local full posts.
- Products: existing six external products.
- Services: existing engineering/consulting/mentoring offers, plain factual copy.

Preserve the existing Formspree destination through a labeled native form on
Services, with an email alternative. Do not submit test messages to the owner.

Use structured article/product data and a talks collection. Content must not
invent employers, dates, quantified impact, job titles, clients, or testimonials.
Public LinkedIn excerpts are incomplete. Public conference bios and own decks
support the current Preply payments/platform and mentoring descriptions.

## Medium synchronization

Automatic import is required. Import at build/scheduled time with Python standard
library; merge into durable article data, deduplicate stable links, preserve older
entries and curated values, strip unsafe markup, use timeouts and atomic writes.
Network/feed failures retain the last successful dataset. Bootstrap verified
historical entries separately; RSS completeness is not guaranteed. No browser-time
Medium service dependency. A scheduled workflow persists successful metadata
updates; static Jekyll output displays the persisted records.

## Migration and delivery

Preserve CNAME, product destinations, /feed.xml, and dated product URLs with
explicit local redirects. Retain meaningful home fragment targets. Replace old
Agency runtime/assets and tracked generated output; document setup and publishing.
Build and deployment workflow targets GitHub Pages; settings may need source set
to Actions before deployment. Do not push, merge, or publish in this task.

## Verification

Importer tests cover valid RSS, duplication, repeated import, older archive
preservation, malformed/empty feeds, unsafe content and external URLs, and failed
fetches. Build validation covers requested pages, navigation, direct Medium links,
chronological ordering, products, old URLs, asset links, and removal of demo text.
Run real Jekyll build and fresh code review. Browser QA when available; report its
absence accurately. Never claim deployed behavior from a local build.
