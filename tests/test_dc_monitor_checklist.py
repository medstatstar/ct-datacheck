#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tests/test_dc_monitor_checklist.py — DataCheck 监查（MN.001–005）与 CDE44 清单测试。

MN 监查族（monitor_build.py）：
- MN.001 SAE 24h 报告时效（需 --sae-log；缺日志记 UNAVAILABLE，不静默通过）
- MN.002 SAE 记录缺起病日期
- MN.003 末例末次访视（LPLV）+ 入组收口状态
- MN.004 SDV 关键字段缺失 → 核查队列
- MN.005 SDR 九环节报告骨架

CDE44 清单（checklist_build.py）：
- C44.E4.1 设备来源域元数据承载变量存在性（PASS/GAP/N-A）
- C44.E8.1 审计侧车可导出性与字段完整性
- C44.E8.2 周期性评审与异常模式检出（≥2 次运行；跃升 >2× 且 Δ>5 → WARNING）

全部夹具内置、零文件依赖。
"""
import copy
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.abspath(os.path.join(HERE, '..', 'scripts'))
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

import monitor_build as mb  # noqa: E402
import checklist_build as cl  # noqa: E402


def base_monitor_ds():
    return copy.deepcopy({
        'DM': [
            {'USUBJID': '01-001', 'RFSTDTC': '2024-01-10', 'RFENDTC': '2024-04-10'},
            {'USUBJID': '01-002', 'RFSTDTC': '2024-01-12', 'RFENDTC': '2024-04-12'},
        ],
        'AE': [
            # SAE：起病 2024-02-01，报告 2024-02-01 02:00（2h，未超时）
            {'USUBJID': '01-001', 'AESEQ': '1', 'AESER': 'Y', 'AESTDTC': '2024-02-01',
             'AEENDTC': '2024-02-05', 'AEDECOD': 'SEPSIS'},
            # 普通 AE，关键字段齐全
            {'USUBJID': '01-002', 'AESEQ': '1', 'AESER': 'N', 'AESTDTC': '2024-02-10',
             'AEENDTC': '2024-02-12', 'AEDECOD': 'RASH'},
        ],
        'LB': [
            {'USUBJID': '01-001', 'LBTESTCD': 'HGB', 'LBORRES': '14', 'LBDTC': '2024-02-01'},
        ],
        'VS': [
            {'USUBJID': '01-002', 'VSTESTCD': 'SYSBP', 'VSORRES': '120', 'VSDTC': '2024-02-10'},
        ],
        'EX': [
            {'USUBJID': '01-001', 'EXTRT': 'Drug', 'EXDOSE': '100', 'EXSTDTC': '2024-01-10'},
        ],
    })


def _sae_log():
    return [
        {'USUBJID': '01-001', 'AESTDTC': '2024-02-01', 'RPTDTC': '2024-02-01 02:00'},
    ]


class TestMN001SaeTimeliness(unittest.TestCase):
    def test_unavailable_without_sae_log(self):
        ds = base_monitor_ds()
        issues, summ = mb.check_sae_timeliness(ds, None)
        self.assertEqual(summ['status'], 'UNAVAILABLE')
        self.assertEqual(issues, [])

    def test_breach_when_late(self):
        ds = base_monitor_ds()
        late_log = [{'USUBJID': '01-001', 'AESTDTC': '2024-02-01',
                     'RPTDTC': '2024-02-03'}]  # 48h > 24h
        issues, summ = mb.check_sae_timeliness(ds, late_log)
        self.assertEqual(summ['status'], 'CHECKED')
        self.assertTrue(any(i['rule_id'] == 'MN.001' and i['severity'] == 'Error'
                            for i in issues))
        self.assertEqual(summ['n_breach'], 1)

    def test_clean_within_deadline(self):
        ds = base_monitor_ds()
        issues, summ = mb.check_sae_timeliness(ds, _sae_log())
        self.assertEqual(summ['n_breach'], 0)
        self.assertEqual(summ['status'], 'CHECKED')

    def test_run_monitor_includes_mn001(self):
        ds = base_monitor_ds()
        issues, summ = mb.run_monitor(ds, sae_log=_sae_log(), as_of=__import__('datetime').date(2024, 5, 1))
        self.assertEqual(summ['MN.001']['status'], 'CHECKED')
        # MN.001 仅在超时/未知时产出 issue；未超时则为 0 条（状态已核验）
        self.assertEqual(summ['MN.001']['n_breach'], 0)


class TestMN002SaeOnsetMissing(unittest.TestCase):
    def test_trigger_missing_onset(self):
        ds = base_monitor_ds()
        ds['AE'][0]['AESTDTC'] = ''  # SAE 缺起病日期
        issues, summ = mb.run_monitor(ds, as_of=__import__('datetime').date(2024, 5, 1))
        self.assertTrue(any(i['rule_id'] == 'MN.002' and i['severity'] == 'Error'
                            for i in issues))

    def test_clean_no_false_positive(self):
        ds = base_monitor_ds()
        issues, _ = mb.run_monitor(ds, as_of=__import__('datetime').date(2024, 5, 1))
        self.assertFalse(any(i['rule_id'] == 'MN.002' for i in issues))


class TestMN003Lplv(unittest.TestCase):
    def test_lplv_computed(self):
        ds = base_monitor_ds()
        res = mb.compute_lplv(ds, as_of=__import__('datetime').date(2024, 5, 1))
        self.assertEqual(res['status'], 'OK')
        self.assertEqual(res['lplv'], '2024-04-12')  # 最晚研究日期
        self.assertIn(res['closure_status'], ('ACTIVE', 'LIKELY_CLOSED'))

    def test_lplv_unavailable_without_dates(self):
        ds = {'DM': [{'USUBJID': '01-001'}]}
        res = mb.compute_lplv(ds, as_of=__import__('datetime').date(2024, 5, 1))
        self.assertEqual(res['status'], 'UNAVAILABLE')

    def test_run_monitor_includes_lplv(self):
        ds = base_monitor_ds()
        _, summ = mb.run_monitor(ds, as_of=__import__('datetime').date(2024, 5, 1))
        self.assertEqual(summ['MN.003']['status'], 'OK')


class TestMN004Sdv(unittest.TestCase):
    def test_trigger_missing_sdv_field(self):
        ds = base_monitor_ds()
        # MN.004 仅当列存在但为空时进核查队列（pop 视为列不存在，不报）
        ds['AE'][0]['AESER'] = ''  # SDV 关键字段空白
        issues, summ = mb.run_monitor(ds, as_of=__import__('datetime').date(2024, 5, 1))
        self.assertTrue(any(i['rule_id'] == 'MN.004' and i['variable'] == 'AESER'
                            and i['severity'] == 'Error' for i in issues))

    def test_clean_no_false_positive(self):
        ds = base_monitor_ds()
        issues, _ = mb.run_monitor(ds, as_of=__import__('datetime').date(2024, 5, 1))
        self.assertFalse(any(i['rule_id'] == 'MN.004' for i in issues))


class TestMN005Sdr(unittest.TestCase):
    def test_sdr_nine_stages(self):
        ds = base_monitor_ds()
        _, summ = mb.run_monitor(ds, as_of=__import__('datetime').date(2024, 5, 1))
        stages = summ['MN.005']['stages']
        self.assertEqual(len(stages), 9)
        codes = [s['stage'] for s in stages]
        self.assertEqual(codes, ['S1', 'S2', 'S3', 'S4', 'S5', 'S6', 'S7', 'S8', 'S9'])

    def test_sdr_counts(self):
        ds = base_monitor_ds()
        _, summ = mb.run_monitor(ds, as_of=__import__('datetime').date(2024, 5, 1))
        self.assertEqual(summ['MN.005']['n_subjects'], 2)
        self.assertEqual(summ['MN.005']['n_sae'], 1)


# ---------------------------------------------------------------------------
# CDE44 清单
# ---------------------------------------------------------------------------
def _audit_events_ok(n_issues_list):
    import datetime as dt
    evs = []
    base = dt.datetime(2024, 1, 1, 0, 0, 0)
    for k, n in enumerate(n_issues_list):
        evs.append({
            'eventId': 'ev-%d' % k,
            'timestamp': (base + dt.timedelta(days=k * 30)).isoformat(),
            'actorId': 'cli', 'actorType': 'script', 'action': 'run-datacheck',
            'entity': 'sdtm_datasets', 'verdict': 'auto',
            'outputSnapshot': {'issue_count': n},
        })
    return evs


class TestC44E4Metadata(unittest.TestCase):
    def test_pass_when_metadata_present(self):
        ds = {'VS': [{'USUBJID': '01-001', 'DEVICEMODEL': 'OMRON-HEM',
                      'VSTESTCD': 'SYSBP', 'VSORRES': '120'}]}
        rows = cl.check_e4_metadata(ds, ['VS'], __import__('re').compile(r'DEV|MODEL', __import__('re').I))
        row = rows[0]
        self.assertEqual(row['item_id'], 'C44.E4.1')
        self.assertEqual(row['status'], 'PASS')

    def test_gap_when_no_metadata(self):
        ds = {'VS': [{'USUBJID': '01-001', 'VSTESTCD': 'SYSBP', 'VSORRES': '120'}]}
        rows = cl.check_e4_metadata(ds, ['VS'], __import__('re').compile(r'DEV|MODEL', __import__('re').I))
        self.assertEqual(rows[0]['status'], 'GAP')
        self.assertEqual(rows[0]['finding_class'], 'gap')

    def test_na_when_domain_absent(self):
        rows = cl.check_e4_metadata({'DM': [{'USUBJID': '01-001'}]}, ['VS'],
                                    __import__('re').compile(r'DEV|MODEL', __import__('re').I))
        self.assertEqual(rows[0]['status'], 'N-A')


class TestC44E8AuditTrail(unittest.TestCase):
    def test_unavailable_without_audit(self):
        rows = cl.check_e8_audit_trail(None)
        self.assertEqual(rows[0]['status'], 'UNAVAILABLE')

    def test_pass_with_complete_events(self):
        rows = cl.check_e8_audit_trail(_audit_events_ok([1, 2]))
        # 首行应为 PASS（无缺失字段、eventId 唯一）
        self.assertEqual(rows[0]['status'], 'PASS')

    def test_gap_with_missing_field(self):
        ev = _audit_events_ok([1, 2])[0]
        ev.pop('verdict', None)  # 缺必填字段
        rows = cl.check_e8_audit_trail([ev])
        self.assertTrue(any(r['status'] == 'GAP' for r in rows))


class TestC44E8PeriodicReview(unittest.TestCase):
    def test_unavailable_with_single_run(self):
        rows = cl.check_e8_periodic_review(_audit_events_ok([1]))
        self.assertTrue(all(r['status'] == 'UNAVAILABLE' for r in rows))

    def test_warning_on_anomaly_spike(self):
        # 1 → 12：比率 12× 且 Δ=11 > 5 → WARNING
        rows = cl.check_e8_periodic_review(_audit_events_ok([1, 12]))
        self.assertTrue(any(r['status'] == 'WARNING' for r in rows))

    def test_pass_on_stable(self):
        rows = cl.check_e8_periodic_review(_audit_events_ok([10, 11]))
        # Δ=1，不触发阈值
        self.assertFalse(any(r['status'] == 'WARNING' for r in rows))


if __name__ == '__main__':
    unittest.main(verbosity=2)
