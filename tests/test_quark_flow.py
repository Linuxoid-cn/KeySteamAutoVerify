# -*- coding: utf-8 -*-
"""mock 夸克网盘：验证取码流程"每次都拿新包 + 用完即删"。

为什么要有这个测试：
    真实验证码包约 20 分钟换内容、**文件名不变**。若转存到固定位置，
    第二次运行会命中上一次的同名旧文件 → 下回来旧码 → KeySteam 提示"验证码失效"。
    这个 bug 只能在多次运行的时间线上复现，所以用假网盘把它固化成回归测试。

同时把 /file/delete 的真实契约钉死（踩过两次 14001）：
    * 字段名必须是 filelist（不是 file_list）
    * filelist 与 current_dir_fid 不能同时出现
"""
from __future__ import annotations

import contextlib
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import requests                      # noqa: E402
from src import quark                # noqa: E402

SHARE_NAME = "2026-11-27 验证码.zip"


# --------------------------------------------------------------------- 假网盘
class FakeDrive:
    def __init__(self, share_blob: bytes = b"CODE=v2-fresh"):
        self.items: dict[str, dict] = {}
        self.n = 0
        self.share_blob = share_blob
        self.delete_bodies: list[dict] = []

    # -- 数据操作 --
    def add(self, pdir: str, name: str, blob: bytes = b"", is_dir: bool = False) -> str:
        self.n += 1
        fid = f"f{self.n}"
        self.items[fid] = {
            "fid": fid, "file_name": name, "dir": is_dir,
            "pdir_fid": pdir, "size": len(blob), "updated_at": self.n,
            "blob": blob, "share_fid_token": "tok",
        }
        return fid

    def children(self, pdir: str) -> list[dict]:
        return [dict(v) for v in self.items.values() if v["pdir_fid"] == pdir]

    def find(self, pdir: str, name: str) -> dict | None:
        for v in self.items.values():
            if v["pdir_fid"] == pdir and v["file_name"] == name:
                return v
        return None

    def delete_tree(self, fid: str) -> None:
        kids = [k for k, v in self.items.items() if v["pdir_fid"] == fid]
        for k in kids:
            self.delete_tree(k)
        self.items.pop(fid, None)

    def names(self) -> list[str]:
        return sorted(v["file_name"] for v in self.items.values())


def _install(drive: FakeDrive):
    """把 quark.Quark._req 和 requests.Session.get 换成假实现，返回还原函数。"""
    orig_req = quark.Quark._req
    orig_get = requests.Session.get

    def fake_req(self, method, path, *, params=None, body=None):
        params = params or {}
        body = body or {}

        if path == "/share/sharepage/token":
            return {"data": {"stoken": "ST"}}

        if path == "/share/sharepage/detail":
            pdir = params.get("pdir_fid", "0")
            if pdir == "0":
                return {"data": {"list": [
                    {"fid": "sh_dir", "file_name": "2026-11-27-0950", "dir": True}]}}
            return {"data": {"list": [
                {"fid": "sh_code", "file_name": SHARE_NAME, "dir": False,
                 "size": len(drive.share_blob), "share_fid_token": "tok"}]}}

        if path == "/share/sharepage/save":
            dest = body["to_pdir_fid"]
            if drive.find(dest, SHARE_NAME):
                # 撞名：真实网盘会命中已有文件（这正是旧实现的坑）
                return {"data": {"task_id": "t-hit"}}
            fid = drive.add(dest, SHARE_NAME, drive.share_blob)
            return {"data": {"task_id": "t-" + fid}}

        if path == "/task":
            return {"data": {"status": 2}}

        if path == "/file/sort":
            return {"data": {"list": drive.children(params.get("pdir_fid", "0"))}}

        if path == "/file":                       # mkdir
            fid = drive.add(body["pdir_fid"], body["file_name"], is_dir=True)
            return {"data": {"fid": fid}}

        if path == "/file/download":
            fid = body["fids"][0]
            return {"data": [{"fid": fid, "download_url": "mock://" + fid}]}

        if path == "/file/delete":
            drive.delete_bodies.append(dict(body))
            # --- 真实契约校验 ---
            if "filelist" not in body:
                raise quark.QuarkError(
                    "夸克接口错误 code=14001: Bad Parameter: "
                    "[current_dir_fid,filelist 不能同时为空]")
            if "current_dir_fid" in body:
                raise quark.QuarkError(
                    "夸克接口错误 code=14001: Bad Parameter: "
                    "[current_dir_fid,filelist 不能同时存在值]")
            for fid in body["filelist"]:
                drive.delete_tree(fid)
            return {"data": {}}

        raise AssertionError("未模拟的接口: " + path)

    def fake_get(self, url, timeout=None, **kw):
        fid = url.split("mock://", 1)[1]
        blob = drive.items[fid]["blob"]

        class _Resp:
            content = blob
            status_code = 200

            def raise_for_status(self):
                pass

        return _Resp()

    quark.Quark._req = fake_req
    requests.Session.get = fake_get

    def restore():
        quark.Quark._req = orig_req
        requests.Session.get = orig_get

    return restore


