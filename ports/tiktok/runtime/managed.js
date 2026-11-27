"use strict";

const {startprobe} = require("./probe.js");
const {loadsubpackage, createreader} = require("./resources.js");
const config = require("./managedconfig.js");
const {selectclock} = require("./clock.js");
const probe = startprobe(globalThis);

/*//////////////////////////////////////////////////////////////////////*/

function publish(status, details = {}) {
    probe.report.dotnet = status;
    probe.report.checks.managed = {status, ...details};
    console.log(`ctrdx-managed-report ${JSON.stringify({managed: probe.report.checks.managed,
        timers: probe.report.checks.timers})}`);
    probe.publish();
}

probe.managed = probe.ready.then(async () => {
    let timer;
    try {
        const clock = await selectclock(globalThis);
        probe.report.checks.timers = {status: clock.status, source: clock.source,
            callback: clock.callback, asynccallback: clock.asynccallback};
        const dispose = probe.dispose;
        probe.dispose = () => {dispose(); clock.dispose();};
        const constructors = probe.report.checks.constructors;
        if (constructors.standard.status !== "pass") {
            if (constructors.native.status !== "pass") {
                throw new Error("Byte-backed native WASM constructors unavailable");
            }
            globalThis.WebAssembly = globalThis.TTWebAssembly;
        }
        for (const name of ["Memory", "Table", "instantiate"]) {
            if (typeof globalThis.WebAssembly[name] !== "function") {
                throw new Error(`Managed WASM API unavailable: ${name}`);
            }
        }
        publish("loading");
        await loadsubpackage(globalThis.TTMinis.game, globalThis, progress => publish("loading", {progress}));
        const readresource = createreader(globalThis.TTMinis.game, globalThis, config.files);
        publish("starting");
        const {runprobe} = require("./bridge.js");
        const result = await Promise.race([
            runprobe(readresource, stage => publish("starting", {stage})),
            new Promise((resolve, reject) => {
                timer = globalThis.setTimeout(() => reject(new Error("Managed startup timed out")), 120000);
            })
        ]);
        if (result.result !== 42 || result.exitcode !== 0) {
            throw new Error(`Managed execution failed: ${JSON.stringify(result)}`);
        }
        publish("pass", result);
    } catch (error) {
        publish("fail", {error: String(error.stack || error)});
    } finally {
        globalThis.clearTimeout(timer);
    }
});

/*//////////////////////////////////////////////////////////////////////*/

module.exports = probe;
