#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ct-datacheck 回归测试：验证核查引擎（对照 CDISC SDTMIG v3.4 + §17.3 规则库）。

测试数据：自带合成数据集 fixture（零真实 PII，符合 ct-base §17.5）。
运行：C:/Tools/anaconda3/python.exe tests/test_datacheck.py
"""
import os
import sys
import csv
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'scripts'))
from datacheck_build import (  # noqa: E402
    run_checks, rule_dc001_missing_required, rule_dc002_uniqueness,
    rule_dc003_range, rule_dc004_logic_order, rule_dc005_date_format,
    rule_dc006_referential, rule_dc007_ct, RULES, DEFAULT_RULE_IDS,
    build_datasets_from_dir, _is_valid_date, _norm_date,
    # --- v0.3.0 跨域规则（DC.1xx）---
    rule_dc101_death_flag_consistency, rule_dc102_death_date_consistency,
    rule_dc103_ae_date_consistency, rule_dc104_post_death_records,
    rule_dc105_ex_dose, rule_dc106_ex_disposition,
    rule_dc107_ds_ae_discontinuation, rule_dc108_ds_disposition,
    rule_dc109_dm_ref_vs_ex, rule_dc110_sae_flag_consistency,
    build_death_index, build_exposure_index, build_disposition_index,
    death_date_of, CROSS_CFG, RULE_SETS,
    SINGLE_DOMAIN_RULE_IDS, CROSS_DOMAIN_RULE_IDS,
    QUALITY_RULE_IDS, CORE_RULE_IDS,
    _cmp_partial, _date_prec, _col_present,
)


def _dm(uid, age='50', sex='M', race='WHITE', subjid=None, siteid='S1',
        armcd='P', arm='Placebo', rfstdtc='2024-01-01', rfendtc='2024-03-01'):
    return {
        'DOMAIN': 'DM',
        'USUBJID': uid, 'SUBJID': subjid or uid.split('-')[-1], 'SITEID': siteid,
        'AGE': age, 'SEX': sex, 'RACE': race, 'ARMCD': armcd, 'ARM': arm,
        'RFSTDTC': rfstdtc, 'RFENDTC': rfendtc,
    }


class TestDc001Missing(unittest.TestCase):
    def test_missing_required_fires(self):
        dm = [_dm('ST-01-001'), _dm('ST-01-002', age='')]  # 第二条缺 AGE
        datasets = {'DM': dm}
        issues = []
        rule_dc001_missing_required(datasets, issues)
        dc001 = [i for i in issues if i['rule_id'] == 'DC.001']
        self.assertEqual(len(dc001), 1)
        self.assertEqual(dc001[0]['variable'], 'AGE')
        self.assertEqual(dc001[0]['usubjid'], 'ST-01-002')

    def test_clean_no_issue(self):
        datasets = {'DM': [_dm('ST-01-001')]}
        issues = []
        rule_dc001_missing_required(datasets, issues)
        self.assertEqual(issues, [])


class TestDc002Uniqueness(unittest.TestCase):
    def test_dup_usubjid(self):
        dm = [_dm('ST-01-001'), _dm('ST-01-001')]
        issues = []
        rule_dc002_uniqueness({'DM': dm}, issues)
        self.assertEqual(len([i for i in issues if i['rule_id'] == 'DC.002']), 1)

    def test_dup_seq(self):
        ae = [
            {'USUBJID': 'ST-01-001', 'AESEQ': '1', 'AETERM': 'X', 'AESEV': 'MILD'},
            {'USUBJID': 'ST-01-001', 'AESEQ': '1', 'AETERM': 'Y', 'AESEV': 'MILD'},
        ]
        issues = []
        rule_dc002_uniqueness({'AE': ae}, issues)
        self.assertEqual(len([i for i in issues if i['rule_id'] == 'DC.002']), 1)

    def test_unique_ok(self):
        dm = [_dm('ST-01-001'), _dm('ST-01-002')]
        issues = []
        rule_dc002_uniqueness({'DM': dm}, issues)
        self.assertEqual(issues, [])


class TestDc003Range(unittest.TestCase):
    def test_age_out_of_range(self):
        dm = [_dm('ST-01-001'), _dm('ST-01-002', age='200')]
        issues = []
        rule_dc003_range({'DM': dm}, issues)
        dc = [i for i in issues if i['rule_id'] == 'DC.003']
        self.assertEqual(len(dc), 1)
        self.assertEqual(dc[0]['variable'], 'AGE')

    def test_age_in_range(self):
        dm = [_dm('ST-01-001', age='0'), _dm('ST-01-002', age='120')]
        issues = []
        rule_dc003_range({'DM': dm}, issues)
        self.assertEqual([i for i in issues if i['rule_id'] == 'DC.003'], [])


class TestDc004Logic(unittest.TestCase):
    def test_end_before_start(self):
        ae = [{'USUBJID': 'ST-01-001', 'AESTDAT': '2024-03-01', 'AEENDAT': '2024-01-01'}]
        issues = []
        rule_dc004_logic_order({'AE': ae}, issues)
        self.assertEqual(len([i for i in issues if i['rule_id'] == 'DC.004']), 1)

    def test_end_after_start_ok(self):
        ae = [{'USUBJID': 'ST-01-001', 'AESTDAT': '2024-01-01', 'AEENDAT': '2024-03-01'}]
        issues = []
        rule_dc004_logic_order({'AE': ae}, issues)
        self.assertEqual(issues, [])


class TestDc005Date(unittest.TestCase):
    def test_invalid_date(self):
        dm = [_dm('ST-01-001', rfstdtc='2024/01/01')]
        issues = []
        rule_dc005_date_format({'DM': dm}, issues)
        dc = [i for i in issues if i['rule_id'] == 'DC.005']
        self.assertEqual(len(dc), 1)
        self.assertEqual(dc[0]['variable'], 'RFSTDTC')

    def test_valid_partial_date(self):
        dm = [_dm('ST-01-001', rfstdtc='2024-01', rfendtc='2024')]
        issues = []
        rule_dc005_date_format({'DM': dm}, issues)
        self.assertEqual(issues, [])


class TestDc006Referential(unittest.TestCase):
    def test_orphan_subject(self):
        dm = [_dm('ST-01-001')]
        ae = [{'USUBJID': 'ST-01-999', 'AESEQ': '1', 'AETERM': 'X', 'AESEV': 'MILD'}]
        issues = []
        rule_dc006_referential({'DM': dm, 'AE': ae}, issues)
        dc = [i for i in issues if i['rule_id'] == 'DC.006']
        self.assertEqual(len(dc), 1)
        self.assertEqual(dc[0]['usubjid'], 'ST-01-999')

    def test_present_ok(self):
        dm = [_dm('ST-01-001')]
        ae = [{'USUBJID': 'ST-01-001', 'AESEQ': '1', 'AETERM': 'X', 'AESEV': 'MILD'}]
        issues = []
        rule_dc006_referential({'DM': dm, 'AE': ae}, issues)
        self.assertEqual(issues, [])


class TestDc007CT(unittest.TestCase):
    def test_sex_violation(self):
        dm = [_dm('ST-01-001', sex='X')]
        issues = []
        rule_dc007_ct({'DM': dm}, issues)
        dc = [i for i in issues if i['rule_id'] == 'DC.007']
        self.assertEqual(len(dc), 1)
        self.assertIn('非标准术语', dc[0]['message'])

    def test_aesev_violation(self):
        ae = [{'USUBJID': 'ST-01-001', 'AESEQ': '1', 'AETERM': 'X', 'AESEV': 'CRITICAL'}]
        issues = []
        rule_dc007_ct({'AE': ae}, issues)
        self.assertEqual(len([i for i in issues if i['rule_id'] == 'DC.007']), 1)

    def test_valid_ct_ok(self):
        dm = [_dm('ST-01-001', sex='M', race='WHITE')]
        issues = []
        rule_dc007_ct({'DM': dm}, issues)
        self.assertEqual([i for i in issues if i['severity'] == 'Error'], [])


class TestRunChecks(unittest.TestCase):
    def test_all_rules_on_dirty_data(self):
        dm = [
            _dm('ST-01-001', age='200', sex='X'),  # DC.003 + DC.007
            _dm('ST-01-001', rfendtc='2023-01-01'),  # DC.004 (end<start) duplicate USUBJID -> DC.002
        ]
        ae = [{'USUBJID': 'ST-01-999', 'AESEQ': '1', 'AETERM': 'X', 'AESEV': 'MILD'}]  # DC.006 orphan
        datasets = {'DM': dm, 'AE': ae}
        issues = run_checks(datasets)
        ids = {i['rule_id'] for i in issues}
        self.assertIn('DC.002', ids)
        self.assertIn('DC.003', ids)
        self.assertIn('DC.004', ids)
        self.assertIn('DC.006', ids)
        self.assertIn('DC.007', ids)

    def test_clean_dataset_zero_issues(self):
        dm = [_dm('ST-01-001', age='50'), _dm('ST-01-002', age='62')]
        ae = [{'DOMAIN': 'AE', 'USUBJID': 'ST-01-001', 'AESEQ': '1', 'AETERM': 'Headache',
               'AESEV': 'MILD', 'AESER': 'N'}]
        lb = [{'DOMAIN': 'LB', 'USUBJID': 'ST-01-001', 'LBSEQ': '1', 'LBTEST': 'Hemoglobin',
               'LBTESTCD': 'HEMOGLOB', 'LBORRES': '13.5', 'LBNRIND': 'NORMAL',
               'LBLOBXFL': 'Y'}]
        datasets = {'DM': dm, 'AE': ae, 'LB': lb}
        issues = run_checks(datasets)
        self.assertEqual(issues, [])

    def test_rule_ids_filter(self):
        dm = [_dm('ST-01-001', sex='X')]
        issues = run_checks({'DM': dm}, rule_ids=['DC.001'])
        self.assertEqual(issues, [])  # DC.007 被过滤掉
        issues2 = run_checks({'DM': dm}, rule_ids=['DC.007'])
        self.assertEqual(len(issues2), 1)


class TestHelpers(unittest.TestCase):
    def test_is_valid_date(self):
        self.assertTrue(_is_valid_date('2024'))
        self.assertTrue(_is_valid_date('2024-01'))
        self.assertTrue(_is_valid_date('2024-01-31'))
        self.assertFalse(_is_valid_date('2024/01/31'))
        self.assertFalse(_is_valid_date('31-01-2024'))

    def test_norm_date(self):
        self.assertEqual(_norm_date('2024'), (2024, 1, 1))
        self.assertEqual(_norm_date('2024-03-15'), (2024, 3, 15))

    def test_rule_registry(self):
        self.assertEqual(set(RULES.keys()), set(DEFAULT_RULE_IDS))
        # v0.5.1（A 路线规则族扩展）：21 单域 DC.001–021 + 13 跨域 DC.101–113
        # + 3 域无关数据质量 DC.201–203 + CORE 引擎 = 38 条。
        self.assertEqual(len(SINGLE_DOMAIN_RULE_IDS), 21)
        self.assertEqual(len(CROSS_DOMAIN_RULE_IDS), 13)
        self.assertEqual(len(QUALITY_RULE_IDS), 3)
        self.assertEqual(len(CORE_RULE_IDS), 1)
        self.assertEqual(len(DEFAULT_RULE_IDS), 38)
        self.assertEqual(len(DEFAULT_RULE_IDS), len(set(DEFAULT_RULE_IDS)),
                         '规则 ID 不得重复')


class TestEndToEnd(unittest.TestCase):
    def test_cli_style_run(self):
        data_dir = tempfile.mkdtemp(prefix='qc_')
        out_dir = tempfile.mkdtemp(prefix='qc_out_')
        dm = [_dm('ST-01-001'), _dm('ST-01-002', age='')]   # DC.001 缺 AGE
        ae = [{'USUBJID': 'ST-01-001', 'AESEQ': '1', 'AETERM': 'X', 'AESEV': 'BAD'}]
        with open(os.path.join(data_dir, 'sdtm_dm.csv'), 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, fieldnames=list(dm[0].keys()))
            w.writeheader()
            for r in dm:
                w.writerow(r)
        with open(os.path.join(data_dir, 'sdtm_ae.csv'), 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, fieldnames=['USUBJID', 'AESEQ', 'AETERM', 'AESEV'])
            w.writeheader()
            for r in ae:
                w.writerow(r)

        datasets = build_datasets_from_dir(data_dir)
        issues = run_checks(datasets)
        # DC.001 (缺 AGE) + DC.007 (AESEV=BAD)
        self.assertTrue(any(i['rule_id'] == 'DC.001' for i in issues))
        self.assertTrue(any(i['rule_id'] == 'DC.007' for i in issues))


# ===========================================================================
# v0.3.0 跨域逻辑规则（DC.101–DC.110）回归套件
#
# 全部使用合成 fixture（零真实 PII，符合 ct-base §17.5）。跨域规则易误报，
# 因此每条规则同时验证「植入缺陷必命中」与「合理数据零命中」两侧。
# ===========================================================================
def _ae(uid, seq='1', term='Headache', sev='MILD', **kw):
    r = {'DOMAIN': 'AE', 'USUBJID': uid, 'AESEQ': seq, 'AETERM': term, 'AESEV': sev}
    r.update(kw)
    return r


def _ex(uid, seq='1', trt='Drug A', st='2024-01-01', en='2024-03-01',
        dose='10', dosu='mg', **kw):
    r = {'DOMAIN': 'EX', 'USUBJID': uid, 'EXSEQ': seq, 'EXTRT': trt,
         'EXSTDTC': st, 'EXENDTC': en, 'EXDOSE': dose, 'EXDOSU': dosu}
    r.update(kw)
    return r


def _ds(uid, decod='COMPLETED', dtc='2024-03-01', cat='DISPOSITION EVENT', **kw):
    r = {'DOMAIN': 'DS', 'USUBJID': uid, 'DSSEQ': '1', 'DSCAT': cat, 'DSDECOD': decod,
         'DSTERM': decod, 'DSSTDTC': dtc, 'DSDTC': dtc}
    r.update(kw)
    return r


def _ids(issues, rule_id):
    return [i for i in issues if i['rule_id'] == rule_id]


def clean_study():
    """完全自洽的多域合成研究：3 名受试者（完成者 / 筛败 / 死亡）。

    该 fixture 是跨域规则的**误报门控**：run_checks 全规则应返回 0 条 issue。
    """
    dm = [
        {'DOMAIN': 'DM', 'USUBJID': 'ST-01-001', 'SUBJID': '001', 'SITEID': 'S1', 'AGE': '50',
         'SEX': 'M', 'RACE': 'WHITE', 'ARMCD': 'A', 'ARM': 'Drug A',
         'RFSTDTC': '2024-01-01', 'RFENDTC': '2024-03-01',
         'RFXSTDTC': '2024-01-01', 'RFXENDTC': '2024-03-01',
         'DTHFL': 'N', 'DTHDTC': ''},
        {'DOMAIN': 'DM', 'USUBJID': 'ST-01-002', 'SUBJID': '002', 'SITEID': 'S1', 'AGE': '60',
         'SEX': 'F', 'RACE': 'ASIAN', 'ARMCD': 'SCRNFAIL', 'ARM': 'Screen Failure',
         'RFSTDTC': '', 'RFENDTC': '', 'RFXSTDTC': '', 'RFXENDTC': '',
         'DTHFL': 'N', 'DTHDTC': ''},
        {'DOMAIN': 'DM', 'USUBJID': 'ST-01-003', 'SUBJID': '003', 'SITEID': 'S2', 'AGE': '70',
         'SEX': 'M', 'RACE': 'BLACK', 'ARMCD': 'A', 'ARM': 'Drug A',
         'RFSTDTC': '2024-01-01', 'RFENDTC': '2024-02-10',
         'RFXSTDTC': '2024-01-01', 'RFXENDTC': '2024-02-05',
         'DTHFL': 'Y', 'DTHDTC': '2024-02-10'},
    ]
    ae = [
        _ae('ST-01-001', '1', 'Headache', 'MILD', AESER='N',
            AEOUT='RECOVERED/RESOLVED', AESTDTC='2024-01-15', AEENDTC='2024-01-20',
            AEACN='DOSE NOT CHANGED', AESDTH='N', AESHOSP='N'),
        _ae('ST-01-003', '2', 'Sepsis', 'SEVERE', AESER='Y',
            AEOUT='FATAL', AESTDTC='2024-02-01', AEENDTC='2024-02-10',
            AEACN='DRUG WITHDRAWN', AESDTH='Y', AESHOSP='Y'),
    ]
    ex = [
        _ex('ST-01-001', seq='1', st='2024-01-01', en='2024-03-01', EXOCCUR='Y'),
        _ex('ST-01-003', seq='2', dose='20', st='2024-01-01', en='2024-02-05', EXOCCUR='Y'),
    ]
    ds = [
        _ds('ST-01-001', 'COMPLETED', '2024-03-01'),
        _ds('ST-01-002', 'SCREEN FAILURE', '2024-01-05'),
        _ds('ST-01-003', 'DEATH', '2024-02-10'),
    ]
    ds[0]['DSSEQ'], ds[1]['DSSEQ'], ds[2]['DSSEQ'] = '1', '2', '3'
    lb = [
        {'DOMAIN': 'LB', 'USUBJID': 'ST-01-001', 'LBSEQ': '1', 'LBTEST': 'Hemoglobin',
         'LBTESTCD': 'HEMOGLOB', 'LBORRES': '13.5', 'LBNRIND': 'NORMAL',
         'LBDTC': '2024-01-10'},
        {'DOMAIN': 'LB', 'USUBJID': 'ST-01-003', 'LBSEQ': '2', 'LBTEST': 'Hemoglobin',
         'LBTESTCD': 'HEMOGLOB', 'LBORRES': '10.1', 'LBNRIND': 'LOW',
         'LBDTC': '2024-02-03'},
    ]
    vs = [
        {'DOMAIN': 'VS', 'USUBJID': 'ST-01-001', 'VSSEQ': '1', 'VSTEST': 'Systolic BP',
         'VSTESTCD': 'SYSBP', 'VSORRES': '120', 'VSDTC': '2024-01-10'},
    ]
    return {'DM': dm, 'AE': ae, 'EX': ex, 'DS': ds, 'LB': lb, 'VS': vs}


class TestCrossHelpers(unittest.TestCase):
    def test_date_precision(self):
        self.assertEqual(_date_prec('2024'), 1)
        self.assertEqual(_date_prec('2024-05'), 2)
        self.assertEqual(_date_prec('2024-05-01'), 3)
        self.assertEqual(_date_prec('2024/05/01'), 0)
        self.assertEqual(_date_prec(''), 0)

    def test_cmp_partial_precision_aware(self):
        # 共同精度截断：年份日期与全日期在同年视为相等（防误报核心）
        self.assertEqual(_cmp_partial('2024', '2024-05-01'), 0)
        self.assertEqual(_cmp_partial('2024-05', '2024-05-31'), 0)
        self.assertEqual(_cmp_partial('2024-05-01', '2024-06-01'), -1)
        self.assertEqual(_cmp_partial('2024-06-01', '2024-05-01'), 1)
        # 不可比 → None，规则须跳过
        self.assertIsNone(_cmp_partial('', '2024-05-01'))
        self.assertIsNone(_cmp_partial('2024/05/01', '2024-05-01'))

    def test_col_present(self):
        rows = [{'USUBJID': 'X'}, {'USUBJID': 'Y', 'AEOUT': 'FATAL'}]
        self.assertTrue(_col_present(rows, 'AEOUT'))
        self.assertFalse(_col_present(rows, 'AESDTH'))
        self.assertFalse(_col_present([], 'AEOUT'))

    def test_death_index_and_date(self):
        ds = clean_study()
        idx = build_death_index(ds)
        self.assertIn('ST-01-003', idx)
        self.assertTrue(idx['ST-01-003']['dm_flag'])
        self.assertTrue(idx['ST-01-003']['ae_fatal'])
        self.assertTrue(idx['ST-01-003']['ds_death'])
        self.assertEqual(death_date_of(idx['ST-01-003']), '2024-02-10')
        self.assertEqual(death_date_of(None), '')

    def test_exposure_index(self):
        idx = build_exposure_index(clean_study())
        self.assertEqual(idx['ST-01-001']['first'], '2024-01-01')
        self.assertEqual(idx['ST-01-001']['last'], '2024-03-01')
        self.assertEqual(idx['ST-01-001']['n_dosed'], 1)
        self.assertNotIn('ST-01-002', idx)

    def test_disposition_index(self):
        idx = build_disposition_index(clean_study())
        self.assertTrue(idx['ST-01-003']['death'])
        self.assertTrue(idx['ST-01-001']['completed'])
        self.assertEqual(len(idx['ST-01-001']['terminal']), 1)
        self.assertFalse(idx['ST-01-002']['terminal'])  # SCREEN FAILURE 非终止集


class TestDc101DeathFlag(unittest.TestCase):
    def test_fatal_ae_but_dthfl_not_y(self):
        d = clean_study()
        d['DM'][2]['DTHFL'] = 'N'
        d['DM'][2]['DTHDTC'] = ''
        d['DS'] = [x for x in d['DS'] if x['USUBJID'] != 'ST-01-003']
        issues = []
        rule_dc101_death_flag_consistency(d, issues)
        msgs = [i['message'] for i in _ids(issues, 'DC.101')]
        self.assertTrue(any('DTHFL 未标记为 Y' in m for m in msgs))
        self.assertTrue(any('DTHDTC 为空' in m for m in msgs))

    def test_ds_death_but_dthfl_not_y(self):
        d = clean_study()
        d['DM'][2]['DTHFL'] = 'N'
        d['AE'] = [d['AE'][0]]  # 去掉 FATAL AE，只留 DS DEATH 证据
        issues = []
        rule_dc101_death_flag_consistency(d, issues)
        self.assertTrue(any('DS 存在 DEATH 处置' in i['message']
                            for i in _ids(issues, 'DC.101')))

    def test_dm_dead_but_no_ae_no_ds_evidence(self):
        d = clean_study()
        d['AE'][1]['AEOUT'] = 'RECOVERED/RESOLVED'
        d['AE'][1]['AESDTH'] = 'N'
        d['DS'][2]['DSDECOD'] = 'COMPLETED'
        d['DS'][2]['DSTERM'] = 'COMPLETED'
        issues = []
        rule_dc101_death_flag_consistency(d, issues)
        sev = {i['severity'] for i in _ids(issues, 'DC.101')}
        self.assertEqual(sev, {'Warning'})
        self.assertEqual(len(_ids(issues, 'DC.101')), 2)  # AE 侧 + DS 侧各 1

    def test_missing_dthfl_column_no_false_positive(self):
        """DM 无 DTHFL/DTHDTC 列 → 不得凭空报错（列缺失守卫）。"""
        dm = [{'USUBJID': 'ST-01-001', 'ARMCD': 'A'}]
        ae = [_ae('ST-01-001', AEOUT='FATAL')]
        issues = []
        rule_dc101_death_flag_consistency({'DM': dm, 'AE': ae}, issues)
        self.assertEqual(issues, [])

    def test_clean_no_issue(self):
        issues = []
        rule_dc101_death_flag_consistency(clean_study(), issues)
        self.assertEqual(issues, [])


class TestDc102DeathDate(unittest.TestCase):
    def test_dm_ds_date_mismatch(self):
        d = clean_study()
        d['DS'][2]['DSSTDTC'] = '2024-02-14'
        issues = []
        rule_dc102_death_date_consistency(d, issues)
        dc = _ids(issues, 'DC.102')
        self.assertTrue(dc)
        self.assertEqual(dc[0]['severity'], 'Error')
        self.assertIn('2024-02-14', dc[0]['message'])

    def test_ae_date_mismatch(self):
        d = clean_study()
        d['AE'][1]['AEENDTC'] = '2024-02-11'
        issues = []
        rule_dc102_death_date_consistency(d, issues)
        self.assertTrue(_ids(issues, 'DC.102'))

    def test_partial_date_not_flagged(self):
        """DM 死亡日仅到月、DS 到日 → 同月即视为一致，不报错。"""
        d = clean_study()
        d['DM'][2]['DTHDTC'] = '2024-02'
        d['AE'][1]['AEENDTC'] = '2024-02-10'
        issues = []
        rule_dc102_death_date_consistency(d, issues)
        self.assertEqual(_ids(issues, 'DC.102'), [])

    def test_clean_no_issue(self):
        issues = []
        rule_dc102_death_date_consistency(clean_study(), issues)
        self.assertEqual(issues, [])


class TestDc103AeDates(unittest.TestCase):
    def test_aeendtc_before_aestdtc(self):
        d = clean_study()
        d['AE'][0]['AEENDTC'] = '2024-01-10'  # 早于 AESTDTC 2024-01-15
        issues = []
        rule_dc103_ae_date_consistency(d, issues)
        dc = _ids(issues, 'DC.103')
        self.assertEqual(len(dc), 1)
        self.assertEqual(dc[0]['variable'], 'AEENDTC')
        self.assertEqual(dc[0]['severity'], 'Error')

    def test_ae_start_before_reference(self):
        d = clean_study()
        d['AE'][0]['AESTDTC'] = '2023-12-20'
        d['AE'][0]['AEENDTC'] = '2023-12-25'
        issues = []
        rule_dc103_ae_date_consistency(d, issues)
        dc = _ids(issues, 'DC.103')
        self.assertEqual(len(dc), 1)
        self.assertEqual(dc[0]['severity'], 'Warning')
        self.assertIn('参考起始日', dc[0]['message'])

    def test_ae_after_death(self):
        d = clean_study()
        d['AE'].append(_ae('ST-01-003', '2', 'Rash', 'MILD',
                           AESER='N', AEOUT='RECOVERED/RESOLVED',
                           AESTDTC='2024-02-20', AEENDTC='2024-02-25',
                           AEACN='DOSE NOT CHANGED', AESDTH='N', AESHOSP='N'))
        issues = []
        rule_dc103_ae_date_consistency(d, issues)
        dc = _ids(issues, 'DC.103')
        self.assertEqual(len(dc), 2)  # AESTDTC + AEENDTC 均晚于死亡日
        self.assertTrue(all(i['severity'] == 'Error' for i in dc))

    def test_partial_dates_no_false_positive(self):
        d = clean_study()
        d['AE'][0]['AESTDTC'] = '2024'
        d['AE'][0]['AEENDTC'] = '2024-01-20'
        issues = []
        rule_dc103_ae_date_consistency(d, issues)
        self.assertEqual(_ids(issues, 'DC.103'), [])

    def test_clean_no_issue(self):
        issues = []
        rule_dc103_ae_date_consistency(clean_study(), issues)
        self.assertEqual(issues, [])


class TestDc104PostDeath(unittest.TestCase):
    def test_dosing_after_death(self):
        d = clean_study()
        d['EX'][1]['EXENDTC'] = '2024-02-20'  # 死亡日 2024-02-10 之后
        issues = []
        rule_dc104_post_death_records(d, issues)
        dc = _ids(issues, 'DC.104')
        self.assertEqual(len(dc), 1)
        self.assertEqual(dc[0]['domain'], 'EX')
        self.assertEqual(dc[0]['variable'], 'EXENDTC')

    def test_lab_after_death(self):
        d = clean_study()
        d['LB'][1]['LBDTC'] = '2024-03-01'
        issues = []
        rule_dc104_post_death_records(d, issues)
        self.assertEqual(len(_ids(issues, 'DC.104')), 1)

    def test_no_death_no_issue(self):
        d = clean_study()
        d['DM'][2]['DTHFL'] = 'N'
        d['DM'][2]['DTHDTC'] = ''
        d['AE'][1]['AEOUT'] = 'RECOVERING/RESOLVING'
        d['DS'][2]['DSDECOD'] = 'COMPLETED'
        d['LB'][1]['LBDTC'] = '2024-12-31'
        issues = []
        rule_dc104_post_death_records(d, issues)
        self.assertEqual(issues, [])

    def test_clean_no_issue(self):
        issues = []
        rule_dc104_post_death_records(clean_study(), issues)
        self.assertEqual(issues, [])


class TestDc105ExDose(unittest.TestCase):
    def test_zero_dose_while_dosed(self):
        d = clean_study()
        d['EX'][0]['EXDOSE'] = '0'
        issues = []
        rule_dc105_ex_dose(d, issues)
        dc = _ids(issues, 'DC.105')
        self.assertEqual(len(dc), 1)
        self.assertEqual(dc[0]['severity'], 'Error')

    def test_non_numeric_dose(self):
        d = clean_study()
        d['EX'][0]['EXDOSE'] = '十毫克'
        issues = []
        rule_dc105_ex_dose(d, issues)
        self.assertTrue(any('非数值' in i['message'] for i in _ids(issues, 'DC.105')))

    def test_not_occurred_zero_dose_ok(self):
        d = clean_study()
        d['EX'][0]['EXOCCUR'] = 'N'
        d['EX'][0]['EXDOSE'] = '0'
        issues = []
        rule_dc105_ex_dose(d, issues)
        self.assertEqual(_ids(issues, 'DC.105'), [])

    def test_not_occurred_but_positive_dose(self):
        d = clean_study()
        d['EX'][0]['EXOCCUR'] = 'N'
        issues = []
        rule_dc105_ex_dose(d, issues)
        self.assertTrue(any('未给药' in i['message'] for i in _ids(issues, 'DC.105')))

    def test_missing_unit(self):
        d = clean_study()
        d['EX'][0]['EXDOSU'] = ''
        issues = []
        rule_dc105_ex_dose(d, issues)
        dc = _ids(issues, 'DC.105')
        self.assertEqual(len(dc), 1)
        self.assertEqual(dc[0]['variable'], 'EXDOSU')

    def test_missing_dose_value(self):
        d = clean_study()
        d['EX'][0]['EXDOSE'] = ''
        issues = []
        rule_dc105_ex_dose(d, issues)
        self.assertTrue(any('EXDOSE 为空' in i['message'] for i in _ids(issues, 'DC.105')))

    def test_range_override_via_cfg(self):
        d = clean_study()
        cfg = {'CROSS_CFG': {'EX_DOSE_RANGE': [0, 5]}}  # 默认剂量 10 → 超限
        issues = []
        rule_dc105_ex_dose(d, issues, cfg=cfg)
        dc = _ids(issues, 'DC.105')
        self.assertEqual(len(dc), 2)
        self.assertTrue(all(i['severity'] == 'Warning' for i in dc))

    def test_no_exdose_column_skipped(self):
        ex = [{'USUBJID': 'ST-01-001', 'EXSEQ': '1', 'EXTRT': 'Drug A'}]
        issues = []
        rule_dc105_ex_dose({'EX': ex}, issues)
        self.assertEqual(issues, [])

    def test_clean_no_issue(self):
        issues = []
        rule_dc105_ex_dose(clean_study(), issues)
        self.assertEqual(issues, [])


class TestDc106ExDisposition(unittest.TestCase):
    def test_dosing_after_study_termination(self):
        d = clean_study()
        d['EX'][0]['EXENDTC'] = '2024-04-01'  # DS COMPLETED 于 2024-03-01
        d['DM'][0]['RFXENDTC'] = '2024-04-01'
        issues = []
        rule_dc106_ex_disposition(d, issues)
        dc = _ids(issues, 'DC.106')
        self.assertEqual(len(dc), 1)
        self.assertIn('研究终止日', dc[0]['message'])
        self.assertEqual(dc[0]['severity'], 'Error')

    def test_screen_failure_with_dosing(self):
        d = clean_study()
        d['EX'].append(_ex('ST-01-002', st='2024-01-02', en='2024-01-02'))
        issues = []
        rule_dc106_ex_disposition(d, issues)
        self.assertTrue(any('未接受治疗' in i['message'] for i in _ids(issues, 'DC.106')))

    def test_treated_arm_without_exposure(self):
        d = clean_study()
        d['EX'] = [x for x in d['EX'] if x['USUBJID'] != 'ST-01-001']
        issues = []
        rule_dc106_ex_disposition(d, issues)
        dc = _ids(issues, 'DC.106')
        self.assertEqual(len(dc), 1)
        self.assertEqual(dc[0]['severity'], 'Warning')
        self.assertIn('无任何暴露记录', dc[0]['message'])

    def test_dosing_after_reference_end(self):
        d = clean_study()
        d['DS'] = []
        d['DM'][0]['RFXENDTC'] = '2024-02-01'
        issues = []
        rule_dc106_ex_disposition(d, issues)
        dc = _ids(issues, 'DC.106')
        self.assertEqual(len(dc), 1)
        self.assertEqual(dc[0]['severity'], 'Warning')

    def test_clean_no_issue(self):
        issues = []
        rule_dc106_ex_disposition(clean_study(), issues)
        self.assertEqual(issues, [])


class TestDc107DsAeDiscontinuation(unittest.TestCase):
    def test_withdrawn_without_disposition(self):
        d = clean_study()
        d['DS'] = [x for x in d['DS'] if x['USUBJID'] != 'ST-01-003']
        issues = []
        rule_dc107_ds_ae_discontinuation(d, issues)
        self.assertTrue(any('DS 无相应终止/中断处置记录' in i['message']
                            for i in _ids(issues, 'DC.107')))

    def test_withdrawn_but_unrelated_disposition(self):
        d = clean_study()
        d['DS'][2]['DSDECOD'] = 'WITHDRAWAL BY SUBJECT'
        issues = []
        rule_dc107_ds_ae_discontinuation(d, issues)
        self.assertTrue(any('非 ADVERSE EVENT / DEATH' in i['message']
                            for i in _ids(issues, 'DC.107')))

    def test_death_disposition_is_compatible(self):
        """因 AE 停药且 DS=DEATH 属合理组合，不得误报。"""
        issues = []
        rule_dc107_ds_ae_discontinuation(clean_study(), issues)
        self.assertEqual(issues, [])

    def test_ds_ae_discontinuation_without_ae_record(self):
        dm = [{'USUBJID': 'ST-01-001'}]
        ae = [_ae('ST-01-009', AEACN='DOSE NOT CHANGED')]
        ds = [_ds('ST-01-001', 'ADVERSE EVENT', '2024-02-01')]
        issues = []
        rule_dc107_ds_ae_discontinuation({'DM': dm, 'AE': ae, 'DS': ds}, issues)
        dc = _ids(issues, 'DC.107')
        self.assertEqual(len(dc), 1)
        self.assertEqual(dc[0]['severity'], 'Error')
        self.assertIn('无任何 AE 记录', dc[0]['message'])

    def test_ds_ae_discontinuation_without_aeacn(self):
        dm = [{'USUBJID': 'ST-01-001'}]
        ae = [_ae('ST-01-001', AEACN='DOSE NOT CHANGED')]
        ds = [_ds('ST-01-001', 'ADVERSE EVENT', '2024-02-01')]
        issues = []
        rule_dc107_ds_ae_discontinuation({'DM': dm, 'AE': ae, 'DS': ds}, issues)
        dc = _ids(issues, 'DC.107')
        self.assertEqual(len(dc), 1)
        self.assertEqual(dc[0]['severity'], 'Warning')

    def test_no_ds_domain_skipped(self):
        issues = []
        rule_dc107_ds_ae_discontinuation({'AE': [_ae('X', AEACN='DRUG WITHDRAWN')]}, issues)
        self.assertEqual(issues, [])


class TestDc108DsDisposition(unittest.TestCase):
    def test_subject_without_disposition(self):
        d = clean_study()
        d['DS'] = [x for x in d['DS'] if x['USUBJID'] != 'ST-01-002']
        issues = []
        rule_dc108_ds_disposition(d, issues)
        dc = _ids(issues, 'DC.108')
        self.assertEqual(len(dc), 1)
        self.assertEqual(dc[0]['usubjid'], 'ST-01-002')
        self.assertEqual(dc[0]['severity'], 'Warning')

    def test_multiple_terminal_dispositions(self):
        d = clean_study()
        d['DS'].append(_ds('ST-01-001', 'LOST TO FOLLOW-UP', '2024-03-05'))
        issues = []
        rule_dc108_ds_disposition(d, issues)
        self.assertTrue(any('研究终止类处置' in i['message'] for i in _ids(issues, 'DC.108')))

    def test_completed_and_death_conflict(self):
        d = clean_study()
        d['DS'].append(_ds('ST-01-003', 'COMPLETED', '2024-02-10'))
        issues = []
        rule_dc108_ds_disposition(d, issues)
        errs = [i for i in _ids(issues, 'DC.108') if i['severity'] == 'Error']
        self.assertTrue(any('处置结论矛盾' in i['message'] for i in errs))

    def test_disposition_before_reference_start(self):
        d = clean_study()
        d['DS'][0]['DSSTDTC'] = '2023-12-01'
        issues = []
        rule_dc108_ds_disposition(d, issues)
        dc = [i for i in _ids(issues, 'DC.108') if i['severity'] == 'Error']
        self.assertEqual(len(dc), 1)
        self.assertIn('早于 DM 参考起始日', dc[0]['message'])

    def test_clean_no_issue(self):
        issues = []
        rule_dc108_ds_disposition(clean_study(), issues)
        self.assertEqual(issues, [])


class TestDc109DmRefVsEx(unittest.TestCase):
    def test_rfxstdtc_mismatch(self):
        d = clean_study()
        d['DM'][0]['RFXSTDTC'] = '2024-01-05'
        issues = []
        rule_dc109_dm_ref_vs_ex(d, issues)
        dc = _ids(issues, 'DC.109')
        self.assertEqual(len(dc), 1)
        self.assertEqual(dc[0]['variable'], 'RFXSTDTC')
        self.assertEqual(dc[0]['severity'], 'Warning')

    def test_rfxendtc_mismatch(self):
        d = clean_study()
        d['DM'][2]['RFXENDTC'] = '2024-02-09'
        issues = []
        rule_dc109_dm_ref_vs_ex(d, issues)
        self.assertTrue(any(i['variable'] == 'RFXENDTC' for i in _ids(issues, 'DC.109')))

    def test_blank_reference_with_exposure(self):
        d = clean_study()
        d['DM'][0]['RFXSTDTC'] = ''
        issues = []
        rule_dc109_dm_ref_vs_ex(d, issues)
        dc = _ids(issues, 'DC.109')
        self.assertEqual(len(dc), 1)
        self.assertEqual(dc[0]['severity'], 'Error')

    def test_falls_back_to_rfstdtc_when_no_rfx(self):
        dm = [{'USUBJID': 'ST-01-001', 'RFSTDTC': '2024-01-09'}]
        ex = [_ex('ST-01-001', st='2024-01-01', en='2024-02-01')]
        issues = []
        rule_dc109_dm_ref_vs_ex({'DM': dm, 'EX': ex}, issues)
        dc = _ids(issues, 'DC.109')
        self.assertEqual(len(dc), 1)
        self.assertEqual(dc[0]['variable'], 'RFSTDTC')

    def test_clean_no_issue(self):
        issues = []
        rule_dc109_dm_ref_vs_ex(clean_study(), issues)
        self.assertEqual(issues, [])


class TestDc110SaeFlags(unittest.TestCase):
    def test_fatal_but_not_serious(self):
        d = clean_study()
        d['AE'][1]['AESER'] = 'N'
        d['AE'][1]['AESDTH'] = 'N'
        d['AE'][1]['AESHOSP'] = 'N'
        issues = []
        rule_dc110_sae_flag_consistency(d, issues)
        self.assertTrue(any('致死性 AE 必为严重不良事件' in i['message']
                            for i in _ids(issues, 'DC.110')))

    def test_aesdth_y_but_outcome_not_fatal(self):
        d = clean_study()
        d['AE'][1]['AEOUT'] = 'RECOVERED/RESOLVED'
        issues = []
        rule_dc110_sae_flag_consistency(d, issues)
        dc = [i for i in _ids(issues, 'DC.110') if i['variable'] == 'AEOUT']
        self.assertEqual(len(dc), 1)
        self.assertEqual(dc[0]['severity'], 'Error')

    def test_serious_without_criteria(self):
        d = clean_study()
        d['AE'][0]['AESER'] = 'Y'
        issues = []
        rule_dc110_sae_flag_consistency(d, issues)
        dc = [i for i in _ids(issues, 'DC.110') if i['severity'] == 'Warning']
        self.assertEqual(len(dc), 1)
        self.assertIn('判定标准变量', dc[0]['message'])

    def test_nonserious_with_criteria_y(self):
        d = clean_study()
        d['AE'][0]['AESHOSP'] = 'Y'
        issues = []
        rule_dc110_sae_flag_consistency(d, issues)
        dc = [i for i in _ids(issues, 'DC.110') if i['severity'] == 'Error']
        self.assertEqual(len(dc), 1)
        self.assertIn('AESHOSP', dc[0]['message'])

    def test_no_criteria_columns_skipped(self):
        ae = [_ae('ST-01-001', AESER='Y')]
        issues = []
        rule_dc110_sae_flag_consistency({'AE': ae}, issues)
        self.assertEqual(issues, [])

    def test_clean_no_issue(self):
        issues = []
        rule_dc110_sae_flag_consistency(clean_study(), issues)
        self.assertEqual(issues, [])


class TestCrossDomainIntegration(unittest.TestCase):
    def test_clean_full_study_zero_issues(self):
        """误报门控：自洽的 6 域合成研究跑全部 17 条规则应零 issue。"""
        issues = run_checks(clean_study())
        self.assertEqual(issues, [], f"出现误报：{issues[:5]}")

    def test_dirty_study_hits_expected_rules(self):
        d = clean_study()
        d['DM'][2]['DTHFL'] = 'N'                 # DC.101
        d['DS'][2]['DSSTDTC'] = '2024-02-15'      # DC.102（与 DM/AE 死亡日不符）
        d['AE'][0]['AEENDTC'] = '2024-01-01'      # DC.103（结束早于开始）
        d['LB'][1]['LBDTC'] = '2024-03-20'        # DC.104（死亡后化验）
        d['EX'][0]['EXDOSE'] = '0'                # DC.105
        d['EX'].append(_ex('ST-01-002', st='2024-01-02', en='2024-01-02'))  # DC.106
        d['DS'].append(_ds('ST-01-001', 'LOST TO FOLLOW-UP', '2024-03-05'))  # DC.108
        d['DM'][0]['RFXSTDTC'] = '2024-01-08'     # DC.109
        d['AE'][1]['AESER'] = 'N'                 # DC.110
        ids = {i['rule_id'] for i in run_checks(d)}
        for rid in ('DC.101', 'DC.102', 'DC.103', 'DC.104',
                    'DC.105', 'DC.106', 'DC.108', 'DC.109', 'DC.110'):
            self.assertIn(rid, ids, f"{rid} 未命中")

    def test_single_domain_rules_unchanged(self):
        """增量兼容：仅跑 single 规则集，结果与 v0.2.0 行为一致。"""
        d = clean_study()
        self.assertEqual(run_checks(d, rule_ids=RULE_SETS['single']), [])
        d['DM'][0]['AGE'] = '200'
        issues = run_checks(d, rule_ids=RULE_SETS['single'])
        self.assertEqual({i['rule_id'] for i in issues}, {'DC.003'})

    def test_rule_sets_partition(self):
        # 动态取所有非 all 分区：v0.5.1 起新增 quality，以后再扩族也自动覆盖，
        # 无需再改本断言；新增族若漏加进 all 会在此立即暴露。
        parts = [v for k, v in RULE_SETS.items() if k != 'all']
        flat = [r for part in parts for r in part]
        self.assertEqual(flat, RULE_SETS['all'], '分区按声明顺序拼接应等于 all')
        self.assertEqual(len(flat), len(set(flat)), '各分区之间不得重叠')
        self.assertEqual(set(RULE_SETS['all']), set(RULES))
        self.assertTrue(all(r.startswith('DC.1') for r in RULE_SETS['cross']))
        self.assertTrue(all(r.startswith('DC.2') for r in RULE_SETS['quality']))

    def test_cross_rules_isolated_run(self):
        d = clean_study()
        d['EX'][0]['EXDOSE'] = '0'
        issues = run_checks(d, rule_ids=RULE_SETS['cross'])
        self.assertEqual({i['rule_id'] for i in issues}, {'DC.105'})

    def test_missing_domains_no_crash_no_noise(self):
        """仅 DM 一个域：跨域规则不得崩溃、不得误报。"""
        dm = [_dm('ST-01-001')]
        self.assertEqual(run_checks({'DM': dm}, rule_ids=RULE_SETS['cross']), [])
        self.assertEqual(run_checks({}, rule_ids=RULE_SETS['cross']), [])

    def test_cross_cfg_override_end_to_end(self):
        d = clean_study()
        cfg = {'CROSS_CFG': {'UNTREATED_ARMCD': ['A']}}  # 把 A 组当作未治疗组
        ids = {i['rule_id'] for i in run_checks(d, rule_ids=['DC.106'], cfg=cfg)}
        self.assertEqual(ids, {'DC.106'})
        self.assertEqual(run_checks(d, rule_ids=['DC.106']), [])

    def test_cross_cfg_defaults_have_expected_keys(self):
        for k in ('DEATH_FLAG_VAR', 'AE_FATAL_OUTCOMES', 'EX_DOSE_RANGE',
                  'DS_TERMINAL_DECODES', 'SAE_CRITERIA_VARS',
                  'POST_DEATH_DATE_VARS', 'UNTREATED_ARMCD'):
            self.assertIn(k, CROSS_CFG)

    def test_all_issues_have_severity_and_rule_id(self):
        d = clean_study()
        d['EX'][0]['EXDOSE'] = '0'
        d['DM'][2]['DTHFL'] = 'N'
        for i in run_checks(d):
            self.assertIn(i['severity'], ('Error', 'Warning'))
            self.assertTrue(i['rule_id'].startswith(('DC.', 'CORE-')))
            self.assertTrue(i['message'])


class TestCrossDomainCli(unittest.TestCase):
    def test_cli_rule_set_cross(self):
        import subprocess
        # realpath 解析 Windows 8.3 短名（含 '~'，会被 _SAFE_PATH_RE 白名单拒绝）
        data_dir = os.path.realpath(tempfile.mkdtemp(prefix='qc_x_'))
        out_dir = os.path.realpath(tempfile.mkdtemp(prefix='qc_xout_'))
        d = clean_study()
        d['EX'][0]['EXDOSE'] = '0'   # 植入 DC.105
        for dom, rows in d.items():
            keys = sorted({k for r in rows for k in r})
            with open(os.path.join(data_dir, f'sdtm_{dom.lower()}.csv'), 'w',
                      newline='', encoding='utf-8') as f:
                w = csv.DictWriter(f, fieldnames=keys)
                w.writeheader()
                for r in rows:
                    w.writerow(r)
        script = os.path.join(HERE, '..', 'scripts', 'datacheck_build.py')
        res = subprocess.run(
            [sys.executable, script, '--data', data_dir.replace('\\', '/'),
             '--out', out_dir.replace('\\', '/'), '--rule-set', 'cross'],
            capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, res.stderr)
        with open(os.path.join(out_dir, 'qc_issues.csv'), encoding='utf-8') as f:
            rows = list(csv.DictReader(f))
        self.assertEqual({r['rule_id'] for r in rows}, {'DC.105'})


if __name__ == '__main__':
    unittest.main(verbosity=2)
