#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ct-datacheck 监查支持模式回归测试（MN.001-MN.005，零真实 PII）。

运行：C:/Tools/anaconda3/python.exe tests/test_monitor.py
"""
import csv
import json
import os
import sys
import tempfile
import unittest
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'scripts'))
from monitor_build import (  # noqa: E402
    run_monitor, parse_iso_prefix, parse_iso_datetime,
    check_sae_onset_missing, check_sae_timeliness, compute_lplv,
    build_sdv_checklist, SAE_REPORT_DEADLINE_HOURS, SDR_STAGES,
)


def _ae(uid, aeser="N", astdtc="2026-01-10", aedecod="HEADACHE"):
    return {"DOMAIN": "AE", "USUBJID": uid, "AESER": aeser,
            "AESTDTC": astdtc, "AEDECOD": aedecod}


def _dm(uid, rfendtc="2026-03-01"):
    return {"DOMAIN": "DM", "USUBJID": uid, "RFSTDTC": "2026-01-01",
            "RFENDTC": rfendtc}


class TestIsoParsing(unittest.TestCase):
    def test_full_and_partial(self):
        self.assertEqual(parse_iso_prefix("2026-03-15"), date(2026, 3, 15))
        self.assertEqual(parse_iso_prefix("2026-03"), date(2026, 3, 1))
        self.assertEqual(parse_iso_prefix("2026"), date(2026, 1, 1))
        self.assertIsNone(parse_iso_prefix(""))
        self.assertIsNone(parse_iso_prefix("not-a-date"))

    def test_datetime(self):
        from datetime import datetime
        self.assertEqual(parse_iso_datetime("2026-03-15T14:30"),
                         datetime(2026, 3, 15, 14, 30))
        self.assertIsNone(parse_iso_datetime("2026-13-40"))


class TestMn001SaeTimeliness(unittest.TestCase):
    def test_within_deadline_no_issue(self):
        datasets = {"AE": [_ae("S-001", aeser="Y")]}
        log = [{"USUBJID": "S-001", "AESTDTC": "2026-01-10",
                "RPTDTC": "2026-01-10T20:00"}]
        issues, summ = check_sae_timeliness(datasets, log)
        self.assertEqual(issues, [])
        self.assertEqual(summ["status"], "CHECKED")
        self.assertEqual(summ["n_breach"], 0)

    def test_breach_flagged(self):
        datasets = {"AE": [_ae("S-001", aeser="Y")]}
        log = [{"USUBJID": "S-001", "AESTDTC": "2026-01-10",
                "RPTDTC": "2026-01-12T09:00"}]
        issues, summ = check_sae_timeliness(datasets, log)
        self.assertEqual(len(issues), 1)
        self.assertEqual(issues[0]["severity"], "Error")
        self.assertEqual(summ["n_breach"], 1)

    def test_no_log_unavailable(self):
        datasets = {"AE": [_ae("S-001", aeser="Y")]}
        issues, summ = check_sae_timeliness(datasets, None)
        self.assertEqual(issues, [])
        self.assertEqual(summ["status"], "UNAVAILABLE")

    def test_missing_rptdtc_warning(self):
        datasets = {"AE": [_ae("S-001", aeser="Y")]}
        log = [{"USUBJID": "S-001", "AESTDTC": "2026-01-10", "RPTDTC": ""}]
        issues, summ = check_sae_timeliness(datasets, log)
        self.assertEqual(len(issues), 1)
        self.assertEqual(issues[0]["severity"], "Warning")
        self.assertEqual(summ["n_unavailable"], 1)


class TestMn002SaeOnset(unittest.TestCase):
    def test_missing_onset_error(self):
        datasets = {"AE": [_ae("S-001", aeser="Y", astdtc="")]}
        issues = check_sae_onset_missing(datasets)
        self.assertEqual(len(issues), 1)
        self.assertEqual(issues[0]["severity"], "Error")

    def test_non_sae_ignored(self):
        datasets = {"AE": [_ae("S-001", aeser="N", astdtc="")]}
        self.assertEqual(check_sae_onset_missing(datasets), [])


class TestMn003Lplv(unittest.TestCase):
    def test_max_date_wins(self):
        datasets = {"DM": [_dm("S-001", rfendtc="2026-02-01"),
                           _dm("S-002", rfendtc="2026-04-15")]}
        r = compute_lplv(datasets, as_of=date(2026, 5, 1))
        self.assertEqual(r["lplv"], "2026-04-15")
        self.assertEqual(r["closure_status"], "ACTIVE")  # 16 天

    def test_likely_closed(self):
        datasets = {"DM": [_dm("S-001", rfendtc="2025-01-01")]}
        r = compute_lplv(datasets, as_of=date(2026, 5, 1))
        self.assertEqual(r["closure_status"], "LIKELY_CLOSED")

    def test_no_dates_unavailable(self):
        datasets = {"DM": [{"DOMAIN": "DM", "USUBJID": "S-001",
                            "RFSTDTC": "", "RFENDTC": ""}]}
        r = compute_lplv(datasets, as_of=date(2026, 5, 1))
        self.assertEqual(r["status"], "UNAVAILABLE")


class TestMn004Sdv(unittest.TestCase):
    def test_missing_critical_field(self):
        datasets = {"AE": [{"DOMAIN": "AE", "USUBJID": "S-001",
                            "AESER": "N", "AESTDTC": "", "AEDECOD": "RASH"}]}
        rows = build_sdv_checklist(datasets)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["variable"], "AESTDTC")

    def test_complete_no_rows(self):
        datasets = {"AE": [_ae("S-001")]}
        self.assertEqual(build_sdv_checklist(datasets), [])


class TestRunMonitorIntegration(unittest.TestCase):
    def test_end_to_end(self):
        datasets = {
            "DM": [_dm("S-001", rfendtc="2026-03-01")],
            "AE": [_ae("S-001", aeser="Y", astdtc="2026-01-10")],
        }
        log = [{"USUBJID": "S-001", "AESTDTC": "2026-01-10",
                "RPTDTC": "2026-01-11T10:00"}]
        issues, summaries = run_monitor(datasets, log, as_of=date(2026, 5, 1))
        mn005 = summaries["MN.005"]
        self.assertEqual(len(mn005["stages"]), 9)
        self.assertEqual(mn005["n_sae"], 1)
        self.assertEqual(mn005["n_subjects"], 1)
        # S3 自动发现指向 SDV 清单
        s3 = [s for s in mn005["stages"] if s["stage"] == "S3"][0]
        self.assertIn("SDV", s3["auto_finding"])

    def test_nine_stage_codes(self):
        codes = [s[0] for s in SDR_STAGES]
        self.assertEqual(codes, [f"S{i}" for i in range(1, 10)])


class TestCli(unittest.TestCase):
    def test_cli_end_to_end(self):
        from monitor_build import main
        with tempfile.TemporaryDirectory() as td:
            dm_p = os.path.join(td, "dm.csv")
            ae_p = os.path.join(td, "ae.csv")
            log_p = os.path.join(td, "log.csv")
            out_d = os.path.join(td, "out", "monitor")
            with open(dm_p, "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=["DOMAIN", "USUBJID",
                                                  "RFSTDTC", "RFENDTC"])
                w.writeheader()
                w.writerow({"DOMAIN": "DM", "USUBJID": "S-001",
                            "RFSTDTC": "2026-01-01", "RFENDTC": "2026-03-01"})
            with open(ae_p, "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=["DOMAIN", "USUBJID",
                                                  "AESER", "AESTDTC", "AEDECOD"])
                w.writeheader()
                # 超时 SAE（48h）+ 缺关键字段（AEDECOD 空）
                w.writerow({"DOMAIN": "AE", "USUBJID": "S-001", "AESER": "Y",
                            "AESTDTC": "2026-01-10", "AEDECOD": ""})
            with open(log_p, "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=["USUBJID", "AESTDTC", "RPTDTC"])
                w.writeheader()
                w.writerow({"USUBJID": "S-001", "AESTDTC": "2026-01-10",
                            "RPTDTC": "2026-01-12T10:00"})
            rc = main(["--data", td, "--sae-log", log_p,
                       "--as-of", "2026-05-01", "--out", out_d])
            self.assertEqual(rc, 1)  # 有 Error
            with open(os.path.join(out_d, "monitor_report.json"),
                      encoding="utf-8") as f:
                rep = json.load(f)
            self.assertGreaterEqual(rep["n_error"], 2)  # MN.001 超时 + MN.004 缺字段
            self.assertTrue(os.path.exists(
                os.path.join(out_d, "monitor_report.md")))

    def test_cli_clean_exit_zero(self):
        from monitor_build import main
        with tempfile.TemporaryDirectory() as td:
            dm_p = os.path.join(td, "dm.csv")
            with open(dm_p, "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=["DOMAIN", "USUBJID",
                                                  "RFSTDTC", "RFENDTC"])
                w.writeheader()
                w.writerow({"DOMAIN": "DM", "USUBJID": "S-001",
                            "RFSTDTC": "2026-01-01", "RFENDTC": "2026-03-01"})
            out_d = os.path.join(td, "out")
            rc = main(["--data", td, "--as-of", "2026-05-01", "--out", out_d])
            self.assertEqual(rc, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
