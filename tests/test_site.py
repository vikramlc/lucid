import copy
import json
import tempfile
import unittest
from pathlib import Path
from urllib.parse import unquote, urlsplit
from unittest.mock import patch

from bs4 import BeautifulSoup
from pipeline.models import ROOT, load_config
from pipeline.store import load_articles
from site_builder.build import build
from site_builder.evidence import load_evidence


class SiteBuildTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.dist = Path(cls.temp.name) / 'site'
        with patch('site_builder.build.DIST', cls.dist):
            build(load_config())
        cls.pages = {p: BeautifulSoup(p.read_text(), 'html.parser') for p in cls.dist.rglob('*.html')}

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_all_internal_destinations_and_fragments_exist(self):
        for path, soup in self.pages.items():
            for element in soup.select('[href], [src]'):
                url = urlsplit(element.get('href', element.get('src', '')))
                if url.scheme or url.netloc:
                    continue
                target = (path.parent / unquote(url.path)).resolve() if url.path else path
                self.assertTrue(target.exists(), f'{path.name}: {url.geturl()}')
                if url.fragment and target in self.pages:
                    # #saved is a progressive client-side route on the home page.
                    if target.name == 'index.html' and url.fragment == 'saved':
                        continue
                    self.assertIsNotNone(self.pages[target].find(id=unquote(url.fragment)), f'{path.name}: {url.geturl()}')

    def test_article_content_and_legacy_anchors_survive_without_js(self):
        for path, soup in self.pages.items():
            if path.parent.name != 'a':
                continue
            for anchor in ['tldr', 'simply', 'why', 'ideas', 'example', 'how', 'limits', 'glossary', 'quiz', 'evidence', 'mini-labs']:
                node = soup.find(id=anchor)
                self.assertIsNotNone(node, f'{path.name}: {anchor}')
                self.assertFalse(node.has_attr('hidden'))
            self.assertTrue(soup.select_one('.reading-controls').has_attr('hidden'))
            self.assertIn('AI-assisted', soup.get_text())

    def test_unique_ids_and_labeled_controls(self):
        for path, soup in self.pages.items():
            ids = [e['id'] for e in soup.select('[id]')]
            self.assertEqual(len(ids), len(set(ids)), path.name)
            for control in soup.select('input:not([type=checkbox]), select'):
                self.assertTrue(control.get('aria-label') or control.find_parent('label') or soup.find('label', attrs={'for': control.get('id')}), path.name)

    def test_labs_and_evidence_are_in_sitemap_and_static_fallback(self):
        sitemap = (self.dist / 'sitemap.xml').read_text()
        self.assertIn('/labs.html', sitemap); self.assertIn('/evidence.html', sitemap)
        labs = self.pages[self.dist / 'labs.html']
        self.assertEqual(len(labs.select('#ranking-results li')), 3)
        self.assertEqual(len(labs.select('#threshold-results tr')), 8)
        self.assertEqual(labs.select_one('#lab-precision').text, '60%')
        evidence = self.pages[self.dist / 'evidence.html']
        self.assertEqual(len(evidence.select('[data-evidence-panel]')), 4)
        self.assertFalse(any(p.has_attr('hidden') for p in evidence.select('[data-evidence-panel]')))


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.articles = load_articles()
        self.data = json.loads((ROOT / 'content/evidence.json').read_text())
        self.slug = next(iter(self.data['articles']))

    def load(self, data):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / 'evidence.json'
            path.write_text(json.dumps(data))
            return load_evidence(path, self.articles)

    def test_checked_in_mappings_are_valid_and_missing_file_is_optional(self):
        self.assertEqual(len(self.load(self.data)), 2)
        self.assertEqual(load_evidence(Path('/nonexistent/lucid-evidence.json'), self.articles), {})

    def test_wrong_paper_unversioned_and_external_urls_are_rejected(self):
        for url in ['https://arxiv.org/html/9999.99999v1#abstract1.1', 'https://arxiv.org/html/2612.17246#abstract1.1', 'https://example.com/html/2612.17246v1#abstract1.1', 'javascript:alert(1)']:
            data = copy.deepcopy(self.data)
            data['articles'][self.slug][0]['source_url'] = url
            with self.assertRaises(ValueError): self.load(data)

    def test_duplicate_claim_ids_and_unknown_articles_are_rejected(self):
        data = copy.deepcopy(self.data); data['articles'][self.slug][1]['id'] = data['articles'][self.slug][0]['id']
        with self.assertRaises(ValueError): self.load(data)
        data = copy.deepcopy(self.data); data['articles']['unknown'] = []
        with self.assertRaises(ValueError): self.load(data)


if __name__ == '__main__':
    unittest.main()
