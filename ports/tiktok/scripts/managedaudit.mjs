import {readFileSync as readfile, readdirSync as readdirectory,
    statSync as stat, existsSync as exists} from "node:fs";
import path from "node:path";
import {port, savejson, digest} from "./files.mjs";

const argumentslist = process.argv.slice(2);
if (argumentslist.length && (argumentslist.length !== 2 || argumentslist[0] !== "--input")) {
    throw new Error("Usage: node scripts/managedaudit.mjs [--input DIRECTORY]");
}
const directory = path.resolve(argumentslist[1] || path.join(port, "generated", "dotnet"));
const files = [];
const hostpatterns = ["document", "window", "fetch", "XMLHttpRequest", "Worker",
    "SharedArrayBuffer", "importScripts", "createObjectURL", "instantiateStreaming",
    "compileStreaming", "import.meta", "WebAssembly", "require("];

/*//////////////////////////////////////////////////////////////////////*/

function inspectwasm(bytes) {
    const module = new WebAssembly.Module(bytes);
    const features = [];
    for (const section of WebAssembly.Module.customSections(module, "target_features")) {
        const data = new Uint8Array(section);
        let offset = 0;
        function unsigned() {
            let value = 0;
            let shift = 0;
            let byte;
            do {
                if (offset >= data.length || shift > 28) {
                    throw new Error("Malformed WASM feature section");
                }
                byte = data[offset++];
                value |= (byte & 127) << shift;
                shift += 7;
            } while (byte & 128);
            return value >>> 0;
        }
        const count = unsigned();
        for (let index = 0; index < count; index++) {
            const prefix = String.fromCharCode(data[offset++]);
            const length = unsigned();
            if (offset + length > data.length) {
                throw new Error("Truncated WASM feature name");
            }
            features.push(prefix + new TextDecoder().decode(data.subarray(offset, offset + length)));
            offset += length;
        }
    }
    return {
        validation: "compiled by local Node WebAssembly engine; not executed",
        imports: WebAssembly.Module.imports(module),
        exports: WebAssembly.Module.exports(module),
        declaredfeatures: features,
        featurecaveat: "Missing declarations do not establish feature absence or TikTok support"
    };
}

function scan(current) {
    for (const entry of readdirectory(current, {withFileTypes: true})) {
        if (entry.isSymbolicLink()) {
            throw new Error("Managed artifact directory must not contain symlinks");
        }
        const filename = path.join(current, entry.name);
        if (entry.isDirectory()) {
            scan(filename);
            continue;
        }
        const relative = path.relative(directory, filename).replaceAll("\\", "/");
        const file = {path: relative, bytes: stat(filename).size};
        if (/\.(?:wasm|js|json)$/.test(filename)) {
            const bytes = readfile(filename);
            file.sha256 = digest(bytes);
            if (filename.endsWith(".wasm")) {
                file.wasm = inspectwasm(bytes);
            } else if (filename.endsWith(".js")) {
                const source = bytes.toString("utf8");
                file.hostreferences = hostpatterns.filter(pattern => source.includes(pattern));
            }
        }
        files.push(file);
    }
}

/*//////////////////////////////////////////////////////////////////////*/

try {
    if (!exists(directory)) {
        throw new Error(`Managed output directory does not exist: ${directory}`);
    }
    scan(directory);
    const wasm = files.filter(file => file.wasm);
    if (!wasm.length) {
        throw new Error("No WASM artifact found; managed publication is incomplete");
    }
    const output = path.join(port, "generated", "managedaudit.json");
    const report = {
        schema: 1, created: new Date().toISOString(), directory,
        scope: "static artifact inventory and Node WASM compilation only",
        bytes: files.reduce((total, file) => total + file.bytes, 0),
        uncompressedframeworkbytes: files.filter(file => file.path.startsWith("wwwroot/_framework/")
            && !/\.(?:gz|br)$/.test(file.path)).reduce((total, file) => total + file.bytes, 0),
        hostreferencecaveat: "Text matches are inspection leads, not proof that a host API executes",
        files
    };
    savejson(output, report);
    console.log(JSON.stringify({output, bytes: report.bytes,
        uncompressedframeworkbytes: report.uncompressedframeworkbytes,
        wasm: wasm.map(file => ({path: file.path, bytes: file.bytes,
            imports: file.wasm.imports.length, exports: file.wasm.exports.length,
            declaredfeatures: file.wasm.declaredfeatures}))}, null, 4));
} catch (error) {
    console.error(error.message);
    process.exitCode = 1;
}
