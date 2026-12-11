# -*- coding: utf-8 -*-
"""locate 模块的纯函数测试：路径清理、exe 探测、来源描述。

不依赖 KeySteam 是否安装：config 命中分支用临时目录里的假 exe 验证，
其余分支只验证"不抛异常、返回值形状正确"。
"""
from __future__ import annotations

import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from src import locate  # noqa: E402


def _tmp_dir() -> str:
    d = tempfile.mkdtemp(prefix="ksav_locate_")
    return d


def test_norm_strips_display_icon_suffix():
    assert locate._norm(r'"C:\Games\KeySteam\keysteam.exe",0') == \
        r"C:\Games\KeySteam\keysteam.exe"
    assert locate._norm(r"C:\Games\KeySteam\keysteam.exe,0") == \
        r"C:\Games\KeySteam\keysteam.exe"
    assert locate._norm("  \"C:\\a b\\keysteam.exe\"  ") == r"C:\a b\keysteam.exe"
    assert locate._norm("") == ""


def test_exe_in_dir_is_case_insensitive():
    d = _tmp_dir()
    p = os.path.join(d, "KeySteam.EXE")     # 故意大小写不同
    with open(p, "wb") as f:
        f.write(b"MZ")
    got = locate._exe_in_dir(d)
    assert got and os.path.basename(got).lower() == "keysteam.exe", got
    assert locate._exe_in_dir(os.path.join(d, "nope")) == ""


def test_ok_rejects_non_exe_and_missing():
    d = _tmp_dir()
    txt = os.path.join(d, "readme.txt")
    with open(txt, "w", encoding="utf-8") as f:
        f.write("x")
    assert locate._ok(txt) == ""
    assert locate._ok(os.path.join(d, "missing.exe")) == ""
    exe = os.path.join(d, "keysteam.exe")
    with open(exe, "wb") as f:
        f.write(b"MZ")
    assert locate._ok(exe) == exe


def test_find_prefers_existing_config_path():
    """config 里写的路径存在时，必须原样返回并标记来源 config。"""
    d = _tmp_dir()
    exe = os.path.join(d, "keysteam.exe")
    with open(exe, "wb") as f:
        f.write(b"MZ")
    path, how = locate.find(exe, log=lambda *_a: None)
    assert path == exe, path
    assert how == "config", how
    assert locate.describe(how)  # 能翻译成人话


def test_find_never_raises():
    """路径不存在时也不能抛，只能返回 ("", "") 或回退结果。"""
    path, how = locate.find(r"Z:\definitely\missing\keysteam.exe",
                            log=lambda *_a: None)
    assert isinstance(path, str) and isinstance(how, str)


def test_describe_covers_all_sources():
    for code in ("config", "process", "registry", "common", "path"):
        label = locate.describe(code)
        assert label and label != code, f"{code} 没有可读标签"
    assert locate.install_hint()
