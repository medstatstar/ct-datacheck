#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tests/test_dc_single_rules.py — DataCheck 单域规则（DC.001–DC.021）规则级精确测试。

设计原则（与 ct-base §17 反幻觉护栏一致）：
- **精确触发**：每条规则用一个最小夹具，注入恰好一个缺陷，断言该规则编号被触发、
  严重级符合实际接线；
- **零误报**：一个「全洁净」夹具跑完整 `single` 规则集（DC.0xx 全部），断言零 issue——
  这是防止规则间串扰 / 边界误报的核心回归；
- **接线契约**：DC.010–DC.018 的触发逻辑以「运行时 RULES 注册表实际接线」为准
  （datacheck_build.RULES 经 RULES.update() 二次定义，实际生效的是与
  RULE_PROVENANCE 一致的第 2 版函数，见 test_dc_registry_integrity.py）。

夹具全部内置，零文件、零联网、零外部依赖（B 档·不出域）。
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


# ---------------------------------------------------------------------------
# 洁净夹具：覆盖 DC.0xx 全部相关域，且不应触发任何单域规则
# 注意：序列类变量（AESEQ/EXSEQ/DSSEQ）须在受试者间有变化，否则 DC.008 零方差会误报。
# ---------------------------------------------------------------------------
def clean_datasets():
    ds = {
        'DM': [
            {'STUDYID': 'S', 'DOMAIN': 'DM', 'USUBJID': '01-001',
             'SUBJID': '001', 'SITEID': 'S01', 'SEX': 'M', 'RACE': 'ASIAN',
             'ETHNIC': 'NOT HISPANIC OR LATINO', 'AGE': '63',
             'BRTHDTC': '1960-05-01', 'RFSTDTC': '2024-01-10', 'RFENDTC': '2024-04-10'},
            {'STUDYID': 'S', 'DOMAIN': 'DM', 'USUBJID': '01-002',
             'SUBJID': '002', 'SITEID': 'S01', 'SEX': 'F', 'RACE': 'WHITE',
             'ETHNIC': 'UNKNOWN', 'AGE': '58',
             'BRTHDTC': '1965-03-01', 'RFSTDTC': '2024-01-12', 'RFENDTC': '2024-04-12'},
        ],
        'AE': [
            {'STUDYID': 'S', 'DOMAIN': 'AE', 'USUBJID': '01-001', 'AESEQ': '1',
             'AETERM': '乏力', 'AESTDAT': '2024-01-15', 'AEENDAT': '2024-01-20',
             'AESEV': 'MILD', 'AESER': 'N'},
            {'STUDYID': 'S', 'DOMAIN': 'AE', 'USUBJID': '01-002', 'AESEQ': '2',
             'AETERM': '皮疹', 'AESTDAT': '2024-02-01', 'AEENDAT': '2024-02-05',
             'AESEV': 'MODERATE', 'AESER': 'N'},
        ],
        # LB 4 行：LBTESTCD=HGB，LBSTRESN 13-16（非常数、不超临床范围、非离群）
        'LB': [
            {'STUDYID': 'S', 'DOMAIN': 'LB', 'USUBJID': '01-001', 'LBSEQ': '1',
             'LBTEST': 'Hemoglobin', 'LBTESTCD': 'HGB', 'LBSTDAT': '2024-01-10',
             'LBSTRESN': '13.0', 'LBNRIND': 'NORMAL', 'LBLOBXFL': 'N'},
            {'STUDYID': 'S', 'DOMAIN': 'LB', 'USUBJID': '01-001', 'LBSEQ': '2',
             'LBTEST': 'Hemoglobin', 'LBTESTCD': 'HGB', 'LBSTDAT': '2024-02-10',
             'LBSTRESN': '14.0', 'LBNRIND': 'NORMAL', 'LBLOBXFL': 'N'},
            {'STUDYID': 'S', 'DOMAIN': 'LB', 'USUBJID': '01-002', 'LBSEQ': '1',
             'LBTEST': 'Hemoglobin', 'LBTESTCD': 'HGB', 'LBSTDAT': '2024-01-12',
             'LBSTRESN': '15.0', 'LBNRIND': 'NORMAL', 'LBLOBXFL': 'N'},
            {'STUDYID': 'S', 'DOMAIN': 'LB', 'USUBJID': '01-002', 'LBSEQ': '2',
             'LBTEST': 'Hemoglobin', 'LBTESTCD': 'HGB', 'LBSTDAT': '2024-02-12',
             'LBSTRESN': '16.0', 'LBNRIND': 'NORMAL', 'LBLOBXFL': 'N'},
        ],
        # VS 4 行：VSTESTCD=SYSBP，VSORRES 118-124（非常数、不超临床范围、非离群）
        'VS': [
            {'STUDYID': 'S', 'DOMAIN': 'VS', 'USUBJID': '01-001', 'VSSEQ': '1',
             'VSTEST': 'Systolic BP', 'VSTESTCD': 'SYSBP', 'VSSTDAT': '2024-01-10',
             'VSORRES': '118', 'VSBLFL': 'Y'},
            {'STUDYID': 'S', 'DOMAIN': 'VS', 'USUBJID': '01-001', 'VSSEQ': '2',
             'VSTEST': 'Systolic BP', 'VSTESTCD': 'SYSBP', 'VSSTDAT': '2024-02-10',
             'VSORRES': '120', 'VSBLFL': 'N'},
            {'STUDYID': 'S', 'DOMAIN': 'VS', 'USUBJID': '01-002', 'VSSEQ': '1',
             'VSTEST': 'Systolic BP', 'VSTESTCD': 'SYSBP', 'VSSTDAT': '2024-01-12',
             'VSORRES': '122', 'VSBLFL': 'N'},
            {'STUDYID': 'S', 'DOMAIN': 'VS', 'USUBJID': '01-002', 'VSSEQ': '2',
             'VSTEST': 'Systolic BP', 'VSTESTCD': 'SYSBP', 'VSSTDAT': '2024-02-12',
             'VSORRES': '124', 'VSBLFL': 'N'},
        ],
        'EX': [
            {'STUDYID': 'S', 'DOMAIN': 'EX', 'USUBJID': '01-001', 'EXSEQ': '1',
             'EXTRT': 'Placebo', 'EXSTDTC': '2024-01-10', 'EXENDTC': '2024-04-10',
             'EXDOSE': '100', 'EXOCCUR': 'Y', 'EXDOSU': 'mg'},
            {'STUDYID': 'S', 'DOMAIN': 'EX', 'USUBJID': '01-002', 'EXSEQ': '2',
             'EXTRT': 'Drug', 'EXSTDTC': '2024-01-12', 'EXENDTC': '2024-04-12',
             'EXDOSE': '50', 'EXOCCUR': 'Y', 'EXDOSU': 'mg'},
        ],
        'CM': [
            {'STUDYID': 'S', 'DOMAIN': 'CM', 'USUBJID': '01-001', 'CMSEQ': '1',
             'CMDECOD': 'PARACETAMOL', 'CMINDC': 'HEADACHE', 'CMSTDTC': '2024-01-20',
             'CMENDTC': '2024-01-25'},
        ],
        'DS': [
            {'STUDYID': 'S', 'DOMAIN': 'DS', 'USUBJID': '01-001', 'DSSEQ': '1',
             'DSDECOD': 'COMPLETED', 'DSDTC': '2024-04-10', 'DSCAT': 'DISPOSITION EVENT'},
            {'STUDYID': 'S', 'DOMAIN': 'DS', 'USUBJID': '01-002', 'DSSEQ': '2',
             'DSDECOD': 'COMPLETED', 'DSDTC': '2024-04-12', 'DSCAT': 'DISPOSITION EVENT'},
        ],
        'SV': [
            {'STUDYID': 'S', 'DOMAIN': 'SV', 'USUBJID': '01-001', 'VISITNUM': '1',
             'SVSTDTC': '2024-01-10', 'SVENDTC': '2024-01-10', 'SVSTDY': '1'},
            {'STUDYID': 'S', 'DOMAIN': 'SV', 'USUBJID': '01-001', 'VISITNUM': '2',
             'SVSTDTC': '2024-02-10', 'SVENDTC': '2024-02-10', 'SVSTDY': '31'},
        ],
    }
    return copy.deepcopy(ds)


