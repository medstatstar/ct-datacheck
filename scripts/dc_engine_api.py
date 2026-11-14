#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
dc_engine_api.py — ct-datacheck 引擎函数化分层（coze 统一后端本地侧预研 · G14）。

定位（ct-base §20.19.5 / §20.19.6）：
  ct-datacheck 已通过后端合并判定五原则（第一梯队）。服务端镜像
  （`handler.py` `_SKILLS` + `src/datacheck_engine.py`）属 coze 部署目录，
  由用户人工部署；本文件是**引擎侧的函数化入口**——服务端引擎 vendored
  本技能 scripts/ 后，经 `run_envelope(envelope) -> result` 单入口分发，
  与 CLI 解耦（不读 argv、不写文件、不联网）。

与 CLI 的关系：`datacheck_build.py` / `monitor_build.py` / `checklist_build.py`
保持 CLI 形态不变（B 档本地全功能模式永远是参考形态，§20.19.7 红线 2）；
本层只做「信封进 → 结果出」的纯函数编排，供云端与本地测试共用。

安全边界（B 档红线）：
  - 本层零联网、确定性（同输入同输出）；
  - **受试者级保密数据的默认去处是本地**——云端计算是显式 opt-in
    （客户端授权门控 + 用户确认），服务端数据卫生属部署方责任；
  - 响应绝不回显任何外部凭据；本层无任何 token/endpoint 概念。

信封契约（R6 六字段的 params 子集，口径与 ct-sdtm 家族一致）：
  请求：{"skill": "datacheck", "action": <str>, "params": {...}, "mode": "run",
        "skill_version": <str>, "entry_point": <str>, "query_origin": <str>}
  响应：{"status": "ok"|"error", "action": <str>, "skill_version": <str>,
        ...action 特有载荷；error 时带 "error" 文案}
