"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const {createsave} = require("../runtime/storage.js");

/*//////////////////////////////////////////////////////////////////////*/

test("preserves source preference blobs and observes first-level progress across fresh adapters", () => {
    const values = new Map([["other", "unchanged"]]);
    const sdk = {getStorageInfoSync: () => ({keys: [...values.keys()]}),
        getStorageSync: name => values.get(name), setStorageSync: (name, value) => values.set(name, value)};
    const report = {saves: {}, storageerrors: []};
    const store = createsave(sdk, report, error => {throw error;});
    assert.equal(store.read("ctr_preferences.json"), null);
    const blob = JSON.stringify({STARS_0_0: 3, SCORE_0_0: 1200, UNLOCKED_0_0: true});
    store.write("ctrsave_slot00.json", blob);
    assert.equal(values.get("ctrdx:ctrsave_slot00.json"), blob);
    assert.equal(report.savedprogress.stars, 3);
    assert.equal(report.saves["ctrsave_slot00.json"], 1);
    const next = {saves: {}, storageerrors: []};
    const reloaded = createsave(sdk, next, error => {throw error;});
    assert.equal(reloaded.read("ctrsave_slot00.json"), blob);
    assert.equal(next.loadedprogress.stars, 3);
    assert.deepEqual(reloaded.slots(), ["ctrsave_slot00.json"]);
    assert.equal(values.get("other"), "unchanged");
});

test("reports storage failures and rejects failed write readback", () => {
    const failures = [];
    const report = {saves: {}, storageerrors: []};
    const sdk = {setStorageSync() {}, getStorageSync: () => "wrong",
        getStorageInfoSync() {throw new Error("storage unavailable");}};
    const store = createsave(sdk, report, error => failures.push(error));
    assert.throws(() => store.write("ctr_preferences.json", "{}"), /readback mismatch/);
    assert.throws(() => store.read("ctr_preferences.json"), /storage unavailable/);
    assert.equal(failures.length, 2);
    assert.equal(report.storageerrors.length, 2);
    assert.equal(report.saves["ctr_preferences.json"], undefined);
});
