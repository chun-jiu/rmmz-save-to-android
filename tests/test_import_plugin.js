// tests/test_import_plugin.js — Node 测试桩（无三方依赖）
// 运行: node tests/test_import_plugin.js
"use strict";

const fs = require("fs");
const os = require("os");
const path = require("path");
const vm = require("vm");
const assert = require("assert");

const pluginPath = path.join(__dirname, "..", "templates", "ImportPCSave.js");
const pluginSrc = fs.readFileSync(pluginPath, "utf8");

// 造一个临时“游戏目录”
const dir = fs.mkdtempSync(path.join(os.tmpdir(), "import-pc-save-"));
fs.mkdirSync(path.join(dir, "data"), { recursive: true });
fs.mkdirSync(path.join(dir, "save"), { recursive: true });
const GAME_ID = 123456;
fs.writeFileSync(path.join(dir, "data", "System.json"), JSON.stringify({ advanced: { gameId: GAME_ID } }));
fs.writeFileSync(path.join(dir, "save", "file0.rmmzsave"), "PC_FILE0_TEXT");
fs.writeFileSync(path.join(dir, "save", "global.rmmzsave"), "PC_GLOBAL_TEXT");
fs.writeFileSync(path.join(dir, "save", "config.rmmzsave"), "PC_CONFIG_TEXT");

function makeStorage() {
    const store = {};
    return {
        _store: store,
        _forageKeys: [],
        forageKey(n) { return "rmmzsave." + GAME_ID + "." + n; },
        loadFromForage(n) { return Promise.resolve(Object.prototype.hasOwnProperty.call(store, this.forageKey(n)) ? store[this.forageKey(n)] : null); },
        forageExists(n) { return this._forageKeys.includes(this.forageKey(n)); },
        removeForage(n) { delete store[this.forageKey(n)]; return this.updateForageKeys(); },
        updateForageKeys() { this._forageKeys = Object.keys(store); return Promise.resolve(0); },
    };
}

class FakeXHR {
    open(method, url, async) {
        if (async !== false) throw new Error("plugin should use sync XHR, got async=" + async);
        this._url = url;
        this.status = 404;
        this.responseText = "";
    }
    overrideMimeType() {}
    send() {
        const p = path.join(dir, this._url);
        try {
            this.responseText = fs.readFileSync(p, "utf8");
            this.status = 200;
        } catch (e) {
            this.status = 404;
        }
    }
}

function loadPlugin({ isNwjs }) {
    const StorageManager = makeStorage();
    const sandbox = { Utils: { isNwjs: () => isNwjs }, StorageManager, XMLHttpRequest: FakeXHR, console };
    vm.runInNewContext(pluginSrc, sandbox, { filename: "ImportPCSave.js" });
    return StorageManager;
}

(async () => {
    // 1) 非 NW.js（JoiPlay / 浏览器）
    const S = loadPlugin({ isNwjs: false });
    assert.strictEqual(S.forageExists("file0"), true, "file0 should exist via PC fallback");
    assert.strictEqual(S.forageExists("file9"), false, "file9 should not exist");
    assert.strictEqual(await S.loadFromForage("file0"), "PC_FILE0_TEXT", "file0 should fall back to PC text");
    assert.strictEqual(await S.loadFromForage("config"), null, "config should NOT be imported");

    // 2) 手机已有存档优先
    S._store[S.forageKey("file0")] = "DEVICE_SAVE";
    assert.strictEqual(await S.loadFromForage("file0"), "DEVICE_SAVE", "device save takes priority");
    delete S._store[S.forageKey("file0")];
    assert.strictEqual(await S.loadFromForage("file0"), "PC_FILE0_TEXT", "fallback returns after device save gone");

    // 3) updateForageKeys 并入 PC 键
    await S.updateForageKeys();
    assert.ok(S._forageKeys.includes("rmmzsave." + GAME_ID + ".file0"));
    assert.ok(S._forageKeys.includes("rmmzsave." + GAME_ID + ".global"));
    assert.ok(!S._forageKeys.includes("rmmzsave." + GAME_ID + ".config"));

    // 4) 删除后不再出现
    assert.strictEqual(S.forageExists("global"), true);
    await S.removeForage("global");
    assert.strictEqual(S.forageExists("global"), false, "removed PC fallback must stay gone");
    assert.strictEqual(S.forageExists("file0"), true, "other slots unaffected");

    // 5) NW.js（PC）模式：不包装任何方法
    const N = loadPlugin({ isNwjs: true });
    assert.strictEqual(N.forageExists("file0"), false, "NW.js mode must not attach fallback");
    assert.strictEqual(await N.loadFromForage("file0"), null, "NW.js mode loadFromForage untouched");

    fs.rmSync(dir, { recursive: true, force: true });
    console.log("All ImportPCSave tests passed.");
})().catch(err => {
    fs.rmSync(dir, { recursive: true, force: true });
    console.error(err);
    process.exit(1);
});
