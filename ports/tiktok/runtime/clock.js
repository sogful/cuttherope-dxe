"use strict";

function createclock(environment) {
    const jobs = new Map();
    let sequence = 0;
    let frame = null;
    let disposed = false;
    const now = () => environment.performance && typeof environment.performance.now === "function"
        ? environment.performance.now() : Date.now();

    function request() {
        if (!disposed && frame === null && jobs.size) {
            frame = environment.requestAnimationFrame(tick);
        }
    }

    function tick() {
        frame = null;
        const timestamp = now();
        const due = Array.from(jobs.values()).filter(job => job.deadline <= timestamp);
        try {
            for (const job of due) {
                if (!jobs.has(job.id)) {
                    continue;
                }
                if (job.repeat) {
                    job.deadline = timestamp + job.delay;
                } else {
                    jobs.delete(job.id);
                }
                job.callback(...job.values);
            }
        } finally {
            request();
        }
    }

    function add(callback, delay, repeat, values) {
        if (disposed || typeof callback !== "function") {
            throw new Error("Frame clock requires an active clock and a callback");
        }
        delay = Number(delay);
        delay = Number.isFinite(delay) ? Math.max(repeat ? 1 : 0, delay) : 0;
        const id = ++sequence;
        jobs.set(id, {id, callback, delay, deadline: now() + delay, repeat, values});
        request();
        return id;
    }

    function cancel(id) {
        jobs.delete(id);
        if (!jobs.size && frame !== null) {
            environment.cancelAnimationFrame(frame);
            frame = null;
        }
    }

    function dispose() {
        disposed = true;
        jobs.clear();
        if (frame !== null) {
            environment.cancelAnimationFrame(frame);
            frame = null;
        }
    }

    return {
        setTimeout: (callback, delay, ...values) => add(callback, delay, false, values),
        setInterval: (callback, delay, ...values) => add(callback, delay, true, values),
        clearTimeout: cancel, clearInterval: cancel, dispose
    };
}

/*//////////////////////////////////////////////////////////////////////*/

async function selectclock(environment) {
    const clock = createclock(environment);
    let observed = false;
    let asyncobserved = false;
    const original = Object.fromEntries(["setTimeout", "clearTimeout", "setInterval", "clearInterval"]
        .map(name => [name, environment[name]]));
    let token;
    let asynctoken;
    try {
        token = environment.setTimeout(() => {observed = true;}, 0);
        asynctoken = environment.setTimeout(async () => {asyncobserved = true;}, 0);
        await new Promise(resolve => clock.setTimeout(resolve, 250));
    } finally {
        environment.clearTimeout(token);
        environment.clearTimeout(asynctoken);
    }
    if (observed && asyncobserved) {
        clock.dispose();
        return {status: "pass", source: "host timers", callback: observed,
            asynccallback: asyncobserved, dispose() {}};
    }
    for (const name of Object.keys(original)) {
        environment[name] = clock[name];
    }
    return {status: "adapted", source: "animation frame clock", callback: observed,
        asynccallback: asyncobserved,
        dispose() {
            clock.dispose();
            for (const name of Object.keys(original)) {
                if (environment[name] === clock[name]) {
                    environment[name] = original[name];
                }
            }
        }};
}

/*//////////////////////////////////////////////////////////////////////*/

module.exports = {createclock, selectclock};
