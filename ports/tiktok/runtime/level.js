"use strict";

const {createhost} = require("./host.js");
const {selectclock} = require("./clock.js");
const {loadsubpackage, createreader} = require("./resources.js");
const {loadcontent} = require("./content.js");
const {loadassets} = require("./assets.js");
const {createaudio} = require("./audio.js");
const {createsave} = require("./storage.js");
const config = require("./managedconfig.js");
const host = createhost(globalThis);
const size = host.resize();
globalThis.ctrdxgraphicscanvas = host.screen;
const report = {kind: "original level experiment", status: "loading", initialmap: "1_1.xml",
    dimensions: {...size, surfacewidth: host.screen.width, surfaceheight: host.screen.height},
    frames: 0, touches: 0, lifecycle: [], audioerrors: [], audioevents: [], saves: {}, storageerrors: []};
let visible = true;
let probe;

/*//////////////////////////////////////////////////////////////////////*/

function publish(stage) {
    report.stage = stage;
    console.log(`ctrdx-level-report ${JSON.stringify(report)}`);
}

function contact(point) {
    if (!probe) {
        return;
    }
    const phase = {start: 2, move: 1, end: 3, cancel: 3}[point.phase];
    probe.touch(Number(point.id), phase, point.surfacex, point.surfacey);
    report.touches++;
}

host.input(contact);
host.bind("onHide", "offHide", () => {
    visible = false;
    host.cancelcontacts(contact);
    if (probe) probe.visibility(false);
    report.lifecycle.push("hide");
    publish("hidden");
});
host.bind("onShow", "offShow", () => {
    visible = true;
    if (probe) probe.visibility(true);
    report.lifecycle.push("show");
    publish("shown");
});

const ready = (async () => {
    try {
        const clock = await selectclock(globalThis);
        report.timers = clock.status;
        await loadsubpackage(host.sdk, globalThis, value => publish(`managed ${value}`));
        await loadsubpackage(host.sdk, globalThis, value => publish(`content ${value}`), "content");
        const paths = await loadassets(host.sdk, globalThis, config.content, config.remote, value => {
            report.assets = value;
            publish("cache assets");
        }, config.previewassets);
        const content = await loadcontent(host.sdk, globalThis, config.content,
            value => {if (value % 10 === 0) publish(`read content ${value}`);}, config.contentpacked, paths);
        const services = {
            ...content,
            ratio: () => size.ratio,
            ...createsave(host.sdk, report, error => console.error(`ctrdx-storage-error ${JSON.stringify(error)}`)),
            audio: createaudio(host.sdk, config.content, error => {
                report.audioerrors.push(error);
                console.error(`ctrdx-audio-error ${JSON.stringify(error)}`);
            }, event => {
                report.audioevents.push(event);
                if (report.audioevents.length > 24) report.audioevents.shift();
                console.log(`ctrdx-audio-event ${JSON.stringify(event)}`);
            }, paths)
        };
        const {runlevel} = require("./bridge.js");
        probe = await runlevel(createreader(host.sdk, globalThis, config.files, config.compressed), services, publish);
        report.viewport = {top: probe.viewtop(), width: host.screen.width, height: probe.viewheight()};
        probe.visibility(visible);
        report.status = "running";
        publish("original level initialized; acceptance pending");
        function frame(timestamp) {
            try {
                const supplied = Number.isFinite(timestamp);
                const current = supplied ? timestamp : globalThis.performance
                    && typeof globalThis.performance.now === "function" ? globalThis.performance.now() : Date.now();
                if (!Number.isFinite(current)) throw new Error("Native frame timestamp unavailable");
                report.frameclock = supplied ? "animation" : "host clock";
                probe.frame(current);
                report.frames++;
                if (report.frames === 1 || report.frames % 600 === 0) publish("frame");
                globalThis.requestAnimationFrame(frame);
            } catch (error) {
                report.status = "fail";
                report.error = String(error.stack || error);
                console.error(`ctrdx-level-report ${JSON.stringify(report)}`);
                host.dispose();
            }
        }
        globalThis.requestAnimationFrame(frame);
    } catch (error) {
        report.status = "fail";
        report.error = String(error.stack || error);
        console.error(`ctrdx-level-report ${JSON.stringify(report)}`);
        host.dispose();
    }
    return report;
})();

/*//////////////////////////////////////////////////////////////////////*/

module.exports = {report, ready};
