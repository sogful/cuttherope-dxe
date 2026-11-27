"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const {createhost} = require("../runtime/host.js");
const {startprobe} = require("../runtime/probe.js");
const {createenvironment} = require("./environment.cjs");
const {inspectwasm} = require("../runtime/wasm.js");

/*//////////////////////////////////////////////////////////////////////*/

test("rejects a browser or Douyin namespace instead of treating it as TikTok", () => {
    const mock = createenvironment();
    assert.throws(() => createhost({tt: mock.sdk, wx: mock.sdk}), /TikTok native runtime missing/);
});

test("keeps touch identifiers and scales to backing pixels once", () => {
    const mock = createenvironment();
    const host = createhost(mock.environment);
    const points = [];
    host.resize();
    host.input(point => points.push(point));
    assert.equal(host.screen.width, 1600);
    assert.equal(host.screen.height, 900);
    mock.emit("TouchStart", {changedTouches: [
        {identifier: 7, clientX: 100, clientY: 50},
        {identifier: 19, x: 200, y: 80}
    ]});
    assert.deepEqual(points.map(point => [point.id, point.surfacex, point.surfacey]), [
        [7, 200, 100], [19, 400, 160]
    ]);
    mock.emit("TouchEnd", {changedTouches: [{identifier: 7, clientX: 110, clientY: 60}]});
    mock.emit("TouchCancel");
    assert.deepEqual(points.slice(2).map(point => [point.id, point.phase]), [[7, "end"], [19, "cancel"]]);
    mock.emit("TouchMove", {changedTouches: [{identifier: 19, x: 900, y: 900}]});
    assert.equal(points.length, 4);
    host.dispose();
    host.dispose();
    assert.ok(Array.from(mock.listeners.values()).every(listeners => listeners.size === 0));
});

test("validates dimensions and supports older system information API", () => {
    const mock = createenvironment();
    mock.sdk.getSystemInfoSync = () => ({windowWidth: 320, windowHeight: 480, devicePixelRatio: 3});
    delete mock.sdk.getWindowInfo;
    const host = createhost(mock.environment);
    host.resize();
    assert.equal(host.screen.width, 960);
    mock.sdk.getSystemInfoSync = () => ({windowWidth: 0, windowHeight: 480});
    assert.throws(host.resize, /Invalid TikTok window/);
});

test("storage checks preserve progress and remove their temporary key even on mismatch", () => {
    const mock = createenvironment();
    const host = createhost(mock.environment);
    assert.equal(host.storagecheck(), "pass");
    assert.deepEqual(Array.from(mock.storage), [["ctr_preferences.json", "existing progress"]]);
    mock.sdk.getStorageSync = () => "unexpected";
    assert.throws(host.storagecheck, /round trip mismatch/);
    assert.equal(mock.storage.size, 1);
});

test("requires graphics readback instead of claiming success from a context object", () => {
    const mock = createenvironment();
    const host = createhost(mock.environment);
    assert.equal(host.graphicscheck("webgl").status, "pass");
    assert.equal(host.graphicscheck("webgl2").status, "unavailable");
    mock.graphics.readPixels = () => {};
    assert.throws(() => host.graphicscheck("webgl"), /Graphics readback failed/);
});

test("distinguishes buffered WASM constructors from a file-only instantiator", () => {
    assert.equal(inspectwasm({instantiate() {}}).status, "unavailable");
    const result = inspectwasm(WebAssembly);
    assert.equal(result.status, "pass");
    assert.equal(result.result, 42);
    assert.equal(result.apis.Memory, "function");
    const rejected = inspectwasm({Module: class {}, Instance: class {
        constructor() {throw new Error("buffered execution rejected");}
    }});
    assert.equal(rejected.status, "fail");
    assert.match(rejected.error, /buffered execution rejected/);
});

test("executes packaged WASM through TTWebAssembly and surfaces failure", async () => {
    const mock = createenvironment();
    const host = createhost(mock.environment);
    assert.equal((await host.wasmcheck()).status, "unavailable");
    const {wasm} = await import("../scripts/build.mjs");
    mock.environment.TTWebAssembly = {instantiate: async (filename, imports) => {
        assert.equal(filename, "probe/add.wasm");
        return WebAssembly.instantiate(wasm, imports);
    }};
    assert.equal((await host.wasmcheck()).status, "pass");
    mock.environment.TTWebAssembly.instantiate = async () => ({exports: {add: () => 0}});
    await assert.rejects(host.wasmcheck(), /execution failed/);
});

test("bounds a stalled native WASM load and clears its timer", async () => {
    const mock = createenvironment();
    let cleared = null;
    mock.environment.TTWebAssembly = {instantiate: () => new Promise(() => {})};
    mock.environment.setTimeout = callback => {
        queueMicrotask(callback);
        return 77;
    };
    mock.environment.clearTimeout = timer => {cleared = timer;};
    await assert.rejects(createhost(mock.environment).wasmcheck(), /timed out/);
    assert.equal(cleared, 77);
});

test("reports a native WASM rejection without claiming managed or audio execution", async () => {
    const mock = createenvironment();
    mock.environment.TTWebAssembly = {instantiate: async () => {throw new Error("native compile rejected");}};
    const probe = startprobe(mock.environment);
    await probe.ready;
    assert.equal(probe.report.checks.wasm.status, "fail");
    assert.match(probe.report.checks.wasm.error, /native compile rejected/);
    assert.equal(probe.report.checks.audio.status, "api present");
    assert.equal(probe.report.dotnet, "not tested");
    probe.dispose();
    assert.equal(mock.frames.size, 0);
});

test("releases partial event subscriptions when startup fails", () => {
    const mock = createenvironment();
    delete mock.sdk.offTouchEnd;
    assert.throws(() => startprobe(mock.environment), /cleanup API missing/);
    assert.ok(Array.from(mock.listeners.values()).every(listeners => listeners.size === 0));
    assert.equal(mock.frames.size, 0);
});
