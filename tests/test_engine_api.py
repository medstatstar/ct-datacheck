#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tests/test_engine_api.py — 引擎函数化分层（coze 后端本地侧预研 · G14）。

覆盖：
- 信封分发与直接引擎调用的结果等价性（run_checks / run_monitor /
  run_cde44_checklist / list_rules / ruleset_digest）；
- rule_ids 口径与 CLI 一致（strip+upper 先于未知校验）；
- 错误信封路径（结构错误 / 未知 action / 未知规则 / 引擎内部异常
  不回显堆栈与数据内容）；
- run_local 不经网络直通（客户端复用本层的本地降级通道）。
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.abspath(os.path.join(HERE, '..', 'scripts'))
ADAPTERS = os.path.abspath(os.path.join(HERE, '..', 'adapters'))
for p in (SCRIPTS, ADAPTERS):
    if p not in sys.path:
        sys.path.insert(0, p)

import datacheck_build as db  # noqa: E402
import dc_engine_api as api  # noqa: E402
import monitor_build as mb  # noqa: E402
import checklist_build as cl  # noqa: E402


def _sample_datasets():
    """最小夹具：DM + AE；AE 含一条可预期的 DC.002 主键重复。"""
    ds = {
        'DM': [
            {'STUDYID': 'S', 'DOMAIN': 'DM', 'USUBJID': '01-001',
             'SUBJID': '001', 'SITEID': 'S01', 'AGE': '63', 'SEX': 'M'},
            {'STUDYID': 'S', 'DOMAIN': 'DM', 'USUBJID': '01-002',
             'SUBJID': '002', 'SITEID': 'S01', 'AGE': '58', 'SEX': 'F'},
        ],
        'AE': [
            {'STUDYID': 'S', 'DOMAIN': 'AE', 'USUBJID': '01-001',
             'AESEQ': '1', 'AETERM': '乏力', 'AESER': 'N'},
            {'STUDYID': 'S', 'DOMAIN': 'AE', 'USUBJID': '01-001',
             'AESEQ': '1', 'AETERM': '皮疹', 'AESER': 'N'},
        ],
    }
    return ds


class TestRunChecksEquivalence(unittest.TestCase):
    """信封 run_checks 与直接调 run_checks 完全等价。"""

    def test_all_rules_equivalent(self):
        ds = _sample_datasets()
        direct = db.run_checks({d: [dict(r) for r in rows] for d, rows in ds.items()},
                               list(db.RULE_SETS['all']), cfg=db.load_cfg(None))
        env = api.run_envelope({'action': 'run_checks',
                                'params': {'datasets': ds}})
        self.assertEqual(env['status'], 'ok')
        self.assertEqual(env['issues'], direct)
        self.assertEqual(env['summary']['n_issues'], len(direct))
        self.assertEqual(env['ruleset_digest'], db.RULESET_DIGEST)

    def test_rule_ids_subset_equivalent(self):
        ds = _sample_datasets()
        direct = db.run_checks({d: [dict(r) for r in rows] for d, rows in ds.items()},
                               ['DC.002'], cfg=db.load_cfg(None))
        env = api.run_envelope({'action': 'run_checks',
                                'params': {'datasets': ds, 'rule_ids': ['DC.002']}})
        self.assertEqual(env['status'], 'ok')
        self.assertEqual(env['issues'], direct)
        # 信封只跑子集时不得泄漏其他规则结果
        self.assertTrue(all(i['rule_id'] == 'DC.002' for i in env['issues']))

    def test_rule_ids_lowercase_normalized_like_cli(self):
        """CLI 口径：先 strip+upper 再校验——小写 'dc.002' 必须被接受。"""
        ds = _sample_datasets()
        env_upper = api.run_envelope(
            {'action': 'run_checks', 'params': {'datasets': ds,
                                                'rule_ids': ['dc.002']}})
        env_lower = api.run_envelope(
            {'action': 'run_checks', 'params': {'datasets': ds,
                                                'rule_ids': [' DC.002 ']}})
        self.assertEqual(env_upper['status'], 'ok')
        self.assertEqual(env_upper['issues'], env_lower['issues'])
        self.assertTrue(env_upper['issues'])

    def test_rule_set_selects_subset(self):
        env = api.run_envelope({'action': 'run_checks',
                                'params': {'datasets': _sample_datasets(),
                                           'rule_set': 'core'}})
        self.assertEqual(env['status'], 'ok')
        self.assertTrue(all(i['rule_id'].startswith('CORE') for i in env['issues']))

    def test_cfg_override_merges_builtin(self):
        """params.cfg 覆盖层叠加内置默认（顶层浅合并）：RANGE_SPECS 收紧后
        DM.AGE 越界新增 DC.003，其余规则不受影响（信封口径对齐 CLI --rules）。"""
        ds = _sample_datasets()
        base = api.run_envelope({'action': 'run_checks',
                                 'params': {'datasets': ds}})
        self.assertEqual(base['status'], 'ok')
        base_ids = [i['rule_id'] for i in base['issues']]
        self.assertNotIn('DC.003', base_ids)
        # JSON 传输后 tuple 变 list——引擎须同样接受（lo, hi, sev 解包）
        off = api.run_envelope({'action': 'run_checks', 'params': {
            'datasets': ds,
            'cfg': {'RANGE_SPECS': {'DM': {'AGE': [0, 10, 'Error']}}}}})
        self.assertEqual(off['status'], 'ok')
        off_ids = [i['rule_id'] for i in off['issues']]
        self.assertEqual(off_ids.count('DC.003'), 2)  # AGE=63 / AGE=58 均越界
        for rid in base_ids:  # 原有问题不被顶层合并冲掉
            self.assertIn(rid, off_ids)


