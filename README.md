# huachuanf1-resource-site · F1 历史档案

[浏览网站](https://huachuanf1-resource-site.wuzuozi.chatgpt.site/) · [分站官方链接与最快圈](public/data/race-references.json) · [数据字典](public/downloads/data-dictionary.json) · [来源清单](public/downloads/source-manifest.json)

独立非商业中文资料库。本次快照收录至 2026 年 12 月 6 日阿布扎比站，包含 77 个世锦赛赛季、1,172 场比赛、921 份车手基础档案、187 个制造商和 78 条赛道。历史专题的覆盖范围见[研究进度](public/data/research-coverage.json)。

## 资料目录

| 目录 | 内容 |
| --- | --- |
| [public/data](public/data) | 赛季、逐站成绩、车手、车队、赛道与进站 JSON |
| [public/media](public/media) 和 [public/circuits](public/circuits) | 车手照片、车队标识、赛事图像与赛道布局 |
| [public/downloads](public/downloads) | SQLite 压缩库、CSV、F1DB 原始版本包、出处与许可 |
| [research](research) | 研究记录、翻译、规则文档索引、日期修正和核验资料 |
| [src](src) 和 [scripts](scripts) | React 前端、Python 数据处理与回归测试 |

## 本地运行

使用 Node.js 24 和 pnpm 11.25.0。数据已随仓库提供，无需重建即可浏览。

    pnpm install --frozen-lockfile
    pnpm dev

运行 pnpm build 生成 dist。测试另需 Python 3.10+ 与 Pillow。先从快照还原测试所需的数据库和数据包，再执行检查。

    node scripts/restore-snapshot.mjs
    pnpm test

## 来源与使用范围

统计来自 [F1DB v2026.23.0](https://github.com/f1db/f1db/releases/tag/v2026.23.0)，按 CC BY 4.0 署名，本站做了中文翻译、汇总及当地日期修正。详见[署名说明](public/downloads/ATTRIBUTION.txt)。OpenF1 补充进站数据按 CC BY-NC-SA 4.0 单独存放。维修区总耗时与静止时间分列。

图片、商标和其他第三方资料各有许可，见[媒体出处](public/data/brand-media.json)。FIA 原始文件和其他外部参考网页保留链接，未打包本机缓存、文件截图或部署配置。详见[美国站文件索引和校验值](research/usgp-2026/official-review.json)。本站与 FIA、Formula 1 和各车队无隶属关系。
测试准备脚本首次运行时从 FIA 获取四份美国站文件并逐份检查 SHA-256。若官网暂时无法访问，可按文件索引将对应版本放入 research/usgp-2026 后重试。网站运行不依赖这些 PDF。
