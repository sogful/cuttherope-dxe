"use strict";

function createaudio(sdk, files, progress, event = () => {}, paths = {}) {
    const voices = new Map();
    let sequence = 0;
    function command(handle, operation, path, value) {
        if (operation === "create") {
            const normalized = path.replaceAll("\\", "/").replace(/^content\//, "");
            const name = [normalized + ".wav", normalized + ".m4a"].find(name => Object.hasOwn(files, name));
            if (!name) {
                throw new Error(`Unpackaged audio: ${normalized}`);
            }
            const context = sdk.createInnerAudioContext();
            const voice = {context, state: 2};
            const emit = kind => event({path: name, event: kind,
                position: Number(context.currentTime) || 0, duration: Number(context.duration) || 0});
            context.onPlay(() => {voice.state = 0; emit("play");});
            context.onPause(() => {voice.state = 1;});
            context.onStop(() => {voice.state = 2;});
            context.onEnded(() => {voice.state = 2;});
            if (typeof context.onTimeUpdate === "function") {
                let observed = false;
                context.onTimeUpdate(() => {
                    if (!observed && Number(context.currentTime) > 0) {
                        observed = true;
                        emit("position");
                    }
                });
            }
            context.onError(error => {
                voice.state = 2;
                progress({path: name, error});
            });
            context.src = paths[name] || `subpackages/content/${name}`;
            voices.set(++sequence, voice);
            return sequence;
        }
        const voice = voices.get(handle);
        if (!voice) {
            throw new Error(`Unknown audio handle: ${handle}`);
        }
        const context = voice.context;
        switch (operation) {
            case "play": context.play(); voice.state = 0; break;
            case "pause": context.pause(); voice.state = 1; break;
            case "stop": context.stop(); voice.state = 2; break;
            case "loop": context.loop = Boolean(value); break;
            case "volume": context.volume = Math.min(1, Math.max(0, value)); break;
            case "state": return voice.state;
            case "duration": return Number(context.duration) || 0;
            case "destroy": context.destroy(); voices.delete(handle); break;
            default: throw new Error(`Unknown audio operation: ${operation}`);
        }
        return 0;
    }
    return function audio(handle, operation, path, value) {
        try {
            return command(handle, operation, path, value);
        } catch (error) {
            progress({handle, operation, path, error: String(error.stack || error)});
            throw error;
        }
    };
}

/*//////////////////////////////////////////////////////////////////////*/

module.exports = {createaudio};
