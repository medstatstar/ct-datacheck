# Clinical Trial Data Quality Control Expert (ct-datacheck)

[🇨🇳 中文](./README_zh-CN.md) | [🇺🇸 English (Current)](#)

> **Tier: C (confidential input required · local processing · no egress)** | Lifecycle stage: ⑤ Data Management · Quality Control

Reads the sponsor's confidential datasets (SDTM / ADaM / raw) **locally**, runs edit checks, consistency / plausibility checks, and CDISC compliance validation, and produces an issue list and a QC report. **Everything is processed locally; no data ever leaves the boundary.**

<div align="center">
  <img src="assets/icon.svg" width="240" height="240" alt="ct-datacheck logo"/>
</div>

## Core Capabilities

| Unit | Description |
|---|---|
| Import datasets | SDTM/ADaM/sas7bdat/xpt/csv read in locally |
| Edit checks | Cross-domain logic rules (DM-AE-EX consistency, date sequence, controlled-terminology value ranges) |
| CDISC compliance validation | CORE / P21 community rule subset, violations reported by severity |
| Plausibility checks | Missing / abnormal value / outlier detection |
| Generate QC report | Issue list (by domain/severity) + de-identified report |
| Dual-programming reconciliation | Difference comparison table (optional) |

## Tech Stack

- **R**: `sdtmchecks` (SDTM domain validation), `xportr` (dataset-level checks), `haven` (I/O).
- **Python (optional)**: `cdisc-rules-engine` (CORE, consistency rule engine).
- **Reports**: local Markdown / Excel issue list (xlsxwriter).

## Quick Start

```bash
# Safe preview (generates the R code only)
python scripts/datacheck_build.py --data data/sdtm --out out/qc

# Execute
python scripts/datacheck_build.py --data data/sdtm --out out/qc --yes
```

## Security Model

- `network: none` by default; confidential data stays local throughout and is never transmitted.
- SAFE PREVIEW by default (preview does not execute); `--yes` executes explicitly.
- QC reports are de-identified by default (only pseudonymized `USUBJID` retained); input-path allowlist validation + output de-identification.

---

## Confidentiality Notice

> The CT series consists of 20+ specialized domain skills, organized into **two tiers — A, B** — by "whether the input contains confidential information" (network / egress / publish are independent orthogonal attributes; see ct-base §11), providing full coverage of the entire new-drug clinical trial (Clinical Trial) lifecycle.
>
> - **Tier A (non-confidential input)**: run fully locally using only ordinary data; Tier A may need external public retrieval but involves no confidential information. These skills are published openly on GitHub.
> - **Tier B (confidential input)**: accept strictly confidential clinical-trial data / protocols / CRFs from pharma sponsors (e.g., ct-analysis, ct-sdtm, ct-protocol, ct-eligibility); Tier B is processed locally and never leaves the boundary (egress=none), or additionally requires policy approval (egress=approval-req, e.g. ct-eligibility). Tier B packages contain zero confidential data but are NOT publicly published (stays fully local) — confidential input never ships with the package or leaves the machine. For custom / on-prem deployment, contact the author.
>
> 📧 Contact: medstatstar@gmail.com (Wintone Zhang / 张文彤)
---

For feature requests, bug reports, or other feedback, please contact the author directly at medstatstar@gmail.com (Wintone Zhang / 张文彤).
