"""Short Chinese paraphrases of specific inspected FIA pages and period reports."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AS_OF = '2026-10-23'


def main():
    cache = {r['id']: r for r in json.loads((ROOT / 'research/upstream/missing-data-20261023/cache-index.json').read_text(encoding='utf-8'))}
    source_keys = ['fia-2024-sporting-selected', 'fia-2023-sporting-5', 'fia-2025-financial-selected', 'fia-2026-operational-selected']
    titles = ['2024 F1赛事规则 Issue 7（2024-07-31）', '2023 F1赛事规则 Issue 5（2023-04-25）', '2025 F1财务规则 Issue 25（2025-07-31）', '2026 Section F运营规则 Issue 11（2026-10-01）']
    sources = [{'id': 'reviewed-' + key, 'title': title, 'url': cache[key]['sourceUrl'], 'publisher': 'FIA', 'accessed': AS_OF, 'sha256': cache[key]['sha256'], 'license': '版权所有；仅转述少量条款事实并链接原件'} for key, title in zip(source_keys, titles)]
    rules = []
    def add(id, year, title, category, summary, impact, key, locator, *, controversy=None):
        row = {'id': id, 'year': year, 'datePrecision': 'year', 'recordType': 'applicable-rule-snapshot', 'title': title, 'category': category, 'summary': summary, 'impact': impact, 'sourceIds': ['reviewed-' + key], 'locator': locator, 'verifiedAt': AS_OF, 'verification': 'primary-clause-reviewed', 'controversial': bool(controversy)}
        if controversy:
            row['controversy'] = controversy
        rules.append(row)
    add('2023-independent-sprint-shootout', 2023, '冲刺赛取得独立排位程序', '赛事', '该版本规定正赛排位在有冲刺赛的周五举行；周六另设Sprint Shootout决定冲刺发车位。', '冲刺成绩不再直接用作正赛发车顺序。', 'fia-2023-sporting-5', 'Issue 5，第39.1条；PDF第45页')
    add('2024-drs-one-lap', 2024, '2024适用条款：起跑／安全车后完成一圈可启用DRS', '赛事', '第22.1(c)条将规定的等待设为完成一圈；仍受检测点一秒内、控制电子系统及赛会停用决定约束。', '不能把满足一圈条件理解为任何地点都可自由开翼。', 'fia-2024-sporting-selected', 'Issue 7，第22.1(c)—(f)条；PDF第23页')
    add('2024-operational-personnel-snapshot', 2024, '2024适用条款：58名赛事运营人员及例外', '人员', '第23.1条对指定赛期设58名运营人员上限；车手及纯接待、营销等人员按23.2另定义，正赛发车前后有特别例外。', '这是赛场运营口径，并非整支车队员工总数或维修工人数。', 'fia-2024-sporting-selected', 'Issue 7，第23.1—23.4条；PDF第24页')
    add('2024-two-factory-shutdowns', 2024, '2024适用条款：夏季与冬季停工窗口', '人员', '第24.1条列夏季连续14天（特定赛程间隔可为13天）及12月24日起连续9天；研发禁令和例外另有细则。', '工厂停工不等同人员永远不得入场；按具体允许活动解释。', 'fia-2024-sporting-selected', 'Issue 7，第24.1—24.4条；PDF第25—26页')
    add('2024-tyre-allocation-snapshot', 2024, '2024适用条款：普通／冲刺周末的轮胎配额', '轮胎', '常规非测试周末每名车手最多13套干胎；冲刺周末12套。该版本均另列5套半雨胎、2套全雨胎，测试及天气例外另计。', '赛历标记“冲刺”同时影响配额，不能用同一套数解释所有周末。', 'fia-2024-sporting-selected', 'Issue 7，第30.2(a)(i)—(ii)条；PDF第32页')
    add('2024-split-parc-ferme', 2024, '冲刺与正赛分成两段封闭车检期', '赛事', '第40.2条分别从首次驶出冲刺排位／正赛排位的维修区开始，持续至相应冲刺／正赛起跑。', '冲刺结束到正赛排位之间不再由一段连续封闭期贯穿。', 'fia-2024-sporting-selected', 'Issue 7，第40.1—40.2条；PDF第48页')
    add('2025-cost-cap-base-snapshot', 2025, '2025预算帽：基准值不等于每队最终额度', '财务', '第2.3条以21场、未计指数调整的1.35亿美元为基准；比赛数量、指数及其他调整须按原文另算。', '不能把这个基准当成总支出、单年注资或各队最终核定帽额。', 'fia-2025-financial-selected', 'Issue 25，第2.3—2.4条；PDF第3—4页')
    add('2025-cost-cap-exclusions-snapshot', 2025, '2025预算帽：车手报酬及前三高薪人员等排除项', '财务', '第3.1条排除符合定义的营销活动、车手服务报酬，以及规定的三名最高报酬人员等成本。', '法定账目收入／费用不能直接代替FIA Relevant Costs；每项排除仍有定义条件。', 'fia-2025-financial-selected', 'Issue 25，第3.1(a)—(d)条；PDF第5页')
    add('2025-financial-procedural-breach-snapshot', 2025, '财务程序违规与超支违规分开判断', '财务', '第8.1—8.3条将迟报、不配合或误导性申报等程序问题独立分类；处罚须依据程序及情节作出。', '程序违规的存在本身不证明超支，也不能免除后续成本审查。', 'fia-2025-financial-selected', 'Issue 25，第8.1—8.3条；PDF第22—23页')
    add('2026-environmental-accreditation-snapshot', 2026, '2026运营原件：最低三星环境认证', '人员', '运营规则F2.1.1要求每个参赛者至少持有FIA三星环境认证。', '这里只记录该版本的适用文本，不将2026误写为此要求首次出现的年份。', 'fia-2026-operational-selected', 'Section F Issue 11，F2.1.1；PDF第4页')
    add('2026-factory-shutdown-snapshot', 2026, '2026运营原件：停工与外包规避限制', '人员', 'F3.1保留两段工厂停工期，列明风洞、CFD及赛车部件开发限制，并要求通知供应商、不得安排规避禁令。', '人员、供应商和允许的非F1活动须依同版例外条款区分。', 'fia-2026-operational-selected', 'Section F Issue 11，F3.1.1—F3.1.4；PDF第5页')

    report_source = 'period-report-1953-british-pits'
    result_source = 'official-result-1953-british-pits'
    sources.extend([
        {'id': report_source, 'title': '1953英国大奖赛同期赛报（Motor Sport 1953年8月，第15页起）', 'url': 'https://www.motorsportmagazine.com/archive/article/august-1953/15/the-vith-rac-british-grand-prix/', 'publisher': 'Motor Sport', 'publishedAt': '1953-08', 'datePrecision': 'month', 'digitizedAt': '2014-07-07', 'accessed': AS_OF, 'license': '同期观察资料；仅整理少量事实，不转载赛报全文'},
        {'id': result_source, 'title': '1953英国站官方结果：日期与车手／底盘身份', 'url': 'https://www.formula1.com/en/results/1953/races/122/great-britain/race-result', 'publisher': 'Formula 1', 'accessed': AS_OF},
    ])
    season = json.loads((ROOT / 'public/data/seasons/1953.json').read_text(encoding='utf-8'))
    race = next(r for r in season['races'] if r['circuitId'] == 'silverstone')
    rows = []
    for driver, constructor, seconds, work, lap, context in [
        ('peter-whitehead', 'cooper', 38, '加油', None, '赛报称比赛进行了1小时28分后加油。'),
        ('peter-collins', 'hwm', 60, '加油', None, '赛报明确记录HWM的加油耗时。'),
        ('jose-froilan-gonzalez', 'maserati', 41, '加油及补油液', 55, '赛报称完成55圈后停站补充燃料及机油。'),
        ('ken-wharton', 'cooper', 20, '加油', None, '赛报称工作人员加入10加仑燃料；不擅自换算成来源未说明的升数。'),
    ]:
        rows.append({'id': 'period-pit-1953-british-' + driver, 'raceId': race['id'], 'year': 1953, 'date': '1953-07-18', 'datePrecision': 'day', 'circuitId': 'silverstone', 'driverId': driver, 'constructorId': constructor, 'raceName': '英国大奖赛', 'vehicleRegulations': 'F2；计入世界锦标赛', 'reportedDurationSeconds': seconds, 'originalValue': str(seconds) + ' seconds', 'lap': lap, 'workType': work, 'kind': 'period-report-service-duration', 'stationary': None, 'laneDuration': None, 'netLoss': None, 'measurementMethod': '同期记者赛报所载作业用时；计时起止点及器材未说明', 'summary': context + '不得作为现代纯换胎静止纪录或净损失。', 'sourceIds': [report_source, result_source], 'locator': '赛报正文加油段落；Gonzalez／Wharton位于其后段落', 'verification': 'period-report-paraphrase', 'verifiedAt': AS_OF})
    payload = {'batchId': '2026-10-23-rules-pitstops', 'verifiedAt': AS_OF, 'sources': sources, 'profiles': [], 'personnel': [], 'finances': [], 'rules': rules, 'lineages': [], 'events': [], 'pitstopReports': rows, 'reviewNote': '条款快照不冒称首次引入年份；赛报进站时长不冒充现代电子静止计时。'}
    out = ROOT / 'research/batches/2026-10-23-rules-pitstops.json'
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'rules': len(rules), 'periodPitReports': len(rows), 'sources': len(sources)}))


if __name__ == '__main__':
    main()
