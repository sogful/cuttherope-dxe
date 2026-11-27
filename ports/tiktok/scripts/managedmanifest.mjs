export function readmanifest(source) {
    const opening = "/*json-start*/";
    const closing = "/*json-end*/";
    const start = source.indexOf(opening);
    const end = source.indexOf(closing, start + opening.length);
    if (start < 0 || end < start || source.indexOf(opening, start + opening.length) >= 0
        || source.indexOf(closing, end + closing.length) >= 0) {
        throw new Error("Expected exactly one embedded managed boot manifest");
    }
    const boot = JSON.parse(source.slice(start + opening.length, end));
    const files = Object.values(boot.resources || {}).filter(Array.isArray).flat();
    const names = new Set();
    for (const file of files) {
        if (!/^[a-z0-9.]+\.(?:js|wasm)$/i.test(file.name) || names.has(file.name)
            || (file.name.endsWith(".wasm") && !/^sha256-[a-z0-9+/]{43}=$/i.test(file.hash))) {
            throw new Error("Invalid or duplicate managed boot resource");
        }
        names.add(file.name);
    }
    for (const group of ["jsModuleNative", "jsModuleRuntime", "wasmNative"]) {
        if (!Array.isArray(boot.resources[group]) || boot.resources[group].length !== 1) {
            throw new Error(`Expected one managed boot resource: ${group}`);
        }
    }
    return {boot, files};
}
