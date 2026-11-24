"""Build the actual talk templates to check chronology and recording metadata."""
import json
import os
from html.parser import HTMLParser
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_article_pagination import Archive, ROOT


class VideoFrames(HTMLParser):
    def __init__(self, file):
        super().__init__()
        self.frames = []
        self.feed(file.read_text())

    def handle_starttag(self, tag, attrs):
        if tag == 'iframe':
            self.frames.append(dict(attrs))


class TalkArchiveTests(unittest.TestCase):
    def test_apk_conference_note_renders_as_a_paragraph(self):
        command = (
            'require "jekyll"; '
            'content = File.read(ARGV.fetch(0)).sub(/\\A---\\r?\\n.*?\\r?\\n---\\r?\\n/m, ""); '
            'converter = Jekyll::Converters::Markdown.new(Jekyll.configuration("quiet" => true)); '
            'puts converter.convert(content)'
        )
        result = subprocess.run(
            ['bundle', 'exec', 'ruby', '-e', command, str(ROOT / '_talks/360andev-2018.md')],
            cwd=ROOT, capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('<p class="talk-context">Presented at 360|AnDev 2018 in Denver, Colorado.',
                      result.stdout)

    def test_only_valid_youtube_urls_become_embed_ids(self):
        urls = [
            'https://www.youtube.com/watch?v=2uXjavuOf3A&feature=share',
            'https://youtu.be/OJDYfj-rdtw?si=tracking',
            'https://youtube.com.evil.test/watch?v=2uXjavuOf3A',
            'https://www.youtube.com/watch?v=not-an-id',
            'https://example.org/recording',
            '',
            'javascript:alert(1)',
        ]
        command = ('require "jekyll"; require "json"; require ARGV.shift; '
                   'filter = Object.new.extend(ProfessionalSite::VideoFilters); '
                   'puts JSON.generate(ARGV.map { |url| filter.youtube_video_id(url) })')
        result = subprocess.run(
            ['bundle', 'exec', 'ruby', '-e', command,
             str(ROOT / '_plugins/video_filters.rb'), *urls],
            cwd=ROOT, capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout),
                         ['2uXjavuOf3A', 'OJDYfj-rdtw', None, None, None, None, None])

    def test_descending_archive_and_language_and_recording_details(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory).resolve()
            (source / '_talks').mkdir()
            (source / '_layouts').mkdir()
            shutil.copytree(ROOT / '_includes', source / '_includes')
            shutil.copyfile(ROOT / 'talks.html', source / 'talks.html')
            for name in ('profile.html', 'talk.html'):
                shutil.copyfile(ROOT / '_layouts' / name, source / '_layouts' / name)
            (source / '_layouts/default.html').write_text('{{ content }}')
            config = {
                'url': 'https://example.org', 'baseurl': '/preview',
                'collections': {'talks': {'output': True, 'permalink': '/talks/:path/'}},
                'plugins_dir': str(ROOT / '_plugins'),
                'defaults': [
                    {'scope': {'path': ''}, 'values': {'layout': 'profile'}},
                    {'scope': {'path': '', 'type': 'talks'}, 'values': {'layout': 'talk'}},
                ],
            }
            (source / '_config.yml').write_text(json.dumps(config))
            for slug, date in [('oldest', '2017-12-01'), ('newest', '2024-07-15'), ('middle', '2019-10-04')]:
                metadata = {'title': slug.title(), 'event': 'A public appearance',
                            'date': date, 'summary': 'Engineering lessons.'}
                if slug == 'newest':
                    metadata.update(recording='https://www.youtube.com/watch?v=2uXjavuOf3A',
                                    language='Ukrainian', date_label='Published')
                if slug == 'middle':
                    metadata['end_date'] = '2019-10-05'
                    metadata['recording'] = 'https://youtu.be/OJDYfj-rdtw?si=tracking'
                if slug == 'oldest':
                    metadata['recording'] = 'https://example.org/recording'
                (source / '_talks' / (slug + '.md')).write_text(
                    '---\n' + json.dumps(metadata) + '\n---\nTalk description.')
            result = subprocess.run(
                ['bundle', 'exec', 'jekyll', 'build', '--strict_front_matter'],
                cwd=source, env=dict(os.environ, BUNDLE_GEMFILE=str(ROOT / 'Gemfile')),
                capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            output = source / '_site'
            listing = output / 'talks/index.html'
            links = [link for link in Archive(listing).links if link.startswith('/preview/talks/')]
            # Each entry has its title and details link pointing to the same page.
            self.assertEqual(links, [
                '/preview/talks/newest/', '/preview/talks/newest/',
                '/preview/talks/middle/', '/preview/talks/middle/',
                '/preview/talks/oldest/', '/preview/talks/oldest/',
            ])
            latest = output / 'talks/newest/index.html'
            self.assertIn('Ukrainian', latest.read_text())
            self.assertIn('Ukrainian', listing.read_text())
            self.assertIn('Published', latest.read_text())
            self.assertIn('October 5, 2019', (output / 'talks/middle/index.html').read_text())
            self.assertIn('datetime="2019-10-05"', listing.read_text())
            self.assertIn('https://www.youtube.com/watch?v=2uXjavuOf3A', Archive(latest).links)
            self.assertIn('https://example.org/recording', Archive(output / 'talks/oldest/index.html').links)
            self.assertIn('Watch recording', (output / 'talks/oldest/index.html').read_text())
            frames = VideoFrames(latest).frames
            self.assertEqual(len(frames), 1)
            self.assertEqual(frames[0]['src'], 'https://www.youtube-nocookie.com/embed/2uXjavuOf3A')
            self.assertEqual(frames[0]['loading'], 'lazy')
            self.assertTrue(frames[0]['title'])
            self.assertEqual(frames[0]['referrerpolicy'], 'strict-origin-when-cross-origin')
            self.assertIn('allowfullscreen', frames[0])
            self.assertNotIn('autoplay=1', frames[0]['src'])
            short_link = VideoFrames(output / 'talks/middle/index.html').frames
            self.assertEqual(short_link[0]['src'], 'https://www.youtube-nocookie.com/embed/OJDYfj-rdtw')
            self.assertEqual(VideoFrames(output / 'talks/oldest/index.html').frames, [])


if __name__ == '__main__':
    unittest.main()
