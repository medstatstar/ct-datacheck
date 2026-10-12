# CHANGELOG · ct-datacheck

## 0.4.2 (2026-10-12) · AI 自动化 edit-check 模板参考（Beaconcure Verify 借鉴）

> 依据 2026-10-12 公众号情报周报（D 组）对 Beaconcure Verify 的深读，新增可复用 edit-check 模板库参考。纯参考文档变更，引擎代码零改动，DC.001–DC.110 行为不变。

- **§3.2 AI 自动化 edit-check 模板参考**：四类 AI 检查（Format / Reference / Within-Table / Cross-Table）+ ADaM 一致性校验（Table vs ADaM 反向工程抽取结果元数据）+ 独立 AI 复核 + HITL 元数据校验 + 不可变审计日志（inspection-ready）。
- **映射建议**：Format/Reference 挂 `domain_checks.py`；Within/Cross-Table 由 DC.101–DC.110 扩展；ADaM 一致性作为 **DC.111+ 候选**（待立项）。
- 呼应 ct-base `references/ai_asset_metadata.md` 的 AI 资产元数据治理。
- frontmatter 版本 0.4.1 → 0.4.2（正文底版本行 v0.4.0 → v0.4.2，修正既有版本失真）。

## 0.4.1 (2026-10-08) · CAVE-Onc 一手原文深读升级（/ct-update 文献驱动落地）

- `references/cave_onc_contradiction_rules.md` 重写升级：情报源从公众号二手解读升级为 PLOS ONE 原文（peer-reviewed），补全——两层架构全貌（111 SHACL shapes = 85 CORE 移植 + 8 RECIST + 18 原型专属；L2 概率层被主动砍掉的决策证据）、20 原型 A01–A20 / 9 约束模式结构、CORE 8/20 / P21 6/20 / 跨域 0/10 与 Jaccard=0.004 互补性、subject-specific 检出判据、错误注入 + 对抗鲁棒性（删行 10–50% 不增误报）验证协议、4 个 protocol-dependent 原型（A04/A07/A12/A20）按协议配置化的落地形态（规则级 config + QC 报告标注）、多模型交叉验证（≥2 模型全一致才自动采纳、分歧转人工、「可辩护歧义」文档化）、Merkle 哈希链审计存储指针（归 ct-submission）。
- 纯参考文档变更，引擎代码零改动，DC.001–DC.110 行为不变。

## 0.4.0 (2026-10-08) · 方法论扩展蓝本（公众号情报周报落地）

- 新增 `references/cave_onc_contradiction_rules.md`：跨域矛盾检测规则蓝本（CAVE-Onc, PLOS ONE 2026, doi:10.1371/journal.pone.0350376）——「20 类检出 = 19 确定性规则 + 1 Agent 类」架构结论、DC.008+ 扩展候选映射（跨域时序/剂量-暴露/AE-LB 联动/结局-状态矛盾）、错误注入-检出回归测试模式（含 held-out 留出集）。
- 新增 `references/quality_issue_classification_pipeline.md`：质控问题文本智能分类管线（中国医药导刊 2026;28(6):767-774）——四步数据工程（法规→多级指标框架→LLM扩增→人工审核）、encode-only 微调选型证据（Bert 一级 90.3%/二级 81.2%）、空类别 LLM 补样与 Shap 可信度门槛、三类失败模式规避清单。
- SKILL.md 新增 §3.1 方法论参考小节 + §10 升级状态同步；纯增量参考文档，引擎代码零改动。
- 同步修正版本失真：frontmatter 0.2.0 → 0.4.0（正文 §4 已实现 v0.3.0 但 frontmatter/CHANGELOG 从未同步，见下）。
- **回归修复（既有缺陷，基线快照自带 6 个失败）**：测试断言追平引擎 v0.4.0 现状——注册表 7/17 → 21 单域 + 10 跨域 + CORE = 32；`test_rule_sets_partition` 纳入 core 子集；`test_all_issues_have_severity_and_rule_id` 允许 `CORE-` 前缀；fixture 补 `DOMAIN` 列（CORE-001 门控）、补 DS 必备变量（DSSEQ/DSDTC）、打破常数列（AESEQ/EXSEQ/EXDOSE/LBSEQ/LB/VS 变化）触发 DC.008 零方差门控。
- **引擎 CT 白名单扩展**：DS DSDECOD 白名单（DC.007 `CT_CHECKS_EXTENDED` 与 DC.015 两处）新增 `SCREEN FAILURE`（CDISC SDTM CT DSDECOD 收录项，筛败 disposition 常见标准术语），消除合规样例误报。
- 测试：93/93 全通过（原 87 通过 + 6 失败 → 修复后 93/93）。