def _ids(ds):
    return db.run_checks(ds, db.RULE_SETS['single'], cfg=db.load_cfg(None))


def _rule(rid, ds, cfg=None):
    """直接调运行时实际接线的规则函数（db.RULES[rid][0]），返回其产出的 issues。"""
    issues = []
    db.RULES[rid][0](ds, issues, cfg=cfg)
    return issues


class TestCleanFixtureZeroFalsePositive(unittest.TestCase):
    """全洁净夹具跑完整 single 规则集，必须零 issue（防规则间串扰 / 边界误报）。"""

    def test_clean_zero_issues(self):
        ds = clean_datasets()
        issues = _ids(ds)
        self.assertEqual(issues, [],
                         "洁净夹具不应触发任何单域规则；实际触发：%s" %
                         [(i['rule_id'], i['domain'], i['variable']) for i in issues])

    def test_clean_covers_all_single_rules(self):
        ds = clean_datasets()
        self.assertTrue(all(r in db.RULES for r in db.RULE_SETS['single']))
        self.assertTrue(all(r.startswith('DC.0') for r in db.RULE_SETS['single']))


class TestDC001MissingRequired(unittest.TestCase):
    def test_trigger_missing_age(self):
        ds = clean_datasets()
        ds['DM'][0].pop('AGE', None)
        iss = _rule('DC.001', ds)
        self.assertTrue(any(i['rule_id'] == 'DC.001' and i['usubjid'] == '01-001'
                            and i['variable'] == 'AGE' for i in iss))

    def test_clean_no_false_positive(self):
        iss = _rule('DC.001', clean_datasets())
        self.assertEqual(iss, [])


