---
slug: ct-datacheck
displayName: Clinical Trial Data QC / 临床试验数据质控专家
name: ct-datacheck
cn_name: 临床试验数据质控专家
version: 0.5.0
required_commands: [python]
summary: 在本地读取申办方保密数据集（SDTM/ADaM/raw），执行编辑检查、一致性/合理性核查与 CDISC 合规校验，产出带规则编号的 issue 清单与 QC 报告；另设 CRA 面向监查支持模式（SDV 清单/SDR 九环节/SAE 24h 时效/LPLV）。数据零出域。
license: MIT
description: "Runs configurable edit/consistency/plausibility and CDISC compliance checks (missing/range/uniqueness/logic/date/CT, rule IDs DC.001–DC.007) on local sponsor confidential datasets (SDTM/ADaM/raw), producing a rule-ID-tagged issue list and QC report; plus a CRA-facing monitoring support mode (SDV checklist / SDR nine-stage review / SAE 24h timeliness / LPLV). Defaults to a deterministic, zero-dependency, tested Python engine, with an optional sdtmchecks R engine. Data never leaves the machine. / 在本地读取申办方保密数据集（SDTM/ADaM/raw），执行可配置检查规则（缺失值/范围/唯一性/逻辑/日期/CDISC 受控术语，规则编号 DC.001–DC.007），产出带规则编号与严重级的 issue 清单与 QC 报告；另设 CRA 面向监查支持模式（SDV 核查清单 / SDR 九环节评审 / SAE 24h 报告时效 / 末例末次访视 LPLV）。默认确定性 Python 引擎，零依赖、可复现、含回归测试；可选 sdtmchecks R 引擎。数据零出域。"
triggers:
  - "数据质控"
  - "数据核查"
  - "临床试验 质控"
  - "edit check"
  - "SDTM 校验"
  - "ADaM 校验"
  - "CDISC 合规校验"
  - "QC 报告"
  - "clinical trial data check"
metadata:
  openclaw: { emoji: "🔍" }
  authors: ["medstatstar", "phoe-zip"]
  license: "MIT"
  tags: [clinical-trial, data-quality, edit-check, CDISC, QC, local-only, confidential]
  homepage: "https://github.com/medstatstar/ct-datacheck"
permissions:
  scope: "user-space-only"
  network: "none"
  network_note: "C 档涉密技能：默认零联网。规则库（内置通用规则 + CG-ID/CORE-ID 风格编号）随技能内置/离线更新，不向任何外部服务发送数据。安装 R 包须经用户显式 --install 且只在本地 CRAN 镜像进行。"
  filesystem: "reads user-provided datasets (SDTM/ADaM/raw) and optional custom rule config from the current working directory; writes issue list (.csv) and QC report to a user-specified output directory; otherwise read-only"
  data: "local-only — confidential subject-level data is processed entirely on the local machine and never transmitted"

---

# Clinical Trial Data QC

> **🛡️ C 档红线**：本技能处理**受试者级保密数据**，全程本地、数据不出域；默认 `network: none`。
>
> **✅ 真实实现（v0.3.0）**：默认用**确定性 Python 核查引擎**（`scripts/datacheck_build.py`，零依赖、可复现、含回归测试 `tests/test_datacheck.py`），执行可配置检查规则（DC.001–DC.009 单域 + DC.101–DC.110 跨域），每条 issue 带规则编号 + 严重级 + 定位。DC.008（零方差）与 DC.009（完全重复）为新增规则，统一覆盖原 ct-statrev DI001/DI002 的检查职责。

## Language

