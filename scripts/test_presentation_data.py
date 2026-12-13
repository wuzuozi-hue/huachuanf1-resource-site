"""Protect published media rights, file identity, and translation coverage."""
import hashlib
import json
import re
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]

def read(relative):
    return json.loads((ROOT / relative).read_text(encoding='utf-8'))

class PresentationData(unittest.TestCase):
    def test_weekend_identities_match_actual_venues_and_attributed_artwork(self):
        identities, calendar = read('src/race-identity.json'), read('public/data/live-calendar.json')
        sources = read('research/race-identity-sources.json')
        self.assertEqual(sources, read('public/downloads/race-identity-sources.json'))
        self.assertEqual(set(identities), {r['circuitId'] for r in calendar['races']})
        circuits = {r['id']: r for r in read('public/data/index.json')['circuits']}
        for key, item in identities.items():
            self.assertEqual(item['countryId'], circuits[key]['countryId'], key)
            self.assertRegex(item['accent'], '^#[0-9A-Fa-f]{6}$')
            self.assertRegex(item['countryZh'], r'[\u3400-\u9fff]')
            self.assertTrue(item['sourceUrl'].startswith('https://www.formula1.com/'))
        self.assertEqual(identities['sepang']['iso2'], 'MY')
        self.assertEqual(identities['mexico-city']['iso2'], 'MX')
        self.assertEqual(identities['interlagos']['iso2'], 'BR')
        published = {r['url']: r for r in sources['flags'] + sources['eventMarks']}
        self.assertEqual({i['flagUrl'] for i in identities.values()}, {r['url'] for r in sources['flags']})
        for key, item in identities.items():
            for url in (item['flagUrl'], item.get('logoUrl')):
                if not url:
                    continue
                asset = ROOT / 'public' / url.lstrip('/')
                self.assertEqual(hashlib.sha256(asset.read_bytes()).hexdigest(), published[url]['fileSha256'])
                self.assertEqual(ET.fromstring(asset.read_bytes()).tag.split('}')[-1], 'svg')
                self.assertTrue(published[url]['licenseName'])

    def test_season_visual_is_identified_as_a_concept_and_matches_review(self):
        visual = read('research/season-visual-v2.json')
        published = read('public/data/brand-media.json')['seasonVisual']
        self.assertIs(visual['isHistoricalPhotograph'], False)
        self.assertIs(visual['isOfficialTeamCar'], False)
        self.assertIn('概念', visual['caption'])
        self.assertEqual(published['fileSha256'], visual['sha256'])
        self.assertEqual(hashlib.sha256((ROOT / 'public' / published['url'].lstrip('/')).read_bytes()).hexdigest(), visual['sha256'])
        with Image.open(ROOT / 'public' / published['url'].lstrip('/')) as image:
            self.assertEqual(image.size, (visual['width'], visual['height']))
            image.verify()

    def test_photo_coverage_and_visual_approvals_match_published_assets(self):
        media, index = read('research/brand-media.json'), read('public/data/index.json')
        audit = read('research/driver-photo-coverage.json')
        self.assertEqual(audit, read('public/data/driver-photo-coverage.json'))
        self.assertEqual(audit, read('public/downloads/driver-photo-coverage.json'))
        self.assertEqual({r['id'] for r in audit['drivers']}, {r['id'] for r in index['drivers']})
        published = {r['id'] for r in audit['drivers'] if r['status'] == 'published'}
        self.assertEqual(published, {key for key, item in media['drivers'].items() if item.get('url')})
        self.assertEqual(audit['published'] + audit['pending'], len(index['drivers']))
        for group in ('modern', 'historic-a', 'historic-b'):
            review = read(f'research/photo-batches/{group}-review.json')
            for key, asset in media['drivers'].items():
                if asset.get('sourceManifest') != f'driver-photos-{group}.json':
                    continue
                self.assertIn(key, review['acceptedDriverIds'])
                self.assertEqual(asset['fileSha256'], review['acceptedAssets'][key])
                self.assertIs(asset['displayAllowed'], True)
                self.assertEqual(asset['visualReviewStatus'], 'accepted')

    def test_published_brand_assets_match_attributed_files(self):
        media = read('research/brand-media.json')
        self.assertEqual(media, read('public/data/brand-media.json'))
        self.assertEqual(media, read('public/downloads/brand-media.json'))
        for kind in ('drivers', 'teams'):
            for key, item in media[kind].items():
                self.assertTrue(item['sourceUrl'].startswith('https://'), key)
                self.assertTrue(item.get('creditLine'), key)
                if not item['displayAllowed']:
                    self.assertFalse(item.get('url'), key)
                    continue
                asset = (ROOT / 'public' / item['url'].lstrip('/')).resolve()
                self.assertTrue(asset.is_relative_to((ROOT / 'public/media').resolve()))
                self.assertTrue(asset.is_file(), key)
                self.assertEqual(hashlib.sha256(asset.read_bytes()).hexdigest(), item['fileSha256'], key)
                self.assertTrue(item.get('licenseName'), key)
                if kind == 'drivers':
                    minimum = 128 if item.get('resolutionStatus') in ('archival-source-below-800px','source-thumbnail-below-800px') else 800
                    self.assertGreaterEqual(item['width'], minimum, key)
                    self.assertGreaterEqual(item['sourceWidth'], minimum, key)
                    self.assertTrue(item.get('licenseUrl', '').startswith('https://'), key)

    def test_all_driver_champions_have_decodable_licensed_photos(self):
        index, media = read('public/data/index.json'), read('research/brand-media.json')
        champions = [d for d in index['drivers'] if d.get('championships', 0)]
        self.assertEqual(len(champions), 36)
        for driver in champions:
            asset = media['drivers'].get(driver['id'], {})
            self.assertTrue(asset.get('url'), driver['id'])
            self.assertIs(asset.get('displayAllowed'), True, driver['id'])
        for key, asset in media['drivers'].items():
            with Image.open(ROOT / 'public' / asset['url'].lstrip('/')) as photo:
                self.assertEqual(photo.size, (asset['width'], asset['height']), key)
                photo.verify()

    def test_team_images_decode_and_badges_retain_their_own_credit(self):
        media = read('research/brand-media.json')
        for key, team in media['teams'].items():
            for item in (team, team.get('brandBadge')):
                if not item or not item.get('url') or not item.get('displayAllowed'):
                    continue
                asset = ROOT / 'public' / item['url'].lstrip('/')
                self.assertTrue(item.get('sourceUrl', '').startswith('https://'), key)
                self.assertTrue(item.get('creditLine'), key)
                self.assertTrue(item.get('licenseName'), key)
                self.assertEqual(hashlib.sha256(asset.read_bytes()).hexdigest(), item['fileSha256'], key)
                if asset.suffix == '.svg':
                    self.assertEqual(ET.fromstring(asset.read_bytes()).tag.split('}')[-1], 'svg', key)
                else:
                    with Image.open(asset) as image:
                        image.verify()

    def test_modern_brands_and_historical_champions_have_real_images(self):
        index, media = read('public/data/index.json'), read('research/brand-media.json')
        modern = [e for e in index['constructors'] if any(y >= 2000 for y in e['years'])]
        self.assertEqual(len(modern), 41)
        for entity in index['constructors']:
            item = media['teams'][entity['id']]
            if entity in modern or entity.get('championships', 0):
                self.assertTrue(item.get('url'), entity['id'])
                self.assertIs(item.get('displayAllowed'), True, entity['id'])
            if not item.get('url'):
                self.assertEqual(item.get('imageKind'), 'archive-nameplate', entity['id'])
        for key in ('ferrari', 'mercedes'):
            self.assertIs(media['teams'][key]['brandBadge']['displayAllowed'], True)

    def test_restricted_logos_and_posters_are_link_only(self):
        media = read('research/brand-media.json')
        self.assertFalse(media['seasonPoster']['displayAllowed'])
        self.assertFalse(media['seasonPoster'].get('url'))
        for key, item in media['teams'].items():
            if not item['displayAllowed']:
                self.assertTrue(item.get('rightsReview') or item.get('displayReason'), key)
                self.assertFalse(list((ROOT / 'public/media/teams').glob(key + '.*')), key)

    def test_circuit_and_champion_names_have_chinese(self):
        translations = read('research/translations.json')
        self.assertEqual(translations, read('public/data/translations.json'))
        index = read('public/data/index.json')
        for kind in ('drivers', 'constructors', 'circuits'):
            self.assertEqual(set(translations[kind]), {e['id'] for e in index[kind]})
            for entity in index[kind]:
                row = translations[kind][entity['id']]
                if kind == 'circuits' or entity.get('championships', 0):
                    self.assertRegex(row['zh'], r'[\u3400-\u9fff]', entity['id'])
                if row['method'] == 'not-yet-translated':
                    self.assertFalse(row['zh'], entity['id'])
                self.assertIsInstance(row['aliases'], list)

if __name__ == '__main__':
    unittest.main(verbosity=2)
