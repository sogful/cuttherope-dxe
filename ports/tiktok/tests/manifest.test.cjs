"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const hash = `sha256-${Buffer.alloc(32).toString("base64")}`;

/*//////////////////////////////////////////////////////////////////////*/

function source(resources) {
    return `loader(/*json-start*/${JSON.stringify({resources})}/*json-end*/);`;
}

function resources() {
    return {jsModuleNative: [{name: "dotnet.native.current.js"}],
        jsModuleRuntime: [{name: "dotnet.runtime.current.js"}],
        wasmNative: [{name: "dotnet.native.current.wasm", hash}],
        coreAssembly: [{name: "game.current.wasm", hash}]};
}

test("uses current boot-manifest resources instead of stale publish-directory members", async () => {
    const {readmanifest} = await import("../scripts/managedmanifest.mjs");
    const manifest = readmanifest(source(resources()));
    const directory = [...manifest.files.map(file => file.name), "dotnet.native.old.wasm", "game.old.wasm"];
    const selected = directory.filter(name => manifest.files.some(file => file.name === name));
    assert.deepEqual(selected.filter(name => name.endsWith(".wasm")), ["dotnet.native.current.wasm", "game.current.wasm"]);
});

test("rejects missing manifests, escaping names and duplicate resource identities", async () => {
    const {readmanifest} = await import("../scripts/managedmanifest.mjs");
    assert.throws(() => readmanifest("loader()"), /exactly one/);
    const invalid = resources();
    invalid.coreAssembly[0].name = "../game.wasm";
    assert.throws(() => readmanifest(source(invalid)), /Invalid/);
    const duplicate = resources();
    duplicate.coreAssembly.push(duplicate.coreAssembly[0]);
    assert.throws(() => readmanifest(source(duplicate)), /duplicate/);
});
