import {mkdirSync as makedirectory, writeFileSync as writefile} from "node:fs";
import {createHash as createhash} from "node:crypto";
import path from "node:path";
import {fileURLToPath as fileurltopath} from "node:url";

export const port = path.resolve(path.dirname(fileurltopath(import.meta.url)), "..");
export const repo = path.resolve(port, "..", "..");

/*//////////////////////////////////////////////////////////////////////*/

export function savefile(filename, contents) {
    makedirectory(path.dirname(filename), {recursive: true});
    writefile(filename, contents, {flush: true});
}

export function savejson(filename, value) {
    savefile(filename, `${JSON.stringify(value, null, 4)}\n`);
}

export function digest(contents) {
    return createhash("sha256").update(contents).digest("hex");
}

export function ismain(url) {
    return process.argv[1] && path.resolve(process.argv[1]) === fileurltopath(url);
}
