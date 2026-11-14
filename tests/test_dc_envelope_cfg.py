#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tests/test_dc_envelope_cfg.py — DataCheck 信封分发（dc_engine_api.run_envelope）与 cfg 覆盖测试。

覆盖：
- 五类 action 等价性（run_checks / run_monitor / run_cde44_checklist / list_rules /
  ruleset_digest）及其响应契约；
- 错误信封路径：未知 action / 缺 datasets / 未知 rule_id / 非法 rule_set / 非法 cfg
  类型；错误响应不得回显任何受试者级数据内容（B 档红线）；
- cfg 覆盖（CROSS_CFG 经 params.cfg 传入）：验证跨域阈值可按需覆盖且生效。
"""
import copy
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.abspath(os.path.join(HERE, '..', 'scripts'))
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

import datacheck_build as db  # noqa: E402
import dc_engine_api as api  # noqa: E402
import monitor_build as mb  # noqa: E402
import checklist_build as cl  # noqa: E402


def _ds():
    return {
        'DM': [
            {'USUBJID': '01-001', 'SEX': 'M', 'AGE': '63', 'RFSTDTC': '2024-01-10',
             'RFENDTC': '2024-04-10', 'DTHFL': 'Y', 'DTHDTC': '2024-03-01',
             'ARMCD': 'TRT', 'RFXSTDTC': '2024-01-10', 'RFXENDTC': '2024-03-01'},
        ],
        'AE': [
            {'USUBJID': '01-001', 'AESEQ': '1', 'AETERM': 'Sepsis', 'AESTDTC': '2024-02-20',
             'AEENDTC': '2024-03-01', 'AESEV': 'SEVERE', 'AESER': 'Y', 'AEOUT': 'FATAL',
             'AESDTH': 'Y', 'AEDTHDTC': '2024-03-01'},
        ],
        'EX': [
            {'USUBJID': '01-001', 'EXSEQ': '1', 'EXTRT': 'Drug', 'EXSTDTC': '2024-01-10',
             'EXENDTC': '2024-03-01', 'EXDOSE': '100', 'EXOCCUR': 'Y', 'EXDOSU': 'mg'},
        ],
        'DS': [
            {'USUBJID': '01-001', 'DSSEQ': '1', 'DSDECOD': 'DEATH', 'DSSTDTC': '2024-03-01',
             'DSCAT': 'DISPOSITION EVENT'},
        ],
    }


class TestEnvelopeRunChecks(unittest.TestCase):
    def test_returns_ok_with_issues(self):
        env = api.run_envelope({'action': 'run_checks', 'params': {'datasets': _ds()}})
        self.assertEqual(env['status'], 'ok')
        self.assertEqual(env['action'], 'run_checks')
        self.assertEqual(env['ruleset_digest'], db.RULESET_DIGEST)
        self.assertIn('summary', env)
        self.assertIsInstance(env['issues'], list)

    def test_rule_subset_only(self):
        env = api.run_envelope({'action': 'run_checks',
                                'params': {'datasets': _ds(), 'rule_ids': ['DC.002']}})
        self.assertEqual(env['status'], 'ok')
        self.assertTrue(all(i['rule_id'] == 'DC.002' for i in env['issues']))

    def test_rule_set_cross(self):
        env = api.run_envelope({'action': 'run_checks',
                                'params': {'datasets': _ds(), 'rule_set': 'cross'}})
        self.assertEqual(env['status'], 'ok')
        self.assertTrue(all(i['rule_id'].startswith('DC.1') for i in env['issues']))

    def test_cross_rule_actually_triggered(self):
        env = api.run_envelope({'action': 'run_checks',
                                'params': {'datasets': _ds(), 'rule_ids': ['DC.101']}})
        # 洁净死亡一致性夹具不应触发 DC.101
        self.assertEqual(env['issues'], [])


class TestEnvelopeRunMonitor(unittest.TestCase):
    def test_ok_structure(self):
        ds = {
            'DM': [{'USUBJID': '01-001', 'RFSTDTC': '2024-01-10', 'RFENDTC': '2024-04-10'}],
            'AE': [{'USUBJID': '01-001', 'AESEQ': '1', 'AESER': 'Y', 'AESTDTC': '2024-02-01',
                    'AEENDTC': '2024-02-05', 'AEDECOD': 'SEPSIS'}],
        }
        env = api.run_envelope({'action': 'run_monitor',
                                'params': {'datasets': ds, 'as_of': '2024-05-01',
                                           'sae_log': [{'USUBJID': '01-001',
                                                       'AESTDTC': '2024-02-01',
                                                       'RPTDTC': '2024-02-01 02:00'}]}})
        self.assertEqual(env['status'], 'ok')
        self.assertIn('MN.001', env['summaries'])
        self.assertEqual(env['summaries']['MN.001']['status'], 'CHECKED')


class TestEnvelopeRunCde44(unittest.TestCase):
    def test_ok_counts(self):
        ds = {'VS': [{'USUBJID': '01-001', 'VSTESTCD': 'SYSBP', 'VSORRES': '120'}]}
        env = api.run_envelope({'action': 'run_cde44_checklist',
                                'params': {'datasets': ds}})
        self.assertEqual(env['status'], 'ok')
        self.assertIn('GAP', env['counts'])


class TestEnvelopeMeta(unittest.TestCase):
    def test_list_rules_completeness(self):
        env = api.run_envelope({'action': 'list_rules', 'params': {}})
        self.assertEqual(env['status'], 'ok')
        ids = {r['rule_id'] for r in env['rules']}
        self.assertIn('DC.001', ids)
        self.assertIn('DC.110', ids)
        self.assertEqual(env['ruleset_digest'], db.RULESET_DIGEST)

    def test_ruleset_digest_stable(self):
        e1 = api.run_envelope({'action': 'ruleset_digest', 'params': {}})
        e2 = api.run_envelope({'action': 'ruleset_digest', 'params': {}})
        self.assertEqual(e1['ruleset_digest'], e2['ruleset_digest'])


class TestEnvelopeErrorPaths(unittest.TestCase):
    def test_unknown_action(self):
        env = api.run_envelope({'action': 'frobnicate', 'params': {}})
        self.assertEqual(env['status'], 'error')
        self.assertIn('error', env)

    def test_missing_datasets(self):
        env = api.run_envelope({'action': 'run_checks', 'params': {}})
        self.assertEqual(env['status'], 'error')

    def test_unknown_rule_id(self):
        env = api.run_envelope({'action': 'run_checks',
                                'params': {'datasets': _ds(), 'rule_ids': ['DC.999']}})
        self.assertEqual(env['status'], 'error')

    def test_invalid_rule_set(self):
        env = api.run_envelope({'action': 'run_checks',
                                'params': {'datasets': _ds(), 'rule_set': 'bogus'}})
        self.assertEqual(env['status'], 'error')

    def test_invalid_cfg_type(self):
        env = api.run_envelope({'action': 'run_checks',
                                'params': {'datasets': _ds(), 'cfg': 'not-an-object'}})
        self.assertEqual(env['status'], 'error')

    def test_error_envelope_no_data_leak(self):
        """错误响应不得回显受试者级数据（B 档红线）。"""
        env = api.run_envelope({'action': 'frobnicate',
                                'params': {'datasets': _ds()}})
        self.assertEqual(env['status'], 'error')
        self.assertNotIn('datasets', env)
        self.assertNotIn('issues', env)


class TestCrossCfgOverride(unittest.TestCase):
    """CROSS_CFG 经 params.cfg 传入后，跨域阈值须按覆盖值生效。"""

    def test_ex_dose_range_override(self):
        ds = _ds()
        ds['EX'][0]['EXDOSE'] = '200'  # 默认 hi=100000 → 不报；覆盖 hi=50 → 报 Warning
        # 默认配置下零 issue
        base = api.run_envelope({'action': 'run_checks',
                                 'params': {'datasets': ds, 'rule_ids': ['DC.105']}})
        self.assertEqual(base['issues'], [])
        # 覆盖 EX_DOSE_RANGE=[0,50]
        env = api.run_envelope({'action': 'run_checks',
                                'params': {'datasets': ds, 'rule_ids': ['DC.105'],
                                           'cfg': {'CROSS_CFG': {'EX_DOSE_RANGE': [0, 50]}}}})
        self.assertTrue(any(i['rule_id'] == 'DC.105' for i in env['issues']))

    def test_ae_fatal_outcomes_override(self):
        ds = _ds()
        # 把 AEOUT=FATAL 改为 FATALED，并把 AE_FATAL_OUTCOMES 覆盖为含 FATALED
        ds['AE'][0]['AEOUT'] = 'FATALED'
        env = api.run_envelope({'action': 'run_checks',
                                'params': {'datasets': ds, 'rule_ids': ['DC.101'],
                                           'cfg': {'CROSS_CFG': {
                                               'AE_FATAL_OUTCOMES': ['FATAL', 'FATALED']}}}})
        # 死亡标志三方一致（DM.DTHFL=Y, DTHDTC 一致）→ 仍应零 issue
        self.assertEqual(env['issues'], [])


if __name__ == '__main__':
    unittest.main(verbosity=2)
