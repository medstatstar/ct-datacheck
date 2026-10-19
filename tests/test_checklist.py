#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tests/test_checklist.py — ct-datacheck CDE 44 号 E4/E8 清单引擎测试。

覆盖：E4 设备元数据存在性（PASS/GAP/N-A/自定义域与正则）、
E8.1 审计侧车完整性（UNAVAILABLE/PASS/重复 eventId/缺字段）、
E8.2 周期评审与异常检出（单次 UNAVAILABLE/平稳 PASS/跃升 WARNING/边界不报）、
CLI 端到端（产物 + 退出码 + preview）与主 CLI 委派（默认 out/cde44 + 审计回写）。
"""
import csv
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, '..', 'scripts')
sys.path.insert(0, os.path.abspath(SCRIPTS))
sys.path.insert(0, os.path.abspath(HERE))

import checklist_build as cl  # noqa: E402


def _write_csv(path, header, rows):
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def _mk_event(eid, ts, n, action='run-datacheck', **extra):
    ev = {
        'eventId': eid, 'timestamp': ts, 'actorId': 'ct-datacheck/cli',
        'actorType': 'script', 'actorRole': 'validator', 'action': action,
        'description': 'x', 'entity': 'sdtm_datasets', 'namespace': 'ct-datacheck',
        'stepId': 'U2/U3/U4', 'basis': 'b', 'basisRef': ['r'],
        'processDefinitionVersion': 'v', 'verdict': 'auto',
        'controlMode': 'CM0',
        'inputSnapshot': {'files': [], 'domains': ['EG'], 'rules_executed': []},
        'outputSnapshot': {'issue_count': n, 'error_count': n, 'artifacts': []},
    }
    ev.update(extra)
    return ev


class TestE4Metadata(unittest.TestCase):

    def setUp(self):
        self.ds = {'EG': [{'USUBJID': 'S01', 'EGDEVICEL': 'Holter-A'}]}

    def test_pass_when_metadata_var_present(self):
        rows = cl.check_e4_metadata(self.ds, ['EG'], cl.re.compile(r'DEV', cl.re.I))
        self.assertEqual(rows[0]['status'], 'PASS')
        self.assertEqual(rows[0]['finding_class'], '')
        self.assertIn('EGDEVICEL', rows[0]['evidence'])

    def test_gap_when_no_metadata_var(self):
        ds = {'VS': [{'USUBJID': 'S01', 'VSORRES': '120'}]}
        rows = cl.check_e4_metadata(ds, ['VS'], cl.re.compile(r'DEV|FIRM', cl.re.I))
        self.assertEqual(rows[0]['status'], 'GAP')
        self.assertEqual(rows[0]['finding_class'], 'gap')
        self.assertIn('不默认不合规', rows[0]['note'])

    def test_na_when_domain_absent(self):
        rows = cl.check_e4_metadata({'DM': [{'USUBJID': 'S01'}]}, ['EG'],
                                    cl.re.compile(r'DEV', cl.re.I))
        self.assertEqual(rows[0]['status'], 'N-A')

    def test_custom_domains_and_regex(self):
        ds = {'FA': [{'USUBJID': 'S01', 'FADEVSN': 'Fitbit-v9'}]}
        rows = cl.check_e4_metadata(ds, ['FA'], cl.re.compile(r'DEVSN', cl.re.I))
        self.assertEqual(rows[0]['status'], 'PASS')
        self.assertEqual(rows[0]['scope'], 'FA')

    def test_empty_records_not_pass(self):
        rows = cl.check_e4_metadata({'EG': []}, ['EG'], cl.re.compile(r'DEV', cl.re.I))
        self.assertEqual(rows[0]['status'], 'N-A')


class TestE8AuditTrail(unittest.TestCase):

    def test_unavailable_when_none(self):
        rows = cl.check_e8_audit_trail(None)
        self.assertEqual(rows[0]['status'], 'UNAVAILABLE')
        self.assertIn('--audit', rows[0]['note'])

    def test_pass_when_complete_and_unique(self):
        rows = cl.check_e8_audit_trail([_mk_event('a', '2026-10-01T00:00:00+00:00', 3),
                                        _mk_event('b', '2026-10-02T00:00:00+00:00', 4)])
        self.assertEqual(rows[0]['status'], 'PASS')
        self.assertIn('eventId 唯一', rows[0]['evidence'])

    def test_gap_on_duplicate_event_id(self):
        rows = cl.check_e8_audit_trail([_mk_event('a', '2026-10-01T00:00:00+00:00', 3),
                                        _mk_event('a', '2026-10-02T00:00:00+00:00', 4)])
        gaps = [r for r in rows if r['status'] == 'GAP']
        self.assertEqual(len(gaps), 1)
        self.assertIn('eventId 重复', gaps[0]['evidence'])

    def test_gap_on_missing_field(self):
        ev = _mk_event('a', '2026-10-01T00:00:00+00:00', 3)
        del ev['verdict']
        rows = cl.check_e8_audit_trail([ev])
        gaps = [r for r in rows if r['status'] == 'GAP']
        self.assertEqual(len(gaps), 1)
        self.assertIn('verdict', gaps[0]['evidence'])


class TestE8PeriodicReview(unittest.TestCase):

    def test_unavailable_single_run(self):
        rows = cl.check_e8_periodic_review(
            [_mk_event('a', '2026-10-01T00:00:00+00:00', 3)])
        self.assertEqual(rows[0]['status'], 'UNAVAILABLE')

    def test_unavailable_no_events(self):
        rows = cl.check_e8_periodic_review(None)
        self.assertEqual(rows[0]['status'], 'UNAVAILABLE')

    def test_pass_stable_trend(self):
        evs = [_mk_event('a', '2026-10-01T00:00:00+00:00', 3),
               _mk_event('b', '2026-10-08T00:00:00+00:00', 4)]
        rows = cl.check_e8_periodic_review(evs)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['status'], 'PASS')
        self.assertIn('间隔 7.0 天', rows[0]['evidence'])

    def test_warning_on_spike(self):
        evs = [_mk_event('a', '2026-10-01T00:00:00+00:00', 5),
               _mk_event('b', '2026-10-08T00:00:00+00:00', 42)]
        rows = cl.check_e8_periodic_review(evs)
        self.assertEqual(rows[0]['status'], 'WARNING')
        self.assertEqual(rows[0]['finding_class'], 'gap')
        self.assertIn('异常模式候选', rows[0]['note'])

    def test_no_warning_when_ratio_high_but_abs_small(self):
        # 3→6：比率 2.0 未严格大于阈值，且 Δ=3 ≤ 5 → 不报
        evs = [_mk_event('a', '2026-10-01T00:00:00+00:00', 3),
               _mk_event('b', '2026-10-08T00:00:00+00:00', 6)]
        rows = cl.check_e8_periodic_review(evs)
        self.assertEqual(rows[0]['status'], 'PASS')

    def test_no_warning_when_zero_prev(self):
        # 0→10：prev 为 0 时比率不可判（除零保护）→ 不报 WARNING
        evs = [_mk_event('a', '2026-10-01T00:00:00+00:00', 0),
               _mk_event('b', '2026-10-08T00:00:00+00:00', 10)]
        rows = cl.check_e8_periodic_review(evs)
        self.assertEqual(rows[0]['status'], 'PASS')


class TestRunChecklist(unittest.TestCase):

    def test_status_distribution(self):
        ds = {'EG': [{'USUBJID': 'S01', 'EGDEVICEL': 'x'}], 'DM': [{'USUBJID': 'S01'}]}
        rows = cl.run_checklist(ds, None, ['EG', 'VS'])
        counts = {}
        for r in rows:
            counts[r['status']] = counts.get(r['status'], 0) + 1
        self.assertEqual(counts.get('PASS'), 1)          # EG
        self.assertEqual(counts.get('N-A'), 1)           # VS
        self.assertEqual(counts.get('UNAVAILABLE'), 2)   # E8.1 + E8.2
        for r in rows:
            self.assertTrue(r['item_id'].startswith('C44.E'))
            self.assertIn(r['status'], ('PASS', 'GAP', 'WARNING', 'UNAVAILABLE', 'N-A'))


class TestCli(unittest.TestCase):

    def setUp(self):
        self.td = tempfile.mkdtemp(prefix='dc_cl_')
        self.data = os.path.join(self.td, 'data')
        self.out = os.path.join(self.td, 'out')
        os.makedirs(self.data)
        os.makedirs(self.out)
        _write_csv(os.path.join(self.data, 'sdtm_eg.csv'),
                   ['USUBJID', 'EGTESTCD', 'EGDTC', 'EGDEVICEL'],
                   [['S01', 'HR', '2026-01-01', 'Holter-A']])
        _write_csv(os.path.join(self.data, 'sdtm_dm.csv'),
                   ['USUBJID', 'AGE'], [['S01', '45']])
        self.audit = os.path.join(self.out, 'audit_trail.json')
        with open(self.audit, 'w', encoding='utf-8') as f:
            json.dump([_mk_event('a', '2026-10-01T00:00:00+00:00', 3),
                       _mk_event('b', '2026-10-08T00:00:00+00:00', 4)], f)

    def test_cli_writes_three_artifacts(self):
        rc = cl.main(['--data', self.data, '--audit', self.audit, '--out', self.out])
        self.assertEqual(rc, 0)  # 全 PASS/UNAVAILABLE → 不阻塞
        for fn in ('cde44_checklist.csv', 'cde44_checklist.json', 'cde44_checklist.md'):
            self.assertTrue(os.path.isfile(os.path.join(self.out, fn)), fn)
        with open(os.path.join(self.out, 'cde44_checklist.csv'),
                  newline='', encoding='utf-8') as f:
            rows = list(csv.DictReader(f))
        self.assertTrue(all(r['item_id'] for r in rows))

    def test_cli_preview_writes_nothing(self):
        before = set(os.listdir(self.out))
        rc = cl.main(['--data', self.data, '--audit', self.audit,
                      '--out', self.out, '--preview'])
        after = set(os.listdir(self.out))
        self.assertEqual(rc, 0)
        self.assertEqual(before, after)

    def test_cli_exit_1_on_gap(self):
        no_meta = os.path.join(self.td, 'data2')
        os.makedirs(no_meta)
        _write_csv(os.path.join(no_meta, 'sdtm_vs.csv'),
                   ['USUBJID', 'VSORRES'], [['S01', '120']])
        rc = cl.main(['--data', no_meta, '--out', os.path.join(self.td, 'out2')])
        self.assertEqual(rc, 1)  # VS GAP

    def test_cli_requires_data(self):
        with self.assertRaises(SystemExit):
            cl.main(['--out', self.out])

    def test_main_delegation_writes_cde44_and_audit(self):
        # 主 CLI 委派：--cde44-checklist（未显式 --out → out/cde44）+ 审计回写
        import datacheck_build as dc
        saved = sys.argv
        try:
            sys.argv = ['datacheck_build.py', '--data', self.data,
                        '--cde44-checklist', '--audit', self.audit]
            cwd = os.getcwd()
            os.chdir(self.td)
            try:
                with self.assertRaises(SystemExit) as cm:
                    dc.main()
                self.assertEqual(cm.exception.code, 0)
            finally:
                os.chdir(cwd)
        finally:
            sys.argv = saved
        out_dir = os.path.join(self.td, 'out', 'cde44')
        self.assertTrue(os.path.isfile(os.path.join(out_dir, 'cde44_checklist.json')))
        events = json.load(open(self.audit, encoding='utf-8'))
        self.assertEqual(events[-1]['action'], 'run-cde44-checklist')
        self.assertEqual(events[-1]['stepId'], 'U8')
        # ALCOA+ schema 必填字段零缺失
        schema = json.load(open(os.path.join(
            os.path.abspath(os.path.join(HERE, '..', '..', 'ct-base')),
            'assets', 'audit_event.schema.json'), encoding='utf-8'))
        self.assertEqual([f for f in schema['required'] if f not in events[-1]], [])

    def test_markdown_has_summary_and_table(self):
        rows = cl.run_checklist({'EG': [{'USUBJID': 'S01', 'EGDEVICEL': 'x'}]},
                                None, ['EG'])
        md = cl.render_markdown(rows, {'EG': 1})
        self.assertIn('## 汇总', md)
        self.assertIn('## 明细', md)
        self.assertIn('| 条目 | 范围 | 状态 | 证据 | 说明 |', md)


if __name__ == '__main__':
    unittest.main(verbosity=2)
