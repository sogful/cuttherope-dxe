import http from "node:http";
import {readFileSync as readfile, createReadStream as stream} from "node:fs";
import path from "node:path";
import {port, digest} from "./files.mjs";

const pointer = JSON.parse(readfile(path.join(port, "generated", "levelnativepackage.json"), "utf8"));
const receipt = JSON.parse(readfile(pointer.receipt, "utf8"));
const content = JSON.parse(readfile(receipt.content, "utf8"));
const files = new Map();
for (const [name, asset] of Object.entries(receipt.remote || {})) {
    const url = new URL(asset.url);
    if (url.origin !== "http://127.0.0.1:3214" || url.search || url.hash
        || !receipt.previewassets || name.includes("\\")
        || name.split("/").some(part => !part || part === "." || part === "..")) {
        throw new Error("Expected an explicit loopback asset-preview package");
    }
    const filename = path.join(content.directory, name);
    const bytes = readfile(filename);
    if (bytes.length !== asset.bytes || digest(bytes) !== asset.sha256) {
        throw new Error(`Asset server receipt mismatch: ${name}`);
    }
    files.set(url.pathname, {filename, bytes: bytes.length, sha256: asset.sha256});
}
if (!files.size) throw new Error("Package has no preview assets");

/*//////////////////////////////////////////////////////////////////////*/

const server = http.createServer((request, response) => {
    const file = files.get(request.url);
    if (request.method !== "GET" || !file) {
        response.writeHead(404).end();
        return;
    }
    response.writeHead(200, {"Content-Type": "application/octet-stream", "Content-Length": file.bytes,
        "Cache-Control": "public, max-age=31536000, immutable", ETag: `"${file.sha256}"`});
    const source = stream(file.filename);
    source.on("error", error => response.destroy(error));
    source.pipe(response);
    console.log(JSON.stringify({asset: request.url, bytes: file.bytes}));
});
server.listen(3214, "127.0.0.1", () => console.log(JSON.stringify({origin: "http://127.0.0.1:3214", files: files.size})));
const timeout = setTimeout(() => server.close(), 3600000);
timeout.unref();
for (const signal of ["SIGINT", "SIGTERM"]) {
    process.on(signal, () => {clearTimeout(timeout); server.close();});
}
