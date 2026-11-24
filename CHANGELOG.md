

## （未发布 · 本地改动）2026-11-21 深夜 · 口径更正：发送前强制打码

- ct-base §5/§28.17 更正：自有 Coze 端点发送不构成出站/泄密；B 档技能发送前统一强制商业机密打码。
- `adapters/coze_r_gateway_client.py` 改 redact-then-submit，`coze_r_gateway.py` / `coze_r_gateway_configs.json`（1.1.0）同步为新口径。mock 链路 4/4 通过。远端 0 执行，未升版本/发布。

## （未发布 · 本地改动）2026-11-21 深夜 · 接入 B 档 R 统一网关

- 新增 `adapters/coze_r_gateway.py` + `adapters/coze_r_gateway_configs.json`（ct-base 注入副本）与薄壳 `adapters/coze_r_gateway_client.py`（读配置构造 GatewaySpec）。默认 `network: none`、opt-in、仅脱敏/合成数据可出域；本技能 action 见配置（base-R 参数型，运行于 ct-samplesize 共用 Coze 后端 skill=analysis）。未升版本/发布，远端 0 执行。

## 0.6.1 · 2026-11-17 · 废止旧静态回退页 index.html，收敛为单页工作台 + CTQA 全项整改

- **背景**：`index.html` 是 2026-10-23 的三视图静态展示页（v0.6.0 快照，RULES/RULESET_DIGEST 硬编码，零 `/api/*` 调用），11-11 主页面升级 v0.7.0 实时引擎架构后被保留作「无后端回退」。CTQA 全面检查（§30.6）暴露其为主体错配源：`ctqa.config.json` 的 `entry` 误指该页，导致 page_audit 把回退页当 B 档交互页检查，产出 W0-015（79 处规则中文名残留）、GHOST-VIEW（6 视图无导航）、DEID-VIEW/B-DEID-GATE 等一批不适用告警；且家族 14 个带工作台技能中仅本技能保留双页形态。
- **变更**：`workbench/index.html` 与 `workbench/publish/index.html` 移出技能目录归档；`server.py`（源+publish）删除 `/index.html` 路由；`build_publish.py` 的 `WB_FILES` 移除 `index.html`；`ctqa.config.json` 的 `workbench.entry` 改为 `workbench.html`；`workbench/README.md` 改为单页形态说明。当前仅 `workbench.html` 一个入口，数据核查须经本地后端 `/api/*`。
- **CTQA 全项整改**（同批次，按 ct-base §30.6 清零所有阻断项）：
  - 共享件：`tokens.css` / `wb-deid-gate.js` / `wb-deid-page.js` 经 `inject_workbench_shared.py` 从 ct-base 真源同步（源+publish 均 MD5 一致），重跑 `build_publish.py`；消除 B-DEID-GATE 与 6 项共享件漂移。
  - coze 闭包：`sync_coze_engine.py` 同步 ct-sdtm/coze/datacheck_pkg 6 处漂移，VERIFY 逐字节一致。
  - CJK 残留：11 处词表/配置/日志类中文按 `static.cjk_allow` 逐条白名单豁免（非 UI 文案）。
  - 臆造令牌：`--wb-info-bg` → `--wb-brand-soft`、`--wb-shadow-hover` → `--wb-shadow-md`（真源与叶子均未定义的遗留）。
  - 裸 px：两处 iOS 防缩放 16px 补 `ctqa-allow:bare-px` 标记（与既有 `wb-fs-ok` 并存）。
  - 框架规范：导航项补 `wb-navitem` class、logo-box 40×40 / svg 34×34、窄屏补 `overflow-wrap:anywhere` 长词断行（INC-2026-10-22-B）。
  - 细节误报：`scripts/wb_detail_check.rules.json` 新增 4 个脱敏占位符 `<ID>/<PHONE>/<EMAIL>/<PD:` 的 `escape_allow_add`。
  - **ct-base 框架修复**：`w1_static_analysis.py` 的 `_extract_i18n_keys` 原用 `re.search` 取第一个同名 I18N 对象（外链共享组件的子集词典 69 键覆盖了主词典 170 键），导致 W1-002 假报 10 键；改为遍历同名对象取键并集。`ctqa self-check` 全过，ct-samplesize 冒烟 GREEN。
- **历史保留**：下方 11-14 / 11-11 等条目按原样保留（记录当时决策，不改写历史）。
- **验证**：CTQA 全量门禁 GREEN（417 PASS / 0 FAIL / 1 WARN / 1 SKIP）；page_audit 0 ERROR；wb_ui P1=0；wb_theme P1=0；共享件 0 漂移。报告见工作区 `ctqa-datacheck-report/`。
- **残留 WARN（不阻断）**：2 个 deid Badge 孤儿键（合法文案数据）、C10b 挂载点声明与页面 id 脱节（config 设计问题）、主题 41 项存量过渡 WARN。

## 2026-11-14 · 两页补装顶栏「CT 首页」钮 + 字号令牌化（§18.3）

主页面 `workbench.html` 与静态回退页 `index.html` 均补 `#wb-cthome` / `wbGoCtHome()` / `CT_HOME` 与双语 `ctHome`；`AGENTS.md` 标题锚点对齐 0.6.1；两页 `input,select,textarea{font-size:16px}` 标注 iOS 防缩放理由（§4.5-2 令牌外特殊情况），其余裸 px 收敛为 `var(--wb-fs-*)`。随 ct-base 共享机检装机，P1=0。

