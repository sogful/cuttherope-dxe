"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const {loadsubpackage, createreader} = require("../runtime/resources.js");
const vm = require("node:vm");
const fs = require("node:fs");
const path = require("node:path");
const {gzipSync: compress} = require("node:zlib");
const {gunzipSync: decompress} = require("fflate");

/*//////////////////////////////////////////////////////////////////////*/

test("loads the regular managed subpackage and surfaces native failures", async () => {
    const progress = [];
    const sdk = {loadSubpackage(options) {
        assert.equal(options.name, "managed");
        queueMicrotask(() => options.success({}));
        return {onProgressUpdate(listener) {listener({progress: 50});}};
    }};
    await loadsubpackage(sdk, globalThis, value => progress.push(value));
    assert.deepEqual(progress, [50]);
    sdk.loadSubpackage = options => options.fail({errMsg: "subpackage missing"});
    await assert.rejects(loadsubpackage(sdk, globalThis, () => {}), /subpackage missing/);
});

test("reads only packaged binary resources and rejects truncated or text responses", async () => {
    let data = Uint8Array.from([10, 20, 30]);
    const sdk = {getFileSystemManager: () => ({readFile(options) {
        assert.equal(options.filePath, "subpackages/managed/resources/core.wasm");
        options.success({data});
    }})};
    const read = createreader(sdk, globalThis, {"core.wasm": 3});
    assert.deepEqual(Array.from(new Uint8Array(await read("core.wasm"))), [10, 20, 30]);
    await assert.rejects(read("../core.wasm"), /Unpackaged/);
    data = new ArrayBuffer(2);
    await assert.rejects(read("core.wasm"), /size\/type mismatch/);
    data = "abc";
    await assert.rejects(read("core.wasm"), /size\/type mismatch/);
});

test("bounds a stalled native read and ignores a late completion", async () => {
    let callback;
    let complete;
    let cleared = false;
    const environment = {setTimeout(value) {callback = value; return 1;},
        clearTimeout() {cleared = true;}};
    const sdk = {getFileSystemManager: () => ({readFile(options) {complete = options.success;}})};
    const pending = createreader(sdk, environment, {"core.wasm": 3})("core.wasm");
    callback();
    await assert.rejects(pending, /timed out/);
    complete({data: new ArrayBuffer(3)});
    assert.equal(cleared, true);
});

test("expands local gzip WASM and enforces packed and expanded byte counts", async () => {
    const module = {exports: {}};
    vm.runInNewContext(fs.readFileSync(path.join(__dirname, "../runtime/resources.js"), "utf8"), {
        module, require(name) {assert.equal(name, "./inflate.js"); return {decompress};},
        ArrayBuffer, Uint8Array, Promise, Error, Object
    });
    const original = Uint8Array.from([0, 97, 115, 109, 1, 0, 0, 0]);
    let data = compress(original);
    const packedlength = data.length;
    const sdk = {getFileSystemManager: () => ({readFile(options) {
        assert.equal(options.filePath, "subpackages/managed/resources/core.wasm.gz");
        options.success({data});
    }})};
    const read = module.exports.createreader(sdk, globalThis, {"core.wasm": original.length}, {"core.wasm": packedlength});
    assert.deepEqual(new Uint8Array(await read("core.wasm")), original);
    await assert.rejects(module.exports.createreader(sdk, globalThis,
        {"core.wasm": original.length + 1}, {"core.wasm": packedlength})("core.wasm"), /Expanded/);
    data = data.subarray(1);
    await assert.rejects(read("core.wasm"), /size\/type mismatch/);
});
