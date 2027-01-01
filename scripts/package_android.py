#!/usr/bin/env python3
"""package_android.py — 把 NW.js 版 RPG Maker 游戏裁成适合手机（JoiPlay / WebView）的目录或 zip

剔除的是纯 PC 用的 NW.js 运行库（通常 200MB+），游戏资源原样保留；
save/ 里的存档默认保留（file*.rmmzsave、global.rmmzsave），只剔除 config.rmmzsave。

用法:
  # 输出目录
  python package_android.py "<PC游戏目录>" out/stealth_stream --root-name stealth_stream
  # 输出 zip（zip 内根目录名为 --root-name）
  python package_android.py "<PC游戏目录>" out/stealth_stream.zip --root-name stealth_stream

注意：本脚本只做“裁剪 + 打包”，不包含游戏资源版权内容。
"""
from __future__ import annotations

import argparse
import os
import shutil
import sys
import zipfile

# 纯 PC（NW.js / Electron 壳）运行库
EXCLUDE_ROOT_FILES = {
    "Game.exe",
    "nw.exe",
    "notification_helper.exe",
    "helper.exe",
    "crashpad_handler.exe",
    "icudtl.dat",
    "v8_context_snapshot.bin",
    "debug.log",
    "nwjc.exe",
    "package.nw",
}
EXCLUDE_ROOT_DIRS = {
    "locales",
    "swiftshader",
    "crashpad",
    "node_modules",
}
EXCLUDE_SUFFIXES = (".dll", ".pak", ".log", ".bak", ".bak-joiplay")
EXCLUDE_SAVE_FILES = {"config.rmmzsave"}


def should_skip(rel_dir: str, name: str) -> bool:
    """rel_dir 是相对游戏根目录的路径（'/' 分隔，根为空串）"""
    if name.endswith(EXCLUDE_SUFFIXES):
        return True
    if rel_dir == "":
        return name in EXCLUDE_ROOT_FILES or name in EXCLUDE_ROOT_DIRS
    if rel_dir == "save":
        return name in EXCLUDE_SAVE_FILES
    return False


def stage(src: str, dst: str) -> tuple[int, int]:
    if os.path.exists(dst):
        shutil.rmtree(dst)
    os.makedirs(dst)
    nfiles = 0
    nbytes = 0
    for root, dirs, files in os.walk(src):
        rel = os.path.relpath(root, src)
        rel = "" if rel == "." else rel.replace(os.sep, "/")
        dirs[:] = [d for d in dirs if not should_skip(rel, d)]
        out_dir = os.path.join(dst, rel) if rel else dst
        os.makedirs(out_dir, exist_ok=True)
        for f in files:
            if should_skip(rel, f):
                continue
            sp = os.path.join(root, f)
            dp = os.path.join(out_dir, f)
            shutil.copy2(sp, dp)
            nfiles += 1
            nbytes += os.path.getsize(sp)
    return nfiles, nbytes


def make_zip(staged_root: str, zip_path: str, arc_root: str) -> None:
    out_dir = os.path.dirname(os.path.abspath(zip_path))
    os.makedirs(out_dir, exist_ok=True)
    if os.path.exists(zip_path):
        os.remove(zip_path)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=5) as zf:
        base_parent = os.path.dirname(os.path.abspath(staged_root))
        base_name = os.path.basename(staged_root)
        for root, dirs, files in os.walk(staged_root):
            rel = os.path.relpath(root, base_parent).replace(os.sep, "/")
            parts = rel.split("/")
            parts[0] = arc_root  # 重命名 zip 内根目录
            arc_dir = "/".join(parts)
            if not files and not dirs:
                zf.writestr(arc_dir + "/", b"")
            for f in files:
                fp = os.path.join(root, f)
                zf.write(fp, arc_dir + "/" + f)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="裁剪 NW.js 版 RPG Maker 游戏用于手机")
    ap.add_argument("src", help="PC 游戏目录（含 index.html / Game.exe）")
    ap.add_argument("out", help="输出路径：以 .zip 结尾则打 zip，否则输出目录")
    ap.add_argument("--root-name", default=None,
                    help="输出根目录名（zip 根目录 / 目录名），建议纯英文；默认用源目录名")
    ap.add_argument("--no-save", action="store_true", help="不保留 save/ 里的 PC 存档")
    args = ap.parse_args(argv)

    src = os.path.abspath(args.src)
    if not os.path.isdir(src):
        print(f"源目录不存在: {src}", file=sys.stderr)
        return 1
    if not (os.path.exists(os.path.join(src, "index.html")) or
            os.path.exists(os.path.join(src, "www", "index.html"))):
        print("警告: 源目录里没有 index.html，可能不是 RPG Maker MV/MZ 的网页版游戏", file=sys.stderr)

    root_name = args.root_name or os.path.basename(src)
    out = os.path.abspath(args.out)
    is_zip = out.lower().endswith(".zip")

    # 先复制到临时目录（zip 时根目录名即 root_name；目录时 out 本身）
    if is_zip:
        staging_parent = out + ".staging"
        staged = os.path.join(staging_parent, root_name)
    else:
        staged = out
    if os.path.exists(staged if is_zip else out):
        shutil.rmtree(staged if is_zip else out)

    nfiles, nbytes = stage(src, staged)
    if args.no_save:
        save_dir = os.path.join(staged, "save")
        if os.path.isdir(save_dir):
            shutil.rmtree(save_dir)

    if is_zip:
        make_zip(staged, out, root_name)
        shutil.rmtree(staging_parent)
        size = os.path.getsize(out)
        print(f"OK: {out}  （{nfiles} files, 源 {nbytes/1048576:.1f} MB -> zip {size/1048576:.1f} MB, 根目录 {root_name}/）")
    else:
        print(f"OK: {out}  （{nfiles} files, {nbytes/1048576:.1f} MB）")
    print("提醒: 手机解压到 Download/ 或 Games/（别放 Android/data、Android/obb）；"
          "JoiPlay 添加入口选 index.html；记得一起放 js/plugins/ImportPCSave.js 并注册。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
