#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tests/test_dc_a_route.py — A 路线新增规则族（DC.111-113 跨域续编 + DC.201-203 数据质量）。

设计原则（与 test_dc_single_rules.py 同口径）：
- **精确触发**：每条规则用最小夹具注入恰好一个缺陷，断言编号/严重级/变量命中；
- **零误报**：洁净夹具 + 部分日期/精度不足等不可比场景不触发（防误报约束）；
- **规则分配纪律**（2026-11-11 三技能治理决议）：本文件只覆盖 datacheck 本行范围
  （跨域一致性 + 域无关数据质量）；ADaM 族在 ct-adam、SDTM 单域语义在 ct-sdtm，
  均不得出现在本注册表。

夹具全部内置，零文件、零联网、零外部依赖（B 档·不出域）。
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.abspath(os.path.join(HERE, '..', 'scripts'))
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

import datacheck_build as db  # noqa: E402

NEW_IDS = ('DC.111', 'DC.112', 'DC.113', 'DC.201', 'DC.202', 'DC.203')


def base_datasets():
    """洁净基底：一个存活受试者（有暴露），不含任何新规则可命中的缺陷。"""
    return {
        'DM': [
            {'USUBJID': 'S1', 'DTHFL': '', 'DTHDTC': '',
             'RFSTDTC': '2024-01-10', 'RFENDTC': '2024-04-10'},
        ],
        'EX': [
            {'USUBJID': 'S1', 'EXSTDTC': '2024-01-10', 'EXENDTC': '2024-04-01',
             'EXDOSE': 10},
        ],
        'AE': [
            {'USUBJID': 'S1', 'AETERM': 'Headache', 'AESTDTC': '2024-02-01',
             'AEENDTC': '2024-02-03', 'AESEQ': 1},
        ],
        'CM': [
            {'USUBJID': 'S1', 'CMTRT': 'DrugY', 'CMSTDTC': '2023-12-01',
             'CMENDTC': ''},
        ],
        'SV': [
            {'USUBJID': 'S1', 'VISIT': 'VISIT 1', 'SVSTDTC': '2024-01-10',
             'SVENDTC': '2024-01-10'},
        ],
        'LB': [
            {'USUBJID': 'S1', 'LBTESTCD': 'ALT', 'LBSTRESN': '12.3'},
        ],
        'VS': [
            {'USUBJID': 'S1', 'VSORRES': '120'},
        ],
    }


def _hits(ds, rid):
    out = []
    db.RULES[rid][0](ds, out)
    return out


class TestRegistryWiring(unittest.TestCase):
    def test_new_rules_registered(self):
        for rid in NEW_IDS:
            self.assertIn(rid, db.RULES, "%s 未注册" % rid)
            self.assertIn(rid, db.RULE_PROVENANCE, "%s 缺出处登记" % rid)
            self.assertEqual(db.RULE_MATURITY.get(rid), 'Automated',
                             "%s 成熟度应为 Automated" % rid)

    def test_quality_rule_set(self):
        self.assertEqual(sorted(db.RULE_SETS['quality']),
                         ['DC.201', 'DC.202', 'DC.203'])
        for rid in NEW_IDS:
            self.assertIn(rid, db.RULE_SETS['all'], "%s 不在 all 规则集" % rid)

    def test_no_adam_or_sdtm_semantic_ids(self):
        """分配纪律：注册表不得出现 ADaM 专属或非 DC 编号的跨技能规则。"""
        bad = [r for r in db.RULES
               if r.startswith(('ADSL', 'ADAE', 'ADLB', 'ADVS', 'CG.', 'AD.'))]
        self.assertEqual(bad, [], "发现跨技能规则编号：%s" % bad)


class TestDC111PostDeathCM(unittest.TestCase):
    def test_cm_after_death(self):
        ds = base_datasets()
        ds['DM'][0].update(DTHFL='Y', DTHDTC='2024-05-01')
        ds['CM'].append({'USUBJID': 'S1', 'CMTRT': 'DrugX',
                         'CMSTDTC': '2024-06-01', 'CMENDTC': ''})
        hits = [h for h in _hits(ds, 'DC.111') if h['variable'] == 'CMSTDTC']
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]['severity'], 'Error')

    def test_cm_before_death_not_flagged(self):
        ds = base_datasets()
        ds['DM'][0].update(DTHFL='Y', DTHDTC='2024-05-01')
        ds['CM'].append({'USUBJID': 'S1', 'CMTRT': 'DrugX',
                         'CMSTDTC': '2024-04-01', 'CMENDTC': '2024-04-20'})
        self.assertEqual(_hits(ds, 'DC.111'), [])

    def test_partial_date_not_comparable_no_hit(self):
        """部分日期（2024-05）与死亡日精度不可比 → 不报（防误报约束）。"""
        ds = base_datasets()
        ds['DM'][0].update(DTHFL='Y', DTHDTC='2024-05-01')
        ds['CM'].append({'USUBJID': 'S1', 'CMTRT': 'DrugX',
                         'CMSTDTC': '2024-05', 'CMENDTC': ''})
        self.assertEqual(_hits(ds, 'DC.111'), [])


