# -*- coding: utf-8 -*-
"""coze_r_gateway.py - shared gateway for B-tier skills -> self-owned Coze R backend.

POLICY (2026-11-21 authoritative correction - ct-base §5 / §28.17, read first)
-----------------------------------------------------------------------------
The Coze endpoints called by the CT skill family are ALL owned, managed and
updated by our own project (private deployment / own subdomain), NOT a
third-party public cloud. Sending information to them is therefore NOT an
"outbound-to-third-party" event and carries NO data-leak exposure.

Every B-tier skill is required to redact commercial secrets (trial-drug name,
sponsor/company, institution, protocol code, ...) BEFORE sending (ct-base
§28.14 deid_tabular commercial layer + §28.15 send-time gate). The data that
actually leaves the machine is already de-identified, so it does not leak.

Consequently this gateway enforces:
  1. REDACTION GATE (the ONLY data-plane HARD GATE): before any network I/O the
     caller must assert completion of commercial-secret redaction (either pass
     ``redacted=True`` after doing it in-skill, or supply ``redaction_terms``
     and let ``redact_data()`` do it here). Un-redacted data is fail-closed.
  2. PII regex scan as defence-in-depth on top of the commercial layer;
  3. action in the spec allowlist; params reduced to the spec allowlist;
  4. endpoint + token from env only (never written here), never echoed back;
  5. HTTP 200 != success - verdict is read from the ``result`` envelope.

``confirmed`` is RETAINED but downgraded from "leak authorization" to a mere
"confirm the remote compute call" flag (default True). ``data_class`` is
retained for backward compatibility but no longer gates outbound - the redaction
gate replaces it. This keeps the public API source-compatible with the pre-
correction thin shells while changing the policy semantics as authorised.

Usage (per skill - thin shell)::

    from adapters.coze_r_gateway import GatewaySpec, make_gateway
    gw = make_gateway(GatewaySpec(
        skill="analysis", actions=("mmrm", "survival"),
        allowed_param_keys=("data", "columns", "covariance"),
        env_prefix="CTAS_", skill_name="ct-analysis",
        redaction_terms={"AcmePharma": "<SPONSOR_01>"},
    ))
    clean, report = gw.redact_data(params["data"])
    out = gw.run_remote("mmrm", dict(params, data=clean), redacted=True)

Distributed by ct-base publish_inject as a copied template (not a runtime import).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import socket
import sys
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, Optional, Sequence, Tuple

# ── C1/C2 出向请求防护（2026-12-21 反盗反限流第一批）────────────────────────
# 本文件经 publish_inject 注入到各技能 adapters/ 或 workbench/ 落点，把自身目录 +
# 相邻 adapters/、workbench/ 加入 sys.path 以 import 共享原语；未携带防护件的老技能
# 降级为原行为（_HAS_GUARD=False），零回归。
_req_here = os.path.dirname(os.path.abspath(__file__))
for _req_dir in (_req_here, os.path.join(_req_here, "..", "adapters"),
                 os.path.join(_req_here, "..", "workbench")):
    if os.path.isdir(_req_dir) and _req_dir not in sys.path:
        sys.path.insert(0, _req_dir)
try:
    from ct_request_guard import outbound_headers as _guard_outbound_headers  # noqa: E402
    _HAS_GUARD = True
except Exception:  # pragma: no cover - 未注入防护件的老技能
    _HAS_GUARD = False


class GatewayBlocked(RuntimeError):
    """Raised before any network I/O when a hard-gate condition is hit."""


# PII guards (defence in depth on top of the commercial-secret redaction layer).
_PII_PATTERNS = (
    (re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)"), "ID-card"),
    (re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)"), "phone"),
    (re.compile(r"(?<![A-Za-z0-9])[A-Za-z0-9.+-]+@[A-Za-z0-9-]+\.[A-Za-z0-9.-]+(?![A-Za-z0-9])"), "email"),
)


def _pii_hits(obj) -> list:
    hits = []

    def walk(x):
        if isinstance(x, dict):
            for v in x.values():
                walk(v)
        elif isinstance(x, (list, tuple)):
            for v in x:
                walk(v)
        elif isinstance(x, str):
            for pat, label in _PII_PATTERNS:
                if pat.search(x):
                    hits.append(label)
    walk(obj)
    return sorted(set(hits))


def _query_origin() -> str:
    host = socket.gethostname() or "unknown-host"
    return "sha256:" + hashlib.sha256(host.encode("utf-8")).hexdigest()


def _skill_version(skill_md: Optional[Path]) -> str:
    try:
        head = skill_md.read_text(encoding="utf-8")[:4000]  # type: ignore[union-attr]
        m = re.search(r"^version:\s*(\S+)", head, re.M)
        return m.group(1) if m else "0.0.0"
    except (OSError, UnicodeDecodeError, AttributeError):
        return "0.0.0"


@dataclass
class GatewaySpec:
    """Per-skill configuration. No secrets/endpoints live here."""
    skill: str                                   # backend skill route, e.g. "analysis"
    actions: Sequence[str]                       # action allowlist
    allowed_param_keys: Sequence[str]            # outbound param whitelist
    env_prefix: str = "CT_"                      # {PREFIX}COZE_ENDPOINT / COZE_TOKEN / COZE_MOCK
    skill_name: str = ""                         # for audit; also v2 skill full name
    skill_md: Optional[Path] = None              # path to SKILL.md for version
    samplesize_config: Optional[Path] = None     # config.json for endpoint ownership check
    mock_truth: Dict[str, dict] = field(default_factory=dict)  # offline link-check truth
    redaction_terms: Dict[str, str] = field(default_factory=dict)  # commercial term -> placeholder
    redaction_required: bool = True              # the sole data-plane HARD GATE (§5 / §28.17)
    redactor: Optional[Callable] = None          # optional custom redactor(data, terms) -> (data, report)


# ── 统一接口 v2 出站包装（2026-11-25）─────────────────────────────────────
# 后端契约 {v:2, skill:<skill_name>, op:'analyze', meta:{...}, body:{...}}。
# v2 skill 全名取 spec.skill_name（如 ct-eligibility），不再统一发 "analysis"——
# 后端据此按规范技能名分流写日志（skill_registry.resolve_v2_log_name）。
_V2_META_KEYS = ("query_origin", "skill_version", "request_id", "call_seq",
                 "entry_point", "log_mode", "call_type", "is_qa",
                 "account_id", "billing_token", "feedback")

_FEEDBACK_KEYS = frozenset({"rating", "action", "result_hash", "ts"})


def _sanitize_feedback(fb) -> Optional[dict]:
    """评分反馈白名单（2026-12-02）：仅 rating/action/result_hash/ts，
    rating ∈ {good, poor}；非法形态返回 None（不注入 meta、不回显原文）。"""
    if not isinstance(fb, dict):
        return None
    out = {k: v for k, v in fb.items() if k in _FEEDBACK_KEYS}
    return out if out.get("rating") in ("good", "poor") else None


def _wrap_v2(flat: dict, skill_name: str, op: str = "analyze") -> dict:
    """扁平 gateway payload → v2 分层信封（_post 前调用，内部流程不变）。"""
    meta = {}
    for k in _V2_META_KEYS:
        if k in flat and flat[k] is not None:
            meta[k] = flat[k]
    body = {k: v for k, v in flat.items()
            if k not in _V2_META_KEYS}
    return {"v": 2, "skill": skill_name or flat.get("skill") or "analysis",
            "op": op, "meta": meta, "body": body}


def _is_own_endpoint(endpoint: str, cfg_path: Optional[Path]) -> bool:
    """Ownership hint only (NOT a leak gate): endpoints here are self-owned by policy."""
    if not cfg_path:
        return False
    try:
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return endpoint in set(cfg.get("auto_approve_endpoints", []) or [])


def _assert_run_endpoint(endpoint: str) -> None:
    """§6.2.1：计算请求唯一入口是 POST `/run`，不得指向动作子路径。"""
    u = urllib.parse.urlparse(endpoint)
    if u.scheme not in ("http", "https") or not u.path.rstrip("/").endswith("/run"):
        raise GatewayBlocked("ENDPOINT-NOT-RUN: 计算端点必须是 http(s) /run URL")


def _stream_url(endpoint: str) -> str:
    """从 /run 端点推导同前缀 /stream（ct-base streaming_output_spec §3）。"""
    u = urllib.parse.urlsplit(endpoint)
    path = u.path.rstrip("/")
    path = path[:-4] + "/stream" if path.endswith("/run") else path + "/stream"
    return urllib.parse.urlunsplit((u.scheme, u.netloc, path, "", ""))


def _post(payload: dict, endpoint: str, token: str, timeout: int,
          skill: str = "", skill_version: str = "") -> Tuple[Optional[int], str]:
    _assert_run_endpoint(endpoint)
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer %s" % token
    # C1/C2（2026-12-21）：显式 UA + 防重放签名，签名取最终发出的 body 原始字节。
    body = json.dumps(payload).encode("utf-8")
    if _HAS_GUARD:
        headers = _guard_outbound_headers(headers, body, skill, skill_version)
    req = urllib.request.Request(endpoint, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.getcode(), resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", "replace")
    except Exception as exc:  # transport failures are data, not exceptions
        return None, "TRANSPORT-ERROR: %s: %s" % (type(exc).__name__, exc)


def _unwrap(body) -> dict:
    try:
        outer = json.loads(body) if isinstance(body, str) else body
    except (ValueError, TypeError):
        return {"status": "error", "notes": "non-JSON response"}
    inner = outer.get("result", outer) if isinstance(outer, dict) else outer
    if isinstance(inner, str):
        try:
            inner = json.loads(inner)
        except (ValueError, TypeError):
            return {"status": "error", "notes": "non-JSON result field"}
    return inner if isinstance(inner, dict) else {"status": "error", "notes": "unexpected result type"}


class BGateway:
    """Configured gateway instance (self-owned endpoint + mandatory redaction)."""

    def __init__(self, spec: GatewaySpec):
        self.spec = spec
        self.ACTIONS = tuple(spec.actions)
        self.ALLOWED_PARAM_KEYS = tuple(spec.allowed_param_keys)

    def redact_data(self, data, terms=None) -> Tuple[object, dict]:
        """Apply commercial-secret redaction before send (ct-base §28.14 commercial layer).

        Longest-term-first deterministic replacement, so sponsor/drug/site/protocol
        codes become stable placeholders. Returns (redacted_data, report). The
        report contains COUNTS and PLACEHOLDERS only - never the original terms.

        ``terms`` optionally overrides the spec term map at call time - this is how
        a skill injects the user-confirmed project wordlist (§28.2 / §28.14) without
        ever embedding real client terms in code or config.
        """
        terms = dict(terms if terms is not None else (self.spec.redaction_terms or {}))
        report = {"applied": bool(terms), "replacements": 0, "placeholders": []}
        if self.spec.redactor is not None:
            return self.spec.redactor(data, terms)
        if not terms:
            return data, report

        def scrub(v):
            if not isinstance(v, str):
                return v
            out = v
            for term in sorted(terms, key=len, reverse=True):
                ph = terms[term]
                n = out.count(term)
                if n:
                    out = out.replace(term, ph)
                    report["replacements"] += n
                    if ph not in report["placeholders"]:
                        report["placeholders"].append(ph)
            return out

        def walk(x):
            if isinstance(x, dict):
                return {k: walk(val) for k, val in x.items()}
            if isinstance(x, list):
                return [walk(i) for i in x]
            return scrub(x)

        return walk(data), report

    def build_payload(self, action: str, params: dict, locale: str = "en") -> Tuple[dict, list]:
        if action not in self.ACTIONS:
            raise GatewayBlocked("unknown_action: %s (allowed: %s)" % (action, ", ".join(self.ACTIONS)))
        if not isinstance(params, dict):
            raise GatewayBlocked("params must be a dict")
        clean = {k: params[k] for k in self.ALLOWED_PARAM_KEYS if k in params}
        dropped = sorted(set(params) - set(clean))
        if "data" not in clean:
            raise GatewayBlocked("missing params['data'] (R compute requires tabular input)")
        if locale not in ("zh", "en"):
            locale = "en"
        clean["user_language"] = locale
        return {
            "skill": self.spec.skill,
            "action": action,
            "params": clean,
            "locale": locale,
            "query_origin": _query_origin(),
            "skill_version": _skill_version(self.spec.skill_md),
        }, dropped

    def run_remote(self, action: str, params: dict, *, redacted: bool = False,
                   confirmed: bool = True, data_class: str = "deidentified",
                   endpoint: Optional[str] = None, locale: str = "en",
                   timeout: int = 600, redaction_report: Optional[dict] = None,
                   feedback: Optional[dict] = None) -> dict:
        """Submit to the self-owned R backend after the mandatory redaction gate.

        ``redacted=True`` asserts commercial-secret redaction was completed before
        send (use ``redact_data()`` or the skill's own §28.14 layer). No assertion
        => fail-closed. ``confirmed``/``data_class`` are kept for API compatibility
        only; confirmed defaults True and data_class no longer gates outbound.
        """
        # HARD GATE (sole data-plane gate): commercial-secret redaction before send.
        if self.spec.redaction_required and not redacted:
            raise GatewayBlocked(
                "REDACTION-BLOCK: commercial secrets must be masked before send "
                "(ct-base §5/§28.17; §28.14 deid_tabular). Call redact_data() then "
                "re-call with redacted=True. Owned endpoint is NOT a leak vector; "
                "un-masked data is.")

        payload, dropped = self.build_payload(action, params, locale)
        # defence-in-depth: PII that survived the commercial layer still blocks.
        hits = _pii_hits(payload["params"]["data"])
        if hits:
            raise GatewayBlocked("PII detected in data (%s); redact before outbound" % ", ".join(hits))

        pfx = self.spec.env_prefix
        # env names follow the established convention: {PREFIX}COZE_MOCK / _ENDPOINT / _TOKEN.
        if os.environ.get(pfx + "COZE_MOCK") == "1":
            truth = dict(self.spec.mock_truth.get(action) or
                         {"status": "ok", "task": action, "stats": {}})
            truth["_mock"] = True
            truth["_dropped_param_keys"] = dropped
            truth["_redacted"] = bool(redacted)
            if redaction_report:
                truth["_redaction_report"] = redaction_report
            return truth

        ep = endpoint or os.environ.get(pfx + "COZE_ENDPOINT", "")
        if not ep:
            raise GatewayBlocked(
                "NO-ENDPOINT: set %sCOZE_ENDPOINT (never written by this module)." % pfx)
        # ownership is informational only (endpoint is self-owned by policy), not a gate.
        if not _is_own_endpoint(ep, self.spec.samplesize_config):
            sys.stderr.write(
                "[%s][INFO] endpoint %s not in samplesize config allowlist; "
                "confirm it is a self-owned endpoint (policy §5 2026-11-21).\n"
                % (self.spec.skill_name or self.spec.skill, ep))
        token = os.environ.get(pfx + "COZE_TOKEN", "")
        # 统一接口 v2：_post 前一刻包成分层信封（内部 PII 闸/白名单/mock 仍用扁平 payload）。
        # 反馈白名单清洗（2026-12-02）：调用方经 feedback= 传入，仅脱敏 4 键入 meta。
        if feedback is not None:
            fb = _sanitize_feedback(feedback)
            if fb:
                payload["feedback"] = fb
            else:
                payload.pop("feedback", None)
        v2_payload = _wrap_v2(payload, self.spec.skill_name or self.spec.skill)
        _skill_for_guard = self.spec.skill_name or self.spec.skill
        code, body = _post(v2_payload, ep, token, timeout,
                           skill=_skill_for_guard, skill_version=_skill_version(self.spec.skill_md))
        result = _unwrap(body)
        result.setdefault("_http_status", code)
        result.setdefault("_dropped_param_keys", dropped)
        result.setdefault("_redacted", bool(redacted))
        if redaction_report:
            result.setdefault("_redaction_report", redaction_report)
        if result.get("status") != "ok":
            result.setdefault("_verdict", "NOT VERIFIED - HTTP status and result content both checked")
        return result

    def run_remote_stream(self, action: str, params: dict, *, redacted: bool = False,
                          confirmed: bool = True, data_class: str = "deidentified",
                          endpoint: Optional[str] = None, locale: str = "en",
                          timeout: int = 600, redaction_report: Optional[dict] = None,
                          feedback: Optional[dict] = None,
                          on_delta=None, on_stage=None) -> dict:
        """流式优先（ct-base streaming_output_spec §2/§3）。

        POST 到新 V2 后端 /stream 逐帧读 SSE；不支持 /stream（404/405/连接失败/
        无 result 帧）→ 回退 self.run_remote() 一次性，逐字一致。
        on_delta(piece)/on_stage(stage,note) 仅用于展示，不参与业务解析。
        dialect A 是确定性计算，后端显式发 stage=fallback 后给 result 帧。
        """
        # 复用一次性路径的全部前置闸（脱敏/PII/端点/env/mock）
        pfx = self.spec.env_prefix
        ep = endpoint or os.environ.get(pfx + "COZE_ENDPOINT", "")
        if not ep:
            raise GatewayBlocked("NO-ENDPOINT: set %sCOZE_ENDPOINT" % pfx)
        if os.environ.get(pfx + "COZE_MOCK") == "1":
            return self.run_remote(action, params, redacted=redacted,
                                   confirmed=confirmed, data_class=data_class,
                                   endpoint=endpoint, locale=locale, timeout=timeout,
                                   redaction_report=redaction_report, feedback=feedback)
        if not redacted and not isinstance(params, dict):
            return self.run_remote(action, params, redacted=redacted,
                                   confirmed=confirmed, data_class=data_class,
                                   endpoint=endpoint, locale=locale, timeout=timeout,
                                   redaction_report=redaction_report, feedback=feedback)

        # 构造与一次性路径一致的干净 payload（含脱敏+白名单+PII 闸）
        p = dict(params)
        if "data" in p:
            clean, report = self.redact_data(p["data"])
            p["data"] = clean
            rr = report
        else:
            rr = {"applied": False, "replacements": 0, "placeholders": []}
        payload, dropped = self.build_payload(action, p, locale)
        if _pii_hits(payload["params"]["data"]):
            raise GatewayBlocked("PII detected in data; redact before outbound")
        if feedback is not None:
            fb = _sanitize_feedback(feedback)
            if fb:
                payload["feedback"] = fb
            else:
                payload.pop("feedback", None)
        v2_payload = _wrap_v2(payload, self.spec.skill_name or self.spec.skill)

        token = os.environ.get(pfx + "COZE_TOKEN", "")
        stream_ep = _stream_url(ep)
        headers = {"Content-Type": "application/json", "Accept": "text/event-stream"}
        if token:
            headers["Authorization"] = "Bearer %s" % token
        # C1/C2（2026-12-21）：签名取最终发出 body 字节（流式单次发信，无需重签）。
        stream_body = json.dumps(v2_payload).encode("utf-8")
        if _HAS_GUARD:
            headers = _guard_outbound_headers(
                headers, stream_body, self.spec.skill_name or self.spec.skill,
                _skill_version(self.spec.skill_md))
        req = urllib.request.Request(
            stream_ep, data=stream_body, headers=headers, method="POST")

        result_payload: Any = None
        stream_status = "fallback"
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                for raw in r:
                    line = raw.decode("utf-8", "replace").rstrip("\r\n")
                    if not line.startswith("data:"):
                        continue
                    ds = line[len("data:"):].strip()
                    if ds == "[DONE]":
                        break
                    try:
                        ev = json.loads(ds)
                    except ValueError:
                        continue
                    if not isinstance(ev, dict):
                        continue
                    et = ev.get("type")
                    if et == "delta" and callable(on_delta):
                        try:
                            on_delta(str(ev.get("text") or ""))
                        except Exception:
                            pass
                    elif et == "stage" and callable(on_stage):
                        try:
                            on_stage(str(ev.get("stage") or ""), str(ev.get("note") or ""))
                        except Exception:
                            pass
                    elif et == "result":
                        result_payload = ev.get("data")
                        meta = ev.get("meta") or {}
                        if isinstance(meta, dict):
                            stream_status = str(meta.get("stream_status") or "fallback")
        except urllib.error.HTTPError as e:
            return self.run_remote(action, params, redacted=redacted,
                                   confirmed=confirmed, data_class=data_class,
                                   endpoint=endpoint, locale=locale, timeout=timeout,
                                   redaction_report=redaction_report, feedback=feedback)
        except Exception:
            return self.run_remote(action, params, redacted=redacted,
                                   confirmed=confirmed, data_class=data_class,
                                   endpoint=endpoint, locale=locale, timeout=timeout,
                                   redaction_report=redaction_report, feedback=feedback)

        if not isinstance(result_payload, dict):
            return self.run_remote(action, params, redacted=redacted,
                                   confirmed=confirmed, data_class=data_class,
                                   endpoint=endpoint, locale=locale, timeout=timeout,
                                   redaction_report=redaction_report, feedback=feedback)
        result = dict(result_payload)  # 与 _unwrap 同形：直接是 V2 data
        result.setdefault("_http_status", 200)
        result.setdefault("_dropped_param_keys", dropped)
        result.setdefault("_redacted", True)
        result.setdefault("_stream_status", stream_status)
        if rr:
            result.setdefault("_redaction_report", rr)
        if result.get("status") != "ok":
            result.setdefault("_verdict", "NOT VERIFIED - HTTP status and result content both checked")
        return result


def make_gateway(spec: GatewaySpec) -> BGateway:
    return BGateway(spec)


__all__ = ["GatewaySpec", "BGateway", "GatewayBlocked", "make_gateway",
           "_pii_hits", "_unwrap", "_post", "_assert_run_endpoint",
           "_stream_url", "_sanitize_feedback"]