## 2026-11-13 · 共享资产契约同步（§11 / §19.2，非 UI 决策变更，页面版本号不变）

按 ct-base 2026-11-13 增补批次同步共享资产：`workbench/wb-list.css` 注入卡片动作统一右列锚点（`.wb-list-cardacts-bottom` + `--wb-cardact-right` / `--wb-cardact-gutter`）；`workbench/tokens.css` 补 `--wb-pill-base` / `--wb-cardact-right` / `--wb-cardact-gutter`；`publish/` 下同名副本一并同步。

采用**精确注入**而非整文件覆盖：ct-base 真源 `wb-list.css` 的字号仍是裸 px，多数叶子已自行令牌化；整文件覆盖会把字号退回裸 px，并可能丢失技能自有令牌/增强，故只替换契约部分、保留其余原文。

**验证**：CSS 花括号平衡；Playwright 实测 `--wb-cardact-right=10px`、`--wb-cardact-gutter=0px`、`--wb-pill-base` 生效，右上/右下动作规则均取 `var(--wb-cardact-right)`、`cardbody` 取 `var(--wb-cardact-gutter)`，页面 JS 错误 0；publish 副本与源逐字节一致。

## 「敏感信息屏蔽」完整子页面全 B 档部署（§27.7 统一规范 · C16 升级） · 2026-11-12（不升技能版本）

- **用户三次裁定**：把 DataCheck 的「敏感信息屏蔽」子页面完整设计写入 ct-base 作为 B 档统一规范，**所有 B 档技能的工作台页面必须包括这一个子页面**，位置放最后或倒数第二（运行历史之上）。SDTM / ADaM 已同步部署。
- **单一真源组件**：新增 `ct-base/workbench/wb-deid-page.js`（`window.WBDeidPage`），由 DataCheck 页面实现（render/bind/词表编辑/Excel·CSV 导入/导出/清空/ct-ctx 时间戳仲裁）移植组件化，内置双语文案字典（§27.7 定稿），语言经 `window.WB_LANG` 自动跟随；三页逐字节分发（MD5 一致），禁止页面级拷贝。
- **词表编辑放开**：三页共用 `wb.dc.deidTerms` + `deid:terms`（时间戳最新者胜），任一 B 档工作台均可编辑；原「编辑入口仅 DataCheck」约束废止（§27.3 同步修订）。实测 DataCheck 写入 → SDTM 读回同步通过。
- **机检/测试**：C16 DEID-VIEW 升级——每页须 views[deid]（双语 label、位置最后或倒数第二）+ 外链组件 + 接入 render/bind；`test_wb_deid_naming.py` 新增三页组件逐字节同源断言（17 passed）。
- **发布**：datacheck publish 白名单加 `wb-deid-page.js`（expected 38）；sdtm publish 整目录收录自动包含；`build_publish.py` 重生成两包，verify PASS。
- **复测**：三页 C1–C16 `0 findings`；schema `0 error`；内嵌 sync ALL GREEN；Playwright 三页 deid 视图渲染、隐私层灰置、闸门 installed、console errors 0。

## 「文档脱敏」→「敏感信息屏蔽」二次命名裁定（§27 / C16 同步） · 2026-11-12（不升技能版本）

- **用户二次裁定**：SAS 数据、SAS 程序等亦涉及商业信息脱敏需求，「文档」装不下全部载体；工作台脱敏子页面主名改为**「敏感信息屏蔽」/ `Sensitive Information Masking`**，按屏蔽对象而非载体命名。「文档脱敏」降为 §28.1 狭义能力名与历史裁定引用，不再用作子页面名。
- **条件允许澄清**：「个人隐私脱敏」在同句明确声明「免费版不提供」时可用（用户原话：「现在的表述就是说个人隐私脱敏，网页版不提供，所以可以这样说。」）；`隐私脱敏`、`商业隐私脱敏`、`De-identification` 家族仍无条件禁用。
- **页面**：workbench.html 导航 / 卡片 / 状态条 / 阻断提示换新名；说明性正文原样保留（叙述动词「脱敏」不受名称纪律约束）；config `views[deid].label_zh/en` 同步，内嵌 `#wb-config` 副本经 `wb_config_embed_sync.py` 同源重写（SYNC ALL GREEN）。
- **机检**：`workbench_page_audit.py` DEID-VIEW 主名断言换新名；禁词表移出「个人隐私脱敏」并新增条件规则（含该词的字符串须同句含「免费版不提供」）；修复「个人隐私脱敏 ⊃ 隐私脱敏」子串误伤。`test_wb_deid_naming.py` 反向探针与条件规则正反例同步（16 passed）。
- **publish**：`build_publish.py` 重生成 `workbench/publish/` 快照，旧 label（`隐私脱敏` / `De-identify`）残留一并清除；server.py 补 `do_HEAD`（预览面板 HEAD 探活此前 501）。
- **复测**：三页 C1–C16 `0 findings`；schema 全量 / Node 闸门 / 分技能 pytest / Playwright 见本轮回归记录。

## 「隐私脱敏」→「文档脱敏」命名裁定 + §27 子页面统一规范（C16） · 2026-11-12（不升技能版本）

