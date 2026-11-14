#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tests/test_dc_cross_rules.py — DataCheck 跨域规则（DC.101–DC.110）规则级精确测试。

重点覆盖跨域规则的两大防误报约束（datacheck_build.py 注释①–④）：
- 相关域/列缺失 → 整条子检查跳过（不报错）；
- 日期精度感知（_cmp_partial）：'2024' 与 '2024-05-01' 视为相等，不判早晚，
  这是死亡一致性等关键规则防误报的核心。

每条规则：最小夹具 + 注入单个跨域矛盾 → 断言触发；并配洁净/边界夹具 → 断言零误报。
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


def _rule(rid, ds, cfg=None):
    issues = []
    db.RULES[rid][0](ds, issues, cfg=cfg)
    return issues


def _has(issues, rid, **kw):
    for i in issues:
        if i['rule_id'] != rid:
            continue
        ok = True
        for k, v in kw.items():
            if i.get(k) != v:
                ok = False
                break
        if ok:
            return True
    return False


# ---------------------------------------------------------------------------
# 洁净跨域夹具：死亡三方一致 + 处置/暴露合理
# ---------------------------------------------------------------------------
def clean_cross():
    return copy.deepcopy({
        'DM': [
            {'USUBJID': '01-001', 'DTHFL': 'Y', 'DTHDTC': '2024-03-01',
             'ARMCD': 'TRT', 'RFXSTDTC': '2024-01-10', 'RFXENDTC': '2024-03-01'},
            {'USUBJID': '01-002', 'DTHFL': '', 'DTHDTC': '',
             'ARMCD': 'TRT', 'RFXSTDTC': '2024-01-12', 'RFXENDTC': '2024-04-12'},
        ],
        'AE': [
            # 死亡受试者：AEOUT=FATAL，且 AEDTHDTC 与 DM.DTHDTC 一致
            {'USUBJID': '01-001', 'AESEQ': '1', 'AETERM': 'Sepsis',
             'AESTDTC': '2024-02-20', 'AEENDTC': '2024-03-01',
             'AEOUT': 'FATAL', 'AESDTH': 'Y', 'AESER': 'Y',
             'AEDTHDTC': '2024-03-01'},
            {'USUBJID': '01-002', 'AESEQ': '1', 'AETERM': 'Rash',
             'AESTDTC': '2024-02-01', 'AEENDTC': '2024-02-05',
             'AEOUT': 'RECOVERED/RESOLVED', 'AESER': 'N', 'AESDTH': 'N'},
        ],
        'EX': [
            {'USUBJID': '01-001', 'EXSEQ': '1', 'EXTRT': 'Drug', 'EXSTDTC': '2024-01-10',
             'EXENDTC': '2024-03-01', 'EXDOSE': '100', 'EXOCCUR': 'Y', 'EXDOSU': 'mg'},
            {'USUBJID': '01-002', 'EXSEQ': '1', 'EXTRT': 'Drug', 'EXSTDTC': '2024-01-12',
             'EXENDTC': '2024-04-12', 'EXDOSE': '50', 'EXOCCUR': 'Y', 'EXDOSU': 'mg'},
        ],
        'DS': [
            # 死亡受试者：DSDECOD=DEATH 且 DSSTDTC 与 DM.DTHDTC 一致
            {'USUBJID': '01-001', 'DSSEQ': '1', 'DSDECOD': 'DEATH', 'DSSTDTC': '2024-03-01',
             'DSCAT': 'DISPOSITION EVENT'},
            {'USUBJID': '01-002', 'DSSEQ': '1', 'DSDECOD': 'COMPLETED', 'DSSTDTC': '2024-04-12',
             'DSCAT': 'DISPOSITION EVENT'},
        ],
    })


class TestDC101DeathFlagConsistency(unittest.TestCase):
    def test_trigger_fatal_ae_without_dm_flag(self):
        ds = clean_cross()
        ds['DM'][0]['DTHFL'] = ''           # AE=FATAL 但 DM 未标记
        ds['DM'][0]['DTHDTC'] = ''
        iss = _rule('DC.101', ds)
        self.assertTrue(_has(iss, 'DC.101', domain='DM', usubjid='01-001'))

    def test_clean_no_false_positive(self):
        iss = _rule('DC.101', clean_cross())
        self.assertEqual(iss, [])


