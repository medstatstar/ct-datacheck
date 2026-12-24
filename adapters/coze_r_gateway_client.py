# -*- coding: utf-8 -*-
"""ct-datacheck -> shared Coze R backend (skill=datacheck_core) gateway.

POLICY (2026-11-21 correction, ct-base §5 / §28.17): endpoint is SELF-OWNED ->
submitting is not an outbound/leak event. Commercial secrets are auto-redacted
before every send (§28.14/§28.15); un-redacted data is fail-closed at the gateway.
confirmed/data_class are accepted for API compatibility but no longer gate send.
Credentials from env only (CTDC_COZE_ENDPOINT / _TOKEN), never echoed.
Config is a publish_injected copy (do not hand-edit).
"""
import json as _json
from pathlib import Path

try:
    from adapters.coze_r_gateway import GatewaySpec, GatewayBlocked, make_gateway as _make
except ImportError:  # pragma: no cover
    from .coze_r_gateway import GatewaySpec, GatewayBlocked, make_gateway as _make

_HERE = Path(__file__).resolve().parent
_SPEC = _json.loads((_HERE / "coze_r_gateway_configs.json").read_text(encoding="utf-8"))["skills"]["ct-datacheck"]

GW = _make(GatewaySpec(
    skill="analysis",
    actions=tuple(_SPEC["actions"]),
    allowed_param_keys=tuple(_SPEC["allowed_param_keys"]),
    env_prefix="CTDC_",
    skill_name="ct-datacheck",
    skill_md=_HERE.parent / "SKILL.md",
    samplesize_config=Path.home() / ".workbuddy" / "skills" / "ct-samplesize" / "config" / "config.json",
    mock_truth=_SPEC.get("mock_truth", {}),
))
ACTIONS = GW.ACTIONS
build_payload = GW.build_payload
redact_data = GW.redact_data


def run_remote(action, params, *, redaction_terms=None, redacted=False,
               confirmed=True, data_class="deidentified", **kwargs):
    """Redact-then-submit; caller may pass redacted=True if redacted upstream."""
    if redacted or not isinstance(params, dict):
        return GW.run_remote(action, params, redacted=redacted, **kwargs)
    p = dict(params)
    if "data" in p:
        clean, report = GW.redact_data(p["data"], terms=redaction_terms)
        p["data"] = clean
    else:
        report = {"applied": False, "replacements": 0, "placeholders": []}
    return GW.run_remote(action, p, redacted=True, redaction_report=report, **kwargs)


def run_remote_stream(action, params, *, redaction_terms=None, redacted=False,
                      confirmed=True, data_class="deidentified", **kwargs):
    """流式优先入口（ct-base streaming_output_spec）：委托 GW.run_remote_stream。
    feedback/on_delta/on_stage 经 kwargs 透传；后端无 /stream 时内部回退一次性。"""
    if redacted or not isinstance(params, dict):
        return GW.run_remote_stream(action, params, redacted=redacted, **kwargs)
    p = dict(params)
    if "data" in p:
        clean, report = GW.redact_data(p["data"], terms=redaction_terms)
        p["data"] = clean
    else:
        report = {"applied": False, "replacements": 0, "placeholders": []}
    return GW.run_remote_stream(action, p, redacted=True, redaction_report=report, **kwargs)


__all__ = ["ACTIONS", "GatewayBlocked", "build_payload", "redact_data",
           "run_remote", "run_remote_stream", "GW"]
