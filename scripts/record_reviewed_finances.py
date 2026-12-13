"""Reproduce manually transcribed, visually reviewed statutory account facts.

No OCR guesswork: the page locators refer to the cached original PDFs. GBP '000
is divided by 1000, while strategic-report figures retain their published precision.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESEARCH = ROOT / 'research'
CACHE = RESEARCH / 'upstream/missing-data-20261023'
AS_OF = '2026-10-23'


def main():
    cached = {r['id']: r for r in json.loads((CACHE / 'cache-index.json').read_text(encoding='utf-8'))}
    definitions = [
        ('mercedes-2023-accounts', 'mercedes', 'Mercedes-Benz Grand Prix Ltd及其子公司', '2024-04-13', '2023'),
        ('mercedes-2024-accounts', 'mercedes', 'Mercedes-Benz Grand Prix Ltd及其子公司', '2025-06-19', '2024'),
        ('mercedes-2025-accounts', 'mercedes', 'Mercedes-Benz Grand Prix Ltd及其子公司', '2026-06-07', '2025'),
        ('williams-accounts-12', 'williams', 'Williams Grand Prix Engineering Ltd及其子公司', '2026-09-22', '2025'),
        ('williams-accounts-13', 'williams', 'Williams Grand Prix Engineering Ltd及其子公司', '2025-09-29', '2024'),
        ('alpine-accounts-0', 'alpine', 'Alpine Racing Ltd（Enstone；不含Viry动力单元实体）', '2026-09-29', '2025'),
        ('alpine-accounts-1', 'alpine', 'Alpine Racing Ltd（Enstone；不含Viry动力单元实体）', '2025-09-30', '2024'),
        ('mclaren-accounts-4', 'mclaren', 'McLaren Racing Ltd单体', '2026-09-30', '2025'),
        ('mclaren-accounts-5', 'mclaren', 'McLaren Racing Ltd及其子公司（含其他赛车系列）', '2025-09-30', '2024'),
        ('redbull-accounts-6', 'red-bull', 'Red Bull Racing Ltd单体（不合并Red Bull Technology Ltd）', '2026-10-05', '2025'),
        ('redbull-accounts-7', 'red-bull', 'Red Bull Racing Ltd单体（不合并Red Bull Technology Ltd）', '2025-09-22', '2024'),
    ]
    sources, lookup = [], {}
    for key, team, entity, filed, report_year in definitions:
        source = cached[key]
        sid = 'accounts-reviewed-' + key
        sources.append({'id': sid, 'title': entity + ' ' + report_year + '年度法定账目', 'url': source['sourceUrl'], 'publisher': 'Companies House / ' + entity.split('（')[0], 'accessed': AS_OF, 'publishedAt': filed, 'publicationDateBasis': 'Companies House申报日，非财年结束日', 'sha256': source['sha256'], 'license': '法定公开账目；仅转述事实与链接原件'})
        lookup[key] = {'sourceId': sid, 'constructorId': team, 'entity': entity, 'reportedIn': int(report_year), 'disclosedAt': filed, 'sourceSha256': source['sha256']}

    rows = []
    metrics = {'revenue': '营业收入', 'operating-profit': '营业利润／亏损', 'profit-before-tax': '税前利润／亏损', 'profit-after-tax': '税后利润／亏损', 'net-assets': '年末净资产', 'dividends': '现金股息支付', 'ppe-cash': '购置不动产、厂房及设备的现金流出', 'operating-cash': '经营活动净现金流', 'cash': '年末现金及现金等价物', 'share-proceeds': '发行股本所得现金', 'asset-additions': '固定资产新增额（含无形资产）'}
    def add(key, year, metric, value, page, printed, *, precision='GBP-thousand', version='as-reported', entity=None, note='', basis='原年报会计口径'):
        meta = lookup[key]
        raw = f'{int(round(abs(value) * 1000)):,}' if precision == 'GBP-thousand' else str(abs(value))
        if value < 0 or metric in ('dividends', 'ppe-cash'):
            raw = '(' + raw + ')' if precision == 'GBP-thousand' else raw + '（亏损）'
        original_unit = 'GBP thousand' if precision == 'GBP-thousand' else 'GBP million'
        suffix = '-group' if entity and '及其子公司' in entity else '-standalone' if entity else ''
        rows.append({'id': f"reviewed-{meta['constructorId']}-{year}-{metric}-{version}{suffix}", 'constructorId': meta['constructorId'], 'year': year, 'fiscalYearEnd': f'{year}-12-31', 'metric': metrics[metric], 'metricCode': metric, 'kind': 'official', 'verification': 'primary-document-page-reviewed', 'value': value, 'unit': 'million', 'currency': 'GBP', 'originalValue': raw, 'originalUnit': original_unit, 'precision': precision, 'period': f'{year}年1月1日至12月31日', 'entity': entity or meta['entity'], 'reportedIn': meta['reportedIn'], 'disclosedAt': meta['disclosedAt'], 'reportingVersion': version, 'accountingBasis': basis, 'locator': f'PDF第{page}页／原件第{printed}页', 'sourceIds': [meta['sourceId']], 'sourceSha256': meta['sourceSha256'], 'verifiedAt': AS_OF, 'summary': note or ('重列比较数；与原报值分列。' if version == 'restated-2025' else '按该报告所列实体和原始精度记录。')})

    # Scanned pages read visually, not the press's rounded headline figures.
    for year, values in [(2022, [474.558, 113.600, 113.450, 89.744]), (2023, [546.450, 113.786, 115.830, 83.846])]:
        for metric, amount in zip(['revenue', 'operating-profit', 'profit-before-tax', 'profit-after-tax'], values):
            add('mercedes-2023-accounts', year, metric, amount, 19, 16, basis='2023年报原报口径')
    for metric, amount in zip(['revenue', 'operating-profit', 'profit-before-tax', 'profit-after-tax'], [636.025, 160.640, 163.046, 120.344]):
        add('mercedes-2024-accounts', 2024, metric, amount, 20, 17, basis='2024年报原报口径', note='原报值；2025报告改用IFRS后重列2024比较数，另列记录。')
    for year, values in [(2024, [632.117, 156.152, 158.371, 116.899]), (2025, [633.378, 166.707, 168.472, 125.905])]:
        for metric, amount in zip(['revenue', 'operating-profit', 'profit-before-tax', 'profit-after-tax'], values):
            add('mercedes-2025-accounts', year, metric, amount, 18, 18, version='restated-2025' if year == 2024 else 'as-reported', basis='UK-adopted IFRS；2024比较数按2025报告重列')
    for year, values in [(2024, [100, 26.795, 158.243, 52.613]), (2025, [125, 40.093, 147.897, 29.489])]:
        for metric, amount in zip(['dividends', 'ppe-cash', 'operating-cash', 'cash'], values):
            add('mercedes-2025-accounts', year, metric, amount, 26, 26, version='restated-2025' if year == 2024 else 'as-reported', basis='2025年报合并现金流量表；流出额按正数金额展示')
    add('mercedes-2025-accounts', 2025, 'share-proceeds', .001, 26, 26, note='合并现金流量表列示£1,000；不能据此推断所有非现金股本交易或全部历史股东支持。')

    for year, amounts, key in [(2023, [127.0, -84.3, 67.3], 'williams-accounts-13'), (2024, [179.8, -49.8, 130.1], 'williams-accounts-13'), (2025, [244.0, -25.1, 98.6], 'williams-accounts-12')]:
        for metric, amount in zip(['revenue', 'profit-after-tax', 'net-assets'], amounts):
            add(key, year, metric, amount, 3, 1, precision='GBP-million-one-decimal', note='战略报告保留1位小数；未将取整摘要冒充精确到英镑的金额。')
    for year, amounts, key in [(2023, [250.0, 18.1, 7.8], 'alpine-accounts-1'), (2024, [238.5, -10.2, -14.6], 'alpine-accounts-1'), (2025, [287.6, 16.5, 8.0], 'alpine-accounts-0')]:
        for metric, amount in zip(['revenue', 'operating-profit', 'profit-after-tax'], amounts):
            add(key, year, metric, amount, 3, 1, precision='GBP-million-one-decimal', note='Enstone单体战略报告摘要值；不包括Viry发动机业务。')
    add('alpine-accounts-1', 2024, 'asset-additions', 30.5, 3, 1, precision='GBP-million-one-decimal', note='原文排除£7.8m租赁使用权资产；新增额不等于购置现金流。')
    add('alpine-accounts-0', 2025, 'asset-additions', 35.0, 3, 1, precision='GBP-million-one-decimal', note='原文包含£10.3m租赁使用权资产；与2024排除使用权资产的摘要口径不同。')

    # Both group and standalone appear in the same 2024 report. Keep separate IDs.
    group_entity = 'McLaren Racing Ltd及其子公司（含IndyCar、Formula E等非F1业务）'
    for year, values in [(2023, [431.082, 30.498, 11.591]), (2024, [530.314, 57.601, 37.536])]:
        for metric, amount in zip(['revenue', 'operating-profit', 'profit-before-tax'], values):
            add('mclaren-accounts-5', year, metric, amount, 3, 3, entity=group_entity, note='赛车集团合并值，包含其他系列，不能作为纯F1车队收入或利润。')
    standalone = 'McLaren Racing Ltd单体（不含赛车集团合并子公司）'
    for year, values, key, page, printed in [(2023, [386.968, 24.892], 'mclaren-accounts-5', 3, 3), (2024, [488.393, 48.462], 'mclaren-accounts-4', 15, 12), (2025, [588.483, -42.758], 'mclaren-accounts-4', 15, 12)]:
        for metric, amount in zip(['revenue', 'operating-profit'], values):
            add(key, year, metric, amount, page, printed, entity=standalone, note='仅McLaren Racing Ltd单体；不能与集团合并值混成同一时间序列。')
    for year, values in [(2024, [34.206, 53.836]), (2025, [-43.849, -17.360])]:
        for metric, amount in zip(['profit-before-tax', 'profit-after-tax'], values):
            add('mclaren-accounts-4', year, metric, amount, 15, 12, entity=standalone, note='单体损益表；负数表示亏损。')
    add('redbull-accounts-7', 2023, 'revenue', 307.472, 4, 2)
    for year, values in [(2024, [314.409, .382, 2.895, 1.681]), (2025, [379.583, 10.980, 11.075, 9.384])]:
        for metric, amount in zip(['revenue', 'operating-profit', 'profit-before-tax', 'profit-after-tax'], values):
            add('redbull-accounts-6', year, metric, amount, 13, 11, note='Red Bull Racing Ltd单体；不与Red Bull Technology或动力单元关联公司合并。')

    # Supersede the earlier stale availability marker without deleting its history.
    payload = {'batchId': '2026-10-23-finances', 'verifiedAt': AS_OF, 'sources': sources, 'profiles': [], 'personnel': [], 'finances': rows, 'rules': [], 'lineages': [], 'events': [], 'supersededFactIds': ['mercedes-2025-accounts-status'], 'reviewNote': '原记录称2025账目待公开；2026-06-07申报的2025法定账目现已取得并逐页核验，旧状态由这些带版本的事实取代。'}
    out = RESEARCH / 'batches/2026-10-23-finances.json'
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'financialFacts': len(rows), 'primaryReports': len(sources), 'teams': len({r['constructorId'] for r in rows})}))


if __name__ == '__main__':
    main()
