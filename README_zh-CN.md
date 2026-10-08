# 临床试验数据质控专家（ct-datacheck）

> **档位：C（需保密输入 · 本地处理 · 不出域）** ｜ 生命周期阶段：⑤ 数据管理·质控

在本地读取申办方保密数据集（SDTM / ADaM / raw），执行编辑检查、一致性 / 合理性核查与 CDISC 合规校验，产出 issue 清单与 QC 报告。**全程本地处理，数据零出域。**

<div align="center">
  <img src="assets/icon.svg" width="240" height="240" alt="ct-datacheck 图标"/>
</div>

## 核心能力

| 单元 | 说明 |
|---|---|
| 导入数据集 | SDTM/ADaM/sas7bdat/xpt/csv 本地读入 |
| 编辑检查 | 跨域逻辑规则（DM-AE-EX 一致性、日期顺序、CT 值域） |
| CDISC 合规校验 | CORE / P21 社区规则子集，按 severity 出违例 |
| 合理性核查 | 缺失/异常值/离群检测 |
| 生成 QC 报告 | issue 清单（按 domain/severity）+ 脱敏报告 |
| 双编程 reconciliation | 差异对比表（可选） |

## 技术栈

- **R**：`sdtmchecks`（SDTM 域校验）、`xportr`（数据集级检查）、`haven`（IO）。
- **Python 可选**：`cdisc-rules-engine`（CORE，一致性规则引擎）。
- **报告**：本地 Markdown / Excel issue 清单（xlsxwriter）。

## 快速开始

```bash
# 安全预览（仅生成 R 代码）
python scripts/datacheck_build.py --data data/sdtm --out out/qc

# 执行
python scripts/datacheck_build.py --data data/sdtm --out out/qc --yes
```

## 安全模型

- 默认 `network: none`，保密数据全程本地、绝不外发。
- 默认 SAFE PREVIEW（预览不执行），`--yes` 显式执行。
- QC 报告默认脱敏（仅留 USUBJID 伪名）；输入路径白名单校验 + 输出脱敏。

---

## 保密声明

> CT 全系列技能由 20+ 个技能构成，按「输入是否涉密」分为 **A、B 两档**（network / egress / publish 为独立正交属性，详见 ct-base §11），完整覆盖新药临床试验（Clinical Trial）全流程的各方面需求。
>
> - **A 档（输入非涉密）**：输入为普通数据，可完全本地运行（`network=off`）或对外公开检索（`network=public-retrieval`，如 ct-registry / ct-advisor 等）；不涉及任何保密信息。A 档技能均在 GitHub 公开发布。
> - **B 档（输入涉密）**：输入含药企需严格保密的临床试验数据 / 方案 / CRF（如 ct-analysis、ct-sdtm、ct-protocol、ct-eligibility 等）；B 档**既能本地处理**（`egress=none`，数据不出域）**也能对外公开检索**（`network=public-retrieval`，如 ct-protocol 调 ct-registry / ct-literature 抓取公开试验设计与文献作参考——仅公开查询词出域）；或需审批出站（`egress=approval-req`，如 ct-eligibility）。但**均不对外公开发布**；涉密输入绝不随包 / 出站；若有定制 / 本地部署需求，欢迎与作者联系。
>
> 📧 联系方式：medstatstar@gmail.com，张文彤（Wintone Zhang）
---

如有功能改进建议、Bug 报告或其他反馈，请直接联系作者：medstatstar@gmail.com（张文彤 / Wintone Zhang）。

> 🌐 其他语言：[English README](README.md)
