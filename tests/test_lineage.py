#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ct-datacheck §22 治理回归测试：LINEAGE / 诚实分类 / ALCOA+ 审计侧车（G8/G9/G10）。

依据 ct-base/BASE.md §22.3（三层 QC + LINEAGE + 可复现）、§22.5（ALCOA+ 审计，
assets/audit_event.schema.json）与 references/ai_asset_metadata.md。
测试数据：合成 fixture（零真实 PII，符合 ct-base §17.5）。
运行：C:/Tools/anaconda3/python.exe tests/test_lineage.py
"""
import csv
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'scripts'))
from datacheck_build import (  # noqa: E402
    run_checks, enrich_issues, resolve_rule_provenance, classify_finding,
    RULES, RULE_PROVENANCE, RULESET_DIGEST, write_lineage, append_audit_event,
    main,
)


def _write_csv(path, rows, fieldnames):
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for r in rows:
            w.writerow(r)


def _fixture_dir():
    """构造带植入缺陷的合成 SDTM fixture（DM 缺 AGE；AE 日期逆序）。"""
    d = tempfile.mkdtemp(prefix='dc_lineage_')
    _write_csv(os.path.join(d, 'sdtm_dm.csv'),
               [{'DOMAIN': 'DM', 'USUBJID': 'ST-01-001', 'AGE': '55', 'SEX': 'M',
                 'ARMCD': 'P', 'RFSTDTC': '2024-01-01'},
                {'DOMAIN': 'DM', 'USUBJID': 'ST-01-002', 'AGE': '', 'SEX': 'F',
                 'ARMCD': 'A', 'RFSTDTC': '2024-01-03'}],
               ['DOMAIN', 'USUBJID', 'AGE', 'SEX', 'ARMCD', 'RFSTDTC'])
    _write_csv(os.path.join(d, 'sdtm_ae.csv'),
               [{'DOMAIN': 'AE', 'USUBJID': 'ST-01-001', 'AESEQ': '1',
                 'AESTDTC': '2024-02-01', 'AEENDTC': '2024-01-20', 'AESER': 'N'},
                {'DOMAIN': 'AE', 'USUBJID': 'ST-01-002', 'AESEQ': '1',
                 'AESTDTC': '2024-02-05', 'AEENDTC': '', 'AESER': 'YES'}],
               ['DOMAIN', 'USUBJID', 'AESEQ', 'AESTDTC', 'AEENDTC', 'AESER'])
    return d


# audit_event.schema.json（ct-base §22.5）required 字段
AUDIT_REQUIRED = [
    'eventId', 'timestamp', 'actorId', 'actorType', 'actorRole', 'action',
    'entity', 'namespace', 'stepId', 'basis', 'processDefinitionVersion',
    'inputSnapshot', 'outputSnapshot',
]


class TestProvenance(unittest.TestCase):
    """G8：规则出处分辨（静态表 + CORE 运行时解析）。"""

    def test_all_rules_have_provenance(self):
        """每条已注册规则（DC + CORE 前缀）均可解析出非空出处。"""
        for rid in RULES:
            prov = resolve_rule_provenance(rid)
            self.assertTrue(prov.get('ref'), f"{rid} 缺出处 ref")
            self.assertTrue(prov.get('standard'), f"{rid} 缺 standard")

    def test_core_provenance_from_cache(self):
        prov = resolve_rule_provenance('CORE-001')
        self.assertIn('CDISC CORE', prov.get('standard', ''))
        self.assertTrue(prov.get('cache'))

    def test_unknown_rule_marks_official_verify(self):
        prov = resolve_rule_provenance('DC.999')
        self.assertIn('官方核实', prov.get('ref', ''))

    def test_ruleset_digest_deterministic(self):
        self.assertEqual(len(RULESET_DIGEST), 12)
        self.assertTrue(all(c in '0123456789abcdef' for c in RULESET_DIGEST))


class TestClassify(unittest.TestCase):
    """G9：诚实三分类（data_bug / gap；harness 由运行级事件承载，不预置规则）。"""

    def test_deterministic_rules_are_data_bug(self):
        self.assertEqual(classify_finding('DC.001'), 'data_bug')
        self.assertEqual(classify_finding('DC.101'), 'data_bug')

    def test_heuristic_rules_are_gap(self):
        self.assertEqual(classify_finding('DC.019'), 'gap')
        self.assertEqual(classify_finding('DC.020'), 'gap')
        self.assertEqual(classify_finding('DC.021'), 'gap')

    def test_core_by_check_type(self):
        self.assertEqual(classify_finding('CORE-001', 'structure'), 'data_bug')
        self.assertEqual(classify_finding('CORE-001', 'uniqueness'), 'data_bug')
        self.assertEqual(classify_finding('CORE-001', 'consistency'), 'data_bug')
        self.assertEqual(classify_finding('CORE-999', 'plausibility'), 'gap')

    def test_enrich_backward_compatible(self):
        """旧形态 issue（无新字段）被补齐；显式值不被覆盖。"""
        issues = [{'rule_id': 'DC.001', 'domain': 'DM', 'usubjid': 'S-1',
                   'variable': 'AGE', 'severity': 'Error', 'message': 'x'},
                  {'rule_id': 'DC.019', 'domain': 'LB', 'usubjid': 'S-1',
                   'variable': 'LBORRES', 'severity': 'Warning', 'message': 'y',
                   'finding_class': 'data_bug'}]
        enrich_issues(issues)
        self.assertEqual(issues[0]['finding_class'], 'data_bug')
        self.assertTrue(issues[0]['rule_ref'])
        self.assertIn('SDTMIG', issues[0]['rule_ref'])
        self.assertEqual(issues[1]['finding_class'], 'data_bug')  # 显式值不被覆盖


class TestEndToEnd(unittest.TestCase):
    """CLI 端到端：qc_issues.csv 新列 + lineage.json + audit_trail.json。"""

    def setUp(self):
        self.data_dir = _fixture_dir()
        self.out_dir = tempfile.mkdtemp(prefix='dc_out_')
        self._argv = sys.argv
        sys.argv = ['datacheck_build.py', '--data', self.data_dir,
                    '--out', self.out_dir, '--rule-ids', 'DC.001,DC.004,DC.007']
        try:
            main()
        finally:
            sys.argv = self._argv

    def test_qc_issues_columns(self):
        with open(os.path.join(self.out_dir, 'qc_issues.csv'), encoding='utf-8') as f:
            reader = csv.reader(f)
            header = next(reader)
        for col in ('finding_class', 'rule_ref', 'value'):
            self.assertIn(col, header)

    def test_lineage_json(self):
        with open(os.path.join(self.out_dir, 'lineage.json'), encoding='utf-8') as f:
            doc = json.load(f)
        self.assertEqual(doc['artifact'], 'lineage')
        self.assertEqual(doc['skill'], 'ct-datacheck')
        self.assertEqual(doc['engine']['model_version'], RULESET_DIGEST)
        self.assertTrue(doc['engine']['deterministic'])
        self.assertTrue(doc['human_review']['required'])
        self.assertTrue(doc['input_data_quality']['datasets'])
        with open(os.path.join(self.out_dir, 'qc_issues.csv'), encoding='utf-8') as f:
            n_issues = sum(1 for _ in csv.DictReader(f))
        self.assertEqual(len(doc['lineage']), n_issues)
        for item in doc['lineage']:
            self.assertIn('domain', item['cell'])
            self.assertIn('variable', item['cell'])
            self.assertIn('usubjid', item['cell'])
            self.assertTrue(item['rule']['rule_id'])
            self.assertTrue(item['source']['standard'] or item['source']['ref'])

    def test_audit_schema_fields(self):
        with open(os.path.join(self.out_dir, 'audit_trail.json'), encoding='utf-8') as f:
            events = json.load(f)
        self.assertIsInstance(events, list)
        self.assertEqual(len(events), 1)
        ev = events[0]
        for key in AUDIT_REQUIRED:
            self.assertIn(key, ev, f"audit 缺 schema required 字段 {key}")
        self.assertTrue(ev['basis'], "basis 禁止为空（§22.5 Accurate）")
        self.assertIn('ct-datacheck v', ev['processDefinitionVersion'])
        self.assertEqual(ev['controlMode'], 'CM0')
        self.assertEqual(ev['actorType'], 'script')
        # additionalProperties: false —— 只允许 schema 内字段
        allowed = set(AUDIT_REQUIRED) | {'description', 'basisRef', 'verdict', 'controlMode'}
        self.assertTrue(set(ev) <= allowed, f"越界字段：{set(ev) - allowed}")
        # 输入快照带 sha256（Original）
        self.assertTrue(ev['inputSnapshot']['files'])
        self.assertIn('sha256', ev['inputSnapshot']['files'][0])

    def test_append_is_append_only(self):
        """第二次运行追加而非覆盖。"""
        out2 = tempfile.mkdtemp(prefix='dc_out2_')
        issues = [{'rule_id': 'DC.001', 'domain': 'DM', 'usubjid': 'S-1',
                   'variable': 'AGE', 'severity': 'Error', 'message': 'x'}]
        enrich_issues(issues)
        path = os.path.join(out2, 'audit_trail.json')
        append_audit_event(path, issues, {'DM': []}, ['DC.001'], args=None)
        append_audit_event(path, issues, {'DM': []}, ['DC.001'], args=None)
        with open(path, encoding='utf-8') as f:
            events = json.load(f)
        self.assertEqual(len(events), 2)
        self.assertNotEqual(events[0]['eventId'], events[1]['eventId'])


class TestOptOut(unittest.TestCase):
    """--no-lineage / --no-audit 关闭开关。"""

    def test_no_lineage_no_audit(self):
        data_dir = _fixture_dir()
        out_dir = tempfile.mkdtemp(prefix='dc_noout_')
        argv = sys.argv
        sys.argv = ['x', '--data', data_dir, '--out', out_dir,
                    '--rule-ids', 'DC.001', '--no-lineage', '--no-audit']
        try:
            main()
        finally:
            sys.argv = argv
        self.assertTrue(os.path.exists(os.path.join(out_dir, 'qc_issues.csv')))
        self.assertFalse(os.path.exists(os.path.join(out_dir, 'lineage.json')))
        self.assertFalse(os.path.exists(os.path.join(out_dir, 'audit_trail.json')))


if __name__ == '__main__':
    unittest.main(verbosity=2)
