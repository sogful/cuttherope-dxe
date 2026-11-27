"use strict";

function createhost(environment) {
    const sdk = environment.TTMinis && environment.TTMinis.game;
    if (!sdk || typeof sdk.createCanvas !== "function") {
        throw new Error("TikTok native runtime missing: TTMinis.game.createCanvas");
    }

    const screen = sdk.createCanvas();
    const bindings = [];
    const contacts = new Map();
    let disposed = false;

    function metrics() {
        const info = typeof sdk.getWindowInfo === "function"
            ? sdk.getWindowInfo()
            : sdk.getSystemInfoSync();
        const width = Number(info.windowWidth);
        const height = Number(info.windowHeight);
        const ratio = Number(info.pixelRatio || info.devicePixelRatio || 1);
        if (![width, height, ratio].every(value => Number.isFinite(value) && value > 0)) {
            throw new Error("Invalid TikTok window dimensions or pixel ratio");
        }
        return {width, height, ratio, safearea: info.safeArea || null};
    }

    function resize() {
        const size = metrics();
        screen.width = Math.round(size.width * size.ratio);
        screen.height = Math.round(size.height * size.ratio);
        return size;
    }

    function bind(name, remove, listener) {
        if (typeof sdk[name] !== "function") {
            return false;
        }
        if (typeof sdk[remove] !== "function") {
            throw new Error(`TikTok event cleanup API missing: ${remove}`);
        }
        sdk[name](listener);
        bindings.push(() => sdk[remove](listener));
        return true;
    }

    function input(listener) {
        function deliver(phase, event) {
            const size = metrics();
            const changed = event.changedTouches || [];
            if (phase === "cancel" && changed.length === 0) {
                cancelcontacts(listener);
                return;
            }
            for (const touch of changed) {
                const id = touch.identifier;
                if (id === undefined || id === null) {
                    throw new Error("Touch identifier missing");
                }
                if (phase !== "start" && !contacts.has(id)) {
                    continue;
                }
                const x = Number(touch.clientX ?? touch.x);
                const y = Number(touch.clientY ?? touch.y);
                if (!Number.isFinite(x) || !Number.isFinite(y)) {
                    throw new Error("Touch coordinates missing or invalid");
                }
                const point = {
                    id, phase, x, y,
                    surfacex: x * size.ratio,
                    surfacey: y * size.ratio
                };
                if (phase === "end" || phase === "cancel") {
                    contacts.delete(id);
                } else {
                    contacts.set(id, point);
                }
                listener(point);
            }
        }

        const events = [
            ["onTouchStart", "offTouchStart", "start"],
            ["onTouchMove", "offTouchMove", "move"],
            ["onTouchEnd", "offTouchEnd", "end"],
            ["onTouchCancel", "offTouchCancel", "cancel"]
        ];
        return events.map(([name, remove, phase]) => ({
            name,
            available: bind(name, remove, event => deliver(phase, event))
        }));
    }

    function cancelcontacts(listener) {
        const pending = Array.from(contacts.values());
        contacts.clear();
        for (const point of pending) {
            listener({...point, phase: "cancel"});
        }
    }

    function storagecheck() {
        const key = `ctrdx.tiktok.probe.${Date.now()}.${Math.random()}`;
        const value = JSON.stringify({probe: 42});
        for (const name of ["setStorageSync", "getStorageSync", "removeStorageSync"]) {
            if (typeof sdk[name] !== "function") {
                throw new Error(`Storage API missing: ${name}`);
            }
        }
        try {
            sdk.setStorageSync(key, value);
            if (sdk.getStorageSync(key) !== value) {
                throw new Error("Storage round trip mismatch");
            }
            return "pass";
        } finally {
            sdk.removeStorageSync(key);
        }
    }

    function graphicscheck(type) {
        const canvas = sdk.createCanvas();
        canvas.width = 16;
        canvas.height = 16;
        const context = canvas.getContext(type);
        if (!context) {
            return {status: "unavailable"};
        }
        try {
            context.clearColor(0.25, 0.5, 0.75, 1);
            context.clear(context.COLOR_BUFFER_BIT);
            const pixel = new Uint8Array(4);
            context.readPixels(0, 0, 1, 1, context.RGBA, context.UNSIGNED_BYTE, pixel);
            const error = context.getError();
            const valid = Math.abs(pixel[0] - 64) <= 2
                && Math.abs(pixel[1] - 128) <= 2
                && Math.abs(pixel[2] - 191) <= 2 && pixel[3] === 255;
            if (error !== context.NO_ERROR || !valid) {
                throw new Error(`Graphics readback failed: error=${error}, pixel=${pixel}`);
            }
            return {status: "pass", version: String(context.getParameter(context.VERSION))};
        } finally {
            const extension = context.getExtension("WEBGL_lose_context");
            if (extension) {
                extension.loseContext();
            }
        }
    }

    async function wasmcheck(kind = "add") {
        if (!["add", "simd", "exceptions"].includes(kind)) {
            throw new Error("Unknown WASM probe kind");
        }
        const runtime = environment.TTWebAssembly;
        if (!runtime || typeof runtime.instantiate !== "function") {
            return {status: "unavailable"};
        }
        let timer;
        let result;
        try {
            const timeout = new Promise((resolve, reject) => {
                timer = environment.setTimeout(() => reject(new Error("WebAssembly probe timed out")), 10000);
            });
            result = await Promise.race([runtime.instantiate(`probe/${kind}.wasm`, {}), timeout]);
        } finally {
            environment.clearTimeout(timer);
        }
        const instance = result.instance || result;
        const name = kind === "add" ? "add" : "run";
        const values = kind === "add" ? [20, 22] : [];
        if (!instance.exports || typeof instance.exports[name] !== "function"
            || instance.exports[name](...values) !== 42) {
            throw new Error("Packaged WebAssembly execution failed");
        }
        return {status: "pass", scope: `${kind} fixture only`};
    }

    function dispose() {
        if (disposed) {
            return;
        }
        disposed = true;
        for (const remove of bindings.splice(0).reverse()) {
            remove();
        }
        contacts.clear();
    }

    return {sdk, screen, metrics, resize, bind, input, cancelcontacts,
        storagecheck, graphicscheck, wasmcheck, dispose};
}

/*//////////////////////////////////////////////////////////////////////*/

module.exports = {createhost};