- **English guide** → [README.md](https://github.com/medstatstar/ct-datacheck/blob/main/README.md) · **中文指南** → [README_zh-CN.md](https://github.com/medstatstar/ct-datacheck/blob/main/README_zh-CN.md)
- Bilingual auto-switch: the answer language follows the user's question language (English question → English answer, Chinese question → Chinese answer).

## 1. 定位与档位

- **生命周期阶段**：⑤ 数据管理·质控（与 `ct-sdtm` / `ct-adam` 同阶段，但职责是「核查」而非「转换」）。
- **档位**：**C** —— 输入含受试者级保密数据，全程本地，绝不外发。
- **边界**：`ct-datacheck` 是**守门员**——在 `ct-sdtm` / `ct-adam` 产出后、`ct-analysis` 之前跑；**不做任何数据转换**，只「查问题 + 出报告」。

## 2. 安全模型（C 档，最高优先级）

| 行为 | 说明 |
|---|---|
| 本地处理 | 数据集 / 规则 / 产物均在用户工作目录与本地 Python 环境内；不读用户私人文件除非显式授权 |
| 零联网 | 默认 `network: none`；规则库本地内置，不在线取规则 |
| 输入校验 | 所有文件路径经白名单正则校验，杜绝注入 / RCE |
| 输出脱敏 | QC 报告默认脱敏（隐藏受试者直接标识符，仅留 USUBJID 伪名）；R 输出经 `sanitize_output()` 去除本地绝对路径 |
| R 包安装 | 默认仅打印 `install.packages()` 命令；显式 `--install` 才在本地 CRAN 镜像下载 |

## 3. 原子任务单元

详见 `references/units.md`（6 个单元：U1 导入数据集 → U2 编辑检查 → U3 CDISC 合规校验 → U4 合理性核查 → U5 生成 QC 报告 → U6 双编程 reconciliation）。每个单元登记输入/输出/依赖/AI 自治度/组合接口，供 agent 按需串联。

### 3.1 方法论参考（v0.4.0 新增，v0.4.1 原文深读升级）

- `references/cave_onc_contradiction_rules.md` — 跨域矛盾检测规则蓝本（CAVE-Onc 原文深读版：两层架构 111 SHACL shapes + 20 原型 A01–A20 / 9 约束模式、CORE/P21 跨域 0/10 与 Jaccard=0.004 互补性、subject-specific 检出判据、错误注入 + 对抗鲁棒性验证协议、4 个 protocol-dependent 原型配置化（A04/A07/A12/A20）、多模型交叉验证暴露术语歧义、Merkle 审计链指针；含 DC.008+ 扩展候选映射）。
- `references/quality_issue_classification_pipeline.md` — 质控问题文本智能分类管线（法规→多级指标框架→LLM扩增→人工审核四步数据工程；encode-only 微调在紧耦合专业文本上更优的经验证据；空类别 LLM 补样与 Shap 可信度门槛）。

### 3.2 AI 自动化 edit-check 模板参考（Beaconcure Verify 借鉴 · 2026-10-12 情报落地）
依据 Beaconcure Verify（智药邦 2023；被 Pfizer/Phastar 等 Top 药企/CRO 采用）的 AI 驱动 TLF 验证自动化，沉淀可复用 **edit-check 模板库**参考，目标替代双人独立编程（double programming）手动验证：
- **四类 AI 检查**：① Format Checks（标题/脚注/格式/结构）② Reference Checks（对照 mock shell 与 LoT/ToC）③ Within-Table Checks（表内算术与层级）④ Cross-Table Checks（跨表一致性）。
- **ADaM 一致性**：把统计输出自动验证对照 ADaM 数据集，并反向工程抽取结果元数据链接到对应 ADaM 列/值，实现 Table vs ADaM 校验（呼应 DC.101–DC.110 跨域家族）。
- **独立 AI 复核 + HITL**：生成一份「独立 AI 产出的 TLF」与人工结果对照找差异；用 Metadata Curator 做 human-in-the-loop 校验，沉淀可追溯结构化元数据（呼应 ct-base `references/ai_asset_metadata.md`）。
- **治理**：全量操作写入不可变审计日志，支持 inspection-ready 与跨研究仪表盘（可并入本技能 `audit_trail` 思路）。
- **映射建议**：Format/Reference 类可挂在域级自检（`domain_checks.py`）；Within/Cross-Table 类可由 DC.101–DC.110 跨域规则扩展承载；ADaM 一致性校验可作为 **DC.111+ 候选**（待立项）。

## 4. 技术栈

- **默认引擎（Python，零依赖）**：`scripts/datacheck_build.py` 实现 9 条单域规则（DC.001–DC.009）+ 10 条跨域规则（DC.101–DC.110）；每条 issue 带规则编号 + 严重级（Error/Warning）+ 定位（subject/domain/variable）。确定性、可复现、可测。
  - DC.001 缺失值 / DC.002 唯一性 / DC.003 范围 / DC.004 日期逻辑 / DC.005 日期格式 / DC.006 参照完整性 / DC.007 受控术语 / **DC.008 零方差 / DC.009 完全重复**
  - 跨域（v0.3.0）：死亡标志一致性（DC.101）· 死亡日期一致性（DC.102）· AE 起止日期一致性（DC.103）· 死亡后记录（DC.104）· EX 剂量（DC.105）· EX 给药与处置一致性（DC.106）· DS 中断与 AE 一致性（DC.107）· DS 处置记录一致性（DC.108）· DM 参考日期与 EX 暴露一致性（DC.109）· SAE 标志一致性（DC.110）
- **可选引擎（R/sdtmchecks）**：`scripts/templates/datacheck_basic.R` —— 需要 sdtmchecks 域特定校验或 xportr 数据集级检查时使用。
- **规则底座可配置**：内置通用规则 + CG-ID/CORE-ID 风格编号；可用 `--rules` JSON 覆盖 `REQUIRED_VARS` / `RANGE_SPECS` 等阈值（办方 SOP 适配）。
- **与 ct-statrev 的规则去重**：DC.001–DC.009 是原 DI001–DI007 的单一真相源；ct-statrev 的 `scan_data_integrity` 已改为消费 `ct-datacheck` 的 `qc_issues.csv`，不再重复实现这些规则。ct-statrev 仅保留 USUBJID 缺失（DI005）/重复（DI006）的跨层检查。

## 5. 使用方式（CLI）

```bash
# 默认执行：核查数据目录下 sdtm_*.csv 并写出 issue 清单
python scripts/datacheck_build.py --data data/sdtm --out out/qc

# 仅运行指定规则（逗号分隔编号）
python scripts/datacheck_build.py --data data/sdtm --out out/qc --rule-ids DC.001,DC.007

# 自定义 SOP 阈值（可选 JSON 覆盖内置配置）
python scripts/datacheck_build.py --data data/sdtm --out out/qc --rules spec/qc_rules.json

# 仅预览核查概要（各规则命中数，不写文件）
python scripts/datacheck_build.py --data data/sdtm --out out/qc --preview

# 仅打印 sdtmchecks R 引擎的 R 包安装命令
python scripts/datacheck_build.py --install

# 域级一致性自检（v0.2.1 新增）：不依赖任何规则配置，直接对域数据集做 CDISC 结构性检查
# 八大面：必填/预期变量、SEQ 唯一性、数据类型、ISO 8601、文本长度、跨域 USUBJID、受控术语
python scripts/domain_checks.py --data out/sdtm --out out/qc/domain_checks.json --md out/qc/domain_checks.md
```

输出：汇总 `qc_issues.csv`（rule_id / domain / usubjid / variable / severity / message）。
`domain_checks.py` 另出 JSON / Markdown 报告（DC001–DC008 编号，ERROR 非空即退出码 1）。

- **域级一致性自检（v0.2.1 新增，对标吸收 `validate-domain`）**：`scripts/domain_checks.py` —— 与 `datacheck_build.py`（按规则跑核查）互补，**不依赖任何规则配置**，对域数据集本身做八面结构自检（DC001 必填变量缺失 / DC002 预期变量缺失 / DC003 键值重复 / DC004 类型不符 / DC005 ISO 8601 违规 / DC006 文本超长 / DC007 跨域 USUBJID 不一致 / DC008 受控术语违规）。零依赖、离线、确定性；未提供变量元信息时退回内置最小字典并在报告中标注跳过项，**绝不猜测**。

### 5.1 自定义规则 schema 校验与文档导出（升级项 J，纯本地）

- **`--rules` schema 校验**：`--rules` JSON 除既有的配置覆盖键（`REQUIRED_VARS` / `RANGE_SPECS` / `CROSS_CFG`）外，可新增 `"rules"` 数组承载 CORE 风格自定义规则对象。加载时会先按 `references/rule_schema.json`（JSON Schema draft-07）逐条校验；字段/类型错误会打印清晰错误并以**退出码 2** 终止（向后兼容：无 `"rules"` 键的纯配置覆盖用法不受影响）。
- **单条规则对象字段**（依据 `references/core_rules_cache.json` 真实结构）：`core_id`(string) · `check_type`(string) · `severity`(enum: `Error`/`Warning`) · `standard`(string) · `version`(string) · `substandard`(string) · `rule`(string，描述/条件)。
- **独立校验工具**：`python scripts/validate_rules.py --rules spec.json` —— 合法通过（退出 0），非法报错（退出 1），不依赖主流程。
- **`--list-rules` Markdown 文档**：`python scripts/datacheck_build.py --list-rules` 以 Markdown 输出全部内置规则（含每条 `id` / `name` / `type` / `severity` / `description`）；亦可 `python scripts/list_rules.py --rules spec.json --out <DIR>` 把含用户自定义规则的文档写出到 `<DIR>/rules_doc.md`。

### 5.2 监查支持模式（`--monitor-mode` · CRA 面向 · v0.5.0）

CRA（临床监查员）与 DM 看同一份受试者级数据，但产出物不同：DM 要 issue 清单，CRA 要**可执行的核查队列**。`--monitor-mode` 把数据集转成监查视角产物（`scripts/monitor_build.py`，只读数据集、零联网、确定性）：

```bash
python scripts/datacheck_build.py --data data/sdtm --monitor-mode --out out/monitor
python scripts/datacheck_build.py --data data/sdtm --monitor-mode \
    --sae-log sae_report_log.csv --as-of 2026-10-17 --out out/monitor
```

| 检查面 | 内容 | 确定性说明 |
|---|---|---|
| **MN.001** SAE 24h 报告时效 | SAE 起病→申办方报告 >24h 记 Error（ICH-GCP E6(R2) 4.11 通行 SOP） | 需 `--sae-log`（USUBJID/AESTDTC/RPTDTC）；缺日志或 RPTDTC 显式记 Warning「无法核查」，**不脑补** |
| **MN.002** SAE 起病日期缺失 | SAE 记录缺 AESTDTC → Error（时效无从谈起） | 纯字段存在性 |
| **MN.003** LPLV | 末例末次访视 = 各受试者末次研究日期最大值（DM.RFENDTC 优先，回退 EX/AE/LB/VS/DS 记录日期）+ 收口状态（ACTIVE ≤90 天 / LIKELY_CLOSED >90 天） | 部分日期（YYYY/YYYY-MM）参与比较并标注精度；`--as-of` 固定参考日期保证可复现 |
| **MN.004** SDV 关键字段 | AE/LB/VS/EX 关键字段（如 AESER/AESTDTC、LBORRES/LBDTC、EXDOSE/EXSTDTC）缺失 → 核查队列 `sdv_checklist.csv` | 字段清单写死在 `SDV_CRITICAL_VARS`，可按申办方 SOP 改 |
| **MN.005** SDR 九环节 | 源数据评审九环节报告骨架，数据可推导项（受试者数/AE 数/SAE 数/LPLV/SDV 待核数）自动填充，人核项标 `manual` | 报告定位待核项，**不替代 CRA 的源数据核查本身** |

产出：`monitor_issues.csv`（全量 MN issue）、`sdv_checklist.csv`（SDV 核查队列）、`monitor_report.json`、`monitor_report.md`（含九环节）。有 Error 时退出码 1。

**边界（与 DM 质控的分工）**：`--monitor-mode` 只读数据集、只定位待核项，不做任何数据修改；编辑检查/跨域一致性仍走默认 DC 规则流。受众隔离靠子命令，不稀释 DM 定位。

## 6. 测试与验证（§17.2 / §17.3）

- `tests/test_datacheck.py`：消费自带合成数据集 fixture（零真实 PII，符合 ct-base §17.5），逐条验证 DC.001–DC.007 在植入缺陷的数据上均能命中、且干净数据集零 issue。
- `tests/test_monitor.py`（v0.5.0 新增）：MN.001–MN.005 回归——SAE 时效（窗口内/超时/缺日志/缺 RPTDTC）、LPLV 计算与收口判定、SDV 关键字段、SDR 九环节完整性、CLI 端到端（含退出码语义）。
- 运行：`C:\Tools\anaconda3\python.exe tests/test_datacheck.py` 与 `C:\Tools\anaconda3\python.exe tests/test_monitor.py`
- 也可消费 `ct-synthdata` 生成的合成 SDTM 作回归基线。

## 7. 上下游与协作

- **上游**：`ct-sdtm` / `ct-adam`（产出待核查数据集）。
- **下游**：`ct-analysis` / `ct-tlf`（洁净数据入口）。
- 与 `ct-submission` 关系：递交前合规校验可复用本技能规则集。

## 8. 溯源与合规（ct- 全库硬规则）

- 输出的每条核查断言须可溯源到 `references/` 章节或官方规则（如 SDTMIG v3.4、CORE/P21 规则 ID）。
- 无法溯源的断言须显式标记 `⚠️ 官方核实` 并提示用户对照官方原文核实，不得当作确定结论。
- 涉及「现行版本 / 状态」的时效事项，仍须走官方核实。

## 9. 相关技能（ct- 库，agent 直接串联，无中央编排层）

- **同档相邻**：`ct-sdtm`（标准化）、`ct-adam`（ADaM）、`ct-analysis`、`ct-tlf`、`ct-csr`、`ct-submission`。
- **上游**：`ct-sdtm` / `ct-adam`。
- **权威映射 / 分级**：`ct-base/BASE.md` §1.5 / §9。

## 10. P0 升级状态

- **v0.1.1（脚手架）**：`build_r()` 生成含 `# TODO` 占位的 R，真实核查甩给用户。
- **v0.2.0（真实实现）**：默认 Python 确定性核查引擎（7 条 DC 规则）+ 回归测试；R/sdtmchecks 作为可选增强。
- **v0.3.0（跨域规则落地，CHANGELOG 于 2026-10-08 补录）**：引擎从 7 条单域规则扩展至 DC.008/DC.009（零方差/完全重复，统一覆盖 ct-statrev DI001/DI002）+ DC.101–DC.110 跨域规则族；正文 §4 已先行反映，frontmatter/CHANGELOG 补同步。
- **v0.4.0（方法论扩展蓝本）**：新增 §3.1 两份参考——跨域矛盾检测规则蓝本（CAVE-Onc，DC.008+ 候选映射）与质控问题分类管线（中国医药导刊 2026;28(6)）；均为增量兼容参考文档，不改引擎行为。
- **v0.5.0（监查支持模式，2026-10-17）**：新增 `scripts/monitor_build.py` + `--monitor-mode` 子命令——CRA 面向的 SDV 清单 / SDR 九环节 / SAE 24h 时效 / LPLV（MN.001–MN.005）；只读数据集、零联网、确定性；`tests/test_monitor.py` 17 用例全绿，主套件 93 用例回归通过。动机：SkillHub 竞品扫描发现 CRA 监查执行层被外部技能占据，而 ct-* 链条缺运营执行层；决策为并入本技能而非新建（SDV/SDR 与数据核查同层、同档安全模型）。
- 后续待补：更多域（CM/DS/SV）的必备变量与 CT 项扩展（当前内置覆盖 DM/AE/LB/VS/EX）；DC.008+ 跨域时序/暴露一致性规则（见 §3.1 蓝本）。

**版本**：v0.4.2 ｜ **更新**：2026-10-12 ｜ **License**：MIT ｜ **档位**：C（本地·不出域）

---

## AI 生成治理（ct-base §22）

> 本技能受 `ct-base/BASE.md §22`（AI 生成资产治理，2026-10-18 新增）约束。来源依据：`ct-base/references/cdisc2026_ai_challenge.md`。本技能是 §22.3（三层 QC + LINEAGE + 可复现）的核心承载。

| §22 义务 | 适用项 | 本技能状态 |
|---|---|---|
| §22.3 三层 QC + LINEAGE + 可复现 | T1 形态 / T2 合规 / T3 跨域 | 🟢 已对齐思路——单域规则（DC.001–DC.009）+ 跨域规则族（DC.101–DC.110）对应 T2/T3；形态检查（行数/SEQ 唯一/表头）对应 T1；确定性引擎保证可复现 |
| §22.3 LINEAGE 追溯 | cell 级溯源 | 🟡 部分——`ai_asset_metadata.md` 呼应可追溯结构化元数据；DC 规则输出须补"每条 finding → 规则编号 + 标准出处"LINEAGE（对标 `lineage.json`） |
| §22.3 诚实分类 | data_bug / gap / harness | 🟡 规划——失败项须按"真 bug / 推导未实现 / 校验假阳性"三类标注，禁止把假阳性包装成合规通过 |
| §22.1 HITL 闸门 | 独立 AI 复核 + 人工 | 🟢 已部分——§4 已有独立 AI 复核 + Metadata Curator human-in-the-loop |
| §22.5 ALCOA+ 审计 | basis + processDefinitionVersion | 🟡 部分——`ai_asset_metadata.md` 已呼应；须补 `basis` 字段 |

**红线**：QC 失败项不得静默；确定性校验（同输入同输出）是底线（§22.7）。
