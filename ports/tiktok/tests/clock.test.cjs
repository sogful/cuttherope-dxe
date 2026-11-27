"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const {createclock, selectclock} = require("../runtime/clock.js");

/*//////////////////////////////////////////////////////////////////////*/

function createframes() {
    let timestamp = 0;
    let sequence = 0;
    const frames = new Map();
    const environment = {
        performance: {now: () => timestamp},
        requestAnimationFrame(callback) {frames.set(++sequence, callback); return sequence;},
        cancelAnimationFrame(token) {frames.delete(token);},
        setTimeout() {return 1;}, clearTimeout() {},
        setInterval() {return 2;}, clearInterval() {}
    };
    function advance(value) {
        timestamp = value;
        const pending = Array.from(frames.values());
        frames.clear();
        for (const callback of pending) {
            callback(timestamp);
        }
    }
    return {environment, frames, advance};
}

test("frame clock preserves deadlines, arguments, cancellation and next-frame scheduling", () => {
    const mock = createframes();
    const clock = createclock(mock.environment);
    const received = [];
    clock.setTimeout(value => {
        received.push(value);
        clock.setTimeout(() => received.push("next"), 0);
    }, 20, "first");
    const cancelled = clock.setTimeout(() => received.push("cancelled"), 10);
    clock.clearTimeout(cancelled);
    mock.advance(19);
    assert.deepEqual(received, []);
    mock.advance(20);
    assert.deepEqual(received, ["first"]);
    mock.advance(21);
    assert.deepEqual(received, ["first", "next"]);
    assert.equal(mock.frames.size, 0);
    clock.dispose();
});

test("frame intervals avoid catch-up bursts and disposal cancels pending work", () => {
    const mock = createframes();
    const clock = createclock(mock.environment);
    let count = 0;
    const token = clock.setInterval(() => count++, 10);
    mock.advance(1000);
    assert.equal(count, 1);
    mock.advance(1009);
    assert.equal(count, 1);
    mock.advance(1010);
    assert.equal(count, 2);
    clock.clearInterval(token);
    clock.setTimeout(() => count++, 0);
    clock.dispose();
    mock.advance(2000);
    assert.equal(count, 2);
    assert.equal(mock.frames.size, 0);
    assert.throws(() => clock.setTimeout(() => {}, 0), /active clock/);
});

test("timer selection replaces silent host timers and restores them on disposal", async () => {
    const mock = createframes();
    const original = mock.environment.setTimeout;
    const pending = selectclock(mock.environment);
    mock.advance(251);
    const selected = await pending;
    assert.equal(selected.status, "adapted");
    assert.notEqual(mock.environment.setTimeout, original);
    let observed = false;
    mock.environment.setTimeout(() => {observed = true;}, 0);
    mock.advance(267);
    assert.equal(observed, true);
    selected.dispose();
    assert.equal(mock.environment.setTimeout, original);
    assert.equal(mock.frames.size, 0);
});

test("timer selection retains a host that executes callbacks", async () => {
    const mock = createframes();
    mock.environment.setTimeout = callback => {callback(); return 1;};
    const original = mock.environment.setTimeout;
    const pending = selectclock(mock.environment);
    mock.advance(251);
    const selected = await pending;
    assert.equal(selected.status, "pass");
    assert.equal(mock.environment.setTimeout, original);
    assert.equal(mock.frames.size, 0);
});

test("timer selection detects a host that silently ignores async callbacks", async () => {
    const mock = createframes();
    mock.environment.setTimeout = callback => {
        if (callback.constructor.name !== "AsyncFunction") {
            callback();
        }
        return 1;
    };
    const pending = selectclock(mock.environment);
    mock.advance(251);
    const selected = await pending;
    assert.equal(selected.status, "adapted");
    assert.equal(selected.callback, true);
    assert.equal(selected.asynccallback, false);
    selected.dispose();
});
