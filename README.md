# Dmytro Khmelenko's professional website

English multipage Jekyll site at **https://dkhmelenko.com**, using
[Minimal Mistakes 4.28.1](https://mmistakes.github.io/minimal-mistakes/).
The theme is a pinned gem; only the professional page layout, content lists,
and visual styles live in this repository. Generated `_site` output is ignored.

## Local preview

Use Ruby 3.3 (see `.ruby-version`), Bundler 2.4.22, and Python 3.9 or later.

```sh
gem install bundler -v 2.4.22
bundle install
bundle exec jekyll serve
```

Open http://127.0.0.1:4000. Preview uses the checked-in article archive, so an
internet connection to Medium is unnecessary after dependencies are installed.
The pinned Jekyll 3.10 series matches GitHub Pages' supported Jekyll generation.

## Content editing

| Content | Location |
| --- | --- |
| Home, About, Services | `index.html`, `about.md`, `services.md` |
| Contact page and shared form | `contact.html`, `_includes/contact-form.html` |
| Top navigation | `_data/navigation.yml` |
| Talks and appearances | `_talks/*.md` |
| Products and external destinations | `_data/products.json` |
| Medium previews | `_data/articles.json` |
| Visual styles | `assets/css/main.scss` |

Add a talk as a Markdown document with `title`, `event`, `date` (`YYYY-MM-DD`),
`summary`, and optional `location`, `event_url`, `slides`, or `recording`.
Optional `language` appears in both the archive and detail page. For a conference
date range, use `date` for its first day and `end_date` for its last day. When
only a video's publication date is known, add `date_label: Published` so the page
does not imply that it is the recording date. Set `recording` to the YouTube watch
URL to display a responsive player on the detail page. YouTube watch URLs and
`youtu.be` links are supported; players use `youtube-nocookie.com`, load lazily,
allow fullscreen, and do not autoplay. Other recording providers retain a direct
recording button.

Talks appear newest first. Product records contain an ID, title, kind,
description, local image path, external URL, and action label.

The homepage automatically shows the two most recent talks, newest first,
from the same chronological collection as the full Talks archive.
Recent article cards still show the three newest saved articles automatically.
The featured book reuses the `unlock-the-code` product record.

Homepage search and share metadata live in `index.html`; verified profile links
are under `social.links` in `_config.yml`. To regenerate the checked-in share
image on macOS, run `swift scripts/render_social_preview.swift`. Normal Jekyll
builds use `img/social-preview.png` directly and do not require Swift.

Public facts and talk dates are recorded in [content sources](docs/content-sources.md).
The biography is intentionally concise; expand it with verified career details.
Contact uses the existing Formspree endpoint through a labeled native form, with
an email alternative. No messages are sent by automated verification.

## Automatic Medium import

```sh
python3 scripts/sync_medium.py
```

The importer merges the profile RSS feed into the durable JSON archive. Existing
records win, so curated titles, summaries and older articles remain intact.
To refresh an existing record's metadata from RSS, remove that record and rerun
the importer while the article is still present in the feed.

Medium supplies a limited recent feed, not a guaranteed complete history. The
archive now includes published articles from the owner's September 26, 2025
export, merged with the later saved RSS entries. Older articles can be added with
`id`, `title`, `date`, `url`, and `excerpt`; optional fields are `subtitle`,
`publication`, and `image`. Imported previews use the actual subtitle when one
exists, with the exported summary as a fallback. Use plain text and ISO dates.
Links allow Medium domains and the known
publication `levelup.gitconnected.com`; add other trusted publication domains to
`PUBLICATION_HOSTS` in the importer when needed.

Failed, malformed, empty, or oversized responses retain valid cached articles.
An invalid cache or a failed import with no cache exits unsuccessfully. Writes
are atomic. The website renders previews into HTML; visitors' browsers never
need to fetch Medium RSS. Article clicks go directly to Medium.

## Article pagination and older stories

The article archive displays ten previews per page. Page one is `/articles/`;
subsequent pages use `/articles/page/2/`, `/articles/page/3/`, and so on. The
`/articles/page/1/` alias redirects to `/articles/`.
Previous/Next navigation appears when there is more than one page. Change the
positive integer `article_pagination.per_page` in `_config.yml` to adjust page size.
The homepage continues to show the three newest articles.

`_plugins/article_pagination.rb` generates the pages on every normal Jekyll build
or local serve. It uses the existing Actions publisher; GitHub Pages' built-in
safe-mode builder does not load custom plugin files. No preparation command,
browser JavaScript, or additional gem is needed for pagination.

Pagination includes every saved article, including historical records added
later. The 2025 export supplied the historical backfill; it does not cover
articles published after that backup. Later RSS snapshots contribute newer
entries, but neither source guarantees a complete current account history.
Do not commit a full account export: keep private data/drafts out of the site
and import only published story metadata and original public URLs.

## Checks

```sh
python3 -m unittest discover -s tests -v
python3 -m unittest discover -s tests/site -v
JEKYLL_ENV=production bundle exec jekyll build --strict_front_matter
python3 scripts/verify_site.py _site
```

The importer suite checks synchronization and failure behavior. The pagination
suite builds isolated Jekyll sites for page boundaries, empty archives, equal
dates, base paths, metadata, and cleanup after the archive shrinks. The artifact
check checks page/navigation coverage, chronological articles, six products,
legacy product redirects, feed XML, domain, and local links/assets. Talk detail
pages' shared layout, stylesheet, content structure, and video-player
classes/attributes are checked across the entire collection. Inspect the
preview at desktop and phone widths when changing styles or layouts.

## GitHub Pages publishing

The workflow `.github/workflows/site.yml` builds pull requests without deploying.
After merging to `master`, production builds publish to GitHub Pages. Before the
first deployment, select **Settings → Pages → Build and deployment → Source →
GitHub Actions**. Keep the existing `dkhmelenko.com` custom domain and HTTPS setting.
No hosting provider or DNS migration is required.

A daily schedule at **06:23 UTC** refreshes Medium metadata, commits changed
article data, then builds and deploys that new revision in the same run. The bot
commit does not need to trigger another workflow. The `sync` job alone has
repository write permission; deployment has Pages/OIDC permissions. Branch
protection must allow these bot content commits, or the persistence step will
fail visibly. Do not weaken branch protection automatically; use an approved
content-update process if direct bot commits are disallowed.

You can run **Build and publish site → Run workflow** on `master` to refresh
manually. Scheduled workflows can be delayed, and GitHub may disable schedules
after prolonged public-repository inactivity. A failed remote fetch still builds
the previous valid archive. Running manually on another branch builds only.

`CNAME`, `/feed.xml`, and dated legacy product URLs are retained. Old product
pages redirect to `/products/`; home service/product/contact anchors still exist.
For rollback, revert the migration/content commit and redeploy the desired
revision. If returning to the old branch-based publisher, restore that Pages
source setting as well.

## Theme updates

Change the pinned `minimal-mistakes-jekyll` version in `Gemfile`, run
`bundle update minimal-mistakes-jekyll`, then run the checks and inspect the
preview. Keeping the theme's default layout/navigation/scripts in the gem avoids
merging a copied theme on every update. The original license remains in
`LICENSE`; Minimal Mistakes includes its MIT notices in its distributed assets.