class TestDC112PostDeathSV(unittest.TestCase):
    def test_sv_after_death(self):
        ds = base_datasets()
        ds['DM'][0].update(DTHFL='Y', DTHDTC='2024-05-01')
        ds['SV'].append({'USUBJID': 'S1', 'VISIT': 'FU',
                         'SVSTDTC': '2024-05-20', 'SVENDTC': '2024-05-20'})
        hits = _hits(ds, 'DC.112')
        self.assertEqual(len(hits), 2)  # SVSTDTC + SVENDTC 各一条
        self.assertTrue(all(h['severity'] == 'Error' for h in hits))

    def test_sv_before_death_clean(self):
        ds = base_datasets()
        ds['DM'][0].update(DTHFL='Y', DTHDTC='2024-05-01')
        self.assertEqual(_hits(ds, 'DC.112'), [])


class TestDC113AEPreExposure(unittest.TestCase):
    def test_ae_before_first_dose(self):
        ds = base_datasets()
        ds['AE'].append({'USUBJID': 'S1', 'AETERM': 'Early', 'AESTDTC': '2024-01-05',
                         'AESEQ': 2})
        hits = _hits(ds, 'DC.113')
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]['severity'], 'Warning')
        self.assertEqual(hits[0]['variable'], 'AESTDTC')

    def test_ae_on_or_after_dose_clean(self):
        ds = base_datasets()
        self.assertEqual(_hits(ds, 'DC.113'), [])

    def test_no_exposure_no_hit(self):
        ds = base_datasets()
        ds['EX'] = []
        ds['AE'] = [{'USUBJID': 'S1', 'AETERM': 'X', 'AESTDTC': '2020-01-01', 'AESEQ': 1}]
        self.assertEqual(_hits(ds, 'DC.113'), [])


class TestDC201EmptyDataset(unittest.TestCase):
    def test_empty_domain(self):
        ds = base_datasets()
        ds['QS'] = []
        hits = _hits(ds, 'DC.201')
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]['severity'], 'Warning')
        self.assertEqual(hits[0]['domain'], 'QS')

    def test_all_blank_rows(self):
        ds = base_datasets()
        ds['VS'].append({k: '' for k in ('USUBJID', 'VSORRES')})
        hits = _hits(ds, 'DC.201')
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]['severity'], 'Error')
        self.assertIn('全空行 1 条', hits[0]['message'])

    def test_clean(self):
        self.assertEqual(_hits(base_datasets(), 'DC.201'), [])


class TestDC202InvalidChars(unittest.TestCase):
    def test_fullwidth_digits(self):
        ds = base_datasets()
        ds['VS'][0]['VSORRES'] = '１２０'
        hits = _hits(ds, 'DC.202')
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]['variable'], 'VSORRES')
        self.assertIn('全角', hits[0]['message'])

    def test_zero_width_char(self):
        ds = base_datasets()
        ds['VS'][0]['VSORRES'] = '12\u200b0'
        hits = _hits(ds, 'DC.202')
        self.assertEqual(len(hits), 1)
        self.assertIn('零宽', hits[0]['message'])

    def test_clean(self):
        self.assertEqual(_hits(base_datasets(), 'DC.202'), [])


class TestDC203NumericPrecision(unittest.TestCase):
    def test_excess_decimals(self):
        ds = base_datasets()
        ds['LB'][0]['LBSTRESN'] = '12.34567'
        hits = _hits(ds, 'DC.203')
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]['variable'], 'LBSTRESN')
        self.assertIn('12.34567', hits[0]['message'])

    def test_cfg_override(self):
        ds = base_datasets()
        ds['LB'][0]['LBSTRESN'] = '12.34567'
        # 默认上限 3 位，12.34567（5 位）应命中；cfg 放宽到 5 位后不命中
        hits = _hits(ds, 'DC.203')
        self.assertEqual(len(hits), 1)
        hits2 = []
        db.RULES['DC.203'][0](ds, hits2,
                              cfg={'QUALITY_CFG': {'MAX_DECIMALS': 5}})
        self.assertEqual(hits2, [])

    def test_integers_and_short_decimals_clean(self):
        ds = base_datasets()
        ds['LB'][0]['LBSTRESN'] = '12.345'
        hits = _hits(ds, 'DC.203')
        self.assertEqual(hits, [])  # 恰好 3 位不触发


class TestCleanRunsQuietOnNewFamily(unittest.TestCase):
    def test_quality_rule_set_zero_issues(self):
        issues = db.run_checks(base_datasets(), list(db.RULE_SETS['quality']))
        self.assertEqual(issues, [],
                         "洁净夹具不应触发任何 DC.2xx 规则：%s" % issues)


if __name__ == '__main__':
    unittest.main(verbosity=2)
