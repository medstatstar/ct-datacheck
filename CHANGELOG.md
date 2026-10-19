# CHANGELOG · ct-datacheck

## 0.6.0 (2026-10-19) · AI 资产治理落地 + P21 映射 + CDE 44 E4/E8 清单 + 黄金夹具回归

> 依据 ct-base 登记项推进：§22 AI 生成资产治理（LINEAGE / 诚实分类 / ALCOA+ 审计）、Pinnacle 21 映射、CDE 44 号（2026）E4/E8 承接条目、CDISCPilot01 黄金夹具。均为增量兼容：DC.001–DC.110 判定逻辑不变，新增溯源与合规维度。

### A. ct-base §22 治理落地（引擎层）

- **LINEAGE 溯源**（§22.3）：新增平行注册表 `RULE_PROVENANCE`（不动 RULES 三元组、向后兼容）；CORE-* 运行时从 `references/core_rules_cache.json` 解析出处，不静态复制；`enrich_issues()` 为每条 issue 补 `rule_ref` / `finding_class` / `value`；`write_lineage()` 导出 cell 级溯源（domain/variable/usubjid → 规则 → 标准出处 + engine/input_data_quality/human_review 块）；`RULESET_DIGEST` = 规则清单 + 出处表 + P21 映射的 sha256 前 12 位（确定性）。
- **诚实三分类**（§22.3）：data_bug（确定性规则默认）/ gap（DC.019–DC.021 启发式 + 清单 GAP/WARNING）/ harness（运行级事件承载，不预置规则）。
- **ALCOA+ 审计侧车**（§22.5）：`append_audit_event()` 严格对齐 `ct-base/assets/audit_event.schema.json`（required 14 字段 + additionalProperties:false 实测零缺失零越界）；默认写 `audit_trail.json`，monitor / checklist 模式运行后回写各自事件；`--no-lineage` / `--no-audit` 选择退出。
- 新增 `tests/test_lineage.py`（13 用例）：provenance 覆盖（含 CORE 缓存解析/未登记标「官方核实」）、digest 确定性、分类判据、enrich 向后兼容不覆盖显式值、CLI 端到端（九列表头 / lineage 结构 / audit schema / 追加语义 / 选择退出）。

### B. Pinnacle 21 映射接线（G12）

- 新增 `scripts/build_p21_map.py` + `references/p21_rule_map.json`：12 条 DC/CORE 规则 → 21 个 P21 规则精选语义映射（code/message/三机构严重度快照；exact/related 分级；**无对应不编造**）。
- 引擎接线：`rule_ref` 追加 `｜P21: <code>(<confidence>)`；`lineage.json` source 块新增 `p21` 字段（codes + confidence）；`RULESET_DIGEST` 纳入映射；audit `basisRef` 补映射文件。

### C. CDE 44 号（2026）E4/E8 合规清单（G13）

- 新增 `scripts/checklist_build.py` + `--cde44-checklist` 子命令（只读、零联网、确定性）：
  - **C44.E4.1** 设备来源域元数据承载变量存在性（默认 EG/VS/LB/PC/PP，`--device-domains` / `--metadata-vars` 可覆盖）；未检出记 GAP（finding_class=gap）——元数据可能在 EDC 元层 / design 域 / TS 参数，**不默认不合规**。
  - **C44.E8.1** 审计侧车可导出性与字段完整性（必填字段子集 + eventId 唯一）；缺文件显式 UNAVAILABLE。
  - **C44.E8.2** 周期性评审与异常模式检出（≥2 次运行 issue 数环比；跃升 >2× 且增量 >5 → WARNING 人工归因）。
- 产出 `cde44_checklist.csv`（九列）/ `.json` / `.md`；退出码 0/1/2 语义同 monitor；清单运行回写审计事件（action=`run-cde44-checklist`，stepId=U8，CM0）。
- 新增 `references/cde44_checklist.md`（条目所有权映射 + 检查项定义 + 诚实性护栏）；`references/units.md` 登记 U8；SKILL.md §5.3 + §6 测试清单 + §11 升级状态；双 README 能力索引 / 产物表 / 版本行同步。
- 新增 `tests/test_checklist.py`（22 用例）全绿。

### D. CDISCPilot01 黄金夹具回归（G11）· 暴露并修复两处真实引擎缺陷

