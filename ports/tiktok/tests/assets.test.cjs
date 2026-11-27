"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const {loadassets} = require("../runtime/assets.js");
const hash = "a".repeat(64);
const name = "images/menu.webp";
const filename = `/data/ctrdxassets/${hash}.webp`;
const receipt = {[name]: {url: `https://assets.example/${hash}.webp`, bytes: 5, sha256: hash}};

/*//////////////////////////////////////////////////////////////////////*/

function fixture(valid = false, corrupt = false) {
    const saved = new Map(valid ? [[filename, {size: 5, digest: hash}]] : []);
    const downloads = [];
    const filesystem = {
        accessSync() {}, mkdirSync() {},
        getFileInfo(options) {
            assert.equal(options.digestAlgorithm, "sha256");
            const value = saved.get(options.filePath);
            if (value) options.success(value);
            else options.fail({errMsg: "missing"});
        },
        copyFile(options) {
            saved.set(options.destPath, saved.get(options.srcPath));
            options.success({});
        }
    };
    const sdk = {env: {USER_DATA_PATH: "/data"}, getFileSystemManager: () => filesystem,
        downloadFile(options) {
            downloads.push(options.url);
            saved.set("/temp/asset", {size: corrupt ? 4 : 5, digest: hash});
            options.success({tempFilePath: "/temp/asset", statusCode: 200});
        }};
    return {sdk, downloads};
}

test("verifies remote asset bytes and digest before caching and reuses verified files", async () => {
    const {sdk, downloads} = fixture();
    const progress = [];
    assert.deepEqual(await loadassets(sdk, globalThis, {[name]: 5}, receipt, value => progress.push(value)), {[name]: filename});
    assert.equal(downloads.length, 1);
    await loadassets(sdk, globalThis, {[name]: 5}, receipt, value => progress.push(value));
    assert.equal(downloads.length, 1);
    assert.equal(progress[1].cached, 1);
});

test("rejects corrupt downloads and executable or escaping asset names", async () => {
    const {sdk} = fixture(false, true);
    await assert.rejects(loadassets(sdk, globalThis, {[name]: 5}, receipt), /receipt mismatch/);
    for (const invalid of ["images/../code.webp", "images/code.js"]) {
        await assert.rejects(loadassets(sdk, globalThis, {[invalid]: 5}, {[invalid]: receipt[name]}), /Invalid remote/);
    }
});

test("loopback HTTP assets require an explicit preview build", async () => {
    const {sdk} = fixture(true);
    const local = {[name]: {...receipt[name], url: `http://127.0.0.1:3214/${hash}.webp`}};
    await assert.rejects(loadassets(sdk, globalThis, {[name]: 5}, local), /Invalid remote/);
    assert.deepEqual(await loadassets(sdk, globalThis, {[name]: 5}, local, () => {}, true), {[name]: filename});
    local[name].url = "http://assets.example/file.webp";
    await assert.rejects(loadassets(sdk, globalThis, {[name]: 5}, local, () => {}, true), /Invalid remote/);
});