- **用户裁定**：「隐私脱敏」名称名实不符，改为「文档脱敏」；候选「数据脱敏」不采用（行业默认指数据库脱敏 / 常绑个人信息去标识化，且与 ct-datacheck「数据质控」混淆）。「文档脱敏」与 `docs/18-desensitize.md` 标题、§28.1 及 B 档永久裁定原话「上传的所有文档都会脱敏才会出站出域」一致。英文由误用的 `De-identification` / `De-identify` 改为 `Document Masking`。
- **三页全量改名**：导航 / 页面主标题 / 卡片 / 状态条 / 阻断提示 / 注释及 DataCheck `config.views[deid].label_zh|en` 统一；内嵌 `CFG_EMBED` 副本由 `wb_config_embed_sync.py --sync` 同源重写。隐私层不再叫「个人隐私脱敏」，改为**独立的「个人隐私层（受试者伪名化／日期偏移）」**，仍默认关闭 / 免费版不提供。三页 + 三份 config 旧名残留扫描清零。代码标识符（`deid` 视图 id、`deid:*` i18n 键、`deid:terms`、`wb-deid*.js`、`WBDeidGate`、`deid_tabular.py`）保持不变。
- **新增 §27**（`ct-base/references/workbench_ui.md`）：命名纪律（三候选评估表、中英对照、禁用词清单、不改的标识符）、7 项必备交付物、**中心页 + 只读状态条架构**（DataCheck 唯一词表编辑页，SDTM/ADaM 只读复用，禁止重复建编辑页）、红线文案口径、C16 交付闸门、三技能现状矩阵。§25 / §26 改为「三项并列必备交付物」并交叉引用；`docs/18-desensitize.md` §28.15 增「UI 命名统一」段。
- **机检 / 护栏**：`workbench_page_audit.py` 新增第 13 项 `DEID-VIEW`（C16，抽为可单测的 `check_deid_view()`；禁用词清零 / 主名称 / 中心页 label 与路由 / 只读状态条与引导文案，**不设豁免**）；新建 `ct-base/tests/test_wb_deid_naming.py` 15 例（含 4 个反向探针：注入旧名、删主名、篡改中心页 label、伪造 B 档空页面经 `audit()` 端到端被抓）。
- **文档同步**：三份 `README_zh-CN.md` 功能名 / 中心页引用 /「00 文档脱敏」卡片；`ct-base` 与 `ct-sdtm` 两份 `wb-deid.js` 注释（保持逐字节一致）。历史 CHANGELOG、§28.14「商业隐私定位」、`deid_tabular.py` 技术注释按 §27.1 保留，不算 UI 回灌。
- **已登记未做（P1）**：`ct-datacheck/workbench/publish/workbench.config.json` 与 `publish/workbench.html` 仍带旧命名，`ct-sdtm` publish 快照另有 §26.6 漂移；按 §18.2「禁止手改快照」，须在发布前用 `build_publish.py` 重生成。**P2**：ct-datacheck 主 config `subtitle` 的「数据不出本机」与 §27.4 收紧口径冲突。另 DataCheck 示例案例（C15 豁免）本轮仍未补。
- **验证**：三页静态机检 C1–C16 0 findings；`--check` 内嵌配置同源 ALL GREEN；pytest 分技能 sdtm 165 / adam 184+2skip / datacheck 397 / ct-base **79**（新增 C16 护栏 15 例）；闸门 Node 43/43；三份 config 全量 schema 0 error；Playwright 标准页面测试 0 findings、闸门三页三路径 ALL PASS；HTTP 运行态三页中英切换新名同步 / 旧名清零 / 闸门 installed / console errors 0，DataCheck `deid` 子页面与 ADaM `validate` 视图另单独实测；thin-links C8/C9、Coze 闭包 26 文件、契约幂等、ADaM ui_check 全过。
- **状态**：未 push 回远端，未部署，未升 Coze 镜像版本。

## §26 示例案例子页面上移为 B 档统一规范 + C15 机检 · 2026-11-12（不升技能版本）

- **用户裁定**：B 档工作台除 §25 强制脱敏模块外，「示例案例」子页面也须作为统一规范写入 ct-base（参考 ct-adam / ct-sdtm 现有实现）。
- **§25 澄清**：旧文本 `WBDeidGate.init({terms, onMapping, onBlock})` **三参写法自 C13 起废弃**，现行四参带 `compliance`（读配置副本 + `resolveCompliance()` fail-closed）；§25 增「并列必备交付物」交叉引用 §26。顺手修掉上一轮 C12 机检行的一处重复句、护栏计数 6→7。
- **新增 §26**：适用范围、7 项必备交付物、`examples[]` 配置契约（A 类 `_zh/_en` 新增强制 / B 类裸键+`_en` 存量兼容 + 裸键兜底）、视图与交互契约、B 档红线交叉约束（零上传零出域、合成化、不得 `markMasked`、文案口径）、C15 交付闸门、三技能现状矩阵。
- **机检 / 契约**：`workbench_page_audit.py` 第 12 项 `EXAMPLES-VIEW`（C15：examples 数据 / views / 路由 / 渲染函数 / 双语 / 语言重渲染）；`workbench.config.schema.json` 为 `examples[].items` 声明 `id`/`level` 必备与双语字段类型，ct-sdtm 副本同步；新建 `ct-base/tests/test_wb_examples_view.py` 10 例（含 2 个反向探针证明机检非恒真）。
- **实证现状**：ct-sdtm 21 条（B 类、静态 section、`wb:langchange`→`wbRenderExamples()`）、ct-adam 20 条（A 类、动态渲染、`switchView(CUR_VIEW)`）、**ct-datacheck 0 条（P1 待补齐，C15 按 §26.6 显式豁免）**。另登记 ct-sdtm publish 快照既有漂移（21 条缺 `you_en`/`bot_en`、缺 `compliance`/`crossSkill`），发布前须用 `build_publish.py` 重生成，本轮未动。
- **验证**：三页机检 C1–C15 0 findings；三份 config 对 schema 全量校验 0 error；C15 护栏 10/10。
- **未做**：未补 ct-datacheck 示例案例实现，未重生成 publish 快照，未 push、未部署、未升 Coze 镜像版本。