class TestRunChecksErrors(unittest.TestCase):
    def test_datasets_missing(self):
        env = api.run_envelope({'action': 'run_checks', 'params': {}})
        self.assertEqual(env['status'], 'error')
        self.assertIn('datasets', env['error'])

    def test_datasets_empty(self):
        env = api.run_envelope({'action': 'run_checks', 'params': {'datasets': {}}})
        self.assertEqual(env['status'], 'error')

    def test_dataset_rows_not_list(self):
        env = api.run_envelope({'action': 'run_checks',
                                'params': {'datasets': {'DM': {'a': 1}}}})
        self.assertEqual(env['status'], 'error')
        self.assertIn('行对象数组', env['error'])

    def test_rule_ids_not_list(self):
        env = api.run_envelope({'action': 'run_checks',
                                'params': {'datasets': _sample_datasets(),
                                           'rule_ids': 'DC.002'}})
        self.assertEqual(env['status'], 'error')

    def test_rule_ids_unknown(self):
        env = api.run_envelope({'action': 'run_checks',
                                'params': {'datasets': _sample_datasets(),
                                           'rule_ids': ['DC.999']}})
        self.assertEqual(env['status'], 'error')
        self.assertIn('DC.999', env['error'])

    def test_rule_set_unknown(self):
        env = api.run_envelope({'action': 'run_checks',
                                'params': {'datasets': _sample_datasets(),
                                           'rule_set': 'nope'}})
        self.assertEqual(env['status'], 'error')
        self.assertIn('rule_set', env['error'])

    def test_cfg_not_dict(self):
        env = api.run_envelope({'action': 'run_checks',
                                'params': {'datasets': _sample_datasets(),
                                           'cfg': 'oops'}})
        self.assertEqual(env['status'], 'error')


class TestEnvelopeEnvelopeLevel(unittest.TestCase):
    """信封级错误（早于 action 分发）。"""

    def test_envelope_not_dict(self):
        env = api.run_envelope(['not', 'a', 'dict'])
        self.assertEqual(env['status'], 'error')

    def test_unknown_action(self):
        env = api.run_envelope({'action': 'fly_me_to_the_moon', 'params': {}})
        self.assertEqual(env['status'], 'error')
        self.assertIn('未知 action', env['error'])

    def test_params_not_dict(self):
        env = api.run_envelope({'action': 'list_rules', 'params': 'x'})
        self.assertEqual(env['status'], 'error')

    def test_internal_exception_no_stack_no_data(self):
        """引擎内部异常 → error 文案只含异常类型+前 200 字符；不回显堆栈。"""
        orig = api.run_checks

        def boom(datasets, rule_ids=None, cfg=None):
            raise RuntimeError('A' * 500)  # 模拟冗长内部消息

        api.run_checks = boom
        try:
            env = api.run_envelope({'action': 'run_checks',
                                    'params': {'datasets': _sample_datasets()}})
        finally:
            api.run_checks = orig
        self.assertEqual(env['status'], 'error')
        self.assertIn('引擎内部错误', env['error'])
        self.assertIn('RuntimeError', env['error'])
        # 消息截断至 200 字符，不回显堆栈
        self.assertNotIn('A' * 201, env['error'])
        self.assertNotIn('Traceback', env['error'])

    def test_error_envelope_schema(self):
        env = api.run_envelope({'action': 'nope', 'params': {}})
        self.assertIn('status', env)
        self.assertIn('action', env)
        self.assertIn('skill_version', env)
        self.assertIn('error', env)
        self.assertEqual(env['skill_version'], db.SKILL_VERSION)


