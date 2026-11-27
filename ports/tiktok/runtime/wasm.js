"use strict";

const bytes = Uint8Array.from([
    0, 97, 115, 109, 1, 0, 0, 0,
    1, 7, 1, 96, 2, 127, 127, 1, 127,
    3, 2, 1, 0,
    7, 7, 1, 3, 97, 100, 100, 0, 0,
    10, 9, 1, 7, 0, 32, 0, 32, 1, 106, 11
]);

/*//////////////////////////////////////////////////////////////////////*/

function inspectwasm(runtime) {
    const apis = Object.fromEntries([
        "Module", "Instance", "Memory", "Table", "Tag", "Exception",
        "compile", "instantiate", "validate", "Function"
    ].map(name => [name, runtime ? typeof runtime[name] : "undefined"]));
    if (apis.Module !== "function" || apis.Instance !== "function") {
        return {status: "unavailable", apis};
    }
    try {
        const module = new runtime.Module(bytes);
        const instance = new runtime.Instance(module, {});
        const result = instance.exports.add(20, 22);
        if (result !== 42) {
            throw new Error(`Buffered WASM returned ${result} instead of 42`);
        }
        return {status: "pass", apis, result, scope: "buffered add fixture only"};
    } catch (error) {
        return {status: "fail", apis, error: String(error.message || error)};
    }
}

/*//////////////////////////////////////////////////////////////////////*/

module.exports = {bytes, inspectwasm};
