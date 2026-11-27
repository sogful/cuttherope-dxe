import {readFileSync as readfile, mkdtempSync as maketemporary,
    mkdirSync as makedirectory} from "node:fs";
import path from "node:path";
import {port, savefile, savejson, digest, ismain} from "./files.mjs";
import {wasm, simd, exceptions} from "./fixtures.mjs";

export {wasm};

/*//////////////////////////////////////////////////////////////////////*/

export function buildpackage(clientkey = "") {
    if (clientkey && !/^[a-z0-9_-]+$/i.test(clientkey)) {
        throw new Error("Client Key contains unsupported characters");
    }
    const generated = path.join(port, "generated");
    makedirectory(generated, {recursive: true});
    const directory = maketemporary(path.join(generated, "probe"));
    const files = [];

    function add(relative, contents) {
        const bytes = typeof contents === "string" ? Buffer.from(contents) : contents;
        savefile(path.join(directory, relative), bytes);
        files.push({path: relative, bytes: bytes.length, sha256: digest(bytes)});
    }

    add("game.js", `"use strict";\n\nmodule.exports = require("./runtime/game.js");\n`);
    for (const name of ["game.js", "host.js", "screen.js", "probe.js", "wasm.js"]) {
        add(`runtime/${name}`, readfile(path.join(port, "runtime", name)));
    }
    add("probe/add.wasm", wasm);
    add("probe/simd.wasm", simd);
    add("probe/exceptions.wasm", exceptions);
    add("game.json", `${JSON.stringify({deviceOrientation: "landscape"}, null, 4)}\n`);
    add("project.config.json", `${JSON.stringify({
        appid: clientkey,
        projectname: "ctrdxtiktokprobe",
        compileType: "game"
    }, null, 4)}\n`);

    const bytes = files.reduce((total, file) => total + file.bytes, 0);
    const report = {
        schema: 1,
        directory,
        created: new Date().toISOString(),
        kind: "native runtime probe",
        configured: Boolean(clientkey),
        validation: "offline package only; DevTool and TikTok device pending",
        bytes,
        limits: {main: 4000000, total: 30000000, basis: "conservative decimal bytes"},
        files
    };
    if (bytes > report.limits.main) {
        throw new Error(`Probe main package exceeds budget: ${bytes}`);
    }
    const receipt = path.join(generated, "reports", `${path.basename(directory)}.json`);
    savejson(receipt, report);
    return {directory, receipt, bytes, configured: report.configured};
}

/*//////////////////////////////////////////////////////////////////////*/

if (ismain(import.meta.url)) {
    try {
        const argumentslist = process.argv.slice(2);
        if (argumentslist.length && (argumentslist.length !== 2
            || argumentslist[0] !== "--clientkey" || !argumentslist[1])) {
            throw new Error("Usage: node scripts/build.mjs [--clientkey CLIENTKEY]");
        }
        console.log(JSON.stringify(buildpackage(argumentslist[1] || ""), null, 4));
    } catch (error) {
        console.error(error.message);
        process.exitCode = 1;
    }
}
