"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const {createaudio} = require("../runtime/audio.js");

/*//////////////////////////////////////////////////////////////////////*/

test("uses package-local audio and records native playback events separately from errors", () => {
    const callbacks = {};
    let destroyed = false;
    const context = {currentTime: 0, duration: 2,
        onPlay(value) {callbacks.play = value;}, onPause(value) {callbacks.pause = value;},
        onStop(value) {callbacks.stop = value;}, onEnded(value) {callbacks.ended = value;},
        onTimeUpdate(value) {callbacks.time = value;}, onError(value) {callbacks.error = value;},
        play() {callbacks.play();}, pause() {callbacks.pause();}, stop() {callbacks.stop();},
        destroy() {destroyed = true;}};
    const events = [];
    const errors = [];
    const audio = createaudio({createInnerAudioContext: () => context}, {"sounds/sfx/tap.wav": 2},
        error => errors.push(error), event => events.push(event), {"sounds/sfx/tap.wav": "/data/cache/tap.wav"});
    const handle = audio(0, "create", "sounds/sfx/tap", 0);
    assert.equal(context.src, "/data/cache/tap.wav");
    audio(handle, "play", "", 0);
    context.currentTime = 0.5;
    callbacks.time();
    callbacks.time();
    assert.deepEqual(events.map(event => event.event), ["play", "position"]);
    assert.equal(events[1].position, 0.5);
    audio(handle, "pause", "", 0);
    assert.equal(audio(handle, "state", "", 0), 1);
    audio(handle, "destroy", "", 0);
    assert.equal(destroyed, true);
    assert.throws(() => audio(0, "create", "missing", 0), /Unpackaged/);
    assert.equal(errors.length, 1);
});