class TestDC102DeathDateConsistency(unittest.TestCase):
    def test_trigger_date_mismatch(self):
        ds = clean_cross()
        ds['DS'][0]['DSSTDTC'] = '2024-03-05'  # 与 DM.DTHDTC=2024-03-01 不一致
        iss = _rule('DC.102', ds)
        self.assertTrue(_has(iss, 'DC.102', usubjid='01-001'))

    def test_partial_year_equal_not_mismatch(self):
        """精度感知：DM.DTHDTC='2024' 与 DS.DSSTDTC='2024-03-01' 视为相等，不报。"""
        ds = clean_cross()
        ds['DM'][0]['DTHDTC'] = '2024'
        ds['DS'][0]['DSSTDTC'] = '2024-03-01'
        iss = _rule('DC.102', ds)
        self.assertFalse(_has(iss, 'DC.102', usubjid='01-001'))

    def test_clean_no_false_positive(self):
        iss = _rule('DC.102', clean_cross())
        self.assertEqual(iss, [])


class TestDC103AEDateConsistency(unittest.TestCase):
    def test_trigger_ae_end_before_start(self):
        ds = clean_cross()
        ds['AE'][1]['AESTDTC'] = '2024-02-10'
        ds['AE'][1]['AEENDTC'] = '2024-02-01'
        iss = _rule('DC.103', ds)
        self.assertTrue(_has(iss, 'DC.103', usubjid='01-002', variable='AEENDTC'))

    def test_trigger_ae_after_death(self):
        ds = clean_cross()
        ds['AE'][0]['AESTDTC'] = '2024-03-10'  # 晚于死亡日 2024-03-01
        iss = _rule('DC.103', ds)
        self.assertTrue(_has(iss, 'DC.103', usubjid='01-001', variable='AESTDTC'))

    def test_clean_no_false_positive(self):
        iss = _rule('DC.103', clean_cross())
        self.assertEqual(iss, [])


class TestDC104PostDeathRecords(unittest.TestCase):
    def test_trigger_ex_after_death(self):
        ds = clean_cross()
        ds['EX'][0]['EXSTDTC'] = '2024-03-10'  # 晚于死亡日
        iss = _rule('DC.104', ds)
        self.assertTrue(_has(iss, 'DC.104', domain='EX', usubjid='01-001'))

    def test_clean_no_false_positive(self):
        iss = _rule('DC.104', clean_cross())
        self.assertEqual(iss, [])


class TestDC105ExDose(unittest.TestCase):
    def test_trigger_non_numeric_dose(self):
        ds = clean_cross()
        ds['EX'][0]['EXDOSE'] = 'high'
        iss = _rule('DC.105', ds)
        self.assertTrue(_has(iss, 'DC.105', variable='EXDOSE', usubjid='01-001'))

    def test_trigger_dosed_zero(self):
        ds = clean_cross()
        ds['EX'][0]['EXOCCUR'] = 'Y'
        ds['EX'][0]['EXDOSE'] = '0'
        iss = _rule('DC.105', ds)
        self.assertTrue(_has(iss, 'DC.105', variable='EXDOSE', usubjid='01-001'))

    def test_trigger_dose_exceed_range_warning(self):
        ds = clean_cross()
        ds['EX'][0]['EXDOSE'] = '200000'  # 超 EX_DOSE_RANGE 上限
        iss = _rule('DC.105', ds)
        self.assertTrue(_has(iss, 'DC.105', variable='EXDOSE', severity='Warning',
                             usubjid='01-001'))

    def test_clean_no_false_positive(self):
        iss = _rule('DC.105', clean_cross())
        self.assertEqual(iss, [])


class TestDC106ExDisposition(unittest.TestCase):
    def test_trigger_last_dose_after_terminal(self):
        ds = clean_cross()
        ds['EX'][0]['EXENDTC'] = '2024-03-10'  # 晚于 DS 终止日 2024-03-01
        iss = _rule('DC.106', ds)
        self.assertTrue(_has(iss, 'DC.106', variable='EXENDTC', usubjid='01-001'))

    def test_trigger_untreated_arm_with_dose(self):
        ds = clean_cross()
        ds['DM'][1]['ARMCD'] = 'NOTTRT'  # 未治疗臂却给药
        iss = _rule('DC.106', ds)
        self.assertTrue(_has(iss, 'DC.106', domain='EX', usubjid='01-002'))

    def test_clean_no_false_positive(self):
        iss = _rule('DC.106', clean_cross())
        self.assertEqual(iss, [])