class TestRunMonitorAndChecklistEquivalence(unittest.TestCase):
    def test_monitor_equivalent(self):
        ds = _sample_datasets()
        direct_issues, direct_sum = mb.run_monitor(
            {d: [dict(r) for r in rows] for d, rows in ds.items()})
        env = api.run_envelope({'action': 'run_monitor',
                                'params': {'datasets': ds}})
        self.assertEqual(env['status'], 'ok')
        self.assertEqual(env['issues'], direct_issues)
        self.assertEqual(env['summaries'], direct_sum)
        self.assertEqual(env['summary']['n_issues'], len(direct_issues))

    def test_monitor_sae_log(self):
        ds = _sample_datasets()
        sae = [{'USUBJID': '01-001', 'AESTDTC': '2026-01-05', 'RPTDTC': '2026-03-02'}]
        direct_issues, _ = mb.run_monitor(
            {d: [dict(r) for r in rows] for d, rows in ds.items()},
            sae_log=[dict(r) for r in sae])
        env = api.run_envelope({'action': 'run_monitor',
                                'params': {'datasets': ds, 'sae_log': sae}})
        self.assertEqual(env['status'], 'ok')
        self.assertEqual(env['issues'], direct_issues)

    def test_monitor_sae_log_not_list(self):
        env = api.run_envelope({'action': 'run_monitor',
                                'params': {'datasets': _sample_datasets(),
                                           'sae_log': 'oops'}})
        self.assertEqual(env['status'], 'error')

    def test_cde44_checklist_equivalent(self):
        ds = _sample_datasets()
        audit = [{'eventId': 'E1', 'eventType': 'update', 'utcTs': '2026-01-01T00:00:00Z',
                  'actor': 'dm', 'reason': 'SAE update'},
                 {'eventId': 'E1', 'eventType': 'update', 'utcTs': '2026-01-02T00:00:00Z',
                  'actor': 'dm', 'reason': 'retry'}]
        direct = cl.run_checklist(
            {d: [dict(r) for r in rows] for d, rows in ds.items()},
            audit_events=[dict(e) for e in audit],
            device_domains=['DA'], metadata_var_re=None)
        env = api.run_envelope({'action': 'run_cde44_checklist',
                                'params': {'datasets': ds,
                                           'audit_events': audit,
                                           'device_domains': ['DA']}})
        self.assertEqual(env['status'], 'ok')
        self.assertEqual(env['rows'], direct)
        self.assertEqual(sum(env['counts'].values()), len(direct))

    def test_cde44_audit_events_not_list(self):
        env = api.run_envelope({'action': 'run_cde44_checklist',
                                'params': {'datasets': _sample_datasets(),
                                           'audit_events': 'oops'}})
        self.assertEqual(env['status'], 'error')

    def test_cde44_device_domains_not_list(self):
        env = api.run_envelope({'action': 'run_cde44_checklist',
                                'params': {'datasets': _sample_datasets(),
                                           'device_domains': 'DA'}})
        self.assertEqual(env['status'], 'error')

    def test_cde44_metadata_vars_bad_regex(self):
        env = api.run_envelope({'action': 'run_cde44_checklist',
                                'params': {'datasets': _sample_datasets(),
                                           'metadata_vars': '([unclosed'}})
        self.assertEqual(env['status'], 'error')
        self.assertIn('正则', env['error'])

    def test_cde44_device_domains_absent_ok(self):
        """device_domains 缺省（None）不报错：夹具无设备域时清单不硬失败。"""
        env = api.run_envelope({'action': 'run_cde44_checklist',
                                'params': {'datasets': _sample_datasets()}})
        self.assertEqual(env['status'], 'ok')


class TestListRulesAndDigest(unittest.TestCase):
    def test_list_rules(self):
        env = api.run_envelope({'action': 'list_rules', 'params': {}})
        self.assertEqual(env['status'], 'ok')
        self.assertEqual(len(env['rules']), len(db.RULES))
        ids = [r['rule_id'] for r in env['rules']]
        self.assertEqual(ids, sorted(ids))
        for r in env['rules']:
            self.assertEqual(r['name'], db.RULES[r['rule_id']][1])
            self.assertEqual(r['severity'], db.RULES[r['rule_id']][2])

    def test_ruleset_digest_deterministic(self):
        env = api.run_envelope({'action': 'ruleset_digest', 'params': {}})
        self.assertEqual(env['ruleset_digest'], db.RULESET_DIGEST)
        again = api.run_envelope({'action': 'ruleset_digest', 'params': {}})
        self.assertEqual(again['ruleset_digest'], env['ruleset_digest'])

    def test_actions_enum_matches_dispatch(self):
        self.assertEqual(set(api.ACTIONS), set(api._DISPATCH))


class TestRunLocal(unittest.TestCase):
    """run_local（客户端本地降级通道）不经网络，信封直通。"""

    def setUp(self):
        import coze_client
        self.cc = coze_client

    def test_local_digest(self):
        env = self.cc.run_local('ruleset_digest', {})
        self.assertEqual(env['status'], 'ok')
        self.assertEqual(env['ruleset_digest'], db.RULESET_DIGEST)

    def test_local_run_checks_equivalent(self):
        ds = _sample_datasets()
        env = self.cc.run_local('run_checks', {'datasets': ds})
        direct = db.run_checks({d: [dict(r) for r in rows] for d, rows in ds.items()},
                               list(db.RULE_SETS['all']), cfg=db.load_cfg(None))
        self.assertEqual(env['status'], 'ok')
        self.assertEqual(env['issues'], direct)

    def test_local_unknown_action(self):
        env = self.cc.run_local('nope', {})
        self.assertEqual(env['status'], 'error')


if __name__ == '__main__':
    unittest.main()
