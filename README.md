# Grocery Brawl 批量换皮开发 Skill

基于现有 Grocery Brawl 源码直接派生 Unity 工程，复用代码、场景、Prefab、配置和工具，批量制作同类主题游戏。

**固定继承目标人群、玩法、操作、产品系统及 Android / Google Play 方案，只修改主题、素材和数值。**

用于团队内部复用母版源码：原游戏仓库保留正常配置，新游戏复用接入代码并核对自己的应用身份。Skill可以公开下载；源码访问仍由内部仓库权限控制，下载skill不代表获得源码权限。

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
| `assets/素材授权与来源记录.md` | 记录自主查找/生成许可、7个来源入口、单项免费商用证据与接入结果 |
| `assets/应用身份与服务绑定清单.md` | 核对本款广告/包名/登录绑定、团队共享服务及隔离证据 |
| `assets/美术与成品质量验收.md` | 记录风格样板、分维度评审、实际截图/可玩录像及功能性能验收 |
| `references/` | 源码复用、数值流程、主题及问题防复发规范 |
| `scripts/` | 生成策划目录、采样数值、重建工作簿及导出本地候选 |

## 缺少素材时，由AI自主补齐

使用者可以明确追加：

```text
允许AI在指定素材库中自行查找、获取素材，并生成补齐。
优先使用我自己的Agent已有的生图能力，例如GPT生图，在我已授权的套餐额度内执行。
只采用明确免费商用、无需额外申请授权或付费的资源，不增加支出。
需要付费、额外授权或许可不明确的，只列限制和免费替代，不擅自接入交付。
```

授权后Agent在范围内持续执行，不逐张重复确认；未允许时先沿用明确标记的临时资源。既有授权从实际会话读取，模板初始未记录不要求重问。先做一组可见的新主题样板，导入原游戏验证风格、等级/动作、特效范围/时序，再扩展全量。

支持用户自己的Agent调用原生或已配置的生图/图片编辑工具；GPT生图是示例，不是必装依赖，也不强制注册下面列出的生图网站。Agent先核对实际可用能力、模型/套餐的商用条款和已允许额度；已有订阅额度可用，不自动新购订阅或产生超额费用。

当前Agent不能直接生图时，会整理包含素材槽位、等级/状态、尺寸/透明背景、风格参考、提示词及输出路径的生成任务单，交给用户自己的Agent执行。收到实际图片后再加工、导入与运行验证；提示词不计作已生成素材，单张特效图也不计作已完成的动画或粒子特效。

用户PPT第16页提供的优先入口已收录：

| 入口 | 用途 |
|---|---|
| [ParticleFX Studio](https://particlefx.studio/) | 特效制作/特效资源 |
| [VberAI 生图工具](https://studio.vberai.com/auth/login?redirect=/editor) | 图片生成 |
| [猫啃网](https://www.maoken.com/) | 字体 |
| [ColorOSSE](https://colorosse.com/zh-hans) | UI素材 |
| [LemooUI](https://www.lemooui.com/) | UI分享 |
| [Pixabay](https://pixabay.com/zh/) | 音效/音乐/图片 |
| [icon-icons](https://icon-icons.com/zh/) | 图标 |

这些是候选库或工具，不代表整站资源都免费商用。逐素材核对原作者/官方许可，生成结果同样核对实际工具/模型/套餐的输出条款，不能笼统保证所有GPT图片均免费商用。个人免费、商用需申请、付费或许可不明的内容不能自动采用；署名等免费许可条件须落实。下载免费不等于商用免费，游戏内使用也不等于允许公开分发原始素材。

每款初始化会附带《素材授权与来源记录.md》，记录实际许可、7个入口、资源来源与许可证据、生成记录、加工/导入路径及运行结果。详见[素材查找与生成规范](references/素材查找与生成.md)。

## 新游戏的广告与应用身份

复用Grocery Brawl的广告、登录、存档和构建代码，不直接沿用它的生产广告ID。新应用必须配置对应的AdMob App ID及各广告位，扫描源码、序列化配置、构建注入和最终APK/AAB有效内容；缺ID时先用核实过的官方测试配置或关闭真实请求的开发模拟。生产配置不完整时仍能做主题样局，但不能将商业化候选包标为可发布。

Firebase/后台、Unity组织和签名策略可以按团队既定方案共享，不强制每款重建后台；记录本款注册、数据与参数作用域，验证不串档、不覆盖母版。真实私钥、密码和管理员令牌只用安全引用，不放进公开skill。详见[应用身份与服务绑定规范](references/应用身份与服务绑定.md)。

## 美术与成品质量

先做放回真实游戏的风格样板，再批量扩展。检查主题统一、实际手机尺寸下的等级/敌我辨识、UI文字布局、动画命中/特效遮挡和声音反馈，保留母版与变体实际运行对比、代表场景截图及完整可玩片段到第二局。

候选成品默认美术各维度有证据达到4/5分，并满足已选母版/样板标准；团队可明确调整要求，不用平均分掩盖失败。功能、性能、存档奖励、服务身份、素材许可另行验收。占位版、样局、成品分别标记；Agent自检不等于用户认可，也不保证所有人审美一致。详见[美术与成品质量规范](references/美术与成品质量.md)。这些是执行要求和记录模板，尚非自动构建拦截器。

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
