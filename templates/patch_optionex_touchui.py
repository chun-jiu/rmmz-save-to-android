#!/usr/bin/env python3
"""patch_optionex_touchui.py — 让装了 OptionEx 插件的 RPG Maker MZ 游戏在手机上显示触摸 UI

不少 MZ 桌面游戏带 OptionEx 插件，并把它参数设为：
    "hideTouchUIForMobiles":"true"   # 手机上隐藏触摸按钮
    "defaultTouchUI":"false"          # 默认关闭

结果在 JoiPlay / 手机上没有菜单按钮（右上角那个也没了），只能点地图。
本脚本把这两项改成 false / true（并保留原文件备份）。

用法:
  python patch_optionex_touchui.py <游戏目录>/js/plugins.js          # 修改（先自动备份）
  python patch_optionex_touchui.py <游戏目录>/js/plugins.js --show   # 只看当前值
  python patch_optionex_touchui.py <游戏目录>/js/plugins.js --dry-run
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys


def load_plugins(text: str):
    start = text.find("[")
    end = text.rfind("]")
    if start == -1 or end == -1 or end < start:
        raise ValueError("找不到 $plugins 数组")
    return json.loads(text[start:end + 1])


def dump_plugins(header: str, plugins: list) -> str:
    lines = [json.dumps(p, ensure_ascii=False, separators=(",", ":")) for p in plugins]
    return header + "[\n" + ",\n".join(lines) + "\n];\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="打开 OptionEx 的手机触摸 UI")
    ap.add_argument("plugins_js", help="路径：<游戏目录>/js/plugins.js")
    ap.add_argument("--show", action="store_true", help="只显示当前值")
    ap.add_argument("--dry-run", action="store_true", help="只显示将要做的修改")
    args = ap.parse_args(argv)

    path = args.plugins_js
    if not os.path.exists(path):
        print(f"找不到文件: {path}", file=sys.stderr)
        return 1
    raw = open(path, "r", encoding="utf-8").read()
    header = raw[:raw.find("[")]
    plugins = load_plugins(raw)

    entry = next((p for p in plugins if p.get("name") == "OptionEx"), None)
    if entry is None:
        print("没有找到 OptionEx 插件；这个游戏可能不需要这一步（或者用了别的触摸 UI 插件）。")
        return 2

    params = entry.setdefault("parameters", {})
    cur_hide = params.get("hideTouchUIForMobiles")
    cur_default = params.get("defaultTouchUI")
    cur_use = params.get("useTouchUI")
    print(f"当前: useTouchUI={cur_use!r} hideTouchUIForMobiles={cur_hide!r} defaultTouchUI={cur_default!r}")
    if args.show:
        return 0

    changed = False
    if cur_hide == "true":
        params["hideTouchUIForMobiles"] = "false"
        changed = True
    if cur_default == "false":
        params["defaultTouchUI"] = "true"
        changed = True
    if cur_use == "false":
        params["useTouchUI"] = "true"
        changed = True

    if not changed:
        print("无需修改（参数已经是手机可见触摸 UI 的状态）。")
        return 0
    if args.dry_run:
        print("dry-run：将会把 hideTouchUIForMobiles -> false，defaultTouchUI -> true（如需要 useTouchUI -> true）")
        return 0

    backup = path + ".bak-touchui"
    if not os.path.exists(backup):
        shutil.copy2(path, backup)
        print(f"已备份: {backup}")
    out = dump_plugins(header, plugins)
    open(path, "w", encoding="utf-8", newline="").write(out)
    print("已修改 plugins.js：手机上会显示触摸 UI（选项里的“触摸UI”默认开启）。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
