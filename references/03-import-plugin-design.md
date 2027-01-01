# ImportPCSave 插件：设计、边界情况与自测

## 目标

在**不改手机 App 数据目录**（不需要 root、不翻 IndexedDB 文件）的前提下，让手机端游戏把
`<游戏目录>/save/` 里的 PC 存档（`file0.rmmzsave`、`file1.rmmzsave`、`global.rmmzsave`）当成已有存档。

做法：浏览器（JoiPlay 的 WebView 也是）模式下，MZ 的 `StorageManager` 所有读写都走 localforage。
插件在启动时把 PC 存档文本读进内存，然后把 `StorageManager` 的 4 个 localforage 方法包一层回退。

## 时序

```
index.html → js/main.js → (动态加载 rmmz_core/managers/... + plugins)
                                   └─ PluginManager 加载 js/plugins/ImportPCSave.js
                                          ├─ Utils.isNwjs() ? return : 继续
                                          ├─ 同步 XHR 读 data/System.json → gameId
                                          ├─ 同步 XHR 读 save/{file0,file1,global}.rmmzsave → pcSaves 表
                                          └─ 包装 StorageManager 4 个方法
effekseer wasm 加载完 → SceneManager.run(Scene_Boot) → DataManager.loadGlobalInfo() → 读存档列表
```

因为是在插件加载期同步读文件，读档列表时 `pcSaves` 已就绪，无异步竞态。

## 包装的 4 个方法

| 方法 | 原行为 | 包装后 |
|---|---|---|
| `loadFromForage(saveName)` | `localforage.getItem(key)` | 手机有值（非 null）→ 用手机的；否则回退 `pcSaves[key]` |
| `forageExists(saveName)` | `_forageKeys.includes(key)` | 原来的为真，或 `pcSaves` 有该键 |
| `removeForage(saveName)` | `localforage.removeItem(key)` + 刷新键 | 先从 `pcSaves` 删除该键，再走原来的（删了不会再冒出来） |
| `updateForageKeys()` | `localforage.keys()` 刷新 `_forageKeys` | 原逻辑 + 把 `pcSaves` 的键并入 `_forageKeys` |

`isLocalMode()` 为真（NW.js/PC）时 MZ 根本不调这些方法，所以 PC 版零影响；插件开头还会再拦一次 `Utils.isNwjs()`。

## 关键细节

- **值的形态**：PC 文件按 UTF-8 文本读出的字符串 = pako binary string = 浏览器端 localforage 要存的值。
  XHR 要 `overrideMimeType("text/plain; charset=utf-8")`，保住 0x80–0xFF 字符不被替换。
- **`file://` 状态码**：WebView 从本地文件加载时 `xhr.status` 可能是 `0`，`status === 200 || status === 0` 都接受；
  读不到就 `""`，文件为空/不存在时直接跳过该槽位。
- **`config` 不在导入列表里**：实测 PC 的 `config.rmmzsave` 带 `touchUI=false`，导进来会把手机触摸 UI 关掉。
  插件也没有包装 `loadObject("config")` 之外的逻辑，`FILE_NAMES` 里不放 `"config"` 即不导入。
- **手机已有存档优先**：`loadFromForage` 只在原值为 `null/undefined` 时回退；手机玩过之后同槽位以手机为准。
- **手机新存档不丢**：在手机上保存时 `saveToForage` 写 localforage；之后读取原值为非空，走手机存档。
- **`global` 也是回退**：读档列表来自 `global.rmmzsave` 这个槽位摘要数组。手机第一次读到的就是 PC 的 global；
  手机保存一次后 `saveGlobalInfo` 会把合并后的列表写进 localforage，PC 槽位继续通过 `file*` 回退可读。
- **`gameId`**：不要写死。模板默认读 `data/System.json` 的 `advanced.gameId`，读不到就 `return`（宁可不导入也不写错键）。
  某个具体游戏可以填 `DEFAULT_GAME_ID` 兜底。

## 自测

`tests/test_import_plugin.js`（Node，无需依赖）用桩对象模拟 `XMLHttpRequest` 与 `StorageManager`：

```bash
node tests/test_import_plugin.js
```

覆盖：

1. 非 NW.js 下 `forageExists("file0")` 为真，`file9` 为假
2. `loadFromForage("file0")` 回退到 PC 文本；手机有值时为手机值
3. `config` 不导入
4. `updateForageKeys` 把 PC 键并入 `_forageKeys`
5. `removeForage("file1")` 后该槽位不再存在，`file0` 不受影响
6. NW.js 模式下不改任何方法

实测过的完整链路：PC 存档解码后 `global.rmmzsave` 两个槽位（`01:47:34`、`01:38:40`）能解出标题与角色图；插件在真机（JoiPlay）上的最终表现仍需按实际设备确认。

## 如果 JoiPlay 的同步 XHR 读不到文件

备选方案（按优先级）：

1. 把 PC 存档直接内联进插件：`const INLINE_SAVES = { file0: "…文本…" }`（20KB 级别的存档可接受，注意转义）
2. 自建 WebView 壳（本地 HTTP 服务 + `WebViewAssetLoader`），启动前用 JS 把存档写入 localforage 再加载游戏
3. 自写更简单的启动脚本：在 `index.html` 里 `main.js` 之前放一个脚本，读取 `save/` 后 `localforage.setItem`，
   再把 `SceneManager.run` 包一层等待写入完成
