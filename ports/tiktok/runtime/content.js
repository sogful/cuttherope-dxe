"use strict";

const {request} = require("./resources.js");

async function loadcontent(sdk, environment, files, progress, packed = {}, paths = {}) {
    const filesystem = sdk.getFileSystemManager();
    const cache = new Map();
    const pending = Object.keys(files).filter(name => !name.startsWith("sounds/"));
    let completed = 0;
    async function worker() {
        while (pending.length) {
            const name = pending.shift();
            if (name.includes("\\") || name.split("/").some(part => !part || part === "." || part === "..")) {
                throw new Error(`Unexpected packaged content path: ${name}`);
            }
            const result = await request(environment, (success, fail) => {
                filesystem.readFile({filePath: paths[name] || `subpackages/content/${name}${Object.hasOwn(packed, name) ? ".gz" : ""}`,
                    success, fail, complete() {}});
            }, 20000);
            if (!ArrayBuffer.isView(result.data)
                && Object.prototype.toString.call(result.data) !== "[object ArrayBuffer]") {
                throw new Error(`Content binary type mismatch: ${name}`);
            }
            let bytes = ArrayBuffer.isView(result.data)
                ? new Uint8Array(result.data.buffer, result.data.byteOffset, result.data.byteLength)
                : new Uint8Array(result.data);
            const compressed = Object.hasOwn(packed, name);
            if (bytes.byteLength !== (compressed ? packed[name] : files[name])) {
                throw new Error(`Content byte count mismatch: ${name}`);
            }
            if (compressed) {
                const {decompress} = require("./inflate.js");
                bytes = decompress(bytes);
                if (bytes.byteLength !== files[name]) {
                    throw new Error(`Expanded content byte count mismatch: ${name}`);
                }
            }
            cache.set(name, bytes);
            progress(++completed);
        }
    }
    await Promise.all([worker(), worker()]);
    return {
        contentlength(name) {
            if (!cache.has(name)) {
                console.error(`ctrdx-content-missing: ${name}`);
                return -1;
            }
            return cache.get(name).length;
        },
        contentcopy(name, destination) {
            const bytes = cache.get(name);
            if (!bytes) {
                throw new Error(`Unpackaged content: ${name}`);
            }
            destination.set(bytes);
            return bytes.length;
        }
    };
}

/*//////////////////////////////////////////////////////////////////////*/

module.exports = {loadcontent};
