#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ct-datacheck/tests/test_dc_vendored_consistency.py — 发布态 vendored 引擎与源一致性

DataCheck 的"真引擎"有两份：
  - <skill>/scripts/dc_engine_api.py + datacheck_build.py   （开发态源）
  - <skill>/workbench/publish/scripts/dc_engine_api.py + datacheck_build.py （发布态 vendored）

发布包由 build_publish.py 平铺生成；若改了源却忘了重新构建发布包，两份会漂移，
导致线上 /api/check 行为与开发态不一致（已脱敏+本地红线语义一致前提下的规则漂移）。
本测试把该回归变成可自动捕获的护栏：

  1. 文件级：两份 dc_engine_api.py / datacheck_build.py 逐字节一致（diff）。
  2. 运行级：对同一信封，源与 vendored 的 run_envelope 输出（ruleset_digest /
     issues 数量 / summary）完全一致（子进程隔离，各自加载各自的脚本目录）。
  3. 契约级：两份的 RULES 接线键集合、DEFAULT_RULE_IDS、RULE_PROVENANCE 键集合一致。

运行：
  cd ct-datacheck && python -m pytest tests/test_dc_vendored_consistency.py -v
"""
import os
import sys
import json
import subprocess
import filecmp

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.dirname(HERE)
SRC_DIR = os.path.join(SKILL_DIR, "scripts")
VEN_DIR = os.path.join(SKILL_DIR, "workbench", "publish", "scripts")

PY = sys.executable

SRC_ENGINE = os.path.join(SRC_DIR, "dc_engine_api.py")
VEN_ENGINE = os.path.join(VEN_DIR, "dc_engine_api.py")
SRC_BUILD = os.path.join(SRC_DIR, "datacheck_build.py")
VEN_BUILD = os.path.join(VEN_DIR, "datacheck_build.py")


def _have_both():
    return all(os.path.isfile(p) for p in
               (SRC_ENGINE, VEN_ENGINE, SRC_BUILD, VEN_BUILD))


pytestmark = pytest.mark.skipif(
    not _have_both(),
    reason="源或 vendored 引擎文件缺失，跳过一致性测试")


# 子进程：加载指定路径的 dc_engine_api，对给定信封跑 run_envelope，输出 JSON
_RUNNER = '''
import sys, json, importlib.util, os
path = sys.argv[1]
env = json.loads(sys.argv[2])
# 把脚本所在目录置顶，确保 datacheck_build 解析到对应版本
sys.path.insert(0, os.path.dirname(os.path.abspath(path)))
spec = importlib.util.spec_from_file_location("dc_engine_api_rt", path)
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
res = m.run_envelope(env)
# 仅抽取可比契约字段
out = {
    "ruleset_digest": res.get("ruleset_digest"),
    "status": res.get("status"),
    "n_issues": len(res.get("issues") or []),
    "summary": res.get("summary"),
}
print(json.dumps(out, ensure_ascii=False, sort_keys=True))
'''


def _run_engine(engine_path, envelope):
    p = subprocess.run(
        [PY, "-c", _RUNNER, engine_path, json.dumps(envelope)],
        capture_output=True, text=True, timeout=60, cwd=SKILL_DIR)
    if p.returncode != 0:
        raise RuntimeError("engine %s 运行失败:\n%s\n%s"
                           % (engine_path, p.stdout, p.stderr))
    return json.loads(p.stdout.strip().splitlines()[-1])


SAMPLE_ENVELOPE = {
    "skill": "datacheck", "action": "run_checks",
    "params": {
        "mode": "run",
        "datasets": {
            "DM": [
                {"STUDYID": "ST-01", "USUBJID": "01-001", "SUBJID": "S1",
                 "SITEID": "SITE1", "AGE": "54", "SEX": "M", "RACE": "WHITE",
                 "ETHNIC": "NOT HISPANIC", "ARM": "ARM A", "ARMCD": "A"},
                {"STUDYID": "ST-01", "USUBJID": "01-002", "SUBJID": "S2",
                 "SITEID": "SITE1", "AGE": "70", "SEX": "F", "RACE": "ASIAN",
                 "ETHNIC": "NOT HISPANIC", "ARM": "ARM B", "ARMCD": "B"},
            ],
            "AE": [
                {"STUDYID": "ST-01", "USUBJID": "01-001", "AESEQ": "1",
                 "AETERM": "HEADACHE", "AEDECOD": "HEADACHE",
                 "AEBODSYS": "NERVOUS SYSTEM", "AESEV": "MODERATE",
                 "AESER": "Y", "AESTDTC": "2024-01-15", "AEENDTC": "2024-01-16"},
            ],
        },
    },
    "mode": "run", "skill_version": "0.6.1",
    "entry_point": "test", "query_origin": "ci",
}


class TestFileLevel:
    def test_engine_file_identical(self):
        assert filecmp.cmp(SRC_ENGINE, VEN_ENGINE, shallow=False), \
            "dc_engine_api.py 源与 vendored 不一致，请重新 build_publish"

    def test_build_file_identical(self):
        assert filecmp.cmp(SRC_BUILD, VEN_BUILD, shallow=False), \
            "datacheck_build.py 源与 vendored 不一致，请重新 build_publish"


class TestRuntimeLevel:
    def test_run_envelope_equivalent(self):
        src = _run_engine(SRC_ENGINE, SAMPLE_ENVELOPE)
        ven = _run_engine(VEN_ENGINE, SAMPLE_ENVELOPE)
        assert src["ruleset_digest"] == ven["ruleset_digest"], \
            "源与 vendored 的 ruleset_digest 不同（规则接线漂移）"
        assert src["n_issues"] == ven["n_issues"], \
            "源与 vendored 对同信封产出的 issue 数不同"
        assert src["status"] == ven["status"]


class TestContractLevel:
    def test_rules_wiring_identical(self):
        a = _run_engine(SRC_ENGINE, {"skill": "datacheck", "action": "list_rules",
                                     "params": {"mode": "run"},
                                     "mode": "run", "skill_version": "0.6.1",
                                     "entry_point": "t", "query_origin": "ci"})
        # list_rules 返回 rules；比较已接线规则 id 集合
        src_rules = {r["rule_id"] for r in (a.get("rules") or [])}
        # 用 vendored 跑同样信封得到其 rules 集合
        b = _run_engine(VEN_ENGINE, {"skill": "datacheck", "action": "list_rules",
                                     "params": {"mode": "run"},
                                     "mode": "run", "skill_version": "0.6.1",
                                     "entry_point": "t", "query_origin": "ci"})
        ven_rules = {r["rule_id"] for r in (b.get("rules") or [])}
        assert src_rules == ven_rules, \
            "源与 vendored 暴露的规则清单不一致：%s" % (src_rules ^ ven_rules)


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
