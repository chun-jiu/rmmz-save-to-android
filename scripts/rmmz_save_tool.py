#!/usr/bin/env python3
"""rmmz_save_tool.py — 查看 / 解码 / 重编码 RPG Maker MZ 存档（.rmmzsave）

格式要点（RPG Maker MZ + NW.js）：
  PC 文件字节 = UTF-8( pako.deflate(JSON, {to:"string", level:1}) 的 binary string )
  也就是：read_text(utf-8) -> 得到 chars(0-255) -> encode("latin-1") -> zlib.decompress(wbits=15) -> JSON

浏览器 / JoiPlay 端（localforage, 键 "rmmzsave.<gameId>.<saveName>"）存的值就是这个
binary string 本身；所以「文件按 UTF-8 读出来的文本」就是浏览器端直接可用的值。

用法:
  python rmmz_save_tool.py inspect save/file0.rmmzsave
  python rmmz_save_tool.py inspect save/            # 扫目录里所有文件
  python rmmz_save_tool.py decode save/file0.rmmzsave -o file0.json
  python rmmz_save_tool.py encode file0.json -o save/file0.rmmzsave
  python rmmz_save_tool.py verify save/file0.rmmzsave
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import zlib


def decode_save_bytes(raw: bytes) -> dict | list:
    """PC 磁盘上的 .rmmzsave 字节 -> Python 对象"""
    text = raw.decode("utf-8")            # 得到 pako binary string（字符 0-255）
    binary = text.encode("latin-1")       # 还原成 deflate 字节
    data = zlib.decompress(binary, 15)    # pako.deflate 默认就是 zlib 容器
    return json.loads(data.decode("utf-8"))


def encode_save_bytes(obj) -> bytes:
    """Python 对象 -> PC 磁盘上的 .rmmzsave 字节（与 MZ 的 fs.writeFileSync 结果一致）"""
    json_text = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    compressed = zlib.compress(json_text.encode("utf-8"), 1)   # level 1，与 pako level:1 对应
    binary_string = compressed.decode("latin-1")               # 0-255 字符
    return binary_string.encode("utf-8")                       # fs 默认 UTF-8 写盘


def strip_game_id_save_name(path: str) -> str:
    return os.path.splitext(os.path.basename(path))[0]


def cmd_inspect(args) -> int:
    paths = []
    for p in args.files:
        if os.path.isdir(p):
            files = sorted(f for f in os.listdir(p) if f.endswith(".rmmzsave"))
            for f in files:
                if f == "config.rmmzsave":
                    continue
                paths.append(os.path.join(p, f))
        else:
            paths.append(p)
    if not paths:
        print("没有找到 .rmmzsave 文件", file=sys.stderr)
        return 1

    for p in paths:
        raw = open(p, "rb").read()
        name = strip_game_id_save_name(p)
        try:
            obj = decode_save_bytes(raw)
        except Exception as e:  # noqa: BLE001
            head = raw[:16]
            print(f"[{name}] {len(raw)} bytes  解码失败: {e}")
            if set(raw) <= set(b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/="):
                print("  看起来是 base64 —— 可能是 RPG Maker MV 的 .rpgsave（LZString），本工具不处理 MV")
            else:
                print(f"  头部字节: {head.hex()}（MZ .rmmzsave 应以 7801 开头）")
            continue

        print(f"[{name}] {len(raw)} bytes -> JSON {len(json.dumps(obj, ensure_ascii=False))} chars")
        if isinstance(obj, list):  # global.rmmzsave：按槽位的存档摘要
            if len(obj) == 0:
                print("  空存档列表")
            for idx, slot in enumerate(obj):
                if slot:
                    print(f"  slot {idx}: title={slot.get('title')!r} playtime={slot.get('playtime')!r} "
                          f"map={slot.get('map')} characters={slot.get('characters')}")
                else:
                    print(f"  slot {idx}: (空)")
        elif isinstance(obj, dict):
            keys = list(obj.keys())
            print(f"  keys({len(keys)}): {keys[:16]}{' ...' if len(keys) > 16 else ''}")
            if name == "config":
                for k in ("touchUI", "alwaysDash", "commandRemember", "bgmVolume", "seVolume"):
                    if k in obj:
                        print(f"  config {k} = {obj[k]!r}")
            if "system" in obj and isinstance(obj["system"], dict):
                sysd = obj["system"]
                print(f"  system: _saveEnabled={sysd.get('_saveEnabled')!r} "
                      f"_playtime?={sysd.get('_framesOnSave')!r}")
    return 0


def load_any(path: str):
    return decode_save_bytes(open(path, "rb").read())


def cmd_decode(args) -> int:
    obj = load_any(args.file)
    text = json.dumps(obj, ensure_ascii=False, indent=2)
    if args.out:
        open(args.out, "w", encoding="utf-8").write(text)
        print(f"已写出 {args.out}（{len(text)} 字符）")
    else:
        print(text)
    return 0


def cmd_encode(args) -> int:
    obj = json.load(open(args.json_file, encoding="utf-8"))
    data = encode_save_bytes(obj)
    if args.out:
        open(args.out, "wb").write(data)
        print(f"已写出 {args.out}（{len(data)} bytes，PC 格式 / 浏览器端文本同字节）")
    else:
        sys.stdout.buffer.write(data)
    return 0


def cmd_verify(args) -> int:
    raw = open(args.file, "rb").read()
    obj = decode_save_bytes(raw)
    again = encode_save_bytes(obj)
    if again == raw:
        print(f"OK: {args.file} 解码再编码后字节完全一致（{len(raw)} bytes）")
        return 0
    print(f"注意: {args.file} 重编码后字节不同（{len(raw)} -> {len(again)} bytes）；"
          f"JSON 内容一致：{decode_save_bytes(again) == obj}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="RPG Maker MZ .rmmzsave 工具")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("inspect", help="查看存档摘要（可传目录）")
    p.add_argument("files", nargs="+")
    p.set_defaults(func=cmd_inspect)

    p = sub.add_parser("decode", help="解码为 JSON")
    p.add_argument("file")
    p.add_argument("-o", "--out")
    p.set_defaults(func=cmd_decode)

    p = sub.add_parser("encode", help="把 JSON 编码回 PC 格式 .rmmzsave")
    p.add_argument("json_file")
    p.add_argument("-o", "--out")
    p.set_defaults(func=cmd_encode)

    p = sub.add_parser("verify", help="解码再编码，校验可逆")
    p.add_argument("file")
    p.set_defaults(func=cmd_verify)

    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