- 新增 `tests/fixtures/fetch_pilot01.py` + `README.md`：抓取 `cdisc-org/sdtm-adam-pilot-project`（master, depth 1）→ pyreadstat 转 22 SDTM 域 xpt 为 `sdtm_<dom>.csv`。
  - 工程细节：git clone 走 GitHub 直连国内网络不稳时改用 codeload tarball + curl 断点重试；仓库内 `reference-ranges/lab1_0_1refrangesampledata.xpt` 实为 404 HTML 坏链——魔术字节校验排除；`ts.xpt` 元数据含 cp1252 字节致 pyreadstat 整体解析失败——pandas XPORT 读取器兜底（仅取数据体）；只取 SDTM tabulations（跳过 adam/）。
- 新增 `tests/test_pilot01_regression.py`：夹具缺失时 `skipUnless` 干净 skip（附获取指引）；存在时基线统计比对（`by_rule_domain` + digest 一致前提）+ CAVE-Onc 对抗扰动（固定 seed 删行 10/25/50%，错误密度 ≤1.5×）。
- 新增 `tests/test_core_rules.py`（12 用例）：夹具暴露缺陷的回归防护。
- **修复 1（CORE-001，误报 64403 条）**：DOMAIN 存在性检查曾对无 DOMAIN 列的 SUPPxx 域逐行记 Error——SUPP 域按 SDTMIG v3.4 结构携带 RDOMAIN 而非 DOMAIN。修复：按域结构选变量（SUPPxx 查 RDOMAIN）。
- **修复 2（CORE-002，误报约 500+ 条）**：唯一性检查曾按裸 USUBJID 判重，把事件/发现域同一受试者多条记录（SE/DS 全量）误报为重复。修复：按规则本意 (USUBJID, *SEQ) 组合判重；SUPPxx 键为完整四元组 (USUBJID, IDVAR, IDVARVAL, QNAM)（黄金夹具验证：含 QNAM 零重复）；无键可判域跳过；DM 主键仍由 DC.002 承担。
- **修复后基线**：ruleset `9029a3b0dda3` · 19725 issues / 13107 error（修复前 89740/79901——约 7 万条误报清零），锚定对抗密度比 1.00–1.01×。
- **方法论修正**：对抗扰动只作用于非 DM 域——DM 是子域参照完整性的父锚点，无锚删行 10% 会制造**真实的** DC.006 违规（0→7048，密度 1.59×），属扰动自身结构性副产物而非规则误报；协议测的是「稀疏化下规则不过度报警」。
- **治理**：公开夹具按「抓取时缓存、绝不提交」处理——`.gitignore` 排除 `tests/fixtures/`（ClawHub 侧 `.clawhubignore` 排除整个 `tests/`）；基线统计文件 `tests/baselines/pilot01_issue_profile.json` 随仓库提交；引擎运行期零联网。
- **待用户定夺的标定观察**：夹具 CM 域 7510 行中 CMINDC 空白 4173 行（56%）——本技能 REQUIRED_VARS 将 CMINDC 列为必备（DC.001 Error 4194 条），而参考递交本身大面积不填，提示 CMINDC 疑非 SDTMIG Required 级。是否下调 CM 必备清单（如换入 CMTRT）待用户确认后改，不以夹具单方证据擅动规则配置。

### E. 修复与口径

- **修复真实缺陷**：`_SAFE_PATH_RE` 漏 `~` 导致 Windows 8.3 短名路径（如 `WINTON~1`）被误拒（v0.5.0 CHANGELOG 声称支持但正则漏加）——字符集补 `~`，根因修复。
- **档位口径全库清零**：scripts 四件 + R 模板 + frontmatter `network_note` 的 C 档表述统一为 B 档（输入涉密、`network: none`）。
- ** lint 闸门**：F08 修复（description 中文段与 summary 逐字一致、规则编号 DC.001–DC.009 + DC.101–DC.110）；§9 跨轮连续性节补 continuity.md 引用；AGENTS.md 全量重写对齐 v0.6.0。
- hub 轨迹：`ct-base/hub` 「ct-datacheck」规划中 → 已发布并重建。
- **回归**：221 用例（93 datacheck + 17 monitor + 12 core + 13 lineage + 22 checklist + 31 engine_api + 31 coze_client + 2 pilot01 skip）全绿。

### F. coze 统一后端本地侧预研（G14）

