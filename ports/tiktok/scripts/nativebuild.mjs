import {readFileSync as readfile, mkdirSync as makedirectory,
    mkdtempSync as maketemporary} from "node:fs";
import path from "node:path";
import {gzipSync as compress, gunzipSync as expand} from "node:zlib";
import {build} from "esbuild";
import {port, savefile, savejson, digest} from "./files.mjs";
import {wasm, simd, exceptions} from "./fixtures.mjs";

const argumentslist = process.argv.slice(2);
const options = {};
for (const name of ["--assetsurl", "--localcontent"]) {
    const index = argumentslist.indexOf(name);
    if (index >= 0) {
        options[name.slice(2)] = argumentslist[index + 1];
        argumentslist.splice(index, 2);
    }
}
const previewassets = argumentslist.includes("--previewassets");
if (previewassets) argumentslist.splice(argumentslist.indexOf("--previewassets"), 1);
if ((options.localcontent && !options.assetsurl)
    || (previewassets && !options.assetsurl)) throw new Error("Remote assets need --assetsurl and --localcontent");
if (options.assetsurl) {
    const url = new URL(options.assetsurl);
    if (url.username || url.password || url.search || url.hash
        || (url.protocol !== "https:" && !(previewassets && url.protocol === "http:" && url.hostname === "127.0.0.1"))) {
        throw new Error("Asset base must be HTTPS, or loopback HTTP with --previewassets");
    }
    options.assetsurl = url.href.replace(/\/$/, "");
}
if (![2, 3].includes(argumentslist.length) || argumentslist[0] !== "--clientkey"
    || (argumentslist.length === 3 && !["--graphics", "--level"].includes(argumentslist[2]))
    || !/^[a-z0-9_-]+$/i.test(argumentslist[1])) {
    throw new Error("Usage: node scripts/nativebuild.mjs --clientkey CLIENTKEY [--graphics|--level]");
}
const graphics = argumentslist.includes("--graphics");
const level = argumentslist.includes("--level");
if (options.assetsurl && !level) throw new Error("Remote assets are only supported by the level host");
const profile = level ? "level" : graphics ? "graphics" : "managed";
const bundle = JSON.parse(readfile(path.join(port, "generated", `${profile}bundle.json`), "utf8"));
const bundled = JSON.parse(readfile(bundle.receipt, "utf8"));
const verified = new Map();
for (const file of bundled.files) {
    if (file.path !== "bridge.cjs" && file.path !== "licenses/corejs.txt"
        && !/^resources\/[a-z0-9.]+\.wasm$/i.test(file.path)) {
        throw new Error(`Unexpected managed bundle member: ${file.path}`);
    }
    const bytes = readfile(path.join(bundle.directory, file.path));
    if (bytes.length !== file.bytes || digest(bytes) !== file.sha256) {
        throw new Error(`Managed bundle receipt mismatch: ${file.path}`);
    }
    verified.set(file.path, bytes);
}
if (!verified.has("bridge.cjs")) {
    throw new Error("Managed bundle bridge is missing");
}

/*//////////////////////////////////////////////////////////////////////*/