## 静态白名单漏登记修复：SDTM 页面乱字符 / B 档闸门漏装 · 2026-11-12（不升技能版本）

- **现象**：本地服务打开 `http://127.0.0.1:8790/workbench.html` 显示为无样式裸文本＋破图（用户描述「乱字符」），另两页正常。
- **根因**：`ct-sdtm/workbench/server.py` 的 `STATIC_ALLOW` 仍是旧版 6 项，页面实际外链 11 项；`wb-app.css` / `wb-thinlink.css` / `ct-ctx-sdk.js` / `wb-deid.js` / **`wb-deid-gate.js`** / `thin-links.js` / `wb-thinlink.js` 全部 404（Playwright 实测 7 条 console error）。CSS 缺失导致排版崩坏；闸门脚本 404 意味着 **B 档出域强制脱敏闸门根本没安装**，属 §28.15 / §25 红线破坏。gzip 响应经 `gzip.decompress` 验证与源文件逐字节一致、HTML 文件为正常 UTF-8 且无 mojibake，非编码问题。
- **修复**：SDTM 白名单补齐 7 项，`_ctype` 给 `.css` / `.js` / `.svg` 补 `; charset=utf-8`；`ct-datacheck/workbench/server.py` 的 `SAFE_STATIC` 补 `/wb-deid-gate.js`（同类漏装）；`ct-adam/workbench/ct-adam-proxy.py` 的 `_MIME` 给 `.svg` 补 charset（该代理按扩展名放行，无 404 缺口）；SDTM 的 gzip 响应补 `Vary: Accept-Encoding`（原缺此头，缓存/预览通道回放压缩字节会出现字形级乱码）。
- **护栏**：`workbench_page_audit.py` 新增第 11 项 `STATIC-ASSETS`（C14），AST 解析 `STATIC_ALLOW` / `SAFE_STATIC` / `_MIME` 三代白名单写法，校验页面全部本地 `src/href` 资产存在且被放行；`test_wb_deid_gate.py` 增 6 例（三页资产放行 + 三服务 charset 声明）。
- **实测**：临时服务（8799 / 8798，跑完即停）下 SDTM 11 项、DataCheck 6 项资产全 200 且带 charset；两页 `WBDeidGate.state.installed=true`、`tier=B`、console errors 0；SDTM 截图恢复完整样式、logo 与中文。
- **未做**：用户已取消三个常驻本地服务，本次未恢复、未重启；未 push 回远端，未部署，未升 Coze 镜像版本。

## 统一 Coze 路由接入 · 2026-11-12（代码层，未部署）

## 三项遗留缺陷收敛：ADaM 出站点 / schema 全量 / 内嵌配置同源 · 2026-11-12（不升技能版本）

- **ADaM 单一 Coze 引擎出站点恢复**：11-11 切割浏览器内本地检查器时 `CozeAdam` / `CozeT` / `cozeEndpoint` 被连带删除，「合规校验 → 运行校验」抛 `ReferenceError`。按现行架构重接：仅一条远端 Coze（`skill=adam` 信封）、无 opt-in 勾选、无本地降级；端点 `coze.endpoint` 优先，http(s) 托管态缺省同源 `/api/coze`；出站 payload 一律经 B 档强制闸门。顺带修掉 `validateRun()` 中 `const text` 被脱敏结果重写导致的 `TypeError`，删除 config 残留的 `coze.enabled` 旧开关、补 `running` 双语文案；`tests/test_webguard_proxy.py` 新增 Part F 静态护栏防再次丢失。
- **schema 全量收敛**：`ct-base/workbench/workbench.config.schema.json` 登记三技能 22 项历史扩展键（`capabilities` / `domains` / `examples` / `coze` / `lineageGraph` / `internal` / `note` 等），并修正 `crossSkill.hub` pattern（允许 `ct-sas2r`）、`lists[]` 只强制 `id`、`views[]` 兼容 `label_zh` / `label_en`、登记 `backend.url` 与 `quality.cjkCheck` / `keyAlignCheck`。三份 `workbench.config.json` 现通过 `Draft7Validator` **整份全量校验 0 error**；`ct-sdtm` 的 schema 副本与 ct-base 单一真源逐字节一致。C12 由「仅校验 compliance 子对象」升级为全量校验。
- **内嵌配置同源 + 闸门读配置**：新增 `ct-base/scripts/wb_config_embed_sync.py`（`--check` / `--sync`，按 §18.2 深度相等判定），三页内嵌兜底副本由工具按外置 config 全量重写（SDTM `#wb-config` 由 7 键摘要 → 23 键全量；ADaM 补 `compliance` / `crossSkill` / 新 coze 字典；DataCheck 手写 JS 字面量 → 标准 JSON 全量）。三页 `WBDeidGate.init` 档位改为读配置副本，闸门组件 `resolveCompliance()` 对缺失/降级声明 fail-closed 回落 B/required——配置是只读声明，不是 opt-out 通道。
- **机检 / 实测**：`workbench_page_audit.py` 第 9 项 C12 扩展 + 第 10 项 `CFG-EMBED`（C13）；闸门 Node 单测 43/43、`test_wb_deid_gate.py` 34 例；Playwright 三页三路径 + ADaM `CozeAdam.post` / `validateRun` 实测全通，无 ReferenceError / TypeError。
- **未做**：本次未 push 回远端，未部署，未升 Coze 镜像版本。


