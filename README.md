# Grocery Brawl 批量换皮开发 Skill

基于现有 Grocery Brawl 源码直接派生 Unity 工程，复用代码、场景、Prefab、配置和工具，批量制作同类主题游戏。

**固定继承目标人群、玩法、操作、产品系统及 Android / Google Play 方案，只修改主题、素材和数值。**

- [下载最新 Skill 压缩包](https://github.com/Arie328/grocery-reskin-factory/releases/latest/download/grocery-reskin-factory.skill.zip)
- [查看开发规范](SKILL.md)
- [PRD 模板](assets/PRD模板.md)
- [下载数值与主题表](https://github.com/Arie328/grocery-reskin-factory/raw/refs/heads/main/assets/数值与主题模板.xlsx)
- [54 项验收与防复发清单](assets/验收与防复发清单.md)

## 安装到 Codex

使用 Git 安装到用户级技能目录：

```sh
git clone https://github.com/Arie328/grocery-reskin-factory.git "$HOME/.codex/skills/grocery-reskin-factory"
```

如果设置了自定义 `CODEX_HOME`，安装到该目录下的 `skills/grocery-reskin-factory`。也可下载 Release 压缩包，将其中的 `grocery-reskin-factory` 文件夹放入该技能目录。

安装后重新打开 Codex 聊天；尚未发现技能时，可直接让 Agent 读取安装目录中的 `SKILL.md`。已有同名目录时先检查内容，不覆盖自己正在使用的改动。

## 调用示例

```text
使用 $grocery-reskin-factory。

基于默认 Grocery Brawl 源码制作医院主题变体，游戏名暂定《医院大乱斗》。
采用明亮卡通风格，已有素材在 D:/MyAssets/Hospital。
先保持母版数值，生成本款 PRD、完整素材替换清单、数值表和防复发清单，
再基于原工程实施。缺少的素材先列出来。
```

医院只是示例；实际题材由使用者指定。Agent 应读取源码、整理文件并落实差异，使用者主要决定主题、确认素材效果及修改需要调整的数值，无须手动重填所有模板。

## 源码来源与前提

默认母版仓库：[http://git.20hn.cn/qinxin-app/GroceryBrawl.git](http://git.20hn.cn/qinxin-app/GroceryBrawl.git)。本仓库提供 skill、模板与离线工具，游戏源码通过该地址获取。源码及第三方资产的使用权限按其各自授权执行。

优先使用指定的已有源码检出；没有时克隆到新目录。记录真实 Unity 工程位置、Unity 版本和检出 commit，先跑通原版，再派生变体。不能把本机示例路径当成其他人的固定路径。

附带数值快照采集于 2026-12-09，来源为当时本地包内数据，含 47 个道具、17 个怪物条目、9 大段 AI、723 行现有覆盖项；不代表生产远程配置或远程仓库最新提交。使用其他源码版本前须核对来源哈希，必要时重新提取并同步重建表格。

## 文件分工

| 文件 | 使用方式 |
|---|---|
| `SKILL.md` | Agent 的入口，描述固定范围、源码复用、阶段检查及交付 |
| `assets/PRD模板.md`、`项目确认单.md` | Agent 为本款填写，使用者确认差异 |
| `assets/数值与主题模板.xlsx` | 六个数值页仅手改黄色 L 列；空白继承，合法 0 为显式覆盖 |
| `assets/baseline.snapshot.json` | 数值基准，由工具采样，避免手动改写 |
| `assets/theme-pack.template.json`、`素材替换清单.csv` | 主题、语言和资源映射；按实际等级、状态、入口补全 |
| `assets/variant-manifest.template.json`、`批次开发清单.csv` | 记录源码、主题、数值、应用身份和批次进度 |
| `assets/验收与防复发清单.md` | 每款记录 14 类 54 项检查，初始全部未测 |
| `references/` | 源码复用、数值流程、主题及问题防复发规范 |
| `scripts/` | 生成策划目录、采样数值、重建工作簿及导出本地候选 |

## 本地工具

在本仓库目录执行，普通模板生成与数值导出使用 Python 3 标准库，无须安装第三方 Python 包。

生成一套新策划文件；输出目录必须尚不存在：

```sh
python scripts/init_variant.py --variant-id hospital-brawl --out ../hospital-brawl-planning
```

此命令会复制 PRD、数值表、资源与批次模板及防复发清单，只创建策划目录，不克隆 Unity 工程。

导出填写后的表格，路径按实际情况调整：

```sh
python scripts/export_balance.py ../hospital-brawl-planning/数值与主题模板.xlsx --baseline ../hospital-brawl-planning/baseline.snapshot.json --revision 101 --out ../hospital-brawl-planning/candidate/battle_balance_json.json --project /path/to/GroceryBrawlUnityProject
```

导出产生本地候选和差异报告，不会直接修改 Unity 或发布线上参数。接入前仍需母版解析器、完整 Catalog 及运行验证。详细语义见[数值工作流](references/数值工作流.md)。重建 XLSX 的 `build_workbook.mjs` 依赖 Codex 提供的 `@oai/artifact-tool`，具体环境准备见该文档；日常改表与 Python 导出不依赖 Node。

## 防复发与能力边界

技能从项目复盘提炼了 14 类 54 项检查，覆盖语言、布局、身份登录、存档同步、屏幕能力、导航暂停、AI 节奏、技能特效、等级外观、性能启动、激励广告、远程配置、构建分发和证据交付。

每款先验证完整两局，再按真实页面与资源建立覆盖清单。检查项需记录版本、环境、结果和证据；历史修复不自动算作当前版本通过。详见[防复发规范](references/问题防复发规范.md)。

目前已提供 skill、PRD、可编辑工作簿、主题/批次模板、54 项检查清单和离线数值导出工具。完整 Unity ThemePack 加载器、批量构建和自动发布流水线属于后续按需要实施的内容；54 项清单不是已完成的自动检测器。Google Play 为固定交付目标，实际上传和发布按具体任务授权执行。
