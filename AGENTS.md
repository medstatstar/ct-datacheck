# AGENTS.md — ct-datacheck v0.1.0（C 档 · 本地 · 不出域）

> 本技能为 **C 档涉密技能**，按 ct-base/BASE.md §4 例外：**正文纯中文、不发布、不做双语 README**（仅中文 README_zh-CN.md）。对外发布技能的 AGENTS.md 英文正文规则在此不适用。

## 技能概述 / Overview

`ct-datacheck`：在本地读取申办方保密数据集（SDTM/ADaM/raw），执行编辑检查、一致性/合理性核查与 CDISC 合规校验，产出 issue 清单与 QC 报告。全程本地处理，数据零出域。 / `ct-datacheck`: runs edit checks and CDISC compliance validation on sponsor confidential datasets locally; data never leaves the machine.

---

## 核心规则 / Core Rules（继承 ct-base 全库通用 + C 档强化）

### 1. 档位与安全红线 / Tier & Security
- **C 档**：处理受试者级保密数据，**默认 `network: none`**，绝不把保密输入发往任何外部服务（云端 LLM / SaaS / 第三方 API）。
- 规则库（CORE / P21 社区子集）随技能内置 / 离线更新，不在线取规则。
- 默认 SAFE PREVIEW（dry-run）：生成 R 代码仅展示、不执行，除非显式 `--yes` / `-y`。

### 2. 代码执行 / Code Execution
- 复用 `scripts/r_libs.py` 的 `run_r(code, confirmed=False)`：OFF by default，opt-in 执行。
- 所有文件路径经 `r_libs._SAFE_PATH_RE` 白名单校验，杜绝注入 / RCE。
- 输出经 `sanitize_output()` 去除本地绝对路径、截断超长。

### 3. 环境检测 / Environment
- R ≥ 4.1.0（经 `find_rscript()` 检测，PATH 或 `RSCRIPT_PATH`）；Python 经 Anaconda。
- 核心 R 包：`sdtmchecks` / `xportr` / `haven`（默认仅打印安装命令，显式 `--install` 才装）。

### 4. 复用底座 / Reuse from base
- 共享件已 vendored 到本技能 `scripts/`（r_libs.py、i18n.py）与 `references/`（language_policy.md、report_template.md），自包含运行，无需 ct-base。
- 权威规范见 `ct-base/BASE.md` §1.5 / §9 / §10。

### 5. 原子任务单元 / Units
- 见 `references/units.md`（U1–U6）。agent 串联时按「上游 ct-sdtm/ct-adam → 本技能 → ct-analysis/ct-tlf」顺序。

### 6. 版本基线 / Version Baseline
- 合规校验锁 **SDTMIG v3.4**（FDA 2025-03-15 强制）+ **Define-XML v2.1**（推荐）。勿沿用 v3.2。

---

### 7. 交互与 Triage 合规 / Interaction & Triage Compliance
- 本技能为**显式调用型数据处理技能**：由 ct-advisor 路由，或用户直接点名能力 + 具体子意图（如「映射此 SDTM」「跑这份 TLF」）调用。按 ct-base §5.2，显式调用即 Simple/Complex 明确态，**不需澄清菜单**；遵循 AGENTS.md §6（菜单非互斥基线，本技能无交互式菜单）。 / This skill is an explicit-invocation data-processing skill: invoked via ct-advisor routing or by the user naming a capability + specific sub-intent. Per ct-base §5.2, explicit invocation is already a Simple/Complex explicit state - no clarification menu needed; follows AGENTS.md §6 (non-exclusive menu baseline; this skill has no interactive menu).
- 若未来增加对话式澄清菜单 / 交互式 CLI，须先 triage（§5.2）：Simple 直接给结果、Vague 走 grill-me 逐分支追问，不替用户拍板。 / If a conversational clarification menu / interactive CLI is added later, triage first (§5.2): Simple -> direct result, Vague -> grill-me branch-by-branch probing; never decide for the user.

## 依赖 / Dependencies

### R（核心）
```
sdtmchecks, xportr, haven
```

### Python（调度 + 可选规则引擎）
```
标准库即可（scripts/datacheck_build.py 仅用 argparse + r_libs）
可选：cdisc-rules-engine (CORE)
```