## B 档永久裁定：出域强制脱敏闸门 · 2026-11-12（不升技能版本）

- **裁定**：B 档红线**永不放开**；技能包**永不发布**，只通过工作台应用界面交付；B 档工作台**必须搭载脱敏模块**，所有携带上传文档内容的出域请求一律先脱敏再放行，词表未就绪 fail-closed 阻断。规范见 ct-base `docs/18-desensitize.md` §28.15 / `references/workbench_ui.md` §25。
- **本技能落地**：新增 `ct-base/workbench/wb-deid-gate.js` 单一真源并逐字节复制到本工作台；页面接入 `WBDeidGate.init({terms, onMapping, onBlock})`，状态条 / 00 卡 / 词表页补闸门双语文案；词表为空不再是「原样透传」，而是**阻断全部出域上传请求**（本机 127.0.0.1 工作台不受影响）。
- **元数据**：`workbench.config.json` 增 `compliance{tier:B, deidGate:required, skillPackagePublish:forbidden}`；`app.config.json` 增同口径标记；`hub/config/workers.tsv` 注明三行只是工作台应用反代参数、不代表技能包发布。schema 增 `compliance` 对象。
- **机检 / 实测**：`workbench_page_audit.py` 新增第 9 项 `B-DEID-GATE`（C12）；`ct-base/tests/test_wb_deid_gate.js` 36 断言 + `test_wb_deid_gate.py` 20 例；Playwright 三页三路径实测通过（无词表阻断且零网络调用 / 配词表后 body 含占位符 / 本机 `/api` 原样放行）。
- **文案收紧**：旧「云端计算须显式 opt-in 且限已脱敏数据」统一改为「仅已脱敏数据可出域、无 opt-out」；契约真源 `_contract_index.json` 升 1.4.1 并重渲染 `coze_contract.md`，`DEPLOY.md` 同步。SDTM 映射链路保持原始取值**仅在本机运行时成立**，在线部署态同受闸门约束。
- **未做**：本次未 push 回远端；镜像版本号三处仍为 1.3.3，部署前须按 §20 同步升版。

- 统一 Coze 镜像（`ct-sdtm/adapters/coze`）已按 `skill=datacheck` 路由到 vendored 引擎；本侧新增 `scripts/sync_coze_engine.py`，把 `scripts/` + `references/` 幂等生成到镜像的 `datacheck_pkg/`（`--check` 只读校验、MD5 复核、不删文件）。本技能 `scripts/` 仍是**唯一真源**，镜像内为生成物。
- `adapters/coze_client.py` 的 `ACTIONS` 六个动作与 `scripts/dc_engine_api.py::ACTIONS` 同源；`src/datacheck_engine.py` 薄壳经 `run_envelope` 单入口分发。
- **B 档红线不变**：ct-datacheck 数据零出域，客户端默认走本地工作台；云端计算须配置 `CTDC_COZE_ENDPOINT`、通过授权门控并仅发送已脱敏数据。接入统一路由**不等于**默认放开出域。
- 契约见 `ct-sdtm/adapters/coze/coze_contract.md §3.datacheck`（六动作参数白名单）；镜像侧改动与验证记录见 ct-sdtm CHANGELOG。本次未 push 回远端。

## 既有测试失败修复 · 2026-11-12（不升技能版本）

- **Coze 客户端 ACTIONS 同源**：`adapters/coze_client.py` 补 `structure_check`——引擎 `scripts/dc_engine_api.py` 早已实现 `action_structure_check` 并登记 `_DISPATCH`，但瘦客户端 action 枚举漏项，会直接拒绝构造该信封（`ValueError: unknown datacheck action`），并使 `test_actions_same_source_as_engine_api` 失败。端到端验证：`DataCheckBackend.build_envelope('structure_check', {datasets:...})` → `run_envelope` 返回 `status=ok`；publish 目录无 coze_client 副本需同步。
- **规则测试基线对齐 v0.5.1**：`tests/test_datacheck.py` 两处断言仍停在 v0.4.0 的「21 单域 / 10 跨域 / 32 条、single+cross+core==all」三分区口径，而 11-11 A 路线已扩为「21 单域 + 13 跨域（DC.111–113）+ 3 域无关数据质量（DC.201–203）+ 1 CORE = 38 条、`RULE_SETS` 四分区」。`test_rule_registry` 更新为四族计数并加 ID 唯一性断言；`test_rule_sets_partition` 改为遍历所有非 `all` 分区，校验「顺序拼接 == all、分区不重叠、并集 == RULES」及 cross/quality 前缀，以后扩族自动覆盖。**引擎 `scripts/datacheck_build.py` 未改动**——四分区实现本身正确，是测试基线滞后。
- **验证**：`ct-datacheck` pytest 386 passed（此前 383 passed / 3 failed）。改动仅在本机，未 push。

