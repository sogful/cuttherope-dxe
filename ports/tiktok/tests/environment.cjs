"use strict";

function createenvironment() {
    const storage = new Map([["ctr_preferences.json", "existing progress"]]);
    const listeners = new Map();
    const frames = new Map();
    const logs = [];
    const draws = [];
    let sequence = 0;
    let windowsize = {windowWidth: 800, windowHeight: 450, pixelRatio: 2};
    const graphics = {
        COLOR_BUFFER_BIT: 16384, RGBA: 6408, UNSIGNED_BYTE: 5121,
        NO_ERROR: 0, VERSION: 7938,
        clearColor() {},
        clear() {},
        readPixels(x, y, width, height, format, type, pixel) {
            pixel.set([64, 128, 191, 255]);
        },
        getError: () => 0,
        getParameter: () => "controlled WebGL 1 mock",
        getExtension: () => null
    };
    const context = Object.fromEntries([
        "setTransform", "fillRect", "fillText", "beginPath", "arc", "fill"
    ].map(name => [name, (...values) => draws.push({name, values})]));
    const sdk = {
        createCanvas: () => ({width: 0, height: 0,
            getContext: type => type === "2d" ? context : type === "webgl" ? graphics : null}),
        getWindowInfo: () => windowsize,
        setStorageSync: (key, value) => storage.set(key, value),
        getStorageSync: key => storage.get(key),
        removeStorageSync: key => storage.delete(key),
        createInnerAudioContext() {}
    };
    for (const event of ["TouchStart", "TouchMove", "TouchEnd", "TouchCancel", "Show", "Hide"]) {
        listeners.set(event, new Set());
        sdk[`on${event}`] = listener => listeners.get(event).add(listener);
        sdk[`off${event}`] = listener => listeners.get(event).delete(listener);
    }
    const environment = {
        TTMinis: {game: sdk},
        console: {log: (...values) => logs.push(values), error: (...values) => logs.push(values)},
        requestAnimationFrame(callback) {
            frames.set(++sequence, callback);
            return sequence;
        },
        cancelAnimationFrame: id => frames.delete(id),
        setTimeout,
        clearTimeout
    };

    function emit(name, event = {}) {
        for (const listener of listeners.get(name)) {
            listener(event);
        }
    }

    function tick(timestamp) {
        const pending = Array.from(frames.values());
        frames.clear();
        pending.forEach(callback => callback(timestamp));
    }

    return {environment, sdk, storage, listeners, frames, logs, draws, graphics, emit, tick,
        resize: size => {windowsize = size;}};
}

/*//////////////////////////////////////////////////////////////////////*/

module.exports = {createenvironment};
