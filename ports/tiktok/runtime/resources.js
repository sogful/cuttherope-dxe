"use strict";

function request(environment, operation, duration) {
    return new Promise((resolve, reject) => {
        let settled = false;
        const timer = environment.setTimeout(() => finish(new Error("Native resource request timed out")), duration);
        function finish(error, value) {
            if (settled) {
                return;
            }
            settled = true;
            environment.clearTimeout(timer);
            if (error) {
                reject(error);
            } else {
                resolve(value);
            }
        }
        try {
            operation(value => finish(null, value), error => finish(new Error(String(error.errMsg || error))));
        } catch (error) {
            finish(error);
        }
    });
}

/*//////////////////////////////////////////////////////////////////////*/

function loadsubpackage(sdk, environment, progress, name = "managed") {
    if (typeof sdk.loadSubpackage !== "function") {
        return Promise.reject(new Error("Native subpackage API unavailable"));
    }
    return request(environment, (success, fail) => {
        const task = sdk.loadSubpackage({name, success, fail, complete() {}});
        if (task && typeof task.onProgressUpdate === "function") {
            task.onProgressUpdate(value => progress(value.progress));
        }
    }, 60000);
}

function createreader(sdk, environment, files, compressed = {}) {
    if (typeof sdk.getFileSystemManager !== "function") {
        throw new Error("Native filesystem API unavailable");
    }
    const filesystem = sdk.getFileSystemManager();
    if (!filesystem || typeof filesystem.readFile !== "function") {
        throw new Error("Native binary reader unavailable");
    }
    return name => {
        if (!Object.hasOwn(files, name) || /[\\/]/.test(name)) {
            return Promise.reject(new Error(`Unpackaged managed resource: ${name}`));
        }
        return request(environment, (success, fail) => {
            filesystem.readFile({filePath: `subpackages/managed/resources/${name}${Object.hasOwn(compressed, name) ? ".gz" : ""}`,
                success, fail, complete() {}});
        }, 20000).then(result => {
            let bytes = result.data;
            if (ArrayBuffer.isView(bytes)) {
                bytes = bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength);
            }
            const packed = Object.hasOwn(compressed, name);
            if (Object.prototype.toString.call(bytes) !== "[object ArrayBuffer]"
                || bytes.byteLength !== (packed ? compressed[name] : files[name])) {
                throw new Error(`Managed binary resource size/type mismatch: ${name}`);
            }
            if (packed) {
                const {decompress} = require("./inflate.js");
                const expanded = decompress(new Uint8Array(bytes));
                if (expanded.byteLength !== files[name]) {
                    throw new Error(`Expanded managed binary resource size mismatch: ${name}`);
                }
                bytes = expanded.buffer.slice(expanded.byteOffset, expanded.byteOffset + expanded.byteLength);
            }
            return bytes;
        });
    };
}

/*//////////////////////////////////////////////////////////////////////*/

module.exports = {loadsubpackage, createreader, request};