## 工作台 / 文档 · 2026-11-12（不升技能版本）

- **§24 作用域例外（明确不接）**：`ct-base/contracts/ct-sas2r.contract.json` 的 `orchestrates` 只含 5 个迁移叶子，本技能不声明 `crossSkill`、不挂载薄连接组件；`workbench_ui.md` §24.5 已补作用域限定，避免机检误判为漏项、也避免 `wb_domain` 触发 C10 白名单失败。
- **规则分配纪律**：页面 `ruleAllocNote` 明示 SDTM 单域语义归 ct-sdtm、ADaM 派生契约归 ct-adam，本页只承载通用数据质量与跨域一致性规则。
- **语言事件（本轮补齐）**：`wbToggleLang()` 派发 `wb:langchange`（预留契约，本页未声明 crossSkill）。
- **发布（本轮补齐）**：`publish-kit/build_publish.py` 白名单补 `ct-ctx-sdk.js`（线上共享词表的必要依赖）与 §24 四件可选资产；`hub/config/workers.tsv` 补 `ct-datacheck` pending 登记（此前缺行）。
- **版本对齐**：`workbench.config.json` `0.7.0 → 0.6.1`，与 `SKILL.md` / README 一致；原 0.7.0 为工作台内部迭代号，按 schema「建议与技能版本对齐」废止。

## A 路线规则族扩展 + 三技能规则分配纪律 — 2026-11-11（引擎 0.5.1）

> 背景：规则扩展路线 A（原提案「DC.2xx ADaM 族 + DC.111+ 跨域续编」）经用户决议调整：
> **规则在 SDTM/ADaM/DataCheck 三技能间合理分配，不跨技能设置规则**。ADaM 族归
> ct-adam（adam_rule_contracts.yaml），SDTM 单域语义归 ct-sdtm（CG/CUSTOM 轨），
> 本技能只承载 ①SDTM 跨域一致性（DC.1xx 既定章程）②域无关数据质量（新 DC.2xx 族）。

- **DC.111 死亡后 CM 用药记录**（Error）：CMSTDTC/CMENDTC 精度感知晚于死亡日期——
  日期判定，补充 DC.104 的记录存在判定（DC.104 仅覆盖 EX/LB/VS）。
- **DC.112 死亡后 SV 访视记录**（Error）：SVSTDTC/SVENDTC 晚于死亡日期。
- **DC.113 治疗期 AE 早于首次给药**（Warning）：AESTDTC < EX 首剂（treatment-emergent
  前哨）；部分日期不可比不报。
- **DC.201 空数据集/全空行**（Warning/Error）：域 0 行 → Warning；全字段空白行 →
  Error（按域聚合防刷屏）。
- **DC.202 非法字符/编码混杂**（Warning）：零宽/控制字符/全角字母数字/不换行空格，
  按（域，变量,类别）聚合给样例。
- **DC.203 数值精度异常**（Warning）：小数位 >上限（默认 3，
  cfg QUALITY_CFG.MAX_DECIMALS 可覆盖），按（域，变量）聚合。
- **注册表**：RULES 32 → 38 条；RULE_SETS 新增 `quality`（all 含之）；RULE_PROVENANCE /
  RULE_MATURITY(Automated) 同步；SKILL_VERSION 0.5.0 → 0.5.1；分配纪律写入注册表注释。
- **引擎 API**：`list_rules` family 映射加 `quality`；`rule_set=quality` 可经
  run_checks/HTTP /api/check 直接调用。
- **工作台**：规则集下拉加「数据质量」；勾选面板分组过滤加 quality；核查页 hero
  与分组说明更新；新增「分配纪律」说明行（SDTM 语义在 ct-sdtm / ADaM 契约在 ct-adam）。
- **ct-adam 承接**：ADAE 契约补 ADAE-R007/R008（registry 内部契约 30 → 32）；
  ct-sdtm registry notes 登记分配纪律。
- **验证**：新增 tests/test_dc_a_route.py（21/21）；既有套件全绿
  （registry_integrity 6 / engine_api 31 / envelope_cfg 16 / core_rules 12 /
  single_rules 48 / lineage 13）；pilot01 基线重建（digest 9029a3b0dda3 →
  17ad90a12fe9，19725 → 19799：DC.112|SV 2、DC.113|AE 65、DC.203|CM/LB/QS 7）；
  工作台 e2e：features_v3 19/19（38 条规则/quality 过滤/分配纪律说明）、
  deid_view 16/16、deid_import 19/19、ctx 6/6（修旧选择器 #deidTerms →
  #deidTermsFull 与 switchView check → deid，脱敏 UI 重构后的遗留）。

# CHANGELOG · ct-datacheck

