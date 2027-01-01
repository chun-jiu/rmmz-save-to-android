/*:
 * @target MZ
 * @plugindesc Import desktop (NW.js) save files as a read-only fallback in browser/JoiPlay builds.
 * @author rmmz-save-to-android
 * @help
 * ImportPCSave.js
 *
 * 用途：把 PC（NW.js）版游戏目录里 save/*.rmmzsave 的存档，作为安卓 JoiPlay / WebView /
 * 浏览器环境下的“只读回退存档”读进来，让手机端直接看到 PC 的进度。
 *
 * 使用：
 *   1. 本文件放到 <游戏>/js/plugins/ImportPCSave.js
 *   2. js/plugins.js 的 $plugins 数组追加：
 *      {"name":"ImportPCSave","status":true,"description":"import PC saves","parameters":{}}
 *   3. 把 PC 版的 save/file0.rmmzsave、file1.rmmzsave、global.rmmzsave 拷到手机游戏目录的 save/
 *      （不要带 config.rmmzsave：那里面是 PC 的音量、触摸 UI 等端末设置）
 *   4. 重启游戏
 *
 * 行为：
 *   - 只在非 NW.js 环境（浏览器 / JoiPlay / WebView）生效；PC 版自己用文件存档，本插件直接返回。
 *   - 手机 localStorage/localforage 里已有同名存档时，优先用手机的，不会覆盖手机进度。
 *   - 手机上没有、但 save/ 下有对应文件时，游戏会把 PC 存档当成已有存档显示和读取。
 *   - 在手机上保存新存档会正常写进 IndexedDB；删除存档时 PC 回退的那份也一起隐藏。
 *   - 不导入 config.rmmzsave，保留手机自己的设置。
 *
 * 可改项：
 *   - FILE_NAMES：要导入的存档槽位，默认 file0、file1、global。
 *     想导入更多槽位就往数组里加 "file2"、"file3"…
 */

(() => {
    "use strict";

    // ---------- 可配置区 ----------
    const FILE_NAMES = ["file0", "file1", "global"];
    const DEFAULT_GAME_ID = 0; // 兜底值；正常会从 data/System.json 的 advanced.gameId 读取
    // ------------------------------

    if (typeof Utils === "undefined" || Utils.isNwjs()) {
        return; // PC (NW.js) 版直接用文件存档，不需要本插件
    }

    function syncGetText(url) {
        try {
            const xhr = new XMLHttpRequest();
            xhr.open("GET", url, false);
            xhr.overrideMimeType("text/plain; charset=utf-8");
            xhr.send();
            if (xhr.status === 200 || xhr.status === 0) {
                return xhr.responseText || "";
            }
        } catch (e) {
            // 文件不存在 / 读取失败：跳过
        }
        return "";
    }

    let gameId = DEFAULT_GAME_ID;
    const systemText = syncGetText("data/System.json");
    if (systemText) {
        try {
            const advanced = JSON.parse(systemText).advanced || {};
            if (advanced.gameId) {
                gameId = advanced.gameId;
            }
        } catch (e) {
            // 保持默认 gameId
        }
    }
    if (!gameId) {
        return; // 拿不到 gameId 就不猜了，避免写错键
    }

    // PC 文件里的文本（UTF-8 解码后）就是 pako 的 binary string，也就是浏览器端要存的值。
    // 不做任何编码转换。
    const pcSaves = {};
    for (const name of FILE_NAMES) {
        const text = syncGetText("save/" + name + ".rmmzsave");
        if (text && text.length > 0) {
            pcSaves["rmmzsave." + gameId + "." + name] = text;
        }
    }
    if (Object.keys(pcSaves).length === 0) {
        return; // 没有 PC 存档可导入
    }

    const hasPCSave = key => Object.prototype.hasOwnProperty.call(pcSaves, key);

    const _loadFromForage = StorageManager.loadFromForage;
    StorageManager.loadFromForage = function (saveName) {
        return _loadFromForage.call(this, saveName).then(value => {
            if (value != null) {
                return value; // 手机本地存档优先
            }
            const key = this.forageKey(saveName);
            return hasPCSave(key) ? pcSaves[key] : value;
        });
    };

    const _forageExists = StorageManager.forageExists;
    StorageManager.forageExists = function (saveName) {
        if (_forageExists.call(this, saveName)) {
            return true;
        }
        return hasPCSave(this.forageKey(saveName));
    };

    const _removeForage = StorageManager.removeForage;
    StorageManager.removeForage = function (saveName) {
        delete pcSaves[this.forageKey(saveName)];
        return _removeForage.call(this, saveName);
    };

    const _updateForageKeys = StorageManager.updateForageKeys;
    StorageManager.updateForageKeys = function () {
        return _updateForageKeys.call(this).then(result => {
            for (const key of Object.keys(pcSaves)) {
                if (!this._forageKeys.includes(key)) {
                    this._forageKeys.push(key);
                }
            }
            return result;
        });
    };
})();
