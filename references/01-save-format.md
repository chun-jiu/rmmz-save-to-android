# RPG Maker MZ 存档格式与两端差异（.rmmzsave）

## 1. 存档文件在哪

```
<游戏目录>/
  js/rmmz_managers.js   ← StorageManager 在这里
  data/System.json      ← advanced.gameId = localforage 键里的 gameId
  save/
    config.rmmzsave     ← 设置（音量、触摸UI、弹幕透明度…端末相关）
    global.rmmzsave     ← 存档槽摘要数组（读档界面里的列表：title/playtime/characters…）
    file0.rmmzsave      ← 槽位 0
    file1.rmmzsave      ← 槽位 1 …
```

`StorageManager.forageKey(saveName)`：`"rmmzsave." + $dataSystem.advanced.gameId + "." + saveName`。

## 2. MZ 的序列化管线（`js/rmmz_managers.js`）

```js
StorageManager.jsonToZip = function(json) {
    return new Promise((resolve, reject) => {
        const zip = pako.deflate(json, { to: "string", level: 1 });   // binary string，字符 0–255
        resolve(zip);
    });
};

// PC / NW.js
StorageManager.saveToLocalFile = function(saveName, zip) {
    ...
    this.fsWriteFile(filePath, zip);   // fs.writeFileSync(path, data) —— 没传 encoding，默认 utf8！
};

// 安卓 / JoiPlay / 浏览器（非 NW.js）
StorageManager.saveToForage = function(saveName, zip) {
    const key = this.forageKey(saveName);
    return localforage.setItem(key, zip);
};
```

两个关键结论：

1. **PC 磁盘上的 `.rmmzsave` 把 binary string 又按 UTF-8 编码了一次**（0x80–0xFF 的字符变成两字节）。
   所以文件不是裸 zlib 流，而是「UTF-8 文本化的 zlib 流」——直接 `zlib.decompress` 会失败。
2. **浏览器端 localforage 存的是 binary string 字符串本身**。
   而「PC 文件按 UTF-8 读出的文本」恰好就等于那个 binary string。
   → 迁移时**不需要任何解码/转码**：把 PC 文件当 UTF-8 文本读出来，原样塞进 localforage 同名键即可。

判定 `Utils.isNwjs()`：`typeof require === "function" && typeof process === "object"`。

## 3. Python 编解码（已验证可逆）

```python
import json, zlib

def decode_save_bytes(raw: bytes):
    text   = raw.decode("utf-8")            # binary string
    binary = text.encode("latin-1")         # 还原 deflate 字节
    return json.loads(zlib.decompress(binary, 15).decode("utf-8"))

def encode_save_bytes(obj) -> bytes:
    data = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    compressed = zlib.compress(data, 1)     # level 1，对应 pako 的 level:1
    return compressed.decode("latin-1").encode("utf-8")   # 再按 UTF-8 写盘
```

`scripts/rmmz_save_tool.py` 就是这两个函数 + `inspect / decode / encode / verify` 子命令。

## 4. 浏览器 / JoiPlay 端（非 NW.js）

- 存储：`localforage`（MZ 自带 `js/libs/localforage.min.js`），默认 IndexedDB 库 `localforage`
- 键：`rmmzsave.<gameId>.<saveName>`，例如 `rmmzsave.40292070.file0`
- 值：binary string（UTF-8 文本化的 zlib 流，和 PC 文件文本一致）
- 存档是否“存在”：`StorageManager._forageKeys`（由 `localforage.keys()` 刷新）

调试时在游戏的开发者工具控制台里可以：

```js
await localforage.keys()                                   // 看所有键
await localforage.getItem("rmmzsave.<gameId>.file0")       // 看值
```

但手机上没有便利的 devtools，所以推荐用游戏内插件导入（见 03-import-plugin-design.md）。

## 5. 哪些文件要迁、哪些不要

| 文件 | 迁？ | 原因 |
|---|---|---|
| `file0.rmmzsave`、`file1.rmmzsave`、`fileN.rmmzsave` | ✅ | 玩家进度 |
| `global.rmmzsave` | ✅ | 没有它读档界面不显示存档槽；它是槽位摘要数组 |
| `config.rmmzsave` | ❌ | 端末设置：实测 PC 版 `touchUI=false`，迁过去会把手机触摸 UI 关掉；还有音量、字体、插件自定义选项 |

`global.rmmzsave` 的一个槽位样例：

```json
[{"title":"...","characters":[["Heroine_8_Socks",0]],"faces":[["",0]],
  "playtime":"01:47:34","timestamp":1798797708985,"sfpVariables":{"19":"便利店","41":137461}}]
```

## 6. RPG Maker MV（未实测，结构不同）

- 存档文件名 `save/file1.rpgsave`、`save/global.rpgsave`、`save/config.rpgsave`
- 格式：`LZString.compressToBase64(JSON)`，文本文件，无 UTF-8 二次编码
- 浏览器端：`localStorage`，键为 `"RPG " + saveName`（如 `RPG File1`、`RPG Global`、`RPG Config`），值为同一 base64 字符串
- 迁移思路：把文件文本写进 `localStorage["RPG File1"]` 等键（可在 WebView 壳里启动前注入 JS，或写成 MV 插件启动时从 `save/` 读文件填充 localStorage，逻辑与 MZ 插件类似，但 `StorageManager` 的浏览器分支在 `localForage`/`localStorage` 上不同——MV 的 `StorageManager.loadFromLocalFile`/`loadFromWebStorage` 需另行适配）
