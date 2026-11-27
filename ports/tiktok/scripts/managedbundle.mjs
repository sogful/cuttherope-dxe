import {readdirSync as readdirectory, readFileSync as readfile,
    mkdirSync as makedirectory, mkdtempSync as maketemporary} from "node:fs";
import path from "node:path";
import {build} from "esbuild";
import {port, savefile, savejson, digest} from "./files.mjs";
import {readmanifest} from "./managedmanifest.mjs";

const argumentslist = process.argv.slice(2);
if (argumentslist.length && (argumentslist.length !== 1 || !["--graphics", "--level"].includes(argumentslist[0]))) {
    throw new Error("Usage: node scripts/managedbundle.mjs [--graphics|--level]");
}
const graphics = argumentslist.includes("--graphics");
const level = argumentslist.includes("--level");
const profile = level ? "level" : graphics ? "graphics" : "managed";
const framework = path.join(port, "generated", level ? "level" : graphics ? "graphics" : "dotnet", "wwwroot", "_framework");
const names = readdirectory(framework);
const manifest = readmanifest(readfile(path.join(framework, "dotnet.js"), "utf8"));
const native = manifest.boot.resources.jsModuleNative.map(file => file.name);
const runtime = manifest.boot.resources.jsModuleRuntime.map(file => file.name);
if (!native.concat(runtime).every(name => names.includes(name))) {
    throw new Error("Publish exactly one managed runtime before bundling");
}
const modules = {
    managedloader: path.join(framework, "dotnet.js"),
    managednative: path.join(framework, native[0]),
    managedruntime: path.join(framework, runtime[0])
};

/*//////////////////////////////////////////////////////////////////////*/

const bundled = await build({
    entryPoints: [path.join(port, "experiments", "dotnet", "bridge.js")],
    bundle: true, write: false, format: "cjs", platform: "neutral",
    target: "es2020", external: ["module", "process"], legalComments: "inline",
    banner: {js: "const WebAssembly = globalThis.WebAssembly;\nconst setTimeout = globalThis.setTimeout;\nconst clearTimeout = globalThis.clearTimeout;"},
    define: {"import.meta.url": JSON.stringify("ctrdx:///managed/dotnet.js")},
    plugins: [{
        name: "managedmodules",
        setup(builder) {
            builder.onResolve({filter: /^managed(?:loader|native|runtime)$/}, args => ({path: modules[args.path]}));
        }
    }]
});
const generated = path.join(port, "generated");
makedirectory(generated, {recursive: true});
const directory = maketemporary(path.join(generated, `${profile}bundle`));
const files = [];

function add(name, bytes) {
    savefile(path.join(directory, name), bytes);
    files.push({path: name, bytes: bytes.length, sha256: digest(bytes)});
}

add("bridge.cjs", bundled.outputFiles[0].contents);
add("licenses/corejs.txt", readfile(path.join(port, "node_modules", "core-js-pure", "LICENSE")));
for (const file of manifest.files.filter(file => file.name.endsWith(".wasm"))) {
    const bytes = readfile(path.join(framework, file.name));
    if (`sha256-${Buffer.from(digest(bytes), "hex").toString("base64")}` !== file.hash) {
        throw new Error(`Managed boot resource integrity mismatch: ${file.name}`);
    }
    add(`resources/${file.name}`, bytes);
}
const report = {
    schema: 1, created: new Date().toISOString(), directory,
    scope: "bundled managed experiment; not a TikTok package",
    bytes: files.reduce((total, file) => total + file.bytes, 0),
    files,
    pending: level ? ["original level client execution and acceptance"] : ["profile client execution"]
};
const receipt = path.join(generated, "reports", `${path.basename(directory)}.json`);
savejson(receipt, report);
savejson(path.join(generated, `${profile}bundle.json`), {directory, receipt});
console.log(JSON.stringify({directory, receipt, bytes: report.bytes}, null, 4));
