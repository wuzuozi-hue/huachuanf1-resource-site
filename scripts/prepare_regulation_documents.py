"""Build a version register from the cached FIA index; never infer event applicability."""
import hashlib
import html
import json
import logging
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / 'research/upstream/missing-data-20261023'
AS_OF = '2026-10-23'
CUTOFF = '2026-10-16'
logging.getLogger('pypdf').setLevel(logging.ERROR)


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def cover_date(text):
    published = re.search(r'PUBLISHED ON\s+(\d{1,2}\s+[A-Z]+\s+20\d{2})', text, re.I)
    if published:
        try:
            return datetime.strptime(published[1].title(), '%d %B %Y').date().isoformat()
        except ValueError:
            return None
    dated = re.search(r'\bDate:\s*(\d{2})/(\d{2})/(20\d{2})', text, re.I)
    if dated:
        try:
            return datetime.strptime(dated[0].split(':', 1)[1].strip(), '%d/%m/%Y').date().isoformat()
        except ValueError:
            return None
    return None


def main():
    cached = {r['sourceUrl']: r for r in read(CACHE / 'cache-index.json') if r['status'] == 'cached'}
    rows, excluded, seen = [], [], set()
    index_text = (CACHE / 'fia-registry-0.html').read_text(encoding='utf-8')
    for url, markup in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>([\s\S]*?)</a>', index_text):
        title = html.unescape(re.sub(r'\s+', ' ', re.sub('<[^>]+>', '', markup))).strip()
        if not url.startswith('https://www.fia.com/') or not url.endswith('.pdf') or url in seen:
            continue
        if not re.search(r'formula (?:one|1)|f1 regulations', title, re.I):
            continue
        year = re.search(r'20\d{2}', title)
        if not year or int(year[0]) > 2026:
            continue
        seen.add(url)
        label = title.split(' Published on ')[0]
        dates = re.findall(r'20\d{2}[-_]\d{2}[-_]\d{2}', label)
        document_date = dates[-1].replace('_', '-') if dates else None
        if document_date and document_date > CUTOFF:
            excluded.append({'url': url, 'title': label, 'reason': '文件日期晚于原资料核验基准2026-10-16'})
            continue
        lower = label.lower()
        category = next((v for v in ('sporting', 'technical', 'financial', 'operational', 'general') if v in lower), 'other')
        issue = re.search(r'(?:issue|iss)[ ._-]*(\d+)', label, re.I)
        web_date = re.search(r'Published on (\d{2})\.(\d{2})\.(\d{2})', title)
        row = {
            'id': 'fia-document-' + hashlib.sha256(url.encode()).hexdigest()[:16],
            'year': int(year[0]), 'category': category, 'title': label, 'sourceUrl': url,
            'version': issue[1] if issue else None,
            'documentDate': document_date,
            'documentDateBasis': 'registry-document-title' if document_date else 'unconfirmed',
            'datePrecision': 'day' if document_date else 'unconfirmed',
            'registryPublishedAt': '20' + web_date[3] + '-' + web_date[2] + '-' + web_date[1] if web_date else None,
            'registryRetrievedAt': AS_OF,
            'sourceIds': ['fia-regulations-registry-20261023'],
            'verification': 'official-index-listed',
            'applicabilityStatus': '逐场适用版本尚待核验；文件日期不等于所有条款生效日',
        }
        record = cached.get(url)
        if record:
            pdf = ROOT / record['path']
            try:
                reader = PdfReader(pdf)
                first = reader.pages[0].extract_text()
                normalized = re.sub(r'\s+', ' ', first)
                # An accessible file is only marked checked after its own cover is readable.
                if len(normalized) > 100 and str(row['year']) in normalized:
                    row.update(verification='official-pdf-cover-checked', pdfPageCount=len(reader.pages), sha256=record['sha256'], retrievedAt=record['fetchedAt'], reviewedLocator='PDF第1页：文档标题、日期与版本；未宣称全文逐条核验')
                    match = re.search(r'(?:Issue|ISSUE)\s+(\d+)', normalized)
                    if match:
                        row['version'] = match[1]
                    published = cover_date(normalized)
                    if published:
                        row.update(documentDate=published, documentDateBasis='pdf-cover-published-date', datePrecision='day')
            except Exception as error:
                row['pdfReviewStatus'] = 'decoder-error-' + type(error).__name__
        rows.append(row)
    sources = [{'id': 'fia-regulations-registry-20261023', 'title': 'FIA Formula One规则原件目录（2026-10-23读取，保留网页日期与文件日期）', 'url': 'https://www.fia.com/regulation/category/110/technical-regulations', 'publisher': 'FIA', 'accessed': AS_OF, 'license': '仅整理文档元数据与链接，规则原文版权归FIA'}]
    payload = {'asOf': AS_OF, 'resultCutoff': '2026-10-11', 'documentCutoff': CUTOFF, 'scope': 'FIA当前公开目录中2018—2026版本；不是1950年以来所有原件的穷尽目录，也未把年末版本当作全年统一版本。', 'documents': rows, 'excluded': excluded, 'sources': sources}
    destination = ROOT / 'research/regulation-documents.json'
    destination.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'documents': len(rows), 'pdfCoversChecked': sum(r['verification'] == 'official-pdf-cover-checked' for r in rows), 'excludedAfterCutoff': len(excluded)}))


if __name__ == '__main__':
    main()
