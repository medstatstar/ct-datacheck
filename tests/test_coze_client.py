#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tests/test_coze_client.py — Coze 瘦客户端（本地侧预研 · G14）。

覆盖：
- mock / unconfigured / blocked / fail-closed（内核缺失）/ error（授权放行后
  连接失败）五态语义；
- 信封契约：R6 六字段、skill 路由、locale→user_language、未知 action ValueError；
- 横切内核委托（query_origin / sanitize / skill_version / 授权）与
  直通降级（ck=None 时不崩溃）；
- B 档 data_boundary 恒带；coze_available 三态；run_local 本地降级。

内核加载策略：从 ct-base 单一真相源 `coze_kernel.py` 以 'coze_kernel'
名注册 sys.modules 后 reload 本客户端（不向 adapters/ 落盘——发布期
publish_inject 才注入副本，测试只验证委托逻辑）。
"""
import contextlib
import importlib
import importlib.util
import io
import os
import re
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
ADAPTERS = os.path.abspath(os.path.join(HERE, '..', 'adapters'))
SCRIPTS = os.path.abspath(os.path.join(HERE, '..', 'scripts'))
for p in (ADAPTERS, SCRIPTS):
    if p not in sys.path:
        sys.path.insert(0, p)

CT_BASE = Path(os.path.expanduser('~/.workbuddy/skills/ct-base'))
KERNEL_SRC = CT_BASE / 'adapters' / 'coze_kernel.py'

_ENV_KEYS = ('CTDC_COZE_MOCK', 'CTDC_COZE_ENDPOINT', 'CTDC_COZE_TOKEN',
             'CTDC_COZE_MIN_INTERVAL', 'CTDC_ACCOUNT_ID', 'CTDC_BILLING_TOKEN',
             'HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy')


def _strip_env():
    """删除 CTDC_*/代理 env 键（回到干净基线）。"""
    saved = {}
    for k in _ENV_KEYS:
        if k in os.environ:
            saved[k] = os.environ.pop(k)
    return saved


def _restore_env(saved):
    os.environ.update(saved)


def _register_kernel():
    """把 ct-base 内核注册为 sys.modules['coze_kernel']（不存在则跳过）。"""
    if not KERNEL_SRC.exists():
        return False
    spec = importlib.util.spec_from_file_location('coze_kernel', str(KERNEL_SRC))
    mod = importlib.util.module_from_spec(spec)
    sys.modules['coze_kernel'] = mod
    spec.loader.exec_module(mod)
    return True


@unittest.skipUnless(KERNEL_SRC.exists(), 'ct-base coze_kernel.py 不可用')
class CozeClientCase(unittest.TestCase):
    """公共 setUp/tearDown：内核在场 + env 干净。"""

    def setUp(self):
        self._saved_env = _strip_env()
        self._had_kernel = 'coze_kernel' in sys.modules
        self._old_kernel = sys.modules.get('coze_kernel')
        self.assertTrue(_register_kernel())
        import coze_client
        self.cc = importlib.reload(coze_client)
        # 授权白名单指向确定不存在的配置（幂等 blocked 语义）
        self._old_config_rel = self.cc._CK.config_rel
        self.cc._CK.config_rel = 'ct-datacheck-test-ghost/config.json'

    def tearDown(self):
        self.cc._CK.config_rel = self._old_config_rel
        if self._had_kernel and self._old_kernel is not None:
            sys.modules['coze_kernel'] = self._old_kernel
        else:
            sys.modules.pop('coze_kernel', None)
        import coze_client
        importlib.reload(coze_client)
        _restore_env(self._saved_env)

    # -- 工具 ----------------------------------------------------------------
    def _backend(self, **kw):
        return self.cc.DataCheckBackend(**kw)


class TestEnvelopeContract(CozeClientCase):
    def test_build_envelope_six_fields(self):
        b = self._backend()
        env = b.build_envelope('run_checks', {'datasets': {'DM': []}})
        for k in ('skill', 'action', 'params', 'mode', 'skill_version',
                  'entry_point', 'query_origin'):
            self.assertIn(k, env)
        self.assertEqual(env['skill'], 'datacheck')
        self.assertEqual(env['action'], 'run_checks')
        self.assertEqual(env['mode'], 'run')
        self.assertRegex(env['query_origin'], r'^sha256:[0-9a-f]{64}$')

    def test_build_envelope_locale(self):
        b = self._backend()
        self.assertEqual(b.build_envelope('run_checks', {})['params']['user_language'], 'zh')
        self.assertEqual(
            b.build_envelope('run_checks', {}, locale='en-US')['params']['user_language'], 'en')
        # 显式传入的 user_language 不被 locale 覆写
        self.assertEqual(
            b.build_envelope('run_checks', {'user_language': 'zh'},
                             locale='en')['params']['user_language'], 'zh')

    def test_build_envelope_unknown_action(self):
        b = self._backend()
        with self.assertRaises(ValueError):
            b.build_envelope('fly', {})

    def test_actions_same_source_as_engine_api(self):
        import dc_engine_api as api
        self.assertEqual(self.cc.ACTIONS, api.ACTIONS)

    def test_account_billing_injected_only_when_present(self):
        b = self._backend()
        env = b.build_envelope('list_rules', {})
        self.assertNotIn('account_id', env)
        self.assertNotIn('billing_token', env)
        with mock.patch.dict(os.environ, {'CTDC_ACCOUNT_ID': 'acc-1',
                                          'CTDC_BILLING_TOKEN': 'bt-1'}):
            env2 = b.build_envelope('list_rules', {})
        self.assertEqual(env2['account_id'], 'acc-1')
        self.assertEqual(env2['billing_token'], 'bt-1')


class TestKernelDelegation(CozeClientCase):
    def test_query_origin_delegated(self):
        self.assertRegex(self.cc._query_origin(), r'^sha256:[0-9a-f]{64}$')

    def test_sanitize_strips_pii(self):
        out = self.cc.sanitize({'phone': '13800138000', 'mail': 'a@b.com',
                                'id': '110101199003077316', 'keep': 'AGE=63'})
        self.assertEqual(out['phone'], '<PHONE>')
        self.assertEqual(out['mail'], '<EMAIL>')
        self.assertEqual(out['id'], '<ID>')
        self.assertEqual(out['keep'], 'AGE=63')

    def test_sanitize_no_mutation(self):
        src = {'phone': '13800138000'}
        self.cc.sanitize(src)
        self.assertEqual(src['phone'], '13800138000')

    def test_skill_version_from_skill_md(self):
        # _CK.skill_md 指向本技能 SKILL.md —— frontmatter version 可读
        self.assertRegex(self.cc._skill_version(), r'^\d+\.\d+\.\d+')

    def test_assess_contract_drift_heal(self):
        parsed = {'validation_issues': [1, 2]}  # issues 的历史别名
        out, drift = self.cc._assess_contract(parsed)
        self.assertTrue(drift)
        self.assertIn('issues', out)

    def test_rate_limit_env_zero_skips_sleep(self):
        """CTDC_COZE_MIN_INTERVAL=0 → 调试豁免不 sleep。"""
        with mock.patch.dict(os.environ, {'CTDC_COZE_MIN_INTERVAL': '0'}):
            t0 = time.monotonic()
            self.cc._rate_limit_wait()
            self.assertLess(time.monotonic() - t0, 0.5)


class TestRunStates(CozeClientCase):
    """run() 五态：mock / unconfigured / blocked / error / coze。"""

    def test_mock_state(self):
        with mock.patch.dict(os.environ, {'CTDC_COZE_MOCK': '1'}):
            b = self._backend()
            res, meta = b.run('run_checks', {'datasets': {'DM': []}})
        self.assertEqual(meta['backend'], 'mock')
        self.assertEqual(res['status'], 'ok')
        self.assertIsNotNone(meta['data_boundary'])
        self.assertIn('B 档', meta['data_boundary'])

    def test_mock_all_actions(self):
        with mock.patch.dict(os.environ, {'CTDC_COZE_MOCK': '1'}):
            b = self._backend()
            for a in self.cc.ACTIONS:
                res, meta = b.run(a, {})
                self.assertEqual(res['status'], 'ok', a)
                self.assertEqual(meta['backend'], 'mock', a)

    def test_unconfigured_state(self):
        b = self._backend()
        res, meta = b.run('list_rules', {})
        self.assertIsNone(res)
        self.assertEqual(meta['backend'], 'unconfigured')
        self.assertIn('ct-sdtm.coze.site/run', meta['hint'])

    def test_blocked_state_no_authorization(self):
        b = self._backend(endpoint='https://ct-sdtm.coze.site/run')
        with contextlib.redirect_stderr(io.StringIO()) as err:
            res, meta = b.run('list_rules', {})
        self.assertIsNone(res)
        self.assertEqual(meta['backend'], 'blocked')
        self.assertIn('AUTH-BLOCK', err.getvalue())

    def test_blocked_fail_closed_when_kernel_missing(self):
        """内核缺失 → 授权无法评估 → fail-closed 拒绝（不发送）。"""
        self.cc.ck = None
        b = self._backend(endpoint='https://ct-sdtm.coze.site/run')
        with contextlib.redirect_stderr(io.StringIO()) as err:
            res, meta = b.run('list_rules', {})
        self.assertIsNone(res)
        self.assertEqual(meta['backend'], 'blocked')
        self.assertIn('coze_kernel 未注入', err.getvalue())

    def test_authorized_then_unreachable_is_error_state(self):
        """授权放行后连接失败 → backend='error'（非 blocked），提示本地兜底。"""
        ep = 'https://127.0.0.1:9/run'
        b = self._backend(endpoint=ep)
        self.cc.authorize_endpoint(ep)  # 会话内存授权
        with mock.patch.dict(os.environ, {'HTTP_PROXY': '', 'HTTPS_PROXY': '',
                                          'CTDC_COZE_MIN_INTERVAL': '0'}):
            res, meta = b.run('list_rules', {})
        self.assertIsNone(res)
        self.assertEqual(meta['backend'], 'error')
        self.assertIn('unreachable', meta['error'])

    def test_data_boundary_in_meta_every_state(self):
        b = self._backend()  # unconfigured
        _, meta_u = b.run('list_rules', {})
        self.assertIn('data_boundary', meta_u)
        b2 = self._backend(endpoint='https://ct-sdtm.coze.site/run')
        with contextlib.redirect_stderr(io.StringIO()):
            _, meta_b = b2.run('list_rules', {})
        self.assertIn('data_boundary', meta_b)

    def test_no_token_or_payload_leak_in_error(self):
        b = self._backend(endpoint='https://127.0.0.1:9/run', token='sk-secret-token')
        self.cc.authorize_endpoint('https://127.0.0.1:9/run')
        res, meta = b.run('run_checks', {'datasets': {'DM': [{'USUBJID': '01-001'}]}})
        self.assertNotIn('sk-secret-token', str(meta.get('error', '')))
        self.assertNotIn('01-001', str(meta.get('error', '')))


class TestModuleHelpers(CozeClientCase):
    def test_coze_available_states(self):
        self.assertFalse(self.cc.coze_available())
        with mock.patch.dict(os.environ, {'CTDC_COZE_ENDPOINT': 'https://x/run'}):
            self.assertTrue(self.cc.coze_available())
        with mock.patch.dict(os.environ, {'CTDC_COZE_MOCK': '1'}):
            self.assertTrue(self.cc.coze_available())

    def test_get_backend_singleton(self):
        self.assertIs(self.cc.get_backend(), self.cc.get_backend())

    def test_family_endpoint_doc(self):
        self.assertEqual(self.cc._FAMILY_ENDPOINT_DOC, 'https://ct-sdtm.coze.site/run')

    def test_run_local_passthrough(self):
        env = self.cc.run_local('ruleset_digest', {})
        self.assertEqual(env['status'], 'ok')
        self.assertRegex(env['ruleset_digest'], r'^[0-9a-f]{12}$')


@unittest.skipUnless(KERNEL_SRC.exists(), 'ct-base coze_kernel.py 不可用')
class TestKernelAbsentDegradation(unittest.TestCase):
    """内核在场时的对照；缺失降级在 TestFailClosedNoKernel 单独验证。"""

    def test_kernel_importable(self):
        self.assertTrue(KERNEL_SRC.exists())


class TestFailClosedNoKernel(unittest.TestCase):
    """ck=None 直通/回退路径：run() 仍给出可用语义，不崩溃。"""

    def setUp(self):
        self._saved_env = _strip_env()
        import coze_client
        self.cc = importlib.reload(coze_client)
        self.cc.ck = None

    def tearDown(self):
        import coze_client
        importlib.reload(coze_client)
        _restore_env(self._saved_env)

    def test_unconfigured_still_unconfigured(self):
        b = self.cc.DataCheckBackend()
        res, meta = b.run('list_rules', {})
        self.assertIsNone(res)
        self.assertEqual(meta['backend'], 'unconfigured')

    def test_blocked_when_kernel_missing(self):
        b = self.cc.DataCheckBackend(endpoint='https://ct-sdtm.coze.site/run')
        with contextlib.redirect_stderr(io.StringIO()) as err:
            res, meta = b.run('list_rules', {})
        self.assertEqual(meta['backend'], 'blocked')
        self.assertIn('coze_kernel 未注入', err.getvalue())

    def test_mock_still_works(self):
        with mock.patch.dict(os.environ, {'CTDC_COZE_MOCK': '1'}):
            b = self.cc.DataCheckBackend()
            res, meta = b.run('ruleset_digest', {})
        self.assertEqual(meta['backend'], 'mock')
        self.assertEqual(res['ruleset_digest'], 'mock-digest')

    def test_sanitize_passthrough(self):
        self.assertEqual(self.cc.sanitize({'a': 'b'}), {'a': 'b'})

    def test_query_origin_fallback(self):
        self.assertEqual(self.cc._query_origin(), 'sha256:unknown')

    def test_skill_version_fallback(self):
        self.assertRegex(self.cc._skill_version(), r'^\d+\.\d+\.\d+')

    def test_build_envelope_still_ok(self):
        b = self.cc.DataCheckBackend()
        env = b.build_envelope('list_rules', {})
        self.assertEqual(env['skill'], 'datacheck')
        self.assertEqual(env['query_origin'], 'sha256:unknown')


if __name__ == '__main__':
    unittest.main()