@contextlib.contextmanager
def fake_drive(share_blob: bytes = b"CODE=v2-fresh"):
    drive = FakeDrive(share_blob)
    # 模拟"上一次运行"遗留：根目录里已经躺着一份同名旧包
    drive.add("0", SHARE_NAME, b"CODE=v1-STALE")
    restore = _install(drive)
    try:
        yield drive
    finally:
        restore()


def _quiet(_msg=""):
    pass


def _client() -> quark.Quark:
    return quark.Quark({"__kps": "x", "__puus": "y"})


# --------------------------------------------------------------------- 测试
def test_fetch_returns_fresh_archive():
    """根目录有同名旧包时，拿到的必须是本次转存的新包。"""
    with fake_drive(b"CODE=v2-fresh") as drive:
        name, blob = _client().fetch_code_zip(
            "https://pan.quark.cn/s/abc123", _quiet, cleanup=True)
        assert name == SHARE_NAME, name
        assert blob == b"CODE=v2-fresh", f"拿到了旧包: {blob!r}"
        # 旧残留 + 临时目录都该清理掉
        left = [n for n in drive.names() if n == SHARE_NAME or n.startswith("run-")]
        assert not left, f"仍有残留: {left}"


def test_consecutive_runs_both_fresh():
    """连续两次运行（分享内容已刷新）都必须拿到各自的新包。"""
    with fake_drive(b"CODE=v2-fresh") as drive:
        qc = _client()
        _, first = qc.fetch_code_zip("https://pan.quark.cn/s/abc123", _quiet)
        drive.share_blob = b"CODE=v3-newer"
        _, second = qc.fetch_code_zip("https://pan.quark.cn/s/abc123", _quiet)
        assert first == b"CODE=v2-fresh", first
        assert second == b"CODE=v3-newer", f"第二次拿到旧包: {second!r}"


def test_delete_contract():
    """删除请求的 body 必须只含 action_type/filelist/exclude_fids。"""
    with fake_drive() as drive:
        _client().fetch_code_zip("https://pan.quark.cn/s/abc123", _quiet)
        assert drive.delete_bodies, "没有发出删除请求"
        for body in drive.delete_bodies:
            assert set(body) == {"action_type", "filelist", "exclude_fids"}, body
            assert body["action_type"] == 2, body
            assert isinstance(body["filelist"], list) and body["filelist"], body
            assert "current_dir_fid" not in body, body


def test_cleanup_disabled_keeps_folder():
    """cleanup=False 时保留临时目录（调试用），且不误删。"""
    with fake_drive() as drive:
        _client().fetch_code_zip("https://pan.quark.cn/s/abc123", _quiet,
                                 cleanup=False)
        runs = [n for n in drive.names() if n.startswith("run-")]
        assert runs, "cleanup=False 时应保留 run-* 目录"
        assert not drive.delete_bodies, "cleanup=False 不应发删除请求"


def test_legacy_cleanup_removes_root_zips():
    """clear_legacy_code_files 只清根目录的验证码压缩包，不动其他文件。"""
    with fake_drive() as drive:
        keep = drive.add("0", "KeySteam_3.3.2_x64-setup.exe", b"MZ")
        drive.add("0", "2026-11-27 验证码(3).zip", b"OLD3")
        n = _client().clear_legacy_code_files(_quiet)
        assert n == 2, f"应删除 2 个旧包，实际 {n}"      # 原残留 + (3).zip
        remaining = drive.names()
        assert "KeySteam_3.3.2_x64-setup.exe" in remaining, remaining
        assert not any(n.endswith(".zip") for n in remaining), remaining
        assert keep in drive.items, "非验证码文件被误删"
