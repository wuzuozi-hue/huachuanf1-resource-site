"""Publication contracts for source-pinned research and mixed-scope historical facts."""
import csv
import hashlib
import io
import json
import sqlite3
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads((ROOT / path).read_text(encoding='utf-8'))


class ResearchUpdates(unittest.TestCase):
    def test_published_batches_are_exact_reviewed_inputs(self):
        manifest = read('research/research-batches.json')
        updates = read('public/data/research-updates.json')
        self.assertEqual({r['batchId'] for r in manifest['batches']}, {r['id'] for r in updates['batches']})
        for row in manifest['batches']:
            self.assertEqual(hashlib.sha256((ROOT / row['path']).read_bytes()).hexdigest(), row['sha256'])
        self.assertEqual(updates['resultCutoff'], '2026-12-06')

    def test_all_current_season_drivers_have_sourced_backgrounds(self):
        editorial = read('public/data/editorial.json')
        profiles = {p['entityId']: p for p in editorial['profiles'] if p['entityType'] == 'driver' and p.get('researchStatus') != 'statistics-only'}
        for driver in read('public/data/seasons/2026.json')['driverStandings']:
            if driver['driverId'] in profiles:
                self.assertTrue(profiles[driver['driverId']]['sourceIds'])
            else:
                self.assertIn(driver['driverId'], ('ryo-hirakawa','rafael-camara'))  # Biography pending, not invented.

    def test_original_and_restated_accounts_are_never_conflated(self):
        rows = read('public/data/editorial.json')['finances']
        mercedes = [r for r in rows if r['constructorId'] == 'mercedes' and r['year'] == 2024 and r.get('metricCode') == 'revenue']
        self.assertEqual({(r['reportingVersion'], r['value']) for r in mercedes}, {('as-reported', 636.025), ('restated-2025', 632.117)})
        mclaren = [r for r in rows if r['constructorId'] == 'mclaren' and r['year'] == 2024 and r.get('metricCode') == 'revenue']
        self.assertEqual({r['value'] for r in mclaren}, {530.314, 488.393})
        self.assertEqual(len({r['entity'] for r in mclaren}), 2)
        self.assertNotIn('mercedes-2025-accounts-status', {r['id'] for r in rows})
        for row in rows:
            if row.get('verification') != 'primary-document-page-reviewed':
                continue
            self.assertTrue(row['locator'] and row['sourceSha256'] and row['originalUnit'] and row['originalValue'])
            self.assertEqual(row['fiscalYearEnd'], str(row['year']) + '-12-31')

    def test_period_report_times_do_not_become_stationary_measurements(self):
        rows = read('public/data/editorial.json')['pitstopReports']
        self.assertEqual(len(rows), 4)
        for row in rows:
            self.assertEqual(row['date'], '1953-07-18')
            self.assertEqual(row['kind'], 'period-report-service-duration')
            self.assertIsNone(row['stationary'])
            self.assertIsNone(row['laneDuration'])
            self.assertIsNone(row['netLoss'])
            self.assertIn(row['reportedDurationSeconds'], [20, 38, 41, 60])

    def test_document_register_preserves_dates_and_partial_review_status(self):
        register = read('public/data/regulation-documents.json')
        self.assertGreaterEqual(len(register['documents']), 200)
        self.assertEqual(len({r['id'] for r in register['documents']}), len(register['documents']))
        self.assertGreaterEqual(sum(r['verification'] == 'official-pdf-cover-checked' for r in register['documents']), 25)
        for row in register['documents']:
            self.assertLessEqual(row.get('documentDate') or '0000', '2026-10-16')
            self.assertTrue(row['sourceUrl'].startswith('https://www.fia.com/'))
            self.assertIn('尚待核验', row['applicabilityStatus'])
        self.assertTrue(any(r['registryPublishedAt'] != r['documentDate'] for r in register['documents']))

    def test_every_entity_and_team_season_has_honest_coverage(self):
        index = read('public/data/index.json')
        report = read('public/data/research-coverage.json')
        self.assertEqual(len(report['entities']), len(index['drivers']) + len(index['constructors']))
        expected = {(c['id'], year) for c in index['constructors'] for year in c['years']}
        actual = {(r['constructorId'], r['year']) for r in report['financialYearCoverage']}
        self.assertEqual(actual, expected)
        self.assertEqual(report['status'], 'in-progress-research')
        self.assertTrue(any(r['status'] == 'pending-research' for r in report['financialYearCoverage']))
        self.assertTrue(all(not r['deepDossierComplete'] for r in report['entities']))

    def test_json_sqlite_and_csv_publish_same_research(self):
        editorial = read('public/data/editorial.json')
        register = read('public/data/regulation-documents.json')
        conn = sqlite3.connect(ROOT / 'research/archive.sqlite')
        with zipfile.ZipFile(ROOT / 'public/downloads/research-tables-csv.zip') as archive:
            for table, rows in [('research_profiles', editorial['profiles']), ('research_finances', editorial['finances']), ('research_regulation_documents', register['documents']), ('research_pitstop_reports', editorial['pitstopReports'])]:
                self.assertEqual(conn.execute('SELECT COUNT(*) FROM ' + table).fetchone()[0], len(rows))
                parsed = list(csv.DictReader(io.StringIO(archive.read(table + '.csv').decode('utf-8-sig'))))
                self.assertEqual(len(parsed), len(rows))
        conn.close()
        self.assertEqual(read('public/data/research-content.json'), read('public/downloads/research-content.json'))


if __name__ == '__main__':
    unittest.main(verbosity=2)