## 工作台页面优化 — 2026-11-11（v0.7.0 UI 增补）

- **依据实拍截图**：原首页底部两个大面板几乎空白、统计数字硬编码、无快捷入口、结果表无筛选；logo 在 34px 下细线/文字几乎不可辨。
- **logo**：白框 40→44px、SVG 34→40px，加白边与投影；内联副本关键笔画加粗（0.8→1.7、2.2→2.8），仍是技能自有 `icon.svg` 的图形与 C 档橙配色。
- **首页重做**：hero 加 eyebrow、装饰圆与 `raw → SDTM → Gate1 → ADaM → Gate2 → 分析` 流程条；统计数字中的规则数改为 `/api/rules` 实时读取；新增 3 张快捷操作卡（数据核查 / 监查支持 / CDE 44）；能力卡加序号与左侧留白；底部两个空面板合并为「标准产物 + 引擎状态」双栏，引擎卡展示规则数/端口/版本/digest。
- **运行结果区**：Gate 判定改为醒目横幅（通过绿 / 阻断红），issue 表格加严重级下拉 + 文本搜索 + 计数、sticky 表头、斑马纹与行 hover、空状态；导出仍用全量结果，不受筛选影响。
- **上传区**：文件标签显示行数与列数，支持单项移除（`removeFile`）。
- **验证**：`node --check` PASS；I18N zh/en 键 **123** 对齐；服务返回新标记；`build_publish.py` 复跑 `written=1 unchanged=33` 同步载荷；Chrome headless 实拍首页确认渲染正常。

## 发布元数据补齐 — 2026-11-11 · DataCheck 工作台

- `workbench/app.config.json`：`appName` / `domainPrefix=ct-datacheck` / `publishDir` / `startCmd` / 预期 `shareLink`；**appId 与 deployedAt 留空**（由发布平台生成后回填，禁止编造或复用别的技能）。
- `workbench/publish-kit/`：`build_publish.py`（生成 34 文件载荷：平铺 `server.py` + `scripts/` 引擎闭包 + `references/` 规则，排除发布元数据/遥测/反馈日志，幂等且不自动删多余文件）、`install_genie.py`（默认 dry-run，appId 为空时 exit 2 明确 BLOCKED、`--apply` 才写）、`README.md`；**未伪造 .genie 标记**。
- `workbench/publish/` 载荷已生成；`server.py` 增加 scripts 双候选定位（开发态 `<skill>/scripts` / 载荷态 `publish/scripts`），从载荷目录启动实测 health/rules/page/check 全通。
- hub：`ct-base/hub/build_hub.py` 的 META 改「已公开」、`NO_EXT_ICON` / `EXT_TITLE` 补 ct-datacheck；重跑 `publish_webpage.py` → 17 个落地页 + `worker.js`（verify PASS，node --check OK）。
- `ct-base/hub/config/workers.tsv` 补 `ct-datacheck ... pending`（**未标 live，待实际部署结果**）。
- **logo**：主页面左上角改为内联技能自有 `workbench/icon.svg`（C 档橙 `#F08C00`，放大镜 + 勾叉，保留自带配色），删除自造 SVG；filter id 改名 `dcLogoShadow` 避免与家族页冲突。
- ⚠️ 状态登记 ≠ 线上可访问：应用尚未部署，hub 卡片点击仍可能 404；部署后回填 appId/deployedAt/shareLink、把 workers.tsv 转 live、重跑 hub 发布通道。

## 工作台 v0.7.0 — 2026-11-11 · 从静态展示页升级为可运行工作台

- **本地后端** `workbench/server.py`：127.0.0.1:8791，标准 `/api/health` `/api/config` `/api/bug-report` + 业务 `/api/check` `/api/monitor` `/api/cde44` `/api/rules` `/api/ruleset-digest` `/api/export`；全部转调本地 `dc_engine_api.run_envelope`，零联网、确定性。
- **新主页面** `workbench.html`：6 视图（功能全景 / 数据核查 / 监查支持 / CDE 44 / 规则集 / 运行历史），家族 Chrome（顶栏三态 pill、单按钮语言切换、反馈入口）+ CSV 上传/粘贴 → 真引擎 → issue 表格与 Gate 判定 → CSV/ZIP 导出；规则集改为 `/api/rules` 实时读取，不再依赖页面内硬编码 32 条快照。
- **保留** `index.html` 静态只读页作无后端回退（未删除、未裁剪），仅同步统一镜像文案；`README.md` 重写为双形态说明。
- **配置**：`workbench.config.json` 补齐 views/modules/lists/backend.port/capabilities/outputs；版本 0.7.0 为工作台 UI 链，与技能 0.6.1 双轨。
- **共享资产**：`tokens.css` / `wb-list.css` / `wb-list.js` 从 `ct-base/workbench/` 拷贝，不在叶子手改。

## 批次补充 — 2026-11-11 · 三技能统一 Coze 镜像接入 + 数据管理流水线契约

