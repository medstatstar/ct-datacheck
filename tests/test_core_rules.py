#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tests/test_core_rules.py — CORE 引擎规则修正回归（v0.6.0）。

黄金夹具（CDISCPilot01）暴露的两处真实缺陷的回归防护：
- CORE-001 曾对无 DOMAIN 列的 SUPPxx 域逐行误报（64403 条）——SUPP 域按
  SDTMIG v3.4 携带 RDOMAIN 而非 DOMAIN；
- CORE-002 曾按裸 USUBJID 判重，把事件/发现域同一受试者多条记录误报为重复
  （SE/DS 全量误报）——规则本意为 (USUBJID, *SEQ) 组合唯一。

另覆盖：SUPP 完整键（USUBJID, IDVAR, IDVARVAL, QNAM）判重、无 SEQ 域跳过、
DM 由 DC.002 承担不重复判重。
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, '..', 'scripts')))

from datacheck_build import run_checks, RULES  # noqa: E402


def _core_issues(datasets, rule_prefix):
    return [i for i in run_checks(datasets, rule_ids=['CORE'])
            if i['rule_id'].startswith(rule_prefix)]


class TestCore001DomainVar(unittest.TestCase):
    """CORE-001：DOMAIN 变量存在性（SUPPxx 用 RDOMAIN）。"""

    def test_normal_domain_clean(self):
        ds = {'DM': [{'STUDYID': 'S', 'DOMAIN': 'DM', 'USUBJID': '01-001'}]}
        self.assertEqual(_core_issues(ds, 'CORE-001'), [])

    def test_normal_domain_blank_domain_fires(self):
        ds = {'DM': [{'STUDYID': 'S', 'DOMAIN': '', 'USUBJID': '01-001'}]}
        iss = _core_issues(ds, 'CORE-001')
        self.assertEqual(len(iss), 1)
        self.assertEqual(iss[0]['variable'], 'DOMAIN')

    def test_supp_domain_with_rdomain_no_false_positive(self):
        """SUPPxx 无 DOMAIN 列、RDOMAIN 已填——不得逐行误报（v0.6.0 修复点）。"""
        ds = {'SUPPLB': [{'STUDYID': 'S', 'RDOMAIN': 'LB', 'USUBJID': '01-001',
                          'IDVAR': 'LBSEQ', 'IDVARVAL': '1', 'QNAM': 'LBTMSHI'}]}
        self.assertEqual(_core_issues(ds, 'CORE-001'), [])

    def test_supp_domain_blank_rdomain_fires(self):
        ds = {'SUPPLB': [{'STUDYID': 'S', 'RDOMAIN': '', 'USUBJID': '01-001',
                          'IDVAR': 'LBSEQ', 'IDVARVAL': '1', 'QNAM': 'LBTMSHI'}]}
        iss = _core_issues(ds, 'CORE-001')
        self.assertEqual(len(iss), 1)
        self.assertEqual(iss[0]['variable'], 'RDOMAIN')

    def test_domain_var_value_mismatched_not_checked(self):
        """CORE-001 只管存在且非空；DOMAIN 值与文件名/域代码不一致不属本规则。"""
        ds = {'DM': [{'DOMAIN': 'XX', 'USUBJID': '01-001'}]}
        self.assertEqual(_core_issues(ds, 'CORE-001'), [])


class TestCore002KeyUniqueness(unittest.TestCase):
    """CORE-002：(USUBJID, *SEQ) 组合唯一（事件域多记录不误报）。"""

    def test_event_domain_multiple_records_same_subject_ok(self):
        """同一受试者多条 AE 记录但 SEQ 不同——不得误报（v0.6.0 修复点）。"""
        ds = {'AE': [
            {'USUBJID': '01-001', 'AESEQ': '1', 'DOMAIN': 'AE'},
            {'USUBJID': '01-001', 'AESEQ': '2', 'DOMAIN': 'AE'},
            {'USUBJID': '01-001', 'AESEQ': '3', 'DOMAIN': 'AE'},
        ]}
        self.assertEqual(_core_issues(ds, 'CORE-002'), [])

    def test_duplicate_key_pair_fires(self):
        ds = {'AE': [
            {'USUBJID': '01-001', 'AESEQ': '1', 'DOMAIN': 'AE'},
            {'USUBJID': '01-001', 'AESEQ': '1', 'DOMAIN': 'AE'},
        ]}
        iss = _core_issues(ds, 'CORE-002')
        self.assertEqual(len(iss), 1)
        self.assertEqual(iss[0]['variable'], 'USUBJID+AESEQ')

    def test_supp_full_key_distinct_qnam_ok(self):
        """SUPP：同一 (USUBJID,IDVAR,IDVARVAL) 挂多个 QNAM 属正常。"""
        ds = {'SUPPLB': [
            {'USUBJID': '01-001', 'IDVAR': 'LBSEQ', 'IDVARVAL': '1', 'QNAM': 'LBTMSHI'},
            {'USUBJID': '01-001', 'IDVAR': 'LBSEQ', 'IDVARVAL': '1', 'QNAM': 'LBTMSLO'},
        ]}
        self.assertEqual(_core_issues(ds, 'CORE-002'), [])

    def test_supp_duplicate_full_key_fires(self):
        ds = {'SUPPLB': [
            {'USUBJID': '01-001', 'IDVAR': 'LBSEQ', 'IDVARVAL': '1', 'QNAM': 'LBTMSHI'},
            {'USUBJID': '01-001', 'IDVAR': 'LBSEQ', 'IDVARVAL': '1', 'QNAM': 'LBTMSHI'},
        ]}
        iss = _core_issues(ds, 'CORE-002')
        self.assertEqual(len(iss), 1)
        self.assertEqual(iss[0]['variable'], 'USUBJID+IDVAR+IDVARVAL+QNAM')

    def test_domain_without_seq_skipped(self):
        """无 SEQ 键可判的域（如 RELREC 结构）跳过，不崩不误报。"""
        ds = {'RELREC': [{'USUBJID': '01-001', 'RDOMAIN': 'AE', 'IDVAR': 'AESEQ'}]}
        self.assertEqual(_core_issues(ds, 'CORE-002'), [])

    def test_dm_handled_by_dc002(self):
        """DM 主键唯一由 DC.002 承担，CORE-002 不重复判。"""
        ds = {'DM': [{'USUBJID': '01-001', 'DOMAIN': 'DM'},
                     {'USUBJID': '01-001', 'DOMAIN': 'DM'}]}
        self.assertEqual(_core_issues(ds, 'CORE-002'), [])
        dc002 = [i for i in run_checks(ds, rule_ids=['DC.002'])
                 if i['rule_id'] == 'DC.002']
        self.assertTrue(dc002, 'DC.002 应报 DM 重复主键')

    def test_rules_registry_intact(self):
        self.assertIn('CORE', RULES)


if __name__ == '__main__':
    unittest.main(verbosity=2)