## 0.3.0 (2026-10-08 补录) · 跨域规则族落地（正文先行，文档未同步的补录）

- 引擎扩展：新增 DC.008（零方差列）/ DC.009（完全重复记录），统一覆盖原 ct-statrev DI001/DI002 职责；新增 DC.101–DC.110 跨域规则族（死亡标志/死亡日期/AE 起止/死亡后记录/EX 剂量/给药与处置/DS 中断与 AE/DS 处置/DM 参考日期与 EX 暴露/SAE 标志一致性）。
- 本次补录仅将 SKILL.md 正文 §4 已反映的实现登记入册；具体落地日期无记录，以补录日期为准。

## 0.2.0 (2026-08-08) · P0 真实实现：确定性 Python 核查引擎 + 回归测试
- `scripts/datacheck_build.py` 重写：从「含 # TODO 占位的 R 生成」升级为**确定性 Python 核查引擎**（零依赖、可复现、可测）。
- 实现 7 条可配置检查规则（§17.3 CG-ID/CORE-ID 风格编号）：
  - DC.001 缺失值检查（必备变量缺失）
  - DC.002 唯一性检查（USUBJID 主键 / (USUBJID,SEQ) 唯一）
  - DC.003 范围检查（数值超出合理区间，如 AGE∈[0,120]）
  - DC.004 逻辑一致性（同记录结束日期 ≥ 开始日期）
  - DC.005 日期格式/逻辑检查（ISO 部分日期 YYYY/YYYY-MM/YYYY-MM-DD）
  - DC.006 参照完整性（AE/LB/VS/EX 受试者须存在于 DM）
  - DC.007 CDISC 受控术语校验（SEX/AESEV/AESER/RACE/ETHNIC/LBNRIND/标志位）
- 每条 issue 带 rule_id + domain + usubjid + variable + severity(Error/Warning) + message。
- 支持 `--rules` JSON 覆盖内置阈值（REQUIRED_VARS / RANGE_SPECS / DATE_* / CT_CHECKS），适配申办方 SOP。
- 新增 `tests/test_datacheck.py`（23 用例，合成 fixture，零真实 PII）：逐规则命中验证 + 干净数据零 issue + 规则过滤 + 端到端。
- `scripts/templates/datacheck_basic.R` 去 TODO：写真实 sdtmchecks + xportr 工作流示意，标注函数签名待按装包版本核实（⚠️ 官方核实）。
- `required_commands` 收敛为 `[python]`（默认引擎 Python；R 经 `--install` 可选）。
- 同步 BASE.md §17.7 P0 验收标准（① 无 TODO ② 含 tests ③ 对照 §17.3）。

## 0.1.1 (2026-08-03) · 命名统一：中英文显示名对齐 ct 家族规范（英文统一 `Clinical Trial` 前缀，中文统一「临床试验」前缀；ct-advisor 定为「临床试验总顾问 / Clinical Trial Chief Advisor」）

## [0.1.0] — 2026-08-02

- 初始脚手架落地（C 档·本地·不出域）。
- SKILL.md：frontmatter 双语 + 正文中文（C/D 档不发布，按 ct-base/BASE.md §4 豁免双语正文）。
- 原子任务单元 6 个（U1–U6），登记于 `references/units.md`。
- 技术栈锁定 `sdtmchecks` + `xportr` + `haven`（R 侧）+ `cdisc-rules-engine`（CORE，Python 可选）；规则库本地内置。
- 安全模型：默认 `network: none`、QC 报告脱敏、SAFE PREVIEW 默认、r_libs 输入校验 + 输出脱敏。
- 交付脚本：`scripts/datacheck_build.py`（Python 调度入口）+ `scripts/templates/datacheck_basic.R`（R 模板）。
- 复制 ct-base 共享件：r_libs.py / i18n.py / language_policy.md / report_template.md。
- C 档橙档 icon（#F08C00 / 描边 #FBE0B8）。
- 同步 BASE.md §1 / §1.5 / §9（规划中 → 已落地）。

## [Unreleased] 模板 API 回填（R 包联调验证）
- scripts/templates/ct-datacheck_basic.R：将联调 harness（8/8 PASS）验证过的真实 pharmaverse API 回填，修正静态模板中与真实包不一致的写法（如 admiral::vars→rlang::exprs、officer 写出用 print 泛型、datasetjson 两步构造、mmrm::fit_mmrm 公式与 weights、haven::write_xpt 多域导出等）。
