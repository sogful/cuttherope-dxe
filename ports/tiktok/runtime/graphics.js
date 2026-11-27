"use strict";

const {selectclock} = require("./clock.js");
const {inspectwasm} = require("./wasm.js");
const {loadsubpackage, createreader} = require("./resources.js");
const config = require("./managedconfig.js");
const sdk = globalThis.TTMinis && globalThis.TTMinis.game;
if (!sdk || typeof sdk.createCanvas !== "function") {
    throw new Error("TikTok native Canvas API unavailable");
}
const canvas = sdk.createCanvas();
const metrics = typeof sdk.getWindowInfo === "function" ? sdk.getWindowInfo() : sdk.getSystemInfoSync();
const ratio = Number(metrics.pixelRatio || metrics.devicePixelRatio || 1);
canvas.width = Math.round(Number(metrics.windowWidth) * ratio);
canvas.height = Math.round(Number(metrics.windowHeight) * ratio);
globalThis.ctrdxgraphicscanvas = canvas;
const report = {kind: "native graphics probe", status: "loading", gameplay: "not integrated",
    width: canvas.width, height: canvas.height};

/*//////////////////////////////////////////////////////////////////////*/

function publish(stage) {
    report.stage = stage;
    console.log(`ctrdx-graphics-report ${JSON.stringify(report)}`);
}

const ready = (async () => {
    let clock;
    let timer;
    try {
        clock = await selectclock(globalThis);
        report.timers = {status: clock.status, callback: clock.callback, asynccallback: clock.asynccallback};
        if (inspectwasm(globalThis.WebAssembly).status !== "pass") {
            throw new Error("Buffered WASM constructors unavailable for renderer proof");
        }
        await loadsubpackage(sdk, globalThis, progress => publish(`loading ${progress}`));
        const reader = createreader(sdk, globalThis, config.files);
        const {runprobe} = require("./bridge.js");
        const result = await Promise.race([
            runprobe(reader, publish, true),
            new Promise((resolve, reject) => {
                timer = globalThis.setTimeout(() => reject(new Error("Renderer startup timed out")), 180000);
            })
        ]);
        if (result.result !== 42 || result.exitcode !== 0) {
            throw new Error(`Managed renderer execution failed: ${JSON.stringify(result)}`);
        }
        report.status = "pass";
        report.managed = result;
        report.readback = globalThis.ctrdxgraphicsresult;
        publish("complete");
    } catch (error) {
        report.status = "fail";
        report.error = String(error.stack || error);
        console.error(`ctrdx-graphics-report ${JSON.stringify(report)}`);
    } finally {
        globalThis.clearTimeout(timer);
    }
    return report;
})();

/*//////////////////////////////////////////////////////////////////////*/

module.exports = {report, ready};
