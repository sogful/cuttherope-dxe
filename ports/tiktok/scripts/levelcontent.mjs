import {readFileSync as readfile, mkdtempSync as maketemporary, mkdirSync as makedirectory} from "node:fs";
import {spawnSync as spawn} from "node:child_process";
import path from "node:path";
import {port, savefile, savejson, digest} from "./files.mjs";

const root = path.resolve(port, "..", "..", "content");
const manifestpath = path.join(port, "generated", "levelresources.json");
const manifest = JSON.parse(readfile(manifestpath, "utf8"));
const directory = maketemporary(path.join(port, "generated", "levelcontent"));
const files = [];
const encoder = "ffmpeg";
const argumentslist = process.argv.slice(2);
let reuse = false;
let fastimages = false;
let music = "192k";
for (let index = 0; index < argumentslist.length; index++) {
    if (argumentslist[index] === "--reuse" && !reuse) {
        reuse = true;
    } else if (argumentslist[index] === "--fastimages" && !fastimages) {
        fastimages = true;
    } else if (argumentslist[index] === "--music" && ["160k", "192k"].includes(argumentslist[index + 1])) {
        music = argumentslist[++index];
    } else {
        throw new Error("Usage: node scripts/levelcontent.mjs [--reuse] [--fastimages] [--music 160k|192k]");
    }
}
let previous;
if (reuse) {
    const pointer = JSON.parse(readfile(path.join(port, "generated", "levelcontent.json"), "utf8"));
    previous = JSON.parse(readfile(pointer.receipt, "utf8"));
    if (previous.schema !== 1 || !Array.isArray(previous.files)) {
        throw new Error("Unsupported reusable content receipt");
    }
}
if (manifest.language !== "en" || manifest.map.path !== "maps/1_1.xml" || !manifest.assets.length) {
    throw new Error("Expected the source-scanned English first-level manifest");
}

/*//////////////////////////////////////////////////////////////////////*/

function command(values, binary = false) {
    const result = spawn(encoder, ["-hide_banner", "-loglevel", "error", ...values], {
        windowsHide: true, timeout: 180000, maxBuffer: 128000000
    });
    if (result.status !== 0) {
        throw new Error(String(result.stderr || result.error));
    }
    return binary ? result.stdout : String(result.stdout).trim();
}

function pixelhash(filename) {
    const pixels = command(["-i", filename, "-frames:v", "1", "-f", "rawvideo",
        "-pix_fmt", "rgba", "-"], true);
    for (let offset = 0; offset < pixels.length; offset += 4) {
        if (pixels[offset + 3] === 0) {
            pixels[offset] = 0;
            pixels[offset + 1] = 0;
            pixels[offset + 2] = 0;
        }
    }
    return digest(pixels);
}

/*//////////////////////////////////////////////////////////////////////*/

for (const asset of manifest.assets) {
    const source = path.resolve(root, asset.path);
    if (!source.startsWith(root + path.sep)) {
        throw new Error(`Asset escapes content root: ${asset.path}`);
    }
    const original = readfile(source);
    if (original.length !== asset.bytes || digest(original) !== asset.sha256) {
        throw new Error(`Source asset receipt mismatch: ${asset.path}`);
    }
    const expected = asset.path.endsWith(".png")
        ? "lossless webp; rgba equal after zeroing hidden rgb at alpha zero"
        : asset.path.endsWith(".flac")
            ? `aac ${music} mp4 faststart from original lossless music; listening verification pending` : "original";
    const cached = previous && previous.files.find(file => file.source === asset.path
        && file.sourcehash === asset.sha256 && file.encoding === expected);
    if (cached) {
        if (!/^[a-z0-9_/.-]+$/i.test(cached.path)
            || cached.path.split("/").some(part => !part || part === "." || part === "..")) {
            throw new Error("Unexpected reusable content path");
        }
        const encoded = readfile(path.join(previous.directory, cached.path));
        if (encoded.length !== cached.bytes || digest(encoded) !== cached.sha256) {
            throw new Error(`Reusable content receipt mismatch: ${cached.path}`);
        }
        savefile(path.join(directory, cached.path), encoded);
        files.push(cached);
        continue;
    }
    let name = asset.path;
    let bytes = original;
    let encoding = "original";
    let pixels;
    if (name.endsWith(".png")) {
        name = name.slice(0, -4) + ".webp";
        bytes = command(["-i", source, "-frames:v", "1", "-c:v", "libwebp",
            "-lossless", "1", "-quality", fastimages ? "50" : "100", "-compression_level", fastimages ? "3" : "6", "-f", "webp", "-"], true);
        savefile(path.join(directory, name), bytes);
        pixels = pixelhash(source);
        if (pixels !== pixelhash(path.join(directory, name))) {
            throw new Error(`Lossless image verification failed: ${asset.path}`);
        }
        encoding = "lossless webp; rgba equal after zeroing hidden rgb at alpha zero";
    } else if (name.endsWith(".flac")) {
        name = name.slice(0, -5) + ".m4a";
        const target = path.join(directory, name);
        makedirectory(path.dirname(target), {recursive: true});
        command(["-i", source, "-vn", "-c:a", "aac", "-b:a", music,
            "-f", "mp4", "-movflags", "+faststart", target]);
        bytes = readfile(target);
        encoding = `aac ${music} mp4 faststart from original lossless music; listening verification pending`;
    }
    savefile(path.join(directory, name), bytes);
    files.push({path: name, bytes: bytes.length, sha256: digest(bytes),
        source: asset.path, sourcehash: asset.sha256, encoding, pixels});
    console.log(JSON.stringify({path: name, bytes: bytes.length}));
}
const resources = Buffer.from(JSON.stringify({selected: (manifest.bootstrap || manifest.selected)
    .filter(name => !manifest.categories.music.includes(name))}));
savefile(path.join(directory, "levelresources.json"), resources);
files.push({path: "levelresources.json", bytes: resources.length, sha256: digest(resources), encoding: "source resource names"});
const receipt = path.join(port, "generated", "reports", `${path.basename(directory)}.json`);
const bytes = files.reduce((sum, file) => sum + file.bytes, 0);
savejson(receipt, {schema: 1, directory, created: new Date().toISOString(),
    source: manifestpath, sourcehash: digest(readfile(manifestpath)), bytes, files});
savejson(path.join(port, "generated", "levelcontent.json"), {directory, receipt, bytes});
console.log(JSON.stringify({directory, receipt, bytes}));