class TestDC002Uniqueness(unittest.TestCase):
    def test_trigger_dm_usubjid_dup(self):
        ds = clean_datasets()
        ds['DM'].append(dict(ds['DM'][0]))
        iss = _rule('DC.002', ds)
        self.assertTrue(any(i['rule_id'] == 'DC.002' and i['domain'] == 'DM'
                            for i in iss))

    def test_trigger_ae_seq_dup(self):
        ds = clean_datasets()
        ds['AE'].append(dict(ds['AE'][0]))  # 完全复制首行 → 同 (USUBJID,AESEQ)
        iss = _rule('DC.002', ds)
        self.assertTrue(any(i['rule_id'] == 'DC.002' and i['domain'] == 'AE'
                            for i in iss))

    def test_clean_no_false_positive(self):
        iss = _rule('DC.002', clean_datasets())
        self.assertEqual(iss, [])


class TestDC003Range(unittest.TestCase):
    def test_trigger_age_out_of_range(self):
        ds = clean_datasets()
        ds['DM'][0]['AGE'] = '200'
        iss = _rule('DC.003', ds)
        self.assertTrue(any(i['rule_id'] == 'DC.003' and i['variable'] == 'AGE'
                            for i in iss))

    def test_clean_no_false_positive(self):
        iss = _rule('DC.003', clean_datasets())
        self.assertEqual(iss, [])


class TestDC004LogicOrder(unittest.TestCase):
    def test_trigger_rfend_before_rfstd(self):
        ds = clean_datasets()
        ds['DM'][0]['RFENDTC'] = '2024-01-01'
        ds['DM'][0]['RFSTDTC'] = '2024-01-10'
        iss = _rule('DC.004', ds)
        self.assertTrue(any(i['rule_id'] == 'DC.004' and 'RFENDTC' in i['variable']
                            for i in iss))

    def test_clean_no_false_positive(self):
        iss = _rule('DC.004', clean_datasets())
        self.assertEqual(iss, [])


