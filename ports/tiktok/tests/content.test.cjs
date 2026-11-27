"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const {loadcontent} = require("../runtime/content.js");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const {gzipSync: compress} = require("node:zlib");
const {gunzipSync: decompress} = require("fflate");

/*//////////////////////////////////////////////////////////////////////*/

test("preloads binary content for synchronous managed copies and leaves audio package-local", async () => {
    const reads = [];
    const sdk = {getFileSystemManager: () => ({readFile(options) {
        reads.push(options.filePath);
        queueMicrotask(() => options.success({data: Uint8Array.from([11, 22])}));
    }})};
    const progress = [];
    const content = await loadcontent(sdk, globalThis,
        {"maps/1_1.xml": 2, "fonts/font.ttf": 2, "sounds/theme.m4a": 20}, value => progress.push(value));
    assert.deepEqual(reads.sort(), ["subpackages/content/fonts/font.ttf", "subpackages/content/maps/1_1.xml"]);
    assert.deepEqual(progress, [1, 2]);
    assert.equal(content.contentlength("maps/1_1.xml"), 2);
    const destination = new Uint8Array(2);
    assert.equal(content.contentcopy("maps/1_1.xml", {set(value) {destination.set(value);}}), 2);
    assert.deepEqual(Array.from(destination), [11, 22]);
    assert.throws(() => content.contentcopy("missing.xml", destination), /Unpackaged/);
});

test("rejects escaping paths, text responses and truncated content", async () => {
    let data = "text";
    const sdk = {getFileSystemManager: () => ({readFile(options) {options.success({data});}})};
    await assert.rejects(loadcontent(sdk, globalThis, {"../map.xml": 4}, () => {}), /Unexpected/);
    await assert.rejects(loadcontent(sdk, globalThis, {"maps/map.xml": 4}, () => {}), /binary type/);
    data = new ArrayBuffer(3);
    await assert.rejects(loadcontent(sdk, globalThis, {"maps/map.xml": 4}, () => {}), /byte count/);
});

test("reads verified cached content through the same synchronous managed copy boundary", async () => {
    const sdk = {getFileSystemManager: () => ({readFile(options) {
        assert.equal(options.filePath, "/data/cache/map.xml");
        options.success({data: Uint8Array.from([7, 8])});
    }})};
    const content = await loadcontent(sdk, globalThis, {"maps/map.xml": 2}, () => {}, {},
        {"maps/map.xml": "/data/cache/map.xml"});
    const copied = new Uint8Array(2);
    content.contentcopy("maps/map.xml", {set(bytes) {copied.set(bytes);}});
    assert.deepEqual(Array.from(copied), [7, 8]);
});

test("expands package-local metadata without changing bytes and rejects wrong decoded lengths", async () => {
    const module = {exports: {}};
    vm.runInNewContext(fs.readFileSync(path.join(__dirname, "../runtime/content.js"), "utf8"), {
        module, ArrayBuffer, Uint8Array, Object, Map, Error, Promise,
        require(name) {
            return name === "./inflate.js" ? {decompress} : require("../runtime/resources.js");
        }
    });
    const original = Buffer.from("<map/>");
    const data = compress(original);
    const sdk = {getFileSystemManager: () => ({readFile(options) {
        assert.equal(options.filePath, "subpackages/content/maps/map.xml.gz");
        options.success({data});
    }})};
    const packed = {"maps/map.xml": data.length};
    const content = await module.exports.loadcontent(sdk, globalThis,
        {"maps/map.xml": original.length}, () => {}, packed);
    const copied = new Uint8Array(original.length);
    content.contentcopy("maps/map.xml", {set(bytes) {copied.set(bytes);}});
    assert.deepEqual(Buffer.from(copied), original);
    await assert.rejects(module.exports.loadcontent(sdk, globalThis,
        {"maps/map.xml": original.length + 1}, () => {}, packed), /Expanded/);
});
