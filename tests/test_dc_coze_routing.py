#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ct-datacheck/tests/test_dc_coze_routing.py — 统一 Coze 信封分发路由回归

2026-11-12：三技能统一镜像缺口已收口，`_SKILLS` 扩为
("sdtm","adam","datacheck")。本测试锁定统一入口
（ct-sdtm/adapters/coze/src/handler.py）的路由契约：

  - 响应信封六字段完整：status / data / engine / engine_version / skill / skill_version / notes
  - skill 缺省 = sdtm（旧请求向后兼容，无 skill 字段仍路由到 SDTM）
  - skill=sdtm / skill=adam 正常分发（legacy 回归）
  - 未知 skill → status=error 且 notes 指明 unknown skill
  - skill=datacheck 六个 action 正常分发（run_checks / run_monitor /
    run_cde44_checklist / structure_check / list_rules / ruleset_digest）
  - 引擎闭包缺失时明确报错，不静默降级；闭包与真源逐文件一致

早期「datacheck 未接入」的缺口护栏已翻转为正向契约；若 `_SKILLS` 再次回退，
test_datacheck_is_routed 会立即失败。

夹具内置、零联网；闭包一致性检查只读本地文件。运行：
  cd ct-datacheck && python -m pytest tests/test_dc_coze_routing.py -v
"""
import os
import sys
import importlib.util

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.dirname(HERE)                       # ct-datacheck
SKILLS_ROOT = os.path.dirname(SKILL_DIR)                # skills/
HANDLER_PATH = os.path.join(
    SKILLS_ROOT, "ct-sdtm", "adapters", "coze", "src", "handler.py")

pytestmark = pytest.mark.skipif(
    not os.path.isfile(HANDLER_PATH),
    reason="统一 Coze handler 不在预期路径，跳过路由测试")


_spec = importlib.util.spec_from_file_location("coze_handler", HANDLER_PATH)
sys.path.insert(0, os.path.dirname(HANDLER_PATH))
handler = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(handler)


_SKILL_VERSIONS = {"sdtm": "2.8.0", "adam": "0.6.0", "datacheck": "0.6.1"}


def _env(skill, action, params=None):
    return {
        "action": action,
        "params": params or {},
        "mode": "run",
        "skill_version": _SKILL_VERSIONS.get(skill, "0.0.0"),
        "entry_point": "ci",
        "query_origin": "ci",
        "skill": skill,
    }


_DM_DATA = {"DM": [
    {"STUDYID": "S1", "USUBJID": "ST-01-001", "AGE": "50", "SEX": "M",
     "RFSTDTC": "2024-01-01"},
    {"STUDYID": "S1", "USUBJID": "ST-01-002", "AGE": "", "SEX": "F",
     "RFSTDTC": "2024-01-02"},
]}


REQUIRED_FIELDS = {"status", "data", "engine", "engine_version",
                  "skill", "skill_version", "notes"}


class TestEnvelopeContract:
    def _check_fields(self, resp, expected_skill):
        missing = REQUIRED_FIELDS - set(resp.keys())
        assert not missing, f"响应信封缺字段 {missing}"
        assert resp["skill"] == expected_skill
        assert resp["status"] in ("ok", "warn", "error")

    def test_sdtm_route_response_shape(self):
        r = handler.handle_envelope(_env("sdtm", "list_domains"))
        self._check_fields(r, "sdtm")

    def test_adam_route_response_shape(self):
        r = handler.handle_envelope(_env("adam", "adam_list_datasets"))
        self._check_fields(r, "adam")

    def test_default_skill_is_sdtm_legacy(self):
        # 旧请求（无 skill 字段）应向后兼容路由到 sdtm
        env = _env("sdtm", "list_domains")
        del env["skill"]
        r = handler.handle_envelope(env)
        self._check_fields(r, "sdtm")

    def test_unknown_skill_rejected(self):
        r = handler.handle_envelope(_env("zzz", "list_domains"))
        assert r["status"] == "error"
        assert any("unknown skill" in (n or "") for n in r.get("notes", []))


class TestDatacheckRoute:
    """统一后端已接入 datacheck（2026-11-12 缺口收口后的正向契约）。"""

    def _fields(self, resp):
        missing = REQUIRED_FIELDS - set(resp.keys())
        assert not missing, f"响应信封缺字段 {missing}"
        assert resp["skill"] == "datacheck"
        assert resp["skill_version"] == "0.6.1"

    def test_datacheck_is_routed(self):
        assert set(handler._SKILLS) == {"sdtm", "adam", "datacheck"}
        assert set(handler._DISPATCHERS) == set(handler._SKILLS)

    def test_list_rules_shape(self):
        r = handler.handle_envelope(_env("datacheck", "list_rules"))
        self._fields(r)
        assert r["status"] == "ok"
        assert len(r["data"]["rules"]) == 38
        assert not any("skill_version drift" in (n or "") for n in r["notes"])

    @pytest.mark.parametrize("action,params", [
        ("run_checks", {"datasets": _DM_DATA, "rule_set": "single"}),
        ("run_monitor", {"datasets": _DM_DATA}),
        ("run_cde44_checklist", {"datasets": _DM_DATA}),
        ("structure_check", {"datasets": _DM_DATA}),
        ("list_rules", {}),
        ("ruleset_digest", {}),
    ])
    def test_six_actions_dispatch(self, action, params):
        r = handler.handle_envelope(_env("datacheck", action, params))
        self._fields(r)
        assert r["status"] == "ok", (action, r["data"])
        assert r["data"]["action"] == action

    def test_run_checks_real_findings(self):
        r = handler.handle_envelope(
            _env("datacheck", "run_checks", {"datasets": _DM_DATA, "rule_set": "single"}))
        assert r["status"] == "ok"
        assert r["data"]["summary"]["n_issues"] >= 1

    def test_unknown_action_rejected(self):
        r = handler.handle_envelope(_env("datacheck", "fly"))
        assert r["status"] == "error"
        assert "unknown action" in r["data"].get("reason", "")

    def test_missing_closure_fails_loudly(self, monkeypatch):
        import datacheck_engine
        monkeypatch.setattr(datacheck_engine, "_SCRIPTS",
                            os.path.join(HERE, "_no_such_closure_", "scripts"))
        r = handler.handle_envelope(_env("datacheck", "list_rules"))
        assert r["status"] == "error"
        assert "闭包未部署" in r["data"].get("error", "")

    def test_engine_closure_in_sync(self):
        sync = os.path.join(SKILL_DIR, "scripts", "sync_coze_engine.py")
        if not os.path.isfile(sync):
            pytest.skip("同步脚本不存在")
        import subprocess
        cp = subprocess.run([sys.executable, sync, "--check"],
                            capture_output=True, text=True)
        assert cp.returncode == 0, cp.stdout + cp.stderr


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