class TestDC005DateFormat(unittest.TestCase):
    def test_trigger_invalid_date(self):
        ds = clean_datasets()
        ds['DM'][0]['RFSTDTC'] = '2024/01/10'
        iss = _rule('DC.005', ds)
        self.assertTrue(any(i['rule_id'] == 'DC.005' and i['variable'] == 'RFSTDTC'
                            for i in iss))

    def test_clean_no_false_positive(self):
        iss = _rule('DC.005', clean_datasets())
        self.assertEqual(iss, [])


class TestDC006Referential(unittest.TestCase):
    def test_trigger_orphan_subject(self):
        ds = clean_datasets()
        ds['AE'].append({'STUDYID': 'S', 'DOMAIN': 'AE', 'USUBJID': '99-999',
                         'AESEQ': '1', 'AETERM': 'X', 'AESTDAT': '2024-03-01',
                         'AEENDAT': '2024-03-02', 'AESEV': 'MILD', 'AESER': 'N'})
        iss = _rule('DC.006', ds)
        self.assertTrue(any(i['rule_id'] == 'DC.006' and i['usubjid'] == '99-999'
                            for i in iss))

    def test_clean_no_false_positive(self):
        iss = _rule('DC.006', clean_datasets())
        self.assertEqual(iss, [])


class TestDC007CT(unittest.TestCase):
    def test_trigger_invalid_sex(self):
        ds = clean_datasets()
        ds['DM'][0]['SEX'] = 'X'
        iss = _rule('DC.007', ds)
        self.assertTrue(any(i['rule_id'] == 'DC.007' and i['variable'] == 'SEX'
                            for i in iss))

    def test_trigger_invalid_aeser(self):
        ds = clean_datasets()
        ds['AE'][0]['AESER'] = 'YES'
        iss = _rule('DC.007', ds)
        self.assertTrue(any(i['rule_id'] == 'DC.007' and i['variable'] == 'AESER'
                            for i in iss))

    def test_clean_no_false_positive(self):
        iss = _rule('DC.007', clean_datasets())
        self.assertEqual(iss, [])


class TestDC008ZeroVariance(unittest.TestCase):
    def test_trigger_constant_numeric(self):
        ds = clean_datasets()
        for r in ds['LB']:
            r['LBSTRESN'] = '14.0'
        iss = _rule('DC.008', ds)
        self.assertTrue(any(i['rule_id'] == 'DC.008' and i['domain'] == 'LB'
                            and i['variable'] == 'LBSTRESN' for i in iss))

    def test_clean_no_false_positive(self):
        iss = _rule('DC.008', clean_datasets())
        self.assertEqual(iss, [])


class TestDC009FullDuplicate(unittest.TestCase):
    def test_trigger_full_dup(self):
        ds = clean_datasets()
        ds['LB'].append(dict(ds['LB'][0]))
        iss = _rule('DC.009', ds)
        self.assertTrue(any(i['rule_id'] == 'DC.009' and i['domain'] == 'LB'
                            for i in iss))

    def test_clean_no_false_positive(self):
        iss = _rule('DC.009', clean_datasets())
        self.assertEqual(iss, [])


# ---------------------------------------------------------------------------
# DC.010–DC.018：以下触发逻辑以运行时实际接线（RULES.update 第 2 版）为准
# ---------------------------------------------------------------------------
class TestDC010CM(unittest.TestCase):
    def test_trigger_missing_cmdecod(self):
        ds = clean_datasets()
        ds['CM'][0].pop('CMDECOD', None)
        iss = _rule('DC.010', ds)
        self.assertTrue(any(i['rule_id'] == 'DC.010' and i['variable'] == 'CMDECOD'
                            for i in iss))

    def test_clean_no_false_positive(self):
        iss = _rule('DC.010', clean_datasets())
        self.assertEqual(iss, [])


