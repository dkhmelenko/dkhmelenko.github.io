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
| Top navigation | `_data/navigation.yml` |
| Talks and appearances | `_talks/*.md` |
| Products and external destinations | `_data/products.json` |
| Medium previews | `_data/articles.json` |
| Visual styles | `assets/css/main.scss` |

Add a talk as a Markdown document with `title`, `event`, `date` (`YYYY-MM-DD`),
`summary`, and optional `location`, `event_url`, `slides`, or `recording`.
Talks appear newest first. Product records contain an ID, title, kind,
description, local image path, external URL, and action label.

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
initial archive contains ten recent articles. Older articles can be added with
`id`, `title`, `date`, `url`, and `excerpt`; optional fields are `publication` and
`image`. Use plain text and ISO dates. Links allow Medium domains and the known
publication `levelup.gitconnected.com`; add other trusted publication domains to
`PUBLICATION_HOSTS` in the importer when needed.

Failed, malformed, empty, or oversized responses retain valid cached articles.
An invalid cache or a failed import with no cache exits unsuccessfully. Writes
are atomic. The website renders previews into HTML; visitors' browsers never
need to fetch Medium RSS. Article clicks go directly to Medium.

## Checks

```sh
python3 -m unittest discover -s tests -v
JEKYLL_ENV=production bundle exec jekyll build --strict_front_matter
python3 scripts/verify_site.py _site
```

The importer suite checks synchronization and failure behavior. The artifact
check checks page/navigation coverage, chronological articles, six products,
legacy product redirects, feed XML, domain, and local links/assets. Inspect the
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
