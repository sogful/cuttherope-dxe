import "./environment.js";
import {dotnet} from "managedloader";
import * as natives from "managednative";
import * as runtimes from "managedruntime";

/*//////////////////////////////////////////////////////////////////////*/

async function createruntime(readresource, progress, diagnostics) {
    if (typeof readresource !== "function") {
        throw new Error("Managed resource reader is required");
    }
    progress("configuring");
    const instance = await dotnet.withOnConfigLoaded(config => {
        progress("config loaded");
        for (const asset of config.resources.jsModuleRuntime || []) {
            asset.moduleExports = runtimes;
        }
        for (const asset of config.resources.jsModuleNative || []) {
            asset.moduleExports = natives;
        }
    }).withModuleConfig({
        noExitRuntime: true,
        onRuntimeInitialized() {progress("runtime initialized");},
        onAbort(error) {progress(`runtime aborted: ${error}`);}
    }).withDiagnosticTracing(diagnostics).withResourceLoader((type, name, uri) => {
        if (type === "dotnetjs") {
            return uri;
        }
        return Promise.resolve({
            ok: true, status: 200, url: uri,
            headers: {get: () => null},
            arrayBuffer: async () => {
                progress(`reading ${name}`);
                const bytes = await readresource(name);
                progress(`read ${name}: ${bytes.byteLength}`);
                if (diagnostics && type === "dotnetwasm") {
                    progress("compiling native WASM");
                    await WebAssembly.compile(bytes);
                    progress("compiled native WASM");
                }
                return bytes;
            }
        });
    }).create();
    progress("runtime created");
    return instance;
}

/*//////////////////////////////////////////////////////////////////////*/

export async function runprobe(readresource, progress = () => {}, diagnostics = false) {
    const instance = await createruntime(readresource, progress, diagnostics);
    const config = instance.getConfig();
    const exports = await instance.getAssemblyExports(config.mainAssemblyName);
    const result = exports.probe.add(20, 22);
    if (result !== 42) {
        throw new Error(`Managed export returned ${result} instead of 42`);
    }
    const exitcode = await instance.runMain(config.mainAssemblyName, []);
    return {assembly: config.mainAssemblyName, result, exitcode};
}

export async function runlevel(readresource, host, progress = () => {}) {
    const instance = await createruntime(readresource, progress, false);
    instance.setModuleImports("ctrdxhost", host);
    const config = instance.getConfig();
    const exports = await instance.getAssemblyExports(config.mainAssemblyName);
    const exitcode = await instance.runMain(config.mainAssemblyName, []);
    if (exitcode !== 0) {
        throw new Error(`Level host entry failed: ${exitcode}`);
    }
    return exports.probe;
}