"""
from __future__ import annotations

import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from datacheck_build import (  # noqa: E402
    SKILL_VERSION, RULES, RULE_SETS, RULESET_DIGEST, run_checks, load_cfg,
)

#: 云端 action 枚举（契约 manifest.json 的输入 schema 随服务端部署生成）
ACTIONS = (
    'run_checks',          # DC 规则全量/子集核查（等价默认 CLI）
    'run_monitor',         # MN.001–MN.005 监查支持
    'run_cde44_checklist',  # CDE 44 号 E4/E8 合规清单
    'structure_check',     # 域级结构自检（domain_checks 八大检查面）
    'list_rules',          # 规则清单（编号/说明/严重级/分组）
    'ruleset_digest',      # 规则集摘要（确定性 digest）
)


def _err(action, message):
    return {'status': 'error', 'action': action, 'skill_version': SKILL_VERSION,
            'error': message}


def _norm_datasets(params):
    """params['datasets'] → {DOM: [row, ...]}；域名统一大写、行统一为 dict。"""
    raw = params.get('datasets')
    if not isinstance(raw, dict) or not raw:
        return None, 'params.datasets 缺失或为空（需 {DOM: [行对象, ...]}）'
    out = {}
    for dom, rows in raw.items():
        if not isinstance(rows, list):
            return None, 'params.datasets[%s] 应为行对象数组' % dom
        out[str(dom).upper()] = [dict(r) for r in rows if isinstance(r, dict)]
    return out, None


def action_run_checks(params):
    """DC 规则核查：等价 run_checks(datasets, rule_ids, cfg)，但结果以信封返回。

    自定义规则通道（params.custom_rules）：CORE 风格规则对象数组，先经
    validate_rules schema 校验，通过后注入 cfg['CORE_EXTRA_RULES'] 由 CORE
    引擎执行（仅本次请求内存合并，不落盘、不影响其他请求）。按 check_type+
    规则文本关键词做执行家族预判，未命中家族的规则如实登记为 advisory
    （不执行、不静默丢弃），符合 ct-base §17 反奘栏。
    """
    datasets, err = _norm_datasets(params)
    if err:
        return _err('run_checks', err)
    cfg = params.get('cfg') or {}
    if not isinstance(cfg, dict):
        return _err('run_checks', 'params.cfg 应为对象')
    rule_ids = params.get('rule_ids')
    if rule_ids is not None:
        if not isinstance(rule_ids, list):
            return _err('run_checks', 'params.rule_ids 应为数组')
        # 口径同 CLI（datacheck_build main）：先 strip+upper，再校验未知编号
        norm = [str(r).strip().upper() for r in rule_ids if str(r).strip()]
        unknown = [r for r in norm if r not in RULES]
        if unknown:
            return _err('run_checks', '未知规则编号：%s' % ', '.join(unknown))
        rule_ids = norm
    else:
        rule_set = params.get('rule_set', 'all')
        if rule_set not in RULE_SETS:
            return _err('run_checks', '未知 rule_set：%s（可选 %s）'
                        % (rule_set, ' / '.join(sorted(RULE_SETS))))
        rule_ids = list(RULE_SETS[rule_set])
    # load_cfg(None) = 内置默认（{} 起步即内置口径）；params.cfg 为覆盖层
    effective_cfg = dict(load_cfg(None))
    effective_cfg.update(cfg)
    # --- 自定义规则通道（v0.7.1）---
    custom_rules = params.get('custom_rules')
    custom_report = None
    if custom_rules is not None:
        if not isinstance(custom_rules, list) or not custom_rules:
            return _err('run_checks', 'params.custom_rules 应为非空规则对象数组')
        from validate_rules import validate_rules as _validate
        ok, errors, _n = _validate(custom_rules)
        if not ok:
            return _err('run_checks', '自定义规则未通过 schema 校验：%s'
                        % '; '.join(errors[:8]))
        _FAMILIES = (('structure', 'DOMAIN'), ('uniqueness', 'USUBJID'),
                     ('consistency', 'BRTHDTC'), ('cross_variable', 'AEENDAT'))
        accepted, advisory = [], []
        for r in custom_rules:
            if not isinstance(r, dict):
                continue
            ct = str(r.get('check_type', ''))
            text = str(r.get('rule', ''))
            if any(ct == t and kw in text for t, kw in _FAMILIES):
                accepted.append(dict(r))
            else:
                advisory.append({
                    'core_id': r.get('core_id'), 'check_type': ct,
                    'reason': '当前 CORE 引擎未实现该 check_type 家族'
                              '（按规则文本关键词路由），已登记不执行'})
        custom_report = {
            'n_total': len(custom_rules), 'n_executed': len(accepted),
            'n_advisory': len(advisory), 'advisory': advisory,
            'executed_ids': [r.get('core_id') for r in accepted],
        }
        if 'CORE' not in [str(x).upper() for x in
                          (rule_ids if rule_ids is not None else RULE_SETS['all'])]:
            custom_report['note'] = ('本次规则集不含 CORE，自定义规则不会执行'
                                     '（CORE_EXTRA_RULES 由 CORE 引擎消费）')
        if accepted:
            effective_cfg['CORE_EXTRA_RULES'] = accepted
    issues = run_checks(datasets, rule_ids, cfg=effective_cfg)
    by_rule, by_sev = {}, {}
    for i in issues:
        by_rule[i['rule_id']] = by_rule.get(i['rule_id'], 0) + 1
        by_sev[i['severity']] = by_sev.get(i['severity'], 0) + 1
    return {
        'status': 'ok', 'action': 'run_checks', 'skill_version': SKILL_VERSION,
        'ruleset_digest': RULESET_DIGEST,
        'domains': sorted(datasets),
        'row_counts': {d: len(r) for d, r in sorted(datasets.items())},
        'issues': issues,
        'custom_rules_report': custom_report,
        'summary': {'n_issues': len(issues), 'by_severity': by_sev,
                    'by_rule': by_rule,
                    'n_error': by_sev.get('Error', 0),
                    'n_warning': by_sev.get('Warning', 0)},
    }


def action_structure_check(params):
    """域级结构自检：接入 domain_checks.py 八大检查面（v0.7.1 新增）。

    检查面：required_missing / expected_missing / key_duplicate / type_mismatch /
    iso8601_invalid / text_too_long / cross_domain_usubjid / codelist_violation。
    入参 datasets 形态与 run_checks 一致（{DOM: [行对象, ...]}），适配为
    domain_checks 的 {DOM: {header, rows}}：表头取各域行键的首次出现顺序。
    vars_map/codelists 未提供时退回内置最小字典并在 skipped 中如实说明。
    """
    datasets, err = _norm_datasets(params)
    if err:
        return _err('structure_check', err)
    try:
        max_len = int(params.get('max_text_len') or 200)
    except (TypeError, ValueError):
        return _err('structure_check', 'params.max_text_len 应为整数')
    lang = 'en' if str(params.get('lang', '')).lower().startswith('en') else 'zh'
    adapted = {}
    for dom, rows in datasets.items():
        header, seen = [], set()
        for r in rows:
            for k in r.keys():
                if k not in seen:
                    seen.add(k)
                    header.append(k)
        adapted[dom] = {'header': header, 'rows': rows}
    import domain_checks
    try:
        report = domain_checks.run_checks(adapted, {}, {}, max_len, lang=lang)
    except Exception as e:
        return _err('structure_check',
                    '结构自检执行失败：%s: %s' % (type(e).__name__, str(e)[:200]))
    return {
        'status': 'ok', 'action': 'structure_check',
        'skill_version': SKILL_VERSION, 'ruleset_digest': RULESET_DIGEST,
        'domains': sorted(datasets),
        'row_counts': {d: len(r) for d, r in sorted(datasets.items())},
        'report': report,
        'summary': {'n_issues': report.get('n_error', 0) + report.get('n_warning', 0),
                    'by_severity': {'Error': report.get('n_error', 0),
                                    'Warning': report.get('n_warning', 0)},
                    'verdict': report.get('verdict')},
    }


def action_run_monitor(params):
    """监查支持：等价 monitor_build.run_monitor（只读数据集）。"""
    datasets, err = _norm_datasets(params)
    if err:
        return _err('run_monitor', err)
    sae_log = params.get('sae_log')
    if sae_log is not None and not isinstance(sae_log, list):
        return _err('run_monitor', 'params.sae_log 应为行对象数组（USUBJID/AESTDTC/RPTDTC）')
    as_of = params.get('as_of')
    import monitor_build
    issues, summaries = monitor_build.run_monitor(
        datasets,
        sae_log=[dict(r) for r in sae_log] if sae_log else None,
        as_of=monitor_build.parse_iso_prefix(as_of) if as_of else None)
    n_err = sum(1 for i in issues if i['severity'] == 'Error')
    return {
        'status': 'ok', 'action': 'run_monitor', 'skill_version': SKILL_VERSION,
        'domains': sorted(datasets),
        'issues': issues, 'summaries': summaries,
        'summary': {'n_issues': len(issues), 'n_error': n_err},
    }


def action_run_cde44_checklist(params):
    """CDE 44 号 E4/E8 清单：等价 checklist_build.run_checklist。"""
    datasets, err = _norm_datasets(params)
    if err:
        return _err('run_cde44_checklist', err)
    audit_events = params.get('audit_events')
    if audit_events is not None and not isinstance(audit_events, list):
        return _err('run_cde44_checklist', 'params.audit_events 应为事件对象数组')
    import checklist_build
    import re as _re
    device_domains = params.get('device_domains')
    if device_domains is not None and not isinstance(device_domains, list):
        return _err('run_cde44_checklist', 'params.device_domains 应为字符串数组')
    metadata_re = None
    if params.get('metadata_vars'):
        try:
            metadata_re = _re.compile(str(params['metadata_vars']), _re.I)
        except _re.error as e:
            return _err('run_cde44_checklist', 'metadata_vars 正则无法编译：%s' % e)
    rows = checklist_build.run_checklist(
        datasets,
        audit_events=[dict(e) for e in audit_events] if audit_events else None,
        device_domains=device_domains, metadata_var_re=metadata_re)
    counts = {}
    for r in rows:
        counts[r['status']] = counts.get(r['status'], 0) + 1
    return {
        'status': 'ok', 'action': 'run_cde44_checklist',
        'skill_version': SKILL_VERSION,
        'rows': rows, 'counts': counts,
        'summary': {'n_gap': counts.get('GAP', 0),
                    'n_warning': counts.get('WARNING', 0)},
    }


def action_list_rules(params):
    def _family(rid):
        if rid == 'CORE':
            return 'core'
        if rid.startswith('DC.2'):
            return 'quality'
        return 'cross' if rid.startswith('DC.1') else 'single'
    rules = [{'rule_id': rid, 'name': RULES[rid][1], 'severity': RULES[rid][2],
              'family': _family(rid)}
             for rid in sorted(RULES)]
    return {'status': 'ok', 'action': 'list_rules', 'skill_version': SKILL_VERSION,
            'rules': rules, 'ruleset_digest': RULESET_DIGEST}


def action_ruleset_digest(params):
    return {'status': 'ok', 'action': 'ruleset_digest', 'skill_version': SKILL_VERSION,
            'ruleset_digest': RULESET_DIGEST}


_DISPATCH = {
    'run_checks': action_run_checks,
    'run_monitor': action_run_monitor,
    'run_cde44_checklist': action_run_cde44_checklist,
    'structure_check': action_structure_check,
    'list_rules': action_list_rules,
    'ruleset_digest': action_ruleset_digest,
}


def run_envelope(envelope):
    """单入口：请求信封 → 结果信封。未知 action / 结构错误 → status=error。"""
    if not isinstance(envelope, dict):
        return _err('(envelope)', '信封应为 JSON 对象')
    action = envelope.get('action', '')
    if action not in _DISPATCH:
        return _err(str(action), '未知 action：%s（可选 %s）'
                    % (action, ' / '.join(ACTIONS)))
    params = envelope.get('params') or {}
    if not isinstance(params, dict):
        return _err(action, 'params 应为对象')
    try:
        return _DISPATCH[action](params)
    except Exception as e:  # 服务端不许把堆栈抛给前端；错误文案不回显数据内容
        return _err(action, '引擎内部错误：%s: %s' % (type(e).__name__, str(e)[:200]))


def main():
    """本地自测入口：从 stdin 读信封 JSON，结果信封写 stdout（供联调）。"""
    import json
    envelope = json.load(sys.stdin)
    json.dump(run_envelope(envelope), sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write('\n')


if __name__ == '__main__':
    main()
