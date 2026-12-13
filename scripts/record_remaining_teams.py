"""Sourced summaries for the remaining priority constructors; no invented finances."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AS_OF = '2026-10-23'


def main():
    definitions = [
        ('epperly', 'Quincy Epperly', 'https://imsmuseum.org/fame_inductee/quincy-d-epperly/', 'IMS Museum'),
        ('kurtis-kraft', 'Frank Kurtis', 'https://imsmuseum.org/fame_inductee/frank-kurtis/', 'IMS Museum'),
        ('kuzma', 'Eddie Kuzma', 'https://imsmuseum.org/fame_inductee/eddie-kuzma/', 'IMS Museum'),
        ('stevens', 'Myron Stevens', 'https://imsmuseum.org/fame_inductee/myron-stevens/', 'IMS Museum'),
        ('watson', 'A.J. Watson', 'https://imsmuseum.org/fame_inductee/a-j-watson/', 'IMS Museum'),
        ('phillips-estes', 'Bob Estes Special馆藏说明', 'https://www.museumofamericanspeed.org/estes_special-981157.html', 'Museum of American Speed'),
        ('phillips-ims1954', '1954 Indy 500官方结果（底盘、参赛者分列）', 'https://www.indianapolismotorspeedway.com/events/indy500/history/historical-stats/race-stats/race-results/1954', 'Indianapolis Motor Speedway'),
        ('phillips-jud', 'Jud Phillips', 'https://imsmuseum.org/fame_inductee/jud-phillips/', 'IMS Museum'),
        ('lesovsky-savoy', 'FrontRunners馆藏展览', 'https://savoymuseum.org/frontrunners/', 'Savoy Automobile Museum'),
        ('lesovsky-revs', 'Simoniz Special：Bob Tronolone原始照片档案', 'https://www.library.revsinstitute.org/simoniz-special/609093', 'Revs Institute'),
        ('lds', 'Doug and the LDS：馆藏车型与历史来源冲突', 'https://www.fmm.co.za/doug-and-the-lds/', 'Franschhoek Motor Museum'),
        ('lds-car', '1967 LDS-Climax/Repco馆藏车说明', 'https://www.fmm.co.za/portfolio/1967-lds-climax-repco-formula-one/', 'Franschhoek Motor Museum'),
        ('toyota', 'Toyota to Withdraw from F1', 'https://global.toyota/en/detail/307587', 'Toyota Motor Corporation'),
    ]
    sources = [{'id': 'remaining-teams-' + key, 'title': title, 'url': url, 'publisher': publisher, 'accessed': AS_OF, 'license': '仅转述馆方／厂方历史事实并链接原件；未复制照片'} for key, title, url, publisher in definitions]
    sources[-1]['publishedAt'] = '2009-11-04'
    profiles = []
    def add(id, title, summary, sections, ids, organization='source-reviewed'):
        profiles.append({'id': 'profile-constructor-' + id, 'entityType': 'constructor', 'entityId': id, 'title': title, 'summary': summary, 'sections': [{'title': heading, 'text': text, 'sourceIds': ['remaining-teams-' + source]} for heading, text, source in sections], 'sourceIds': ['remaining-teams-' + source for source in ids], 'researchStatus': 'sourced-biography-summary', 'verifiedAt': AS_OF, 'coverage': {'organization': organization, 'technical': 'selected-records', 'personnel': 'selected-records', 'finance': 'pending'}, 'scopeNote': '已核公开背景与选定车型，不是完整组织、人事或逐年财务深档。'})
    add('epperly', '埃珀利：底盘、车身与合作者的不同署名', 'Quin Epperly曾为Frank Kurtis工作，并短期与Lujie Lesovsky合作，之后设立自己的公司。', [
        ('车型成绩', '馆方记载Jim Rathmann在1957年驾驶Epperly获得Indy 500第二，1958年George Amick再获第二，1960年Paul Goldsmith获第三。', 'epperly'),
        ('设计与制造归属', '1957年Sam Hanks冠军车由George Salih设计，Epperly制作车身。合作分工与统计中的制造商标签分别保留，不据此重复计算胜场。', 'epperly')], ['epperly'])
    add('kurtis-kraft', '库尔蒂斯·克拉夫特：印第前置赛车的大规模制造商', 'Frank Kurtis于1941年制作首辆Indianapolis类型赛车，1946年参与前驱Novi底盘，随后大量承接客户订单。', [
        ('1952年的两条创新路线', '一辆为Cummins制造的涡轮柴油赛车取得1952年杆位；另一辆与Frank Coon、Jim Travers为Howard Keck及Bill Vukovich合作，成为早期低矮roadster。', 'kurtis-kraft'),
        ('客户底盘与车队', 'Vukovich用该类赛车赢得1953、1954年Indy 500。Kurtis也供应midget及跑车，不把全部业务或客户车队合成单一F1参赛实体。', 'kurtis-kraft')], ['kurtis-kraft'])
    add('kuzma', '库兹马：由泥地冠军车到印第500', 'Eddie Kuzma的工坊为AAA及USAC赛事制造赛车；Troy Ruttman驾驶Kuzma赛车赢得1952年Indy 500。', [
        ('美国本土赛事背景', 'Jimmy Bryan在其赛车上取得三次美国全国冠军；馆方同时记录泥地比赛和Monza 500赛事。这些冠军与F1 WDC、WCC分开。', 'kuzma'),
        ('世锦赛范围之外', '馆方历史继续记载其与1969年Indy 500胜车的联系；本站世锦赛积分只纳入1950—1960年计分的Indy 500。', 'kuzma')], ['kuzma'])
    add('stevens', '史蒂文斯：由Miller工坊走向独立制造', 'Myron Stevens在1922—1926年为多辆Harry Miller赛车制作车架、油箱及车身，后参与Frank Lockhart的陆地速度纪录计划。', [
        ('独立工坊', 'Lockhart于1928年去世后，Stevens开设自己的工坊，继续为Louis Meyer、Wilbur Shaw、Rex Mays等人制造赛车。', 'stevens'),
        ('世锦赛年代的延续', '制造Indianapolis赛车的活动延续至1950年代初；Jerry Hoyt于1955年驾驶其赛车取得Indy 500杆位。制造角色与其早年的车手、随车机械师角色分列。', 'stevens')], ['stevens'])
    add('watson', '沃森：简洁设计、客户赛车与首席机械师', 'A.J. Watson同时担任赛车制造者和车队首席机械师，也向独立客户出售底盘。', [
        ('不同角色的冠军', '1955年作为首席机械师帮助Bob Sweikert夺冠时，底盘为Kurtis-Kraft；1956年Pat Flaherty、1959年Rodger Ward及1960年Jim Rathmann的胜车则属于Watson制造路线。', 'watson'),
        ('世锦赛之后的制造活动', '1962—1963年冬季在Glendale小工坊一次制作8辆roadster；1964年Foyt驾驶Watson赢得最后一次前置发动机Indy 500胜利，后者不计本站F1世锦赛胜场。', 'watson')], ['watson'])
    add('phillips', '菲利普斯：底盘标记与Bob Estes合作项目', 'IMS官方1954结果将Don Freeland的赛车列为Phillips/Offy，参赛者另列Bob Estes。厂商、车名和所有者不能混成同一个字段。', [
        ('同一赛车的合作署名', 'Museum of American Speed将1954 Bob Estes Special描述为Watson与长期同事Jud Phillips合作的roadster；Freeland以第七完赛。保留这一馆藏说明与官方底盘标签的对应关系。', 'phillips-estes'),
        ('人员背景与边界', 'IMS Museum记载Jud Phillips长期担任机械师，经历前置、后置和地面效应赛车；这段人物履历不是Phillips底盘标签的全部法律实体或财务沿革。', 'phillips-jud')], ['phillips-estes', 'phillips-ims1954', 'phillips-jud'])
    add('lesovsky', '列索夫斯基：工坊赛车与维修协作', 'Lujie Lesovsky参与美国前置roadster及泥地冠军赛车制造；Savoy馆方记录其1956 Lesovsky Wolcott Special馆藏借展车。', [
        ('馆藏证据', '该展览将Kurtis、Watson及Lesovsky列为相关赛车制造者；具体车辆年代与底盘身份按各馆藏条目分别确认。', 'lesovsky-savoy'),
        ('原始工作影像', 'Revs保存Bob Tronolone于1962年在Indy 500拍摄的Lesovsky、Smokey Yunick等人维修Simoniz Special的照片。只链接档案，不将未获展示许可的照片直接转载。', 'lesovsky-revs')], ['lesovsky-savoy', 'lesovsky-revs'])
    add('lds', 'LDS：南非本土单座赛车的制造网络', '名称取自Louis Douglas Serrurier的姓名首字母。馆藏末期车型由Sam Tingle订制，借鉴获授权的Brabham BT11设计并采用Cooper式悬架。', [
        ('车型与赛事范围', '该馆藏车早期使用Climax四缸发动机，后改用Repco V8，并在1968年以Team Gunston涂装出现。本土赛事与世锦赛南非站独立计算。', 'lds-car'),
        ('仍需解释的来源冲突', '博物馆研究明确指出书籍、期刊及同期结果对LDS造车顺序有差异；车型页正文与规格栏也有发动机排量差别，不据其中一个数值推造全部车型参数。', 'lds')], ['lds', 'lds-car'])
    add('toyota', '丰田：完整厂队计划与经济危机中的退出', 'Toyota于2002年以完整制造商车队进入F1，八个赛季取得13次领奖台。2009年11月4日宣布在当季结束后退出。', [
        ('退出原因', '公司原始公告直接提及2008年开始的经济剧变及严峻经营环境，说明退出属于中期赛车活动的综合评估。公告没有披露各赛季投入或终止成本。', 'toyota'),
        ('组织与人员', '公告感谢Toyota Motorsport GmbH员工及历届车手，并承诺为受到影响者寻求解决方案。厂队参赛、研发经验和后续其他赛车活动分别记录。', 'toyota')], ['toyota'])
    finances = [{'id': 'toyota-2009-withdrawal-financial-disclosure', 'constructorId': 'toyota', 'year': 2009, 'metric': '退出F1的经济原因披露', 'kind': 'disclosure', 'entity': 'Toyota Motor Corporation／Toyota Motorsport GmbH的F1计划', 'period': '2009-11-04公告，当季结束后退出', 'disclosedAt': '2009-11-04', 'summary': '官方说明经济环境与中期评估；未在该公告列出年度预算、解约金额、股权注资或退出损失，金额保持未列数值。', 'sourceIds': ['remaining-teams-toyota'], 'locator': '退出理由、参与期间及员工安排段落', 'verifiedAt': AS_OF}]
    data = {'batchId': '2026-10-23-remaining-teams', 'verifiedAt': AS_OF, 'sources': sources, 'profiles': profiles, 'personnel': [], 'finances': finances, 'rules': [], 'lineages': [], 'events': [], 'reviewNote': '补入全部剩余重点制造商的公开背景摘要。Indy合作角色和底盘标签保留差异；不将摘要宣称完整深档，不推造公开财务缺失。'}
    path = ROOT / 'research/batches/2026-10-23-remaining-teams.json'
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'profiles': len(profiles), 'sources': len(sources), 'financialDisclosures': len(finances)}))


if __name__ == '__main__':
    main()
