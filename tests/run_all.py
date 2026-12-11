# -*- coding: utf-8 -*-
"""一次跑完 tests/ 下的全部离线测试。

用法：
    python tests/run_all.py          # 全部
    python tests/run_all.py quark    # 只跑文件名含 quark 的

约定：
    * 测试模块命名为 test_*.py，测试函数命名为 test_*
    * 不用 pytest（减少依赖），函数正常返回即通过，抛异常即失败
    * 不联网、不读真实 cookies.json、不启动 KeySteam
"""
from __future__ import annotations

import importlib
import os
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p in (ROOT, HERE):
    if p not in sys.path:
        sys.path.insert(0, p)


def _modules(keyword: str) -> list[str]:
    out = []
    for name in sorted(os.listdir(HERE)):
        if not name.startswith("test_") or not name.endswith(".py"):
            continue
        if keyword and keyword.lower() not in name.lower():
            continue
        out.append(name[:-3])
    return out


def main() -> int:
    keyword = sys.argv[1] if len(sys.argv) > 1 else ""
    mods = _modules(keyword)
    if not mods:
        print(f"没找到测试模块（keyword={keyword!r}）")
        return 2

    total = passed = 0
    failures: list[tuple[str, str]] = []

    for mod_name in mods:
        print(f"\n=== {mod_name} ===")
        try:
            mod = importlib.import_module(mod_name)
        except Exception:
            print(traceback.format_exc())
            failures.append((mod_name, "<import>"))
            total += 1
            continue

        cases = [n for n in dir(mod) if n.startswith("test_") and callable(getattr(mod, n))]
        if not cases:
            print("  (没有 test_* 函数)")
            continue

        for case in cases:
            total += 1
            try:
                getattr(mod, case)()
            except Exception as e:
                print(f"  FAIL  {case}: {type(e).__name__}: {e}")
                traceback.print_exc()
                failures.append((mod_name, case))
            else:
                passed += 1
                print(f"  ok    {case}")

    print("\n" + "=" * 52)
    print(f"合计 {total} 项，通过 {passed} 项，失败 {len(failures)} 项")
    if failures:
        for m, c in failures:
            print(f"  - {m}::{c}")
        return 1
    print("全部通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