class TestDC011CMDate(unittest.TestCase):
    def test_trigger_invalid_cmstdtc(self):
        ds = clean_datasets()
        ds['CM'][0]['CMSTDTC'] = '10Jan2024'
        iss = _rule('DC.011', ds)
        self.assertTrue(any(i['rule_id'] == 'DC.011' and i['variable'] == 'CMSTDTC'
                            for i in iss))

    def test_clean_no_false_positive(self):
        iss = _rule('DC.011', clean_datasets())
        self.assertEqual(iss, [])


class TestDC012CMIndc(unittest.TestCase):
    def test_trigger_short_cmindc(self):
        ds = clean_datasets()
        ds['CM'][0]['CMINDC'] = 'X'  # 过短（<2 字符）
        iss = _rule('DC.012', ds)
        self.assertTrue(any(i['rule_id'] == 'DC.012' and i['variable'] == 'CMINDC'
                            and i['severity'] == 'Warning' for i in iss))

    def test_clean_no_false_positive(self):
        iss = _rule('DC.012', clean_datasets())
        self.assertEqual(iss, [])


class TestDC013DSConsistency(unittest.TestCase):
    def test_trigger_decoded_without_date(self):
        ds = clean_datasets()
        ds['DS'][0].pop('DSDTC', None)  # 有 DSDECOD 但 DSDTC 缺失
        iss = _rule('DC.013', ds)
        self.assertTrue(any(i['rule_id'] == 'DC.013' and i['variable'] == 'DSDTC'
                            and i['severity'] == 'Warning' for i in iss))

    def test_clean_no_false_positive(self):
        iss = _rule('DC.013', clean_datasets())
        self.assertEqual(iss, [])


class TestDC014DSSeq(unittest.TestCase):
    def test_trigger_dsseq_dup(self):
        ds = clean_datasets()
        ds['DS'].append(dict(ds['DS'][0]))  # 同 (USUBJID,DSSEQ)
        iss = _rule('DC.014', ds)
        self.assertTrue(any(i['rule_id'] == 'DC.014' for i in iss))

    def test_clean_no_false_positive(self):
        iss = _rule('DC.014', clean_datasets())
        self.assertEqual(iss, [])


class TestDC015DSDecod(unittest.TestCase):
    def test_trigger_invalid_decoded(self):
        ds = clean_datasets()
        ds['DS'][0]['DSDECOD'] = 'NONSENSE'
        iss = _rule('DC.015', ds)
        self.assertTrue(any(i['rule_id'] == 'DC.015' and i['variable'] == 'DSDECOD'
                            and i['severity'] == 'Warning' for i in iss))

    def test_clean_no_false_positive(self):
        iss = _rule('DC.015', clean_datasets())
        self.assertEqual(iss, [])


class TestDC016SVDate(unittest.TestCase):
    def test_trigger_svend_before_svstd(self):
        ds = clean_datasets()
        ds['SV'][0]['SVSTDTC'] = '2024-02-10'
        ds['SV'][0]['SVENDTC'] = '2024-01-10'
        iss = _rule('DC.016', ds)
        self.assertTrue(any(i['rule_id'] == 'DC.016' and i['variable'] == 'SVENDTC'
                            for i in iss))

    def test_clean_no_false_positive(self):
        iss = _rule('DC.016', clean_datasets())
        self.assertEqual(iss, [])


class TestDC017SVStdy(unittest.TestCase):
    def test_trigger_svstdy_out_of_range(self):
        ds = clean_datasets()
        ds['SV'][0]['SVSTDY'] = '99999'
        iss = _rule('DC.017', ds)
        self.assertTrue(any(i['rule_id'] == 'DC.017' and i['variable'] == 'SVSTDY'
                            and i['severity'] == 'Warning' for i in iss))

    def test_clean_no_false_positive(self):
        iss = _rule('DC.017', clean_datasets())
        self.assertEqual(iss, [])


