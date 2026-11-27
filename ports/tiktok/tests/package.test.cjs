"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const {createenvironment} = require("./environment.cjs");

/*//////////////////////////////////////////////////////////////////////*/

test("boots the generated package without DOM and cancels input and frames on hide", async () => {
    const {buildpackage} = await import("../scripts/build.mjs");
    const {digest} = await import("../scripts/files.mjs");
    const build = buildpackage("offline-test-key");
    const receipt = JSON.parse(fs.readFileSync(build.receipt, "utf8"));
    for (const file of receipt.files) {
        const contents = fs.readFileSync(path.join(build.directory, file.path));
        assert.equal(contents.length, file.bytes);
        assert.equal(digest(contents), file.sha256);
    }
    const mock = createenvironment();
    mock.environment.TTWebAssembly = {instantiate: async filename => {
        return WebAssembly.instantiate(fs.readFileSync(path.join(build.directory, filename)), {});
    }};
    const context = vm.createContext(mock.environment);
    vm.runInContext("delete globalThis.WebAssembly", context);
    const cache = new Map();

    function load(filename) {
        if (cache.has(filename)) {
            return cache.get(filename).exports;
        }
        const module = {exports: {}};
        cache.set(filename, module);
        const source = fs.readFileSync(filename, "utf8");
        const wrapper = vm.runInContext(`(function(require, module, exports) {\n${source}\n})`, context);
        wrapper(relative => load(path.resolve(path.dirname(filename), relative)), module, module.exports);
        return module.exports;
    }

    const probe = load(path.join(build.directory, "game.js"));
    await probe.ready;
    const latest = () => JSON.parse(mock.logs.filter(values => values[0].startsWith("ctrdx-tiktok-report "))
        .at(-1)[0].slice("ctrdx-tiktok-report ".length));
    assert.equal(latest().checks.wasm.status, "pass");
    assert.equal(latest().checks.simd.status, "pass");
    assert.equal(latest().checks.exceptions.status, "pass");
    assert.equal(latest().checks.constructors.status, "unavailable");
    assert.equal(latest().dotnet, "not tested");
    assert.equal(latest().skia, "not tested");
    assert.equal(latest().gameplay, "not integrated");
    assert.equal(latest().checks.webgl2.status, "unavailable");
    assert.equal(mock.frames.size, 1);
    mock.tick(16);
    assert.equal(latest().checks.frame.status, "observed");
    mock.emit("TouchStart", {changedTouches: [{identifier: 5, x: 40, y: 50}]});
    mock.emit("Hide");
    assert.equal(latest().checks.touch.last.phase, "cancel");
    assert.equal(mock.frames.size, 0);
    assert.equal(latest().observations.hides, 1);
    const before = mock.draws.length;
    mock.tick(5000);
    assert.equal(mock.draws.length, before);
    mock.resize({windowWidth: 400, windowHeight: 700, pixelRatio: 3});
    mock.emit("Show");
    mock.emit("Show");
    assert.equal(mock.frames.size, 1);
    mock.tick(5016);
    assert.equal(latest().observations.shows, 2);
    assert.deepEqual(Array.from(mock.storage), [["ctr_preferences.json", "existing progress"]]);
    assert.ok(mock.draws.some(draw => draw.name === "setTransform" && draw.values[0] === 3));
    probe.dispose();
    probe.dispose();
    assert.ok(Array.from(mock.listeners.values()).every(listeners => listeners.size === 0));
    assert.equal(mock.frames.size, 0);
});

test("builds are isolated and an absent Client Key stays explicitly unconfigured", async () => {
    const {buildpackage} = await import("../scripts/build.mjs");
    const first = buildpackage();
    const second = buildpackage();
    assert.notEqual(first.directory, second.directory);
    assert.equal(first.configured, false);
    assert.equal(JSON.parse(fs.readFileSync(path.join(first.directory, "project.config.json"))).appid, "");
    assert.ok(first.bytes < 4000000);
    assert.throws(() => buildpackage("bad/key"), /unsupported characters/);
});