const generated = path.join(port, "generated");
makedirectory(generated, {recursive: true});
const directory = maketemporary(path.join(generated, level ? "levelnative" : graphics ? "graphicsnative" : "native"));
const files = [];
function add(name, bytes) {
    if (typeof bytes === "string") {
        bytes = Buffer.from(bytes);
    }
    savefile(path.join(directory, name), bytes);
    files.push({path: name, bytes: bytes.length, sha256: digest(bytes)});
}
const entry = level ? "level.js" : graphics ? "graphics.js" : "managed.js";
add("game.js", `"use strict";\n\nmodule.exports = require("./runtime/${entry}");\n`);
for (const name of [entry, "resources.js", "clock.js", "probe.js", "host.js", "screen.js", "wasm.js",
    ...(level ? ["content.js", "audio.js", "storage.js", "assets.js"] : [])]) {
    add(`runtime/${name}`, readfile(path.join(port, "runtime", name)));
}
add("runtime/bridge.js", verified.get("bridge.cjs"));
const resources = {};
const compressed = {};
if (level) {
    const inflater = await build({entryPoints: [path.join(port, "experiments", "dotnet", "inflate.js")],
        bundle: true, write: false, format: "cjs", platform: "neutral", target: "es2020", legalComments: "inline"});
    add("runtime/inflate.js", inflater.outputFiles[0].contents);
    add("licenses/fflate.txt", readfile(path.join(port, "node_modules", "fflate", "LICENSE")));
}
for (const [name, bytes] of verified) {
    if (name.startsWith("licenses/")) {
        add(name, bytes);
    }
    if (name.startsWith("resources/")) {
        resources[name.slice("resources/".length)] = bytes.length;
        if (level) {
            const packed = compress(bytes, {level: 9});
            if (!expand(packed).equals(bytes)) {
                throw new Error(`Compressed WASM readback mismatch: ${name}`);
            }
            compressed[name.slice("resources/".length)] = packed.length;
            add(`subpackages/managed/${name}.gz`, packed);
        } else {
            add(`subpackages/managed/${name}`, bytes);
        }
    }
}
const content = {};
const contentpacked = {};
const remote = {};
let contentreceipt;
if (level) {
    const pointer = JSON.parse(readfile(path.join(generated, "levelcontent.json"), "utf8"));
    contentreceipt = pointer.receipt;
    const manifest = JSON.parse(readfile(contentreceipt, "utf8"));
    const local = options.assetsurl ? new Set(options.localcontent
        ? JSON.parse(readfile(path.resolve(options.localcontent), "utf8")).files.map(file => file.path)
        : manifest.files.filter(file => !/^(?:images|sounds)\//.test(file.path)).map(file => file.path)) : null;
    for (const file of manifest.files) {
        if (!/^[a-z0-9_/.-]+$/i.test(file.path) || file.path.split("/").some(part => !part || part === "." || part === "..")) {
            throw new Error(`Unexpected level content member: ${file.path}`);
        }
        const bytes = readfile(path.join(pointer.directory, file.path));
        if (bytes.length !== file.bytes || digest(bytes) !== file.sha256) {
            throw new Error(`Level content receipt mismatch: ${file.path}`);
        }
        content[file.path] = bytes.length;
        if (local && !local.has(file.path)) {
            if (!/^(?:images|fonts|sounds|maps)\/[a-z0-9_/.-]+\.(?:webp|json|xml|ttf|otf|m4a|wav)$/i.test(file.path)) {
                throw new Error(`Unsupported remote asset: ${file.path}`);
            }
            remote[file.path] = {url: `${options.assetsurl}/${file.sha256}.${file.path.split(".").pop()}`,
                bytes: file.bytes, sha256: file.sha256};
            continue;
        }
        if (/\.(?:json|xml|ttf|otf)$/.test(file.path)) {
            const packed = compress(bytes, {level: 9});
            if (!expand(packed).equals(bytes)) {
                throw new Error(`Compressed content readback mismatch: ${file.path}`);
            }
            contentpacked[file.path] = packed.length;
            add(`subpackages/content/${file.path}.gz`, packed);
        } else {
            add(`subpackages/content/${file.path}`, bytes);
        }
    }
    add("subpackages/content/game.js", `"use strict";\n\nmodule.exports = {};\n`);
}
add("runtime/managedconfig.js", `"use strict";\n\nmodule.exports = ${JSON.stringify({files: resources, ...(level ? {content, contentpacked, compressed, remote, previewassets} : {})}, null, 4)};\n`);
add("subpackages/managed/game.js", `"use strict";\n\nmodule.exports = {};\n`);
add("probe/add.wasm", wasm);
add("probe/simd.wasm", simd);
add("probe/exceptions.wasm", exceptions);
add("game.json", JSON.stringify({deviceOrientation: level ? "portrait" : "landscape",
    subpackages: [{name: "managed", root: "subpackages/managed"},
        ...(level ? [{name: "content", root: "subpackages/content"}] : [])]}, null, 4) + "\n");
add("project.config.json", JSON.stringify({appid: argumentslist[1],
    projectname: `ctrdx${profile}probe`, compileType: "game"}, null, 4) + "\n");
const bytes = files.reduce((sum, file) => sum + file.bytes, 0);
const mainbytes = files.filter(file => !file.path.startsWith("subpackages/"))
    .reduce((sum, file) => sum + file.bytes, 0);
if (mainbytes > 4000000 || bytes > 30000000) {
    throw new Error(`Native managed package exceeds budget: main=${mainbytes}, total=${bytes}`);
}
const receipt = path.join(generated, "reports", `${path.basename(directory)}.json`);
savejson(receipt, {schema: 1, created: new Date().toISOString(), directory,
    scope: `native ${profile} experiment; client execution pending`, bundle: bundle.receipt, content: contentreceipt,
    mainbytes, bytes, files, remote, previewassets});
savejson(path.join(generated, level ? "levelnativepackage.json" : graphics ? "graphicsnativepackage.json" : "nativepackage.json"), {directory, receipt, mainbytes, bytes});
console.log(JSON.stringify({directory, receipt, mainbytes, bytes}, null, 4));