class TestDC018SVEndtc(unittest.TestCase):
    def test_trigger_svendtc_missing(self):
        ds = clean_datasets()
        ds['SV'][0].pop('SVENDTC', None)  # SVSTDTC 在但 SVENDTC 缺失
        iss = _rule('DC.018', ds)
        self.assertTrue(any(i['rule_id'] == 'DC.018' and i['variable'] == 'SVENDTC'
                            and i['severity'] == 'Warning' for i in iss))

    def test_clean_no_false_positive(self):
        iss = _rule('DC.018', clean_datasets())
        self.assertEqual(iss, [])


class TestDC019IQROutlier(unittest.TestCase):
    def test_trigger_iqr_outlier(self):
        ds = clean_datasets()
        for i, r in enumerate(ds['LB']):
            r['LBSTRESN'] = '14.0'
        ds['LB'].append({'STUDYID': 'S', 'DOMAIN': 'LB', 'USUBJID': '01-001',
                         'LBSEQ': '9', 'LBTEST': 'Hemoglobin', 'LBTESTCD': 'HGB',
                         'LBSTDAT': '2024-03-01', 'LBSTRESN': '1400.0',
                         'LBNRIND': 'HIGH', 'LBLOBXFL': 'N'})
        iss = _rule('DC.019', ds)
        self.assertTrue(any(i['rule_id'] == 'DC.019' and i['domain'] == 'LB'
                            for i in iss))

    def test_clean_no_false_positive(self):
        iss = _rule('DC.019', clean_datasets())
        self.assertEqual(iss, [])

    def test_min_rows_guard(self):
        ds = clean_datasets()
        ds['LB'] = ds['LB'][:3]
        iss = _rule('DC.019', ds)
        self.assertEqual(iss, [])


class TestDC020ZscoreOutlier(unittest.TestCase):
    def test_trigger_zscore_outlier(self):
        # 100 条基线（120/121 交替，std 极小）+ 1 条极端离群 100000 → |z|>3
        vs = []
        for i in range(100):
            vs.append({'STUDYID': 'S', 'DOMAIN': 'VS', 'USUBJID': '01-001',
                       'VSSEQ': str(i + 1), 'VSTEST': 'Systolic BP',
                       'VSTESTCD': 'SYSBP', 'VSSTDAT': '2024-01-10',
                       'VSORRES': str(120 + (i % 2)), 'VSBLFL': 'N'})
        vs.append({'STUDYID': 'S', 'DOMAIN': 'VS', 'USUBJID': '01-001',
                   'VSSEQ': '101', 'VSTEST': 'Systolic BP', 'VSTESTCD': 'SYSBP',
                   'VSSTDAT': '2024-03-01', 'VSORRES': '100000', 'VSBLFL': 'N'})
        ds = {'VS': vs}
        iss = _rule('DC.020', ds)
        self.assertTrue(any(i['rule_id'] == 'DC.020' and i['domain'] == 'VS'
                            for i in iss))

    def test_clean_no_false_positive(self):
        iss = _rule('DC.020', clean_datasets())
        self.assertEqual(iss, [])


class TestDC021ClinicalRange(unittest.TestCase):
    def test_trigger_hgb_out_of_range(self):
        ds = clean_datasets()
        ds['LB'][0]['LBSTRESN'] = '50.0'  # HGB 上限 20，远超
        iss = _rule('DC.021', ds)
        # 实际接线把 variable 记为测试代码（HGB），断言 rule_id + domain
        self.assertTrue(any(i['rule_id'] == 'DC.021' and i['domain'] == 'LB'
                            for i in iss))

    def test_trigger_sysbp_out_of_range(self):
        ds = clean_datasets()
        ds['VS'][0]['VSORRES'] = '400'  # SYSBP 上限 250
        iss = _rule('DC.021', ds)
        self.assertTrue(any(i['rule_id'] == 'DC.021' and i['domain'] == 'VS'
                            for i in iss))

    def test_clean_no_false_positive(self):
        iss = _rule('DC.021', clean_datasets())
        self.assertEqual(iss, [])


if __name__ == '__main__':
    unittest.main(verbosity=2)