class TestDC107DsAeDiscontinuation(unittest.TestCase):
    def test_trigger_withdrawn_without_ds(self):
        ds = clean_cross()
        ds['AE'][1]['AEACN'] = 'DRUG WITHDRAWN'  # 因 AE 停药但 DS 无相应终止
        iss = _rule('DC.107', ds)
        self.assertTrue(_has(iss, 'DC.107', domain='DS', usubjid='01-002'))

    def test_trigger_ds_ae_disc_without_ae(self):
        ds = clean_cross()
        ds['DS'][1]['DSDECOD'] = 'ADVERSE EVENT'  # DS 因 AE 中断但无 AE 记录
        ds['AE'] = [r for r in ds['AE'] if r['USUBJID'] != '01-002']
        iss = _rule('DC.107', ds)
        self.assertTrue(_has(iss, 'DC.107', domain='AE', usubjid='01-002'))

    def test_clean_no_false_positive(self):
        iss = _rule('DC.107', clean_cross())
        self.assertEqual(iss, [])


class TestDC108DsDisposition(unittest.TestCase):
    def test_trigger_completed_and_death(self):
        ds = clean_cross()
        # 在 01-002 既有的 COMPLETED 之外，再追加一条 DEATH → 矛盾
        ds['DS'].append({'USUBJID': '01-002', 'DSSEQ': '2', 'DSDECOD': 'DEATH',
                         'DSSTDTC': '2024-04-12', 'DSCAT': 'DISPOSITION EVENT'})
        iss = _rule('DC.108', ds)
        self.assertTrue(_has(iss, 'DC.108', usubjid='01-002'))

    def test_trigger_no_ds_record(self):
        ds = clean_cross()
        ds['DS'] = [r for r in ds['DS'] if r['USUBJID'] != '01-002']
        iss = _rule('DC.108', ds)
        self.assertTrue(_has(iss, 'DC.108', domain='DS', usubjid='01-002'))

    def test_clean_no_false_positive(self):
        iss = _rule('DC.108', clean_cross())
        self.assertEqual(iss, [])


class TestDC109DmRefVsEx(unittest.TestCase):
    def test_trigger_ref_missing_with_exposure(self):
        ds = clean_cross()
        ds['DM'][0]['RFXSTDTC'] = ''  # 有暴露但 DM 参考起始日空
        iss = _rule('DC.109', ds)
        self.assertTrue(_has(iss, 'DC.109', variable='RFXSTDTC', usubjid='01-001'))

    def test_trigger_ref_mismatch(self):
        ds = clean_cross()
        ds['DM'][0]['RFXSTDTC'] = '2024-02-01'  # 与 EX 首次给药 2024-01-10 不一致
        iss = _rule('DC.109', ds)
        self.assertTrue(_has(iss, 'DC.109', severity='Warning', usubjid='01-001'))

    def test_clean_no_false_positive(self):
        iss = _rule('DC.109', clean_cross())
        self.assertEqual(iss, [])


class TestDC110SaeFlagConsistency(unittest.TestCase):
    def test_trigger_fatal_without_ser(self):
        ds = clean_cross()
        ds['AE'][0]['AESER'] = 'N'  # AEOUT=FATAL 但 AESER≠Y
        iss = _rule('DC.110', ds)
        self.assertTrue(_has(iss, 'DC.110', variable='AESER', usubjid='01-001'))

    def test_trigger_ser_without_criteria(self):
        ds = clean_cross()
        ds['AE'][1]['AESER'] = 'Y'  # AESER=Y 但所有 SAE 判定变量非 Y
        ds['AE'][1]['AESDTH'] = 'N'
        iss = _rule('DC.110', ds)
        self.assertTrue(_has(iss, 'DC.110', severity='Warning', usubjid='01-002'))

    def test_clean_no_false_positive(self):
        iss = _rule('DC.110', clean_cross())
        self.assertEqual(iss, [])


class TestCrossIndexHelpers(unittest.TestCase):
    """跨域索引底座（build_death_index / exposure / disposition）契约测试。"""

    def test_death_index_only_enrolled_with_evidence(self):
        ds = clean_cross()
        idx = db.build_death_index(ds)
        # 仅死亡受试者（有证据）入索引；01-002 无证据不入
        self.assertIn('01-001', idx)
        self.assertNotIn('01-002', idx)
        self.assertTrue(idx['01-001']['dm_flag'] is True)
        self.assertTrue(idx['01-001']['ae_fatal'] is True)
        self.assertTrue(idx['01-001']['ds_death'] is True)

    def test_exposure_index_first_last(self):
        ds = clean_cross()
        idx = db.build_exposure_index(ds)
        self.assertEqual(idx['01-001']['first'], '2024-01-10')
        self.assertEqual(idx['01-001']['last'], '2024-03-01')
        self.assertEqual(idx['01-001']['n_dosed'], 1)

    def test_disposition_index_terminal(self):
        ds = clean_cross()
        idx = db.build_disposition_index(ds)
        self.assertTrue(idx['01-001']['death'] is True)
        self.assertTrue(idx['01-002']['completed'] is True)


if __name__ == '__main__':
    unittest.main(verbosity=2)
