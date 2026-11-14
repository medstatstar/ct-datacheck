#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tests/test_dc_registry_integrity.py — DataCheck RULES 注册表完整性 / 接线契约测试。

⚠️ 已知缺陷（已实测确认）：datacheck_build.py 对 DC.010–DC.018 存在**两套**注册：
  - 第一处 RULES 字典（约 L1752）：DC.010–DC.018 指向一组「缺失必填/日期逻辑/序号唯一」函数；
  - 其后 RULES.update({...})（约 L2434）：用一组**语义更窄、与 RULE_PROVENANCE 一致**的函数
    覆盖了上述 12 条。第一处的定义因此成为**死代码**，且两处语义相互矛盾
    （如 DC.012 第一处=CM 日期逻辑/Error，第二处=CMINDC 文本/ Warning）。

本文件锁定**第二处（与 provenance 一致）的实际接线**，并断言第一处的函数已不再被任何
rule_id 接线（即死代码）；若有人误将第一处恢复，相应断言会立即翻红，从而把该回归缺陷
变成可自动捕获的测试。
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.abspath(os.path.join(HERE, '..', 'scripts'))
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

import datacheck_build as db  # noqa: E402

# DC.010–DC.018 实际接线（与 RULE_PROVENANCE / 第二处 RULES.update 一致）
EXPECTED_WIRED = {
    'DC.010': 'rule_dc010_cm_decod_missing',
    'DC.011': 'rule_dc011_cm_stdtc_format',
    'DC.012': 'rule_dc012_cm_indc_logic',
    'DC.013': 'rule_dc013_ds_decod_dsdtc_consistency',
    'DC.014': 'rule_ds014_dsseq_uniqueness',
    'DC.015': 'rule_dc015_ds_decod_valid',
    'DC.016': 'rule_dc016_sv_date_logic',
    'DC.017': 'rule_dc017_sv_stdy_range',
    'DC.018': 'rule_dc018_sv_endtc_required',
}

# 第一处注册表中定义的「死代码」函数（不应被任何 rule_id 接线）
STALE_DEAD_FUNCS = {
    'rule_dc010_cm_missing_required', 'rule_dc011_cm_date_format',
    'rule_dc012_cm_logic', 'rule_dc013_ds_missing_required',
    'rule_dc014_ds_date_consistency', 'rule_dc015_ds_seq_uniqueness',
    'rule_dc016_sv_missing_required', 'rule_dc017_sv_date_logic',
    'rule_dc018_sv_visit_uniqueness',
}


class TestWiredFunctionIdentity(unittest.TestCase):
    def test_dc010_018_wired_as_expected(self):
        for rid, fname in EXPECTED_WIRED.items():
            self.assertIn(rid, db.RULES, "规则 %s 未在 RULES 注册" % rid)
            self.assertEqual(db.RULES[rid][0].__name__, fname,
                             "规则 %s 实际接线 %s，期望 %s（注册表被改动？）"
                             % (rid, db.RULES[rid][0].__name__, fname))

    def test_severity_matches_provenance(self):
        # DC.012/DC.013/DC.015/DC.018 实际为 Warning（与第二处一致）；断言严重级不回退为 Error
        for rid in ('DC.012', 'DC.013', 'DC.015', 'DC.018'):
            self.assertEqual(db.RULES[rid][2], 'Warning',
                             "%s 严重级应为 Warning（provenance 一致），实际 %s"
                             % (rid, db.RULES[rid][2]))


class TestStaleFunctionsAreDead(unittest.TestCase):
    def test_stale_functions_not_wired(self):
        wired_names = {fn.__name__ for fn in (v[0] for v in db.RULES.values())}
        still_wired = STALE_DEAD_FUNCS & wired_names
        self.assertEqual(still_wired, set(),
                         "以下第一处注册表函数为死代码却仍被接线：%s" % sorted(still_wired))

    def test_stale_functions_defined_but_unused(self):
        # 这些函数确实存在（定义未被删除），但已不被任何规则使用 → 标记为待清理
        for fname in sorted(STALE_DEAD_FUNCS):
            self.assertTrue(hasattr(db, fname),
                            "函数 %s 未定义但被列为死代码（列表需更新）" % fname)
            self.assertNotIn(fname, {v[0].__name__ for v in db.RULES.values()},
                             "%s 不应再被 RULES 接线" % fname)


class TestRuleProvenanceConsistency(unittest.TestCase):
    def test_provenance_exists_for_all_rules(self):
        for rid in db.RULES:
            self.assertIn(rid, db.RULE_PROVENANCE,
                          "规则 %s 缺 RULE_PROVENANCE 出处登记" % rid)

    def test_ruleset_digest_stable(self):
        self.assertTrue(isinstance(db.RULESET_DIGEST, str) and len(db.RULESET_DIGEST) == 12)


if __name__ == '__main__':
    unittest.main(verbosity=2)
