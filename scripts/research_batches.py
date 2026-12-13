"""Merge only reviewed, content-pinned research batches into the publication copy."""
import hashlib
import json
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EDITORIAL_KEYS = ('profiles', 'personnel', 'finances', 'rules', 'lineages', 'pitstopReports')
HISTORY_KEYS = ('events', 'quotes', 'media', 'races')


def merge_research_batches(editorial, history, index):
    editorial, history = deepcopy(editorial), deepcopy(history)
    manifest_path = ROOT / 'research/research-batches.json'
    if not manifest_path.exists():
        return editorial, history, []
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    published = []
    known = {'driver': {r['id'] for r in index['drivers']}, 'constructor': {r['id'] for r in index['constructors']}}
    for entry in manifest['batches']:
        path = (ROOT / entry['path']).resolve()
        if not path.is_relative_to((ROOT / 'research/batches').resolve()):
            raise ValueError('Research batch must stay within research/batches')
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != entry['sha256']:
            raise ValueError('Reviewed batch changed: ' + entry['path'])
        batch = json.loads(raw)
        if batch['batchId'] != entry['batchId']:
            raise ValueError('Batch identity mismatch')
        batch_id = batch['batchId']
        sources = {s['id'] for s in editorial['sources'] + history['sources'] + batch.get('sources', [])}
        for source in batch.get('sources', []):
            if not source.get('accessed') or not source.get('url', '').startswith('https://'):
                raise ValueError('Missing source provenance: ' + source['id'])
            existing = next((s for s in editorial['sources'] + history['sources'] if s['id'] == source['id']), None)
            if existing and existing['url'] != source['url']:
                raise ValueError('Source ID reused for a different URL: ' + source['id'])
            if not existing:
                editorial['sources'].append({**source, 'batchId': batch_id})
                # History facts resolve their own source joins, too.
                if any(batch.get(k) for k in HISTORY_KEYS):
                    history['sources'].append({**source, 'batchId': batch_id})
        superseded = set(batch.get('supersededFactIds', []))
        for key in EDITORIAL_KEYS:
            editorial[key] = [r for r in editorial.get(key, []) if r.get('id') not in superseded]
        for key, target in [(k, editorial) for k in EDITORIAL_KEYS] + [(k, history) for k in HISTORY_KEYS]:
            rows = batch.get(key, [])
            seen = set()
            for row in rows:
                identity = (row['entityType'], row['entityId']) if key == 'profiles' else row.get('id')
                if not identity or identity in seen:
                    raise ValueError('Duplicate or absent fact identity in ' + batch_id + '/' + key)
                seen.add(identity)
                if not row.get('sourceIds') or not set(row['sourceIds']) <= sources:
                    raise ValueError('Unresolved fact sources: ' + str(identity))
                for section in row.get('sections', []):
                    if section.get('sourceIds') and not set(section['sourceIds']) <= sources:
                        raise ValueError('Unresolved section sources: ' + str(identity))
                if key == 'profiles' and row['entityId'] not in known[row['entityType']]:
                    raise ValueError('Unknown profile entity: ' + row['entityId'])
                if row.get('constructorId') and row['constructorId'] not in known['constructor']:
                    raise ValueError('Unknown constructor: ' + row['constructorId'])
                if key == 'profiles':
                    target[key] = [r for r in target[key] if (r['entityType'], r['entityId']) != identity]
                else:
                    target[key] = [r for r in target.get(key, []) if r.get('id') != identity]
                target.setdefault(key, []).append({**row, 'batchId': batch_id})
        history_source_ids = {s['id'] for s in history['sources']}
        required = {sid for key in HISTORY_KEYS for row in batch.get(key, []) for sid in row['sourceIds']}
        history['sources'].extend(s for s in editorial['sources'] if s['id'] in required and s['id'] not in history_source_ids)
        published.append({'id': batch_id, 'verifiedAt': batch['verifiedAt'], 'reviewedAt': entry['reviewedAt'], 'sha256': entry['sha256'], 'counts': {k: len(batch.get(k, [])) for k in (*EDITORIAL_KEYS, *HISTORY_KEYS)}, 'supersededFactIds': list(superseded), 'reviewNote': batch.get('reviewNote')})
    return editorial, history, published


def entity_research_coverage(index, editorial):
    """A linked summary never implies that all requested deep research is complete."""
    profiles = {(p['entityType'], p['entityId']): p for p in editorial['profiles']}
    entities, annual_finances = [], []
    for kind, plural in [('driver', 'drivers'), ('constructor', 'constructors')]:
        for entity in index[plural]:
            profile = profiles.get((kind, entity['id']))
            narrative = bool(profile and profile.get('researchStatus') != 'statistics-only')
            coverage = profile.get('coverage', {}) if profile else {}
            fields = {'biography' if kind == 'driver' else 'organization': coverage.get('biography' if kind == 'driver' else 'organization', 'source-linked-summary' if narrative else 'pending')}
            if kind == 'driver':
                fields['family'] = coverage.get('family', 'legacy-sourced-summary' if profile and profile.get('family') else 'pending')
                fields['events'] = coverage.get('events', 'selected-records' if narrative else 'pending')
            else:
                fields.update({field: coverage.get(field, 'pending') for field in ('technical', 'finance', 'personnel')})
                for year in entity.get('years', []):
                    records = [f for f in editorial['finances'] if f['constructorId'] == entity['id'] and f['year'] == year]
                    annual_finances.append({'constructorId': entity['id'], 'year': year, 'status': 'selected-records' if records else 'pending-research', 'recordCount': len(records), 'reviewedAccountFacts': sum(f.get('verification') == 'primary-document-page-reviewed' for f in records), 'entityScopes': sorted({f.get('entity', '') for f in records}), 'note': '已有记录不表示收入、注资、债务等年度栏目全部齐全。' if records else '该队该财年尚无已整理记录；不能据此称为未公开或填0。'})
            entities.append({'id': entity['id'], 'name': entity['name'], 'type': plural, 'priorityDossier': entity.get('championships', 0) > 0 or len(entity.get('years', [])) >= 5, 'narrativeAvailable': narrative, 'deepDossierComplete': bool(profile and profile.get('researchStatus') == 'deep-dossier-complete'), 'fields': fields, 'sourceIds': profile.get('sourceIds', []) if profile else [], 'verifiedAt': profile.get('verifiedAt') if profile else None})
    return entities, annual_finances
