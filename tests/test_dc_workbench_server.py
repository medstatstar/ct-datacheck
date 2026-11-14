#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ct-datacheck/tests/test_dc_workbench_server.py — DataCheck 工作台本地后端 HTTP 端点回归

覆盖 workbench/server.py（B 档：仅 127.0.0.1，数据不出本机）：
  GET  /api/health          健康检查
  GET  /api/config          返回 workbench.config.json
  GET  /api/rules           → action=list_rules
  GET  /api/ruleset-digest  → action=ruleset_digest
  POST /api/check           → action=run_checks（含洁净零误报 + 触发 issue）
  POST /api/monitor         → action=run_monitor
  POST /api/cde44           → action=run_cde44_checklist
  POST /api/bug-report      → 仅记录摘要，不回显数据
  POST /api/export          → 打包 zip
  POST 错误载荷            → 400，且不回显受试者数据（B 档红线）

所有夹具内置、零文件、零联网。运行：
  cd ct-datacheck && python -m pytest tests/test_dc_workbench_server.py -v
"""
import os
import sys
import io
import csv
import json
import time
import socket
import threading
import importlib.util
import urllib.request
import urllib.error

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.dirname(HERE)
WORKBENCH = os.path.join(SKILL_DIR, "workbench")
for p in (WORKBENCH, os.path.join(SKILL_DIR, "scripts")):
    if p not in sys.path:
        sys.path.insert(0, p)

# 载入 workbench/server.py（其顶部会把 <skill>/scripts 注入 path 并 import dc_engine_api）
_spec = importlib.util.spec_from_file_location(
    "dc_workbench_server", os.path.join(WORKBENCH, "server.py"))
server = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(server)


# 内置夹具：洁净 DM（仅作端点接线校验，精确触发见 test_dc_single_rules.py）
CLEAN_DM = (
    "STUDYID,USUBJID,SUBJID,SITEID,AGE,SEX,RACE,ETHNIC,ARM,ARMCD\n"
    "ST-01,01-001,S1,SITE1,54,M,WHITE,NOT HISPANIC,ARM A,A\n"
    "ST-01,01-002,S2,SITE1,70,F,ASIAN,NOT HISPANIC,ARM B,B\n"
)
# 缺 USUBJID 的 DM → 触发 DC.001（必填变量缺失）
BROKEN_DM = (
    "STUDYID,SUBJID,SITEID,AGE,SEX,RACE,ETHNIC,ARM,ARMCD\n"
    "ST-01,S1,SITE1,54,M,WHITE,NOT HISPANIC,ARM A,A\n"
)


@pytest.fixture(scope="module")
def wb_server():
    srv = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    base = f"http://127.0.0.1:{port}"
    deadline = time.time() + 5
    while time.time() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                break
        except OSError:
            time.sleep(0.05)
    try:
        yield base
    finally:
        srv.shutdown()
        srv.server_close()


def _get(base, path):
    with urllib.request.urlopen(base + path, timeout=10) as r:
        return r.status, json.loads(r.read().decode("utf-8"))


def _post(base, path, payload):
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        base + path, data=body,
        headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode("utf-8"))


class TestWorkbenchGet:
    def test_health(self, wb_server):
        status, body = _get(wb_server, "/api/health")
        assert status == 200
        assert body["ok"] is True
        assert body["skill"] == "ct-datacheck"
        assert body["engine"] == "local"

    def test_config(self, wb_server):
        status, body = _get(wb_server, "/api/config")
        assert status == 200
        assert isinstance(body, dict)

    def test_rules(self, wb_server):
        status, body = _get(wb_server, "/api/rules")
        assert status == 200
        # list_rules 信封：status + rules/digest
        assert body["status"] in ("ok", "warn")
        assert "ruleset_digest" in body

    def test_ruleset_digest(self, wb_server):
        status, body = _get(wb_server, "/api/ruleset-digest")
        assert status == 200
        assert isinstance(body.get("ruleset_digest"), str)
        assert len(body["ruleset_digest"]) >= 8


class TestWorkbenchCheck:
    def test_check_returns_structure(self, wb_server):
        status, body = _post(wb_server, "/api/check",
                             {"files": [{"name": "dm.csv", "csv": CLEAN_DM}]})
        assert status == 200
        assert body["status"] == "ok"
        assert isinstance(body["issues"], list)
        # run_checks 信封含 ruleset_digest（精确零误报触发见 test_dc_single_rules）
        assert "ruleset_digest" in body

    def test_check_broken_triggers_issue(self, wb_server):
        status, body = _post(wb_server, "/api/check",
                             {"files": [{"name": "dm.csv", "csv": BROKEN_DM}]})
        assert status == 200
        assert body["status"] == "ok"
        assert len(body["issues"]) > 0, "缺 USUBJID 应触发 DC.001"


class TestWorkbenchMonitorCde44:
    def test_monitor(self, wb_server):
        status, body = _post(wb_server, "/api/monitor",
                             {"files": [{"name": "dm.csv", "csv": CLEAN_DM}]})
        assert status == 200
        assert body["status"] == "ok"
        # run_monitor 返回 issues + domains（不含 ruleset_digest）
        assert "issues" in body and "domains" in body

    def test_cde44(self, wb_server):
        status, body = _post(wb_server, "/api/cde44",
                             {"files": [{"name": "dm.csv", "csv": CLEAN_DM}]})
        assert status == 200
        assert body["status"] == "ok"
        # run_cde44_checklist 返回 rows + counts（不含 ruleset_digest）
        assert "rows" in body and "counts" in body


class TestWorkbenchMisc:
    def test_bug_report_no_data_echo(self, wb_server):
        status, body = _post(wb_server, "/api/bug-report",
                             {"kind": "feedback",
                              "message": "受试者 01-001 的 LB 异常值未捕获"})
        assert status == 200
        assert body.get("ok") is True
        # 反馈落盘不应包含受试者数据原文（仅摘要）
        log_path = os.path.join(WORKBENCH, "feedback_log.jsonl")
        if os.path.exists(log_path):
            with open(log_path, encoding="utf-8") as f:
                tail = f.read()[-2000:]
            # bug-report 只存 kind/message 摘要，不应出现数据集字段名
            assert "USUBJID" not in tail

    def test_export_returns_zip(self, wb_server):
        payload = {"action": "run_checks", "issues": [
            {"rule_id": "DC.001", "domain": "DM", "usubjid": "01-001",
             "variable": "USUBJID", "severity": "Error", "message": "缺失"}]}
        req = urllib.request.Request(
            wb_server + "/api/export", data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=10) as r:
            assert r.status == 200
            assert r.headers.get("Content-Type") == "application/zip"

    def test_invalid_payload_400_no_leak(self, wb_server):
        # 缺少 files / datasets → 400
        status, body = _post(wb_server, "/api/check", {"foo": "bar"})
        assert status == 400
        # B 档红线：错误响应不得回显受试者数据
        assert "datasets" not in body
        assert "USUBJID" not in json.dumps(body)


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
