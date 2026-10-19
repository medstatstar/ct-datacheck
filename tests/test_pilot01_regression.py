#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CDISCPilot01 黄金夹具回归（G11 · ct-base references/cdiscpilot01_regression_fixture.md）。

- 夹具为 FDA 公开试点包（22 SDTM 域 · 零 PII），抓取方式见 tests/fixtures/README.md；
  夹具缺失时本套件自动 skip（不假装通过，不联网）。
- 基线为**各域期望命中统计**（非数据本身，可提交）：tests/baselines/pilot01_issue_profile.json。
  规则演进（ruleset digest 变化）后用 --write-baseline 重新生成基线。
- 对抗扰动（CAVE-Onc 协议）：固定 seed 删行 10–50% 后，错误**密度**（Error/剩余行）
  不得高于原始密度的 1.5 倍——删行不应制造误报膨胀。扰动只作用于非 DM 域
  （DM 为子域参照完整性的父锚点；无锚删行会制造真实 RI 违规而非规则误报）。

运行：C:/Tools/anaconda3/python.exe tests/test_pilot01_regression.py [--write-baseline]
"""
import copy
import json
import os
import random
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'scripts'))
sys.path.insert(0, os.path.join(HERE, '..'))
from datacheck_build import (  # noqa: E402
    run_checks, build_datasets_from_dir, RULESET_DIGEST,
)

FIXTURE_CSV_DIR = os.path.join(HERE, 'fixtures', 'pilot01', 'csv')
BASELINES_DIR = os.path.join(HERE, 'baselines')
BASELINE_PATH = os.path.join(BASELINES_DIR, 'pilot01_issue_profile.json')


def _fixture_available():
    if not os.path.isdir(FIXTURE_CSV_DIR):
        return False
    return any(f.lower().endswith('.csv') for f in os.listdir(FIXTURE_CSV_DIR))


def _profile(issues, datasets):
    """期望命中统计：按 (rule_id, domain) 计数 + 合计。"""
    by_rule_domain = {}
    for i in issues:
        key = '%s|%s' % (i['rule_id'], i['domain'])
        by_rule_domain[key] = by_rule_domain.get(key, 0) + 1
    return {
        'ruleset_digest': RULESET_DIGEST,
        'domains': sorted(datasets),
        'row_counts': {dom: len(rows) for dom, rows in datasets.items()},
        'n_issues': len(issues),
        'n_error': sum(1 for i in issues if i['severity'] == 'Error'),
        'by_rule_domain': by_rule_domain,
    }


@unittest.skipUnless(_fixture_available(),
                     'CDISCPilot01 夹具未抓取；见 tests/fixtures/README.md（fetch_pilot01.py）')
class TestPilot01Regression(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.datasets = build_datasets_from_dir(FIXTURE_CSV_DIR)
        cls.issues = run_checks(cls.datasets)
        cls.total_rows = sum(len(r) for r in cls.datasets.values())
        cls.total_errors = sum(1 for i in cls.issues if i['severity'] == 'Error')

    def test_baseline_matches(self):
        """与基线统计比对（digest 一致前提；digest 漂移时提示重新生成基线）。"""
        if not os.path.exists(BASELINE_PATH):
            self.skipTest('基线文件不存在——夹具就绪后用 --write-baseline 生成')
        with open(BASELINE_PATH, encoding='utf-8') as f:
            baseline = json.load(f)
        if baseline.get('ruleset_digest') != RULESET_DIGEST:
            self.skipTest('ruleset_digest 已变化（规则演进）——用 --write-baseline 重新生成基线')
        current = _profile(self.issues, self.datasets)
        self.assertEqual(current['by_rule_domain'], baseline['by_rule_domain'],
                         '期望命中统计与基线不一致（引擎回归漂移）')
        self.assertEqual(current['n_error'], baseline['n_error'])

    def test_adversarial_deletion_does_not_inflate_errors(self):
        """CAVE-Onc 协议：删行不应制造误报密度膨胀。

        设计要点（v0.6.0 修正）：删行**只作用于非 DM 域**——DM 是子域
        参照完整性的父锚点，独立删 DM 行会让幸存的 AE/LB/VS/EX 记录变成
        孤儿，制造**真实的** DC.006 违规（v0.6.0 首次跑通时实测：无锚删 10% →
        DC.006 0→7048，密度 1.59×）。那是扰动自身的结构性副产物，不是规则
        误报，协议要测的是「规则在数据稀疏时是否过度报警」，故父锚点保留。
        锚定后实测密度比 1.00–1.01×（删 10/25/50%），引擎对稀疏化稳健。
        """
        base_density = self.total_errors / max(1, self.total_rows)
        for pct in (0.10, 0.25, 0.50):
            rng = random.Random(20261019)  # 固定 seed 保证可复现
            perturbed = {}
            for dom, rows in self.datasets.items():
                if dom == 'DM':
                    perturbed[dom] = rows  # 父域锚点保留（见 docstring）
                    continue
                keep = [r for r in rows if rng.random() >= pct]
                if keep:
                    perturbed[dom] = keep
            issues2 = run_checks(perturbed)
            rows2 = sum(len(r) for r in perturbed.values())
            err2 = sum(1 for i in issues2 if i['severity'] == 'Error')
            density2 = err2 / max(1, rows2)
            self.assertLessEqual(
                density2, base_density * 1.5,
                '删行 %d%% 后错误密度 %.4f 超过原始 %.4f 的 1.5 倍（疑似误报膨胀）'
                % (int(pct * 100), density2, base_density))


def _write_baseline():
    datasets = build_datasets_from_dir(FIXTURE_CSV_DIR)
    issues = run_checks(datasets)
    os.makedirs(BASELINES_DIR, exist_ok=True)
    with open(BASELINE_PATH, 'w', encoding='utf-8') as f:
        json.dump(_profile(issues, datasets), f, ensure_ascii=False, indent=2)
    print('[完成] 基线已写出：%s（ruleset %s · %d issues · %d error）' % (
        BASELINE_PATH, RULESET_DIGEST, len(issues),
        sum(1 for i in issues if i['severity'] == 'Error')))


if __name__ == '__main__':
    if '--write-baseline' in sys.argv:
        if not _fixture_available():
            print('[失败] 夹具未就绪，无法生成基线', file=sys.stderr)
            sys.exit(2)
        _write_baseline()
        sys.exit(0)
    unittest.main(verbosity=2)
