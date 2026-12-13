# 派生统计接入审查（2026-10-16）

仅阅读前端和导出元数据；未修改 src 或数据流程。`test_enrichment.py` 的 8 项回归已通过。

## 显示边界

- `poles`、`sprintWins` 都是数值。零杆位应显示 0；1950–2020 没有冲刺赛，数值仍为 0，并说明“本年未举办冲刺赛”。不要把缺失字段自动解释成已验证的 0。当前通用 `fmt(0)` 能正确显示零。
- 2021 杆位不能统一写成“授予冲刺胜者”：英国为 Max，意大利冲刺由 Bottas 获胜但正式杆位为 Max，巴西为 Bottas。[F1 官方年度杆位表](https://www.formula1.com/en/results/2021/awards/pole-positions)与底库标记一致。2022 巴西则是 Magnussen 正式杆位、Russell 冲刺获胜并从正赛 P1 发车。页面应分别使用 `poleDriverId`、`gridPoleDriverId`、`sprintWinnerIds`。
- `podiumResults` 是成绩行，不是已经去重的生涯领奖台次数。1955 阿根廷站同一车手驾驶两车并占据不同领奖台名次：Farina 有 20 行但上游生涯统计 19 次，Trintignant 有 10 行但统计 9 次。保留 `data.podiums` 作为生涯数字，表格称“领奖台成绩记录”，不要按 raceId 删除原始成绩行；同车共享获胜也要保留各车手。
- `raceLapRecord` 仅限 `currentLayoutId`，不得与其他布局混取最小值，也不含排位/冲刺圈速。`allLayoutRecords` 项的记录位于 `record`，可为 null；有并列最快者时读 `equalTimeDriverIds`。显示原始 `time`，不要把毫秒当秒。
- 巴林是已知来源粒度例外：F1DB 把 2004 几何合并到 bahrain-1；`recordExclusions` 显式排除 2004 后，当前纪录为 De la Rosa 1:31.447。[F1 官方现布局说明](https://www.formula1.com/en/information/bahrain-international-circuit.2CaIdaOTCgQ3Yfnb37NmSS)。Indy 统计含早期美国规则分站，但椭圆/公路纪录按布局分开。
- `winsByDriver` 已按胜场降序排序；并列最多胜者使用整个 `mostWinsDriverIds` 数组。Monza 为 Hamilton / Schumacher 各 5 胜。赛道目录的 `races` 是数字，详情 `races` 是数组，勿混用排序。

## 导出与来源元数据

当前 `index.meta.statisticsEnrichment` 已解释派生来源与范围，但下载用 `source-manifest.json`、`data-dictionary.json` 尚无这些新增字段说明。现有 CSV ZIP / SQLite 的规范表在 `prepare_public.py` 中生成；若 enrichment 串在其后，静态导出不会自动拥有新增杆位/冲刺/领奖台/纪录字段。

最终整理导出时宜同步：派生字段字典、统计生成顺序/版本、杆位官方 2021 依据、巴林排除依据、CSV/SQLite 实际包含哪些字段。原始 F1DB ZIP 保持固定字节与校验值，不需要重写；派生统计仍为 F1DB CC BY 4.0，OpenF1 独立包继续 CC BY-NC-SA 4.0。

## 额外可复现的界面边界

`Entities` 同一组件用于车手、车队、赛道。`onlyChamp` 筛选目前对赛道也生效，但赛道页隐藏该复选框；从“仅看世界冠军”的车手列表切换到赛道可能得到无法解除的空列表。筛选条件宜明确对 circuits 禁用，或按页面类型重置。
