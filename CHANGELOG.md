# CHANGELOG · ct-datacheck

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
