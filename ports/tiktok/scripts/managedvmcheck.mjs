import {readFileSync as readfile} from "node:fs";
import path from "node:path";
import vm from "node:vm";
import {performance} from "node:perf_hooks";
import {port, savejson, digest} from "./files.mjs";

const argumentslist = process.argv.slice(2);
if (argumentslist.length && (argumentslist.length !== 1 || argumentslist[0] !== "--sdkglobals")) {
    throw new Error("Usage: node scripts/managedvmcheck.mjs [--sdkglobals]");
}
const sdkglobals = argumentslist.includes("--sdkglobals");

const bundle = JSON.parse(readfile(path.join(port, "generated", "managedbundle.json"), "utf8"));
const receipt = JSON.parse(readfile(bundle.receipt, "utf8"));
const files = new Map();
for (const file of receipt.files) {
    const filename = path.resolve(bundle.directory, file.path);
    if (!filename.startsWith(path.resolve(bundle.directory) + path.sep)) {
        throw new Error("Managed receipt path escapes its bundle");
    }
    const bytes = readfile(filename);
    if (bytes.length !== file.bytes || digest(bytes) !== file.sha256) {
        throw new Error(`Managed bundle receipt mismatch: ${file.path}`);
    }
    files.set(file.path, bytes);
}
const timers = new Set();
const intervals = new Set();
const logs = [];
const module = {exports: {}};
const environment = {
    module, exports: module.exports, performance, WebAssembly, TextEncoder, TextDecoder,
    console: Object.fromEntries(["log", "info", "warn", "error", "debug"].map(name => [name, (...values) => {
        if (logs.length < 100) {
            logs.push({level: name, values: values.map(String)});
        }
    }])),
    setTimeout(callback, delay, ...values) {
        const timer = setTimeout(() => {
            timers.delete(timer);
            callback(...values);
        }, delay);
        timers.add(timer);
        return timer;
    },
    clearTimeout(timer) {
        clearTimeout(timer);
        timers.delete(timer);
    },
    setInterval(callback, delay, ...values) {
        const timer = setInterval(callback, delay, ...values);
        intervals.add(timer);
        return timer;
    },
    clearInterval(timer) {
        clearInterval(timer);
        intervals.delete(timer);
    }
};

/*//////////////////////////////////////////////////////////////////////*/

let deadline;
try {
    if (sdkglobals) {
        environment.window = {};
    }
    const context = vm.createContext(environment);
    const absent = vm.runInContext(`Object.fromEntries(
        ["window", "document", "process", "fetch", "require", "importScripts"]
            .map(name => [name, typeof globalThis[name] === "undefined"]))`, context);
    if (Object.entries(absent).some(([name, value]) => !value && !(sdkglobals && name === "window"))) {
        throw new Error("Controlled environment unexpectedly exposes a browser or Node host");
    }
    const sandbox = {WebAssembly: {compile() {throw new Error("Sandbox WASM binding selected");}},
        setTimeout() {throw new Error("Sandbox timer binding selected");}};
    environment.sandbox = sandbox;
    vm.runInContext(`with (sandbox) {\n${files.get("bridge.cjs").toString("utf8")}\n}`, context, {timeout: 15000});
    const result = await Promise.race([
        module.exports.runprobe(name => {
            if (path.basename(name) !== name) {
                throw new Error("Managed resource name must be a filename");
            }
            const bytes = files.get(`resources/${name}`);
            if (!bytes) {
                throw new Error(`Managed resource was not packaged: ${name}`);
            }
            return bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength);
        }),
        new Promise((resolve, reject) => {
            deadline = setTimeout(() => reject(new Error("Managed VM boot timed out")), 45000);
        })
    ]);
    if (result.exitcode !== 0 || result.result !== 42) {
        throw new Error("Controlled managed execution failed");
    }
    const report = {
        schema: 1, created: new Date().toISOString(), receipt: bundle.receipt,
        scope: "controlled Node VM using Node WASM engine; not TikTok execution",
        sdkglobals, sandbox: "conflicting lexical WASM and timer bindings", absent, result, logs, tiktok: "not tested"
    };
    savejson(path.join(port, "generated", sdkglobals ? "managedsdkcheck.json" : "managedvmcheck.json"), report);
    console.log(JSON.stringify(report, null, 4));
} catch (error) {
    savejson(path.join(port, "generated", "managedvmfailure.json"), {error: String(error.stack || error), logs});
    console.error(String(error));
    process.exitCode = 1;
} finally {
    clearTimeout(deadline);
    for (const timer of timers) {
        clearTimeout(timer);
    }
    for (const timer of intervals) {
        clearInterval(timer);
    }
}
