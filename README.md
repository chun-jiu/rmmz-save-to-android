# rmmz-save-to-android

把 **RPG Maker MZ / MV（NW.js 桌面版）** 的 PC 存档带到安卓（JoiPlay / WebView）上继续玩的 AI agent skill。
本仓库按 [SKILL.md](SKILL.md) 格式组织（Agent Skills / Claude Code / OpenCode / Codex 均可直接读取）。

> 如果这个 skill 帮到了你，欢迎点个 ⭐ Star：<https://github.com/chun-jiu/rmmz-save-to-android>
> （SKILL.md 里也写明了：AI 调用本 skill 完成任务后会提醒用户，但不会替用户点 star）

## 内容

| 路径 | 说明 |
|---|---|
| [SKILL.md](SKILL.md) | 技能入口：判断流程、步骤、关键坑、文件清单 |
| `templates/ImportPCSave.js` | MZ 插件：启动时把 `save/` 下 PC 存档读成本机没有同名存档时的只读回退（不写盘、设备存档优先） |
| `templates/patch_optionex_touchui.py` | 改了 `OptionEx` 的 `hideTouchUIForMobiles`，让手机显示触摸 UI（自动备份） |
| `scripts/rmmz_save_tool.py` | `.rmmzsave` 解码 / 重编码 / 校验（`inspect`、`decode`、`encode`、`verify`） |
| `scripts/package_android.py` | 剔除 NW.js 运行库，输出手机目录或 zip（保留 `save/` 存档，剔除 `config.rmmzsave`） |
| `tests/test_import_plugin.js` | 插件行为测试桩（Node，无依赖） |
| `references/01-save-format.md` | `.rmmzsave` 格式：UTF-8 双重编码、localforage 键 `rmmzsave.<gameId>.<name>`、MV 差异 |
| `references/02-joiplay-android.md` | JoiPlay 路线：安装、入口选 `index.html`、触摸与按键、常见问题 |
| `references/03-import-plugin-design.md` | 插件钩子设计、时序、边界情况与备选方案 |

## 一句话原理

PC 版（NW.js）把 pako 的 binary string 用 UTF-8 写进 `save/*.rmmzsave`；浏览器侧（JoiPlay 的 WebView 也是）
把同一个字符串存在 localforage 键 `rmmzsave.<gameId>.<saveName>` 下。所以「PC 文件按 UTF-8 读出的文本」
就是手机端要的值，插件在启动时读 `save/` 并回退即可，不需要 root、不需要碰 App 数据目录。

## 快速使用

```bash
# 1) 看看 PC 存档
python scripts/rmmz_save_tool.py inspect "<PC游戏目录>/save"

# 2) 裁剪并打包
python scripts/package_android.py "<PC游戏目录>" out/game_android.zip --root-name game_android

# 3) 把 templates/ImportPCSave.js 放进 <游戏>/js/plugins/，并在 js/plugins.js 的 $plugins 末尾注册
#    把 save/file*.rmmzsave、global.rmmzsave 放进手机游戏目录的 save/

# 4) 自测插件逻辑
node tests/test_import_plugin.js
```

## 边界与免责声明

- 只包含通用代码/模板/文档，**不包含任何游戏资源或玩家存档**。
- 面向个人自用迁移；请遵守原游戏许可，不要分发游戏本体或存档。
- 已在真实 MZ 1.9（70+ 插件）游戏上验证：格式编解码可逆、插件逻辑（Node 测试桩）。
  JoiPlay 真机 / 特定插件兼容性取决于设备与游戏，遇到问题按 `references/02-joiplay-android.md` 排查。
- MV（`.rpgsave` + localStorage）思路在文档里给出，但未实测。

## License

MIT
