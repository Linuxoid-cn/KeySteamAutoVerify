# -*- coding: utf-8 -*-
"""风控（QuarkChallenge）与错误可读性的回归测试。

背景（用户实测）：
    登录夸克后接口返回风控挑战页；再次登录后返回一整块 JSON。
    旧实现把整块 JSON 塞进异常消息（刷屏且没用），而且风控和"登录过期"
    混成同一个 QuarkError，上层只能无脑重新登录。
    现在：风控单独成类 + 只报 code/message + 支持 on_challenge 自动刷新重试。
"""
from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import requests                       # noqa: E402
from src import quark                 # noqa: E402
from src import browser_login_cdp as cdp   # noqa: E402


def _quiet(*_a, **_k):
    pass


class _Resp:
    """最小的 requests.Response 替身。"""

    def __init__(self, text: str, status: int = 200):
        self.text = text
        self.status_code = status
        self.headers = {"content-type": "text/html" if text.lstrip().startswith("<")
                        else "application/json"}

    def json(self):
        return json.loads(self.text)

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")


def _with_response(resp: _Resp):
    """把 requests.Session.get/post 换成固定响应，返回还原函数。"""
    orig_get, orig_post = requests.Session.get, requests.Session.post

    def fake_get(self, *a, **k):
        return resp

    def fake_post(self, *a, **k):
        return resp

    requests.Session.get, requests.Session.post = fake_get, fake_post

    def restore():
        requests.Session.get, requests.Session.post = orig_get, orig_post
    return restore


def test_html_challenge_raises_quark_challenge():
    """返回一整页 HTML（风控页）→ QuarkChallenge，而不是"响应不是 JSON"。"""
    html = "<!doctype html><html><head><title>安全验证</title></head><body>...</body></html>"
    restore = _with_response(_Resp(html))
    try:
        qc = quark.Quark({"__kps": "x"})
        try:
            qc.list_dir("0")
        except quark.QuarkChallenge as e:
            assert "风控" in str(e), e
        else:
            raise AssertionError("HTML 挑战页应当抛 QuarkChallenge")
    finally:
        restore()


def test_marker_challenge_detected():
    """不是 HTML 但带 acw_sc__v2 标记，也算风控。"""
    body = 'var x={"acw_sc__v2":"deadbeef"}'
    restore = _with_response(_Resp(body))
    try:
        qc = quark.Quark({"__kps": "x"})
        try:
            qc.list_dir("0")
        except quark.QuarkChallenge:
            pass
        else:
            raise AssertionError("带 acw_sc__v2 的响应应当抛 QuarkChallenge")
    finally:
        restore()


def test_big_json_error_is_summarised():
    """服务端回一大块 JSON 错误时，消息必须短，且不含原始 payload。"""
    payload = {"code": 23018, "message": "服务繁忙", "data": {"k": "x" * 5000}}
    restore = _with_response(_Resp(json.dumps(payload), status=200))
    try:
        qc = quark.Quark({"__kps": "x"})
        try:
            qc.list_dir("0")
        except quark.QuarkError as e:
            msg = str(e)
            assert len(msg) < 300, f"错误消息过长（{len(msg)}）: {msg[:80]}"
            assert "x" * 100 not in msg, "把原始 payload 打出来了"
            assert "23018" in msg, msg
        else:
            raise AssertionError("非 0 code 应当抛 QuarkError")
    finally:
        restore()


def test_challenge_triggers_one_retry_with_new_cookies():
    """on_challenge 返回新 cookie 时，自动换 cookie 并重试一次。"""
    qc = quark.Quark({"__kps": "old"})
    calls = {"n": 0}

    def fake_once(self, *a, **k):
        calls["n"] += 1
        if calls["n"] == 1:
            raise quark.QuarkChallenge("夸克触发风控")
        return ("2026-11-27 验证码.zip", b"CODE=v9")

    orig = quark.Quark._fetch_code_zip_once
    quark.Quark._fetch_code_zip_once = fake_once
    try:
        name, blob = qc.fetch_code_zip(
            "https://pan.quark.cn/s/x", _quiet,
            on_challenge=lambda: {"__kps": "fresh", "__puus": "p"})
    finally:
        quark.Quark._fetch_code_zip_once = orig

    assert (name, blob) == ("2026-11-27 验证码.zip", b"CODE=v9")
    assert calls["n"] == 2, f"应当只重试一次，实际调用 {calls['n']} 次"
    # cookie 同时写在 .quark.cn 与 .uc.cn 两个域，取的时候要指明域
    assert qc.s.cookies.get("__kps", domain=".quark.cn") == "fresh", "旧 cookie 没有被替换"
    assert qc.s.cookies.get("__kps", domain=".uc.cn") == "fresh"


def test_challenge_without_callback_propagates():
    """没有 on_challenge 时，风控异常原样抛出，不吞掉。"""
    qc = quark.Quark({"__kps": "old"})

    def fake_once(self, *a, **k):
        raise quark.QuarkChallenge("夸克触发风控")

    orig = quark.Quark._fetch_code_zip_once
    quark.Quark._fetch_code_zip_once = fake_once
    try:
        try:
            qc.fetch_code_zip("https://pan.quark.cn/s/x", _quiet)
        except quark.QuarkChallenge:
            pass
        else:
            raise AssertionError("应当抛出 QuarkChallenge")
    finally:
        quark.Quark._fetch_code_zip_once = orig


def test_cookie_domain_filter():
    """只保留夸克 / UC 域的 cookie，别把 Bing 那些写进登录态。"""
    assert cdp._is_quark_domain(".quark.cn")
    assert cdp._is_quark_domain("drive-pc.quark.cn")
    assert cdp._is_quark_domain(".uc.cn")
    assert not cdp._is_quark_domain(".bing.com")
    assert not cdp._is_quark_domain("")


def test_brief_never_dumps_payload():
    """_brief 只保留 code/message 这类短字段。"""
    s = quark._brief({"code": 1, "message": "ok", "data": {"blob": "z" * 4000}})
    assert "z" * 50 not in s
    assert "code=1" in s and "message=ok" in s
    assert len(quark._brief({"huge": "q" * 9000})) < 200
