"""Package derived statistics and per-asset attribution without relabelling licenses."""
import csv
import io
import gzip
import json
import shutil
import sqlite3
import zipfile
from pathlib import Path
from prepare_public import add_table, csv_bytes
from release_config import VERSION, CUTOFF, SOURCE

ROOT = Path(__file__).resolve().parents[1]
DATA, RESEARCH, DOWNLOADS = ROOT / 'public/data', ROOT / 'research', ROOT / 'public/downloads'

def read(path):
    return json.loads(path.read_text(encoding='utf-8'))

def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')

def main():
    index = read(DATA / 'index.json')
    for filename in ('race-identity-sources.json', 'season-visual-v2.json'):
        path = RESEARCH / filename
        if path.exists():
            write(DOWNLOADS / filename, read(path))
    with zipfile.ZipFile(RESEARCH / f'upstream/f1db-v{VERSION}-csv.zip') as source:
        with source.open('f1db-engine-manufacturers.csv') as raw:
            index['meta']['engineManufacturers'] = {r['id']: r['name'] for r in csv.DictReader(io.TextIOWrapper(raw, encoding='utf-8-sig'))}
    write(DATA / 'index.json', index)
    frames = {'derived_season_driver_awards': [], 'derived_race_poles': [], 'derived_circuit_records': []}
    for p in sorted((DATA / 'seasons').glob('*.json')):
        season = read(p)
        frames['derived_season_driver_awards'].extend({'year': season['year'], 'driverId': r['driverId'], 'poles': r.get('poles', 0), 'sprintWins': r.get('sprintWins', 0)} for r in season['driverStandings'])
        frames['derived_race_poles'].extend({'year': season['year'], 'raceId': r['id'], 'date': r['date'], 'circuitId': r['circuitId'], 'poleDriverId': r.get('poleDriverId'), 'gridPoleDriverId': r.get('gridPoleDriverId'), 'sprintWinnerIds': r.get('sprintWinnerIds', []), 'attribution': r.get('poleAttribution')} for r in season['races'])
    frames['derived_circuit_records'] = [{k: c.get(k) for k in ('id', 'name', 'races', 'years', 'lengthKm', 'currentLayoutId', 'raceLapRecord', 'mostWinsDriverIds', 'mostWins', 'recordExclusions')} for c in index['circuits']]
    for filename in ('brand-media.json', 'translations.json'):
        path = RESEARCH / filename
        if path.exists():
            value = read(path)
            write(DATA / filename, value)
            write(DOWNLOADS / filename, value)
            if filename == 'brand-media.json':
                frames['media_brand_assets'] = [{'entityType': kind, 'entityId': key, **item} for kind in ('drivers', 'teams') for key, item in value.get(kind, {}).items()]
            else:
                frames['entity_translations'] = [{'entityType': kind, 'entityId': key, **(item if isinstance(item, dict) else {'zh': item})} for kind in ('drivers', 'constructors', 'circuits') for key, item in value.get(kind, {}).items()]
    connection = sqlite3.connect(RESEARCH / 'archive.sqlite')
    for name, rows in frames.items():
        add_table(connection, name, rows)
    connection.commit()
    connection.close()
    with (RESEARCH / 'archive.sqlite').open('rb') as source, gzip.open(DOWNLOADS / 'archive.sqlite.gz', 'wb', compresslevel=9) as target:
        shutil.copyfileobj(source, target)
    with zipfile.ZipFile(DOWNLOADS / 'statistics-enrichment-csv.zip', 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, rows in frames.items():
            archive.writestr(name + '.csv', csv_bytes(rows))
        archive.writestr('README.txt', 'F1DB derived statistics: CC BY 4.0. Pole awards follow their historical attribution, separate from final grid P1. Fastest laps are race-only and layout-specific. Media: individual per-asset license; logos may remain trademarks. Translations: established labels or identified editorial transliterations; see method/sourceUrl. No underlying photographs are included in this CSV package.')
    dictionary = read(DOWNLOADS / 'data-dictionary.json')
    dictionary['derivedStatistics'] = {
        'poles': 'Historical official race pole awards. Separate from final starting-grid position 1; see poleAttribution.',
        'sprintWins': 'Number of classified sprint-race victories; zero when no sprints held.',
        'podiumResults': 'All race classification rows in positions 1-3, including shared drives and multiple cars. Distinct race counts may differ from row count.',
        'raceLapRecord': 'Minimum recorded race lap for latest observed layout only; date, layout, source and exclusions retained. Not a qualifying or outright circuit record.',
        'mostWins': 'World-championship race victories at this circuit across all observed layouts; tied drivers all retained.',
        'lengthKm': 'Length of latest actually raced layout in scope, not a proposed future layout.',
    }
    dictionary.setdefault('websiteCanonicalTables', {}).update({name: {'rows': len(rows), 'columns': list(dict.fromkeys(k for r in rows for k in r))} for name, rows in frames.items()})
    write(DOWNLOADS / 'data-dictionary.json', dictionary)
    manifest = read(DOWNLOADS / 'source-manifest.json')
    manifest['derivedStatistics'] = {'cutoff': CUTOFF, 'source': SOURCE, 'license': 'CC BY 4.0', 'notes': '/downloads/data-dictionary.json', 'package': '/downloads/statistics-enrichment-csv.zip'}
    manifest['mediaAttribution'] = '/downloads/brand-media.json'
    if (DATA / 'driver-photo-coverage.json').exists():
        photo_coverage = read(DATA / 'driver-photo-coverage.json')
        manifest['driverPhotoCoverage'] = {'url': '/downloads/driver-photo-coverage.json', 'published': photo_coverage['published'], 'pending': photo_coverage['pending'], 'reviewedAt': photo_coverage['asOf']}
    manifest['translationAttribution'] = '/downloads/translations.json'
    # Current schedules have their own provenance/license and never extend the result archive.
    calendar_path = RESEARCH / 'live-calendar.json'
    if calendar_path.exists():
        calendar = read(calendar_path)
        write(DATA / 'live-calendar.json', calendar)
        write(DOWNLOADS / 'live-calendar.json', calendar)
        manifest['liveCalendar'] = {
            'package': '/downloads/live-calendar.json',
            'season': calendar['season'],
            'fetchedAt': calendar['fetchedAt'],
            'source': calendar['sourceUrl'],
            'license': 'Jolpica CC BY-NC-SA 4.0; official schedule facts individually attributed',
            'licenseUrl': 'https://github.com/jolpica/jolpica-f1/blob/main/TERMS.md',
            'scope': 'Separate, changeable schedule; excluded from the historical results and CC BY archive package.',
        }
        dictionary['liveCalendar'] = {
            'fetchedAt': 'Time the underlying public source was retrieved; not a result-verification date.',
            'start': 'Published session start in UTC, converted for the selected display timezone.',
            'end': 'Published scheduled window end only; never an actual finishing time.',
            'date': 'Race date in the venue timezone, which can differ from the UTC date.',
            'historyCutoff': f'Result archive remains fixed through {CUTOFF}.',
        }
        write(DOWNLOADS / 'data-dictionary.json', dictionary)
    write(DOWNLOADS / 'source-manifest.json', manifest)
    print(json.dumps({name: len(rows) for name, rows in frames.items()}, ensure_ascii=True))

if __name__ == '__main__':
    main()
