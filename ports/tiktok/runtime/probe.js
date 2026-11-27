"use strict";

const {createhost} = require("./host.js");
const {createscreen} = require("./screen.js");
const {inspectwasm} = require("./wasm.js");

/*//////////////////////////////////////////////////////////////////////*/

function startprobe(environment) {
    const host = createhost(environment);
    const logger = environment === globalThis ? console : environment.console;
    const contacts = new Map();
    const report = {
        schema: 1,
        kind: "native runtime probe",
        checks: {},
        observations: {touches: 0, shows: 0, hides: 0},
        gameplay: "not integrated",
        dotnet: "not tested",
        skia: "not tested"
    };
    let screen = null;
    let active = true;
    let stopped = false;
    let frame = null;

    function publish() {
        logger.log(`ctrdx-tiktok-report ${JSON.stringify(report)}`);
        if (screen && active && !stopped) {
            screen.draw(report, contacts);
        }
    }

    function receive(point) {
        report.observations.touches++;
        if (point.phase === "end" || point.phase === "cancel") {
            contacts.delete(point.id);
        } else {
            contacts.set(point.id, point);
        }
        report.checks.touch = {status: "observed", last: point};
        if (point.phase === "end" || point.phase === "cancel") {
            publish();
        }
        if (screen && active && !stopped) {
            screen.draw(report, contacts);
        }
    }

    function check(name, callback) {
        try {
            report.checks[name] = callback();
        } catch (error) {
            report.checks[name] = {status: "fail", error: String(error.message || error)};
        }
    }

    function requestframe() {
        if (typeof environment.requestAnimationFrame !== "function"
            || typeof environment.cancelAnimationFrame !== "function") {
            report.checks.frame = {status: "unavailable"};
            return;
        }
        frame = environment.requestAnimationFrame(timestamp => {
            frame = null;
            if (!active || stopped) {
                return;
            }
            report.checks.frame = {status: "observed", timestamp};
            publish();
        });
    }

    function cancelframe() {
        if (frame !== null) {
            environment.cancelAnimationFrame(frame);
            frame = null;
        }
    }

    try {
        host.resize();
        screen = createscreen(host);
        report.checks.canvas = {status: "pass", ...host.metrics()};
        check("storage", () => ({status: host.storagecheck()}));
        check("webgl", () => host.graphicscheck("webgl"));
        check("webgl2", () => host.graphicscheck("webgl2"));
        const standard = inspectwasm(environment.WebAssembly);
        const native = inspectwasm(environment.TTWebAssembly);
        report.checks.constructors = {
            status: [standard, native].some(result => result.status === "pass") ? "pass"
                : [standard, native].some(result => result.status === "fail") ? "fail" : "unavailable",
            standard, native
        };
        report.checks.wasm = {status: "pending"};
        report.checks.simd = {status: "pending"};
        report.checks.exceptions = {status: "pending"};
        report.checks.audio = {
            status: typeof host.sdk.createInnerAudioContext === "function"
                ? "api present" : "unavailable"
        };
        report.checks.touch = {status: "waiting", bindings: host.input(receive)};
        const hide = host.bind("onHide", "offHide", () => {
            active = false;
            cancelframe();
            host.cancelcontacts(receive);
            report.observations.hides++;
            report.checks.lifecycle.status = "observed";
            publish();
        });
        const show = host.bind("onShow", "offShow", () => {
            active = true;
            cancelframe();
            host.resize();
            report.observations.shows++;
            report.checks.lifecycle.status = "observed";
            publish();
            requestframe();
        });
        report.checks.lifecycle = {status: "waiting", show, hide};
        publish();
        requestframe();
    } catch (error) {
        cancelframe();
        host.dispose();
        throw error;
    }

    const ready = Promise.all(["add", "simd", "exceptions"].map(async kind => {
        const name = kind === "add" ? "wasm" : kind;
        try {
            report.checks[name] = await host.wasmcheck(kind);
        } catch (error) {
            report.checks[name] = {status: "fail", error: String(error.message || error)};
        }
    })).then(() => {
        if (!stopped) {
            publish();
        }
        return report;
    });

    function dispose() {
        stopped = true;
        cancelframe();
        host.dispose();
        contacts.clear();
    }

    return {report, ready, publish, dispose};
}

/*//////////////////////////////////////////////////////////////////////*/

module.exports = {startprobe};
