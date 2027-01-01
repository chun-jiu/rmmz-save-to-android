# JoiPlay 路线：把 NW.js 版 RPG Maker MZ 放到安卓上跑

## 1. 手机上装什么

JoiPlay 是「本体 + 引擎插件」结构，RPG Maker MV/MZ（HTML5）游戏需要 **RPG Maker Plugin**。

| App | 作用 |
|---|---|
| JoiPlay（本体） | 模拟器壳：添加游戏、存档列表、虚拟按键/按键映射 |
| RPG Maker Plugin | 跑 RPG Maker MV/MZ 的 HTML5 游戏 |

- 官方站：<https://joiplay.cyou/>，最新版也发在 Patreon；中国大陆直连常被拒/超时，需要挂代理后用手机浏览器下载。
- 给 JoiPlay 开“所有文件访问权限”“安装未知应用”。
- 两个 APK 版本要配套（都装最新版）。

## 2. 拷游戏到手机

- 用 `scripts/package_android.py` 裁剪打包（会剔除 NW.js 运行库，保留 `save/` 的存档）。
- 解压到 `Download/` 或 `Games/`（**不要**放 `Android/data`、`Android/obb`，JoiPlay 的选择器可能看不到）。
- 路径/目录名尽量用英文数字，避免个别设备上的编码问题。
- 省空间时可删的纯 PC 文件（约 200MB+，实测一款 597MB 的 MZ 游戏能压到 356MB）：
  `Game.exe`、`*.dll`、`*.pak`、`icudtl.dat`、`v8_context_snapshot.bin`、`locales/`、`swiftshader/`、`debug.log`、
  `save/config.rmmzsave`（端末设置不通用）、`*.bak*`。

## 3. 在 JoiPlay 里添加

1. JoiPlay 主界面 → `+` → 选解压出的游戏目录
2. 弹出“请选择用于开始游戏的可执行文件。支持 EXE、SH、PY 和 HTML 文件。”——这是必经步骤，选 **`index.html`**
   （裁剪包删了 `Game.exe`，所以选 HTML）
3. 类型应自动识别为 RPG Maker MZ；若显示成普通 HTML 或启动报错，把原版 `Game.exe`（约 2MB）单独拷回该目录，
   再添加游戏时选 `Game.exe` 作为入口（JoiPlay 并不真的运行它，只当 MZ 游戏的入口标识）
4. 启动后存档是否出现：若加了 `ImportPCSave` 插件且 `save/` 里有 PC 存档，读档界面直接能看到

## 4. 触摸与按键

- **走路**：MZ 原生支持点地图寻路（`Scene_Map.onMapTouch → $gameTemp.setDestination`），不需要方向键
- **对话/选项/图片按钮**：点屏幕，MZ 的 TouchInput 走鼠标/触摸事件，正常
- **菜单按钮**：由 `ConfigManager.touchUI` 控制（`Scene_Map.createButtons` 在 `touchUI` 为真时才建 `Sprite_Button("menu")`）
  - 很多游戏带 **OptionEx** 插件，并设了 `hideTouchUIForMobiles=true`（手机端强制隐藏触摸 UI）→ 用
    `templates/patch_optionex_touchui.py` 改回 `false`，并把 `defaultTouchUI` 改成 `true`
  - 改完在游戏“选项”里也能看到“触摸UI”开关
- **快捷键**：MZ 游戏常见插件仍绑键盘——WASD(`wasdKeyMZ`)、Shift 冲刺、Ctrl/Alt、Tab、F1–F12（`TMCommonEventKey`）、
  F11 截图（`MakeScreenCapture`）、快进键（`MessageSkip`）、手柄映射（`NovelGameUI`）。
  手机端用 JoiPlay 的按键映射/虚拟按键补；补不齐再考虑自建 WebView 壳注入虚拟键

## 5. 常见问题

| 现象 | 排查 |
|---|---|
| 选文件界面找不到游戏目录 | 改放到 `Download/` 或 `Games/`，给 JoiPlay 所有文件访问权限 |
| 选 `index.html` 后类型不是 RPG Maker MZ / 报 HTML 启动错误 | 补回原版 `Game.exe` 作入口 |
| 黑屏 / 回到菜单 / 报错弹窗 | 先确认 JoiPlay 与 RPG Maker Plugin 都是最新且配套；MZ 1.9 + 大量插件（Spine、Effekseer、自定义 UI）可能不兼容，记下报错文本再逐一排查插件 |
| 没有菜单/取消按钮 | 见上面 OptionEx 的 `hideTouchUIForMobiles` |
| 读档界面没有 PC 存档 | 检查 `save/` 是否在手机游戏目录里、`ImportPCSave.js` 是否已注册进 `plugins.js`、手机已有同名槽位时以手机为准 |
| 存档和 PC 的 `.rmmzsave` 不通用 | 格式不同（IndexedDB vs 文件），用 `ImportPCSave` 插件导入；见 01-save-format.md |

## 6. 哪些插件在浏览器模式会自动降级

实测一个带 70+ 插件的 MZ 1.9 游戏：只有个别桌面插件在运行时调 Node API，且都有保护分支——
`Fs`、`MakeScreenCapture`（F11 截图，`Utils.isNwjs()` 保护）、`PictureMerger`（有 `isNwjs()` 保护）、
`CustomizeErrorScreen`（错误窗口里的“打开目录”功能）；`Text2Frame` 的 `require` 只在编辑器工具路径。

排查方法：在 `js/plugins/*.js` 里搜 `require(`、`isNwjs()`、`process.`、`mainModule`、`child_process`，
确认调用点外面有没有 `Utils.isNwjs()` 之类的守卫。
