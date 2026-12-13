"""Cache an explicitly supplied list of public research documents, never credentials."""
import argparse
import hashlib
import json
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('manifest')
    args = parser.parse_args()
    manifest = json.loads(Path(args.manifest).read_text(encoding='utf-8'))
    cache = ROOT / 'research/upstream/missing-data-20261023'
    cache.mkdir(parents=True, exist_ok=True)
    index_path = cache / 'cache-index.json'
    previous = {r['id']: r for r in json.loads(index_path.read_text(encoding='utf-8'))} if index_path.exists() else {}

    def fetch(row):
        # IDs, not URL path components, determine the local cache filename.
        if not row['id'].replace('-', '').isalnum():
            raise ValueError('Invalid cache ID')
        suffix = '.pdf' if row['url'].split('?')[0].endswith(('.pdf', '/document')) else '.html'
        path = cache / (row['id'] + suffix)
        result = {'id': row['id'], 'sourceUrl': row['url']}
        try:
            downloaded = not path.exists()
            if downloaded:
                request = urllib.request.Request(row['url'], headers={'User-Agent': 'GrandPrixAtlasResearch/1.0 (public historical research)'})
                with urllib.request.urlopen(request, timeout=45) as response:
                    content = response.read()
                if suffix == '.pdf' and not content.startswith(b'%PDF'):
                    raise ValueError('Response is not a PDF')
                path.write_bytes(content)
            content = path.read_bytes()
            fetched = datetime.now(timezone.utc).isoformat() if downloaded else previous.get(row['id'], {}).get('fetchedAt', datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat())
            result.update(status='cached', path=str(path.relative_to(ROOT)), bytes=len(content), sha256=hashlib.sha256(content).hexdigest(), fetchedAt=fetched)
        except Exception as error:
            # Never print redirected signed URLs or response bodies.
            result.update(status='fetch-failed', error=type(error).__name__)
        return result

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(fetch, manifest))
    previous.update({r['id']: r for r in results})
    index_path.write_text(json.dumps(list(previous.values()), ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'requested': len(results), 'cached': sum(r['status'] == 'cached' for r in results), 'failed': [r['id'] for r in results if r['status'] != 'cached']}, ensure_ascii=True))


if __name__ == '__main__':
    main()
