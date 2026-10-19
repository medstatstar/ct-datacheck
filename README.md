# Clinical Trial Data QC Expert (ct-datacheck)

- **English guide** → [README.md](https://github.com/medstatstar/ct-datacheck/blob/main/README.md) · **中文指南** → [README_zh-CN.md](https://github.com/medstatstar/ct-datacheck/blob/main/README_zh-CN.md)

<div align="center">
  <img src="assets/icon.svg" width="240" height="240" alt="ct-datacheck logo"/>
</div>

> **Tier: B (confidential input · processed locally · no egress)** | Lifecycle stage: ⑤ Data management · quality control

Reads sponsor confidential datasets (SDTM / ADaM / raw) **locally** and runs configurable edit checks (single-domain DC.001–DC.009 + cross-domain DC.101–DC.110 + CORE), domain-level structural self-checks and CDISC compliance validation, producing a rule-ID-tagged issue list and QC report. Also supports a CRA-facing monitoring support mode (SDV checklist / SDR nine-stage review / SAE 24h timeliness / LPLV) and a CDE Guideline No.44 (2026) E4/E8 compliance checklist (device-sourced domain metadata presence / audit-trail periodic review). **Everything is processed locally; confidential subject-level data never leaves the boundary.**

---

## How to Use This Skill

This is a **Tier B skill**: the skill package is **not publicly released** (only this document and whitelist files are public; for custom / on-prem deployment, please contact the author). The two usage modes below are therefore **the full-featured edition vs. the shared online edition**:

1. **Conversation prompts (full-featured)**: Load this skill in WorkBuddy or another AI agent and describe your needs in natural language; the skill runs the real checks locally and reports results. All cases and capabilities described in this document are fully delivered through this mode.
2. **Shared online edition (no installation required)**: the ct-series unified web portal **https://ct.medstatstar.com** opens features progressively; ct-datacheck's online form follows the same portal — until it goes live, the local full-featured edition is the reference. On the web, uploaded data must be sent to the Coze server for processing; all users share a daily pool of free quota — please evaluate and control the risk yourself. For confidential subject-level data, prefer the local edition.

---

## Who This Is For

`ct-*` is a clinical-trial skill family covering the entire clinical-trial lifecycle. ct-datacheck is built for four groups that need to **check data quality before lock and analysis**:

- **Data-management and statistical-programming staff at pharmaceutical companies / CROs** — run edit checks, cross-domain consistency and CDISC compliance validation on SDTM / ADaM datasets before database lock;
- **CRAs and clinical monitors** — turn the same subject-level data into an executable monitoring queue: SDV checklist, LPLV, SAE reporting timeliness;
- **QA / inspectorate and regulatory roles** — an issue list with rule IDs and standard provenance, aligned with CORE / Pinnacle 21 conventions;
- **Medical students learning clinical-trial methodology** — how SDTM data-quality checks, controlled terminology and CDISC compliance rules work in practice.

---

## 1. What You Can Do — Capability Scenario Index

Grouped by usage scenario; every row includes a phrase you can **copy verbatim**.

### ① Single-domain edit checks (DC.001–DC.009)

| Capability | Description | Try saying |
|:---|:---|:---|
| Missing-value checks | Required variables missing, flagged by domain / subject | "Find records missing must-have fields" |
| Uniqueness checks | USUBJID primary key / (USUBJID, --SEQ) uniqueness | "Check for duplicate subjects or sequences" |
| Range checks | Values outside a reasonable interval | "Are there any AGE values out of range" |
| Date logic | End date not earlier than start date within a record | "Check AE end dates against start dates" |
| Date format | ISO 8601 partial dates (YYYY / YYYY-MM / YYYY-MM-DD) | "Are all dates in ISO format" |
| Referential integrity | AE / LB / VS / EX subjects must exist in DM | "Are there event records with no DM parent" |
| Controlled terminology | SEX / AESEV / AESER / RACE / flags against SDTM CT | "Check whether AESEV values conform to CT" |
| Zero-variance / full-duplicate | DC.008 zero-variance columns, DC.009 fully duplicated rows | "Find constant columns and duplicated rows" |
| CM / DS / SV domain extensions | DC.010–DC.018 required fields, dates, logic and key uniqueness per domain | "Also check the CM / DS / SV domains" |
| Outliers & clinical range | DC.019 / DC.020 IQR & z-score outliers, DC.021 clinical range | "Flag outliers too" |

### ② Cross-domain consistency (DC.101–DC.110)

| Capability | Description | Try saying |
|:---|:---|:---|
| Death-flag & death-date consistency | DM death flag vs. DS death disposition vs. date records | "Check death records across domains" |
| AE stop/start consistency | AE start/end alignment against exposure windows | "Check AE onset against dosing" |
| Records after death | Event records dated after the death date | "Any records after death" |
| EX dose & administration | Dose consistency and dosing vs. disposition alignment | "Check dosing consistency" |
| DS disposition vs. AE | Discontinuation reconciled with AE records | "Does discontinuation match the AEs" |
| SAE flag consistency | AESER vs. AE seriousness disclosures | "Check SAE flags" |

### ③ Domain-level structural self-check

| Capability | Description | Try saying |
|:---|:---|:---|
| Eight-facet structural check | Required variables, expected variables, sequence uniqueness, data types, ISO 8601, text length, cross-domain USUBJID, controlled terminology | "Run the structural self-check on these domains" |
| No rule config needed | Runs against the domain datasets themselves, independent of rule thresholds | "Check domain structure without any rule file" |
| Never guesses | Missing variable metadata falls back to a built-in minimal dictionary and skips with an explicit note | "Structure check only — don't guess" |

### ④ Custom rules & sponsor SOP adaptation

| Capability | Description | Try saying |
|:---|:---|:---|
| Threshold overrides | REQUIRED_VARS / RANGE_SPECS etc. adapted to sponsor SOP | "Use our SOP ranges" |
| CORE-style custom rules | rules array with JSON Schema validation; illegal input is refused, never silently enabled | "Add our internal edit-check rules" |
| Independent rule validator | Custom rule files validated before running | "Check my rule file first" |

### ⑤ Rule documentation & maturity

| Capability | Description | Try saying |
|:---|:---|:---|
| Rule-list export | Markdown documentation of all built-in + custom rules (id / name / type / severity / description) | "Export the full rule list" |
| Maturity view | Rule maturity distribution, for prioritising what to fix first | "Show rule maturity" |

### ⑥ Monitoring support mode (CRA-facing)

| Capability | Description | Try saying |
|:---|:---|:---|
| SAE 24h timeliness | Onset → sponsor report over 24h flagged as Error; without a report log it says so instead of guessing | "Check SAE reporting timeliness" |
| LPLV | Last-patient last-visit, with closure status and fixed as-of date for reproducibility | "Calculate last-patient last-visit" |
| SDV checklist | Critical-field queue for AE / LB / VS / EX (e.g., AESER, LBORRES, EXDOSE) | "Give me the SDV checklist" |
| SDR nine-stage report | Skeleton auto-filled from derivable data; human-review items marked manual | "Generate the SDR nine-stage report" |

### ⑦ CDE Guideline No.44 (2026) E4/E8 compliance checklist

| Capability | Description | Try saying |
|:---|:---|:---|
| Device metadata presence (E4) | Device-sourced domains (default EG / VS / LB / PC / PP) checked for metadata-bearing variables (device version / identifier / firmware / calibration); a miss is a GAP for human confirmation, never an automatic fail | "Run the CDE 44 checklist" |
| Audit-trail integrity (E8) | audit_trail.json checked for required fields and unique eventIds; missing file says UNAVAILABLE instead of passing silently | "Check our audit trail completeness" |
| Periodic review & anomaly detection (E8) | ≥2 runs compared on issue counts; a spike over 2× with an absolute increase over 5 raises a WARNING for human attribution | "Any anomalous issue trend across runs" |

### ⑧ Plausibility & dual programming

| Capability | Description | Try saying |
|:---|:---|:---|
| Plausibility score | Missing / outlier / anomaly signals summarised per dataset | "Give a plausibility summary" |
| Dual-programming reconciliation | Compare two independent outputs into a difference table | "Reconcile the two programmers' outputs" |
| Rescan after fixes | Full rescan of an existing issue list (find → scan all → fix all → validate) | "Rescan after my fixes" |

### ⑨ Coze unified backend (envelope entry + thin client)

| Capability | Description | Try saying |
|:---|:---|:---|
| Envelope engine layer | `run_envelope` dispatches five actions (run_checks / run_monitor / run_cde44_checklist / list_rules / ruleset_digest), identical to CLI verdicts and fully local | "Run the checks through the envelope interface" |
| Thin client with five states | `run()` reports coze / mock / unconfigured / blocked / error; `run_local()` falls straight back to the local engine | "Is the cloud backend available" |
| B-tier data boundary | Subject-level confidential data defaults to local; cloud is an explicit opt-in for de-identified data only, and the boundary note always rides in meta | "Send this de-identified dataset to the cloud" |

---

## 2. Case Collection (conversation prompts)

> Each case is a real capability walkthrough: what you say, what the assistant replies, and which artifacts land on disk.

### Case 1 · One-shot check of a whole SDTM directory

**You say:**
> Check the SDTM datasets under data/sdtm against all built-in rules.

**Assistant replies (sketch):**
> Read data/sdtm and found 5 domains (DM / AE / LB / VS / EX), 2,431 records total. All rule families ran: 21 single-domain + 10 cross-domain + CORE. Findings: 3 Errors (DC.001 2, DC.102 1), 7 Warnings, 2 Notices. The issue list is in `qc_issues.csv` — every row carries the rule ID, domain, subject, variable, severity and message, and errors are listed first. Key Error examples: AE-013 missing AESTDTC; DM-004's death date disagrees with the DS record. Suggestion: fix and rerun; the report regenerates.

### Case 2 · Run only the rules you name

**You say:**
> Only run DC.001 and DC.007 this time, don't run the rest.

**Assistant replies (sketch):**
> OK — limited to DC.001 (missing values) and DC.007 (controlled terminology): 1 Error (AESER="YES" not in the closed codelist, should be Y), 3 Warnings (ETHNIC not declared). Remaining rules untouched; `qc_issues.csv` only contains hits from these two rules. When you need a full run again, just say so.

### Case 3 · Adapt thresholds to your sponsor SOP

**You say:**
> Our SOP requires AGE 18–80 and HEIGHT 120–220; also AESER must never be blank. Adapt the checks.

**Assistant replies (sketch):**
> Thresholds overridden: AGE range is now 18–80, HEIGHT 120–220; AESER added to the required-variable set. Re-run results: AGE out of range 2 records (one 17-year-old, one 82-year-old — Error), HEIGHT out of range 0, AESER blank 1 record (Error). The overridden config is saved alongside the report for reproducibility, so the same input reruns identically.

### Case 4 · Cross-domain consistency deep dive

**You say:**
> Focus on cross-domain consistency: deaths, AE time windows, dosing.

**Assistant replies (sketch):**
> The 10 cross-domain rules (DC.101–DC.110) ran against DM / AE / EX / DS: 2 Errors, 1 Warning. Errors: S-007 death date (DS) later than an AE end date after death (DC.104); S-011 DM DTHFL=Y with no DS death disposition record (DC.101). Warning: one subject's EX dose is missing on two dosing days (DC.105). Each finding locates to subject + domains + variables, and points at the rule's standard provenance.

### Case 5 · Domain-level structural self-check

**You say:**
> Run the structural self-check on these domains — required variables, sequence uniqueness, date format.

**Assistant replies (sketch):**
> Eight-facet structural check complete, no rule config needed: DC003 sequence key duplicate 2 records (AE), DC005 ISO 8601 violation 5 records (VS dates like "2025/06/01"), DC007 cross-domain USUBJID inconsistency 1 record (an AE subject not in DM). Full report in `domain_checks.md`, per-facet hit counts in `domain_checks.json`. Variable metadata missing facets fall back to the built-in minimal dictionary and skip with an explicit note — nothing is guessed.

### Case 6 · Export the rule list for QA review

**You say:**
> Export all built-in rules with IDs, severity and descriptions; QA wants to review the check coverage.

**Assistant replies (sketch):**
> Rule documentation exported to `rules_doc.md`: 21 single-domain (DC.001–DC.021) + 10 cross-domain (DC.101–DC.110) + CORE subset entries, each with rule ID, name, type, default severity and a description of the condition. Definitely-asserted vs. configurable items are distinguished in the document, so QA can confirm coverage directly.

### Case 7 · CRA monitoring support

**You say:**
> Monitoring support mode: SAE onset 2026-10-10 09:00, sponsor report 2026-10-11 16:00; SDV queue and last-patient last-visit too, reference date 2026-10-17.

**Assistant replies (sketch):**
> Monitoring mode ran (read-only, no data modified): SAE 24h timeliness 31 hours > 24h → Error (ICH-GCP E6(R2) 4.11 SOP); LPLV 2026-10-12, closure status LIKELY_CLOSED (over 90 days from the reference date); SDV checklist 6 critical-field gaps (AESER / LBORRES / EXDOSE …) into `sdv_checklist.csv`; SDR nine-stage report in `monitor_report.md` — derivable items (subject count / AE count / SAE count / LPLV / SDV pending) auto-filled, human-review items marked manual. Boundary: this only locates what needs checking; source-data verification itself is still yours.

### Case 8 · Rescan after fixes

**You say:**
> I fixed the issues from last time; rescan everything and confirm.

**Assistant replies (sketch):**
> Rescan complete: 13 original findings, 11 confirmed fixed, 2 remaining (DC.007 AESER="YES" still not conformant; one VS date still not ISO). Re-scan of the current data found no new findings — no regressions from the fixes. Updated issue list written to `qc_issues.csv`; every change is traceable by rule ID.

---

## 3. First-Time FAQ

**Q: What data formats are supported?**

A: CSV is the native input domain. Practical entry points:

- Datasets already exported from EDC / EDC tools as CSV (e.g., `sdtm_dm.csv`, `sdtm_ae.csv`); the domain is inferred from the file name;
- SAS datasets / XPT / Excel — convert to CSV locally first, or ask the assistant to convert during the conversation;
- A single CSV of one domain, or a directory containing all domains at once.

**Q: Is the preview the same as the real run?**

A: Yes — preview and the real run share the same code path; the only difference is that the preview writes no files, only per-rule hit counts.

**Q: Will the data be modified automatically?**

A: No. The skill only locates problems and writes reports — it never modifies input data or fills values. Fixing happens upstream, by you or by ct-sdtm / ct-adam. Rerun after fixing for confirmation.

**Q: Is the QC report de-identified?**

A: Yes, by default. Reports retain the pseudonymized USUBJID only; direct identifiers are removed. Full identification values stay in the local datasets and do not enter the report.

**Q: Can check results be traced to standards?**

A: Yes. Every issue carries a rule ID; DC rules are traceable to the SDTMIG / consistency-rule conventions registered in the skill's reference documents, and CORE hits carry CORE identifiers. Anything that cannot be traced is explicitly marked for official verification and is never presented as a settled conclusion.

**Q: Can internal company rules be added?**

A: Yes. Custom rule files use a published JSON Schema: condition, severity and provenance fields are validated on load; a failed validation refuses to run rather than silently guessing. Severities follow Error / Warning.

**Q: Is subject-level data ever sent out?**

A: Two modes:

- Local full-featured edition: zero network, no egress; datasets, rules and artifacts all stay on your machine;
- Shared online edition: uploaded data must be sent to the Coze server for processing; all users share a daily free quota. For confidential subject-level data, use the local edition and assess the risk yourself.

**Q: Is the R engine required?**

A: No. The default engine is deterministic Python with zero dependencies — reproducible, same input same output. R / sdtmchecks is an optional enhancement for domain-specific checks and is installed only on explicit opt-in.

---

## Output Artifacts

| File | Contents |
|---|---|
| `qc_issues.csv` | Consolidated issue list (rule ID + domain + subject + variable + severity + message) |
| `domain_checks.json` / `domain_checks.md` | Eight-facet domain-level structural self-check report |
| `monitor_issues.csv` | Full monitoring-mode issue list (MN.001–MN.005) |
| `sdv_checklist.csv` | SDV critical-field check queue |
| `monitor_report.json` / `monitor_report.md` | Monitoring report including the SDR nine-stage sections |
| `rules_doc.md` | Built-in + custom rule documentation (id / name / type / severity / description) |
| `lineage.json` | Cell-level traceability (domain / variable / subject → rule → standard provenance + ruleset digest + human-review status) |
| `audit_trail.json` | ALCOA+ audit events (basis / process-definition version / input fingerprints / control mode) |
| `cde44_checklist.csv` / `.json` / `.md` | CDE 44 (2026) E4/E8 compliance checklist (device metadata / audit-trail integrity / periodic-review anomalies; GAP and WARNING rows go to human review) |

---

## Version Baseline & Security Model (Tier B, highest priority)

- **Version baseline**: checks follow **SDTMIG v3.4** + **Define-XML v2.1**, locked to the same era as the upstream / downstream skills in the pipeline; do not carry over v3.2.
- **Local processing**: datasets, rule files and artifacts all stay local; no reading of private user files without explicit authorization.
- **Zero network**: `network: none` by default; the rule library is bundled and updated offline, never fetched online.
- **Deterministic**: the default engine is pure standard-library Python — same input, same output; every finding carries a rule ID and is traceable to a standard source; untraceable assertions are explicitly marked for official verification.
- **Traceable down to the cell**: every issue carries its rule provenance; `lineage.json` exports cell-level traceability (domain / variable / subject → rule → standard source) and `audit_trail.json` records ALCOA+ audit events (basis, process-definition version, input fingerprints).
- **De-identified reports**: reports default to the pseudonymized USUBJID only; direct identifiers do not enter reports.
- **Cloud opt-in only (Tier B boundary)**: subject-level confidential data defaults to local processing; the Coze unified backend (envelope entry + thin client) is an explicit opt-in for de-identified / synthetic data only — outbound endpoints require user confirmation, and the local engine remains the default reference form.

## Data & Privacy

| Usage mode | Where data goes | Notes |
|:---|:---|:---|
| Local full-featured edition (conversation prompts) | **No egress** | Datasets, rules and artifacts are processed locally; zero network by default; reports are de-identified |
| Shared online edition (web portal) | **Sent to the Coze server** | Uploaded data must be sent to the server for processing; all users share a daily free quota; please evaluate and control the risk yourself |

---

**Version**: v0.6.0 | **License**: MIT | **Authors**: medstatstar, phoe-zip

For feature requests, bug reports, or other feedback, please contact the author directly at medstatstar@gmail.com (Wintone Zhang / 张文彤).

---

## Confidentiality Notice

> The CT series consists of 20+ specialized domain skills, organized into **two tiers — A, B** — by "whether the input contains confidential information" (see ct-base §11), providing full coverage of the entire new-drug clinical trial lifecycle.
>
> - **Tier A (non-confidential input)**: run fully locally using only ordinary data, or perform public retrieval; involves no confidential information. Tier A skills are published openly on GitHub.
> - **Tier B (confidential input)**: accept strictly confidential clinical-trial data / protocols / CRFs from pharma sponsors (e.g., ct-sdtm, ct-datacheck, ct-protocol, ct-eligibility); Tier B can be processed locally (no egress) or perform public retrieval (only public query terms leave the boundary), but packages are **not publicly released**; confidential input never ships with the package or leaves the machine. For custom / on-prem deployment, contact the author.
