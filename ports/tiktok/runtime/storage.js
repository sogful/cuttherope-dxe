"use strict";

function createsave(sdk, report, failure) {
    const prefix = "ctrdx:";
    function observe(name, value, phase) {
        const data = JSON.parse(value);
        if (name === "ctrsave_slot00.json") {
            report[phase + "progress"] = {
                stars: data.STARS_0_0 ?? null, score: data.SCORE_0_0 ?? null,
                unlocked: data.UNLOCKED_0_0 ?? null, state: data.UNLOCKED_STATE_0_0 ?? null
            };
        }
    }
    function guarded(name, operation, action) {
        try {
            return action();
        } catch (error) {
            const result = {name, operation, error: String(error.stack || error)};
            report.storageerrors.push(result);
            failure(result);
            throw error;
        }
    }
    return {
        read(name) {
            return guarded(name, "read", () => {
                if (!sdk.getStorageInfoSync().keys.includes(prefix + name)) return null;
                const value = sdk.getStorageSync(prefix + name);
                if (typeof value !== "string") throw new Error(`Invalid saved blob: ${name}`);
                observe(name, value, "loaded");
                return value;
            });
        },
        write(name, value) {
            guarded(name, "write", () => {
                sdk.setStorageSync(prefix + name, value);
                if (sdk.getStorageSync(prefix + name) !== value) {
                    throw new Error(`Saved blob readback mismatch: ${name}`);
                }
                report.saves[name] = (report.saves[name] || 0) + 1;
                observe(name, value, "saved");
            });
        },
        slots() {
            return guarded("slots", "enumerate", () => sdk.getStorageInfoSync().keys
                .filter(key => key.startsWith(prefix + "ctrsave_slot")).map(key => key.slice(prefix.length)));
        }
    };
}

/*//////////////////////////////////////////////////////////////////////*/

module.exports = {createsave};