- 依据 ct-base §20.19.5 后端合并判定五原则（ct-datacheck 第一梯队全过）+ §20.19.6 合并实施范式：归属 **Python 数据管道族**（宿主端点 `https://ct-sdtm.coze.site/run`，与 ct-sdtm / ct-adam 同一信封族，以 `skill` 字段路由）；**服务端**（`handler.py` `_SKILLS` 登记 + `src/datacheck_engine.py` vendored 引擎）属 coze 部署目录，由用户人工部署，本仓库不含。
- 新增 `scripts/dc_engine_api.py`：引擎函数化分层——`run_envelope(envelope) -> result` 单入口分发五个 action（run_checks / run_monitor / run_cde44_checklist / list_rules / ruleset_digest），与 CLI 判定等价（rule_ids 口径对齐 CLI：strip+upper 先于未知校验；cfg 顶层浅合并叠加内置默认）、零联网、确定性；错误信封只含异常类型 + 前 200 字符，不回显堆栈与数据内容。CLI 三件保持参考形态不变（§20.19.7 红线 2：合并不取消本地引擎）。
- 新增 `adapters/coze_client.py`：`DataCheckBackend.run()` 五态（coze / mock / unconfigured / blocked / error）——未配置端点 R1 豁免静默降级本地；未授权端点 stderr AUTH-BLOCK 且不发送；横切六函数（query_origin / sanitize / 限流 / 授权 / skill_version / 契约自愈）委托 ct-base `coze_kernel.py`（publish_inject 发布期注入，内核缺失时授权 fail-closed、sanitize 直通、版本回退，不崩溃）；mock 联调 `CTDC_COZE_MOCK=1`；**B 档数据边界**——受试者级保密数据默认本地，云端限已脱敏数据显式 opt-in，`data_boundary` 恒带 meta；`run_local()` 本地引擎直通（不经网络）。
- 新增 `tests/test_engine_api.py`（31 用例）+ `tests/test_coze_client.py`（31 用例）：信封分发与直接调用等价性、错误路径、客户端五态 / fail-closed / B 档边界 / 信封契约（内核从 ct-base 源加载验证委托逻辑，不向 adapters/ 落盘）。
- 工程决策：`.gitignore` / `.clawhubignore` 排除注入件（`adapters/coze_kernel.py` / `.ctbase_injected.json` / `*.ctbase_bak_*`）——横切内核单一真相源在 ct-base，发布期 publish_inject 重新注入，git 不留双源（对齐 ct-sdtm 实践）。

## 0.5.0 (2026-10-17) · 监查支持模式（--monitor-mode · CRA 面向）

> 动机：SkillHub 竞品扫描（`ct-update` 2026-10-17）发现 CRA 监查执行层已被外部技能占据（`user_431f2b4a` CRA 全能助手 / `user_a614173f` SDV-SDR 九环节），而 ct-* 链条（protocol→sdtm→datacheck→analysis→tlf→csr）全在纸面与数据侧。决策：**不新建技能**——SDV/SDR 与数据核查同层（同一份受试者级数据、同一份 C 档安全模型），受众差异用 `--monitor-mode` 子命令隔离，不稀释 DM 定位。

- **新增 `scripts/monitor_build.py`**（本地、确定性、零依赖、零联网）：
  - **MN.001** SAE 24h 报告时效（ICH-GCP E6(R2) 4.11 通行 SOP）：起病→申办方报告 >24h 记 Error；需 `--sae-log`（USUBJID/AESTDTC/RPTDTC）；缺日志/缺 RPTDTC 显式记 Warning「无法核查」，不脑补。
  - **MN.002** SAE 记录缺 AESTDTC → Error（时效无从谈起）。
  - **MN.003** LPLV（末例末次访视）：DM.RFENDTC 优先、回退 EX/AE/LB/VS/DS 记录日期取最大值；部分日期标注精度；收口状态 ACTIVE（≤90 天）/ LIKELY_CLOSED（>90 天）；`--as-of` 固定参考日期保证可复现。
  - **MN.004** SDV 关键字段缺失（AE/LB/VS/EX）→ 核查队列 `sdv_checklist.csv`。
  - **MN.005** SDR 九环节报告骨架，数据可推导项（受试者数/AE 数/SAE 数/LPLV/SDV 待核数）自动填充，人核项标 manual。
- **`datacheck_build.py` 新增 `--monitor-mode`**（及配套 `--sae-log` / `--as-of`）：转交 `monitor_build.main()`，只读数据集、不跑 DC 规则；有 Error 退出码 1。
- **新增 `tests/test_monitor.py`**：17 用例（时效窗口内/超时/缺日志/缺 RPTDTC、LPLV 三态、SDV、九环节完整性、CLI 端到端含退出码），全绿；主套件 `test_datacheck.py` 93 用例回归通过。
- **文档同步**：SKILL.md §5.2 监查支持模式（检查面表 + CLI + 边界声明）、frontmatter version 0.5.0 + summary/description 补监查模式、§6 测试清单、§10 升级状态。
- **安全边界不变**：C 档·不出域·零联网；只读数据集；路径白名单校验（对齐家族正则并补 `~` 支持 Windows 8.3 短名）。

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
