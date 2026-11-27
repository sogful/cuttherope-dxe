"use strict";

const {startprobe} = require("./probe.js");

/*//////////////////////////////////////////////////////////////////////*/

try {
    module.exports = startprobe(globalThis);
} catch (error) {
    console.error("ctrdx-tiktok-startup", String(error.stack || error));
}