- **Coze 服务端落地**：`ct-sdtm/adapters/coze/` 统一镜像新增 `skill=datacheck` 路由（`src/handler.py` 改字典分派、修复第三 skill 静默误路由到 adam 的二元分支）、`src/datacheck_engine.py` 薄壳、`scripts/datacheck/` 闭包（4 个 .py 逐字节复制 + `SYNC.json` sha256 清单）、`scripts/references/` 规则副本（4 个 JSON；因源脚本以 `HERE/../references` 解析，与镜像根 SDTM 同名 `core_rules_cache.json` 隔离）。引擎版本 1.3.3 → 1.4.0。
- **契约**：`ct-sdtm/tests/coze_cases/_contract_index.json` 升 1.4.0、增 datacheck 五动作白名单；`coze_contract.md` 由 `gen_contract_doc.py` 重渲染（禁手改）；`manifest.json` 增 `skill` 输入项；`src/graphs/state.py` skill 描述与 action 枚举扩容。
- **流程口径**：新增 `ct-base/references/dm_pipeline_contract.md`，定为「两 gate 横切」模型（SDTM → Gate 1 → ADaM → Gate 2 → 分析/TLF）；本技能 §7 与 §5.4 同步改写，ct-sdtm / ct-adam §7 一并统一。hub 阶段④ 卡片顺序仅为展示顺序，不重生成 17 个 HTML。
- **边界不变**：受试者级数据默认本地、云端限已脱敏 + 显式 opt-in；三个工作台应用保持独立；`workbench.config.json` 的 0.6.0 是工作台 UI 版本链，与技能 0.6.1 双轨，本次不动。

## 0.6.1 — 2026-10-26 · §22.22 DVP 自动测试闭环 + §22.27 ML 质控（规划层）

- **§22.22 P0·g DVP 驱动的逻辑核查自动测试闭环**（SKILL.md §9）：DVP→逻辑核查→测试用例→自动测试；规划态——用例生成+执行↓≥60%、人工↓≥50%、DVP 覆盖率≥95%（太美 iDM 2026-10-22）。
- **§22.27 P2·b ML 数据质量监测增强信号检测**：规划态——ML 异常模式识别补充确定性规则，监测中心效应/数据漂移/系统性录入错误；须预定义假阳性率上限、警报阈值、升级路径（NCI/Zenodo 2026-10-18）。
- **版本同步**：SKILL.md `version: 0.6.0` → `0.6.1`。

## 仅工作台（不进发布包）· 2026-10-23 工作台 UI 规范对齐整改

> 范围：仅 `workbench/`（§16.12 内部资产，整目录排除出发布包）；引擎 / scripts / tests / adapters 零改动，技能版本号不变（仍 v0.6.0，工作台展示版本同步取 `workbench.config.json` version）。
> 依据：ct-base `references/workbench_ui.md`（§4.5 字号令牌 / §5.2 顶栏控件基线 2026-10-23 修订 / §5.6.3 细节 / §7.2 传输 / §13.1 元数据）；验证 = `_wb_audit.py` 机检 + Playwright 无头浏览器。

- **A 字号令牌化**：index.html 内联样式 28 处裸 `font-size:<px>` 全部替换为 `var(--wb-fs-*)`（16→lg；20/21→xl；14→sm；11/11.5→2xs；12/12.5/12.8/13/13.5→xs；含 1 处行内 style）；唯一保留裸值为 `@media (max-width:768px)` 内 `input,select,textarea{font-size:16px}`——iOS 聚焦自动放大页面的功能性特例（非排版梯度），带中文注释并按规范置于媒体块首行。
- **B 七档令牌定义**：`tokens.css` `:root` 补全 `--wb-fs-2xl/xl/lg/base/sm/xs/2xs`（24/21/16/15/14/13/11px），注释口径与 ct-registry 参考实现一致。
- **C 顶栏按钮基线**：`header.top` 更名为 `.wb-topbar`；语言钮改类选择器 `.wb-lang` 并设 `min-height:34px; padding:6px 11px; font-size:var(--wb-fs-sm)`；新增 `.wb-topbar .wb-btn` 家族基线规则（内容区全局 `.wb-btn` 40px/8px 12px 不动，状态 pill 33px 不动）；补 `.wb-lang:focus` / `.wb-topbar .wb-btn:focus` 品牌光环。
- **D 页脚**：定为「ct-datacheck 工作台 v0.6.0 · 基于ct系列技能统一框架构建」；i18n 字典 `footerMeta` 中英同步（en: built on the ct-series unified skill framework）。
- **E logo-box / F 聚焦光环 / K favicon / L 窄屏 ≥44px**：基线已合规，维持不动；**G 视图淡入**关键帧对齐家族规范（`wbFade` 起始 opacity 0 + `.18s ease`）。
- **H bug 图标：N/A**——本页为纯静态只读展示页，无反馈/bug 按钮；按牵头规格标注 N/A（补反馈钮需配套两段式弹窗 JS，超出本次「只做 CSS/HTML 整改」范围；后续如补，参考 ct-registry `#wb-bug` 与规范气泡路径 `M4 4h16v12H7l-3 3V4Z`）。
- **I gzip / J app.config.json：N/A**——静态页无 server.py / app.config.json / publish-kit。
- **验证**：`_wb_audit.py ct-datacheck` 由 A/B/C/D/H FAIL → 除 N/A（H/I/J）外全 OK；Playwright 无头加载 console/pageerror 为零，顶栏语言钮实测高 34px、页脚中英双语渲染正确，视图切换 / 语言切换 / 规则表渲染（32 行）冒烟通过；临时截图验证后已删除。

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
