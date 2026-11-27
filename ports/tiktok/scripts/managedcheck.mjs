import {existsSync as exists} from "node:fs";
import path from "node:path";
import {pathToFileURL as pathtofileurl} from "node:url";
import {port, savejson} from "./files.mjs";

const directory = path.join(port, "generated", "dotnet", "wwwroot", "_framework");
const loader = path.join(directory, "dotnet.js");

/*//////////////////////////////////////////////////////////////////////*/

if (!exists(loader)) {
    throw new Error("Publish the managed experiment before running its Node check");
}
const {dotnet} = await import(pathtofileurl(loader).href);
const runtime = await dotnet.withDiagnosticTracing(false).create();
const config = runtime.getConfig();
const exports = await runtime.getAssemblyExports(config.mainAssemblyName);
const result = exports.probe.add(20, 22);
if (result !== 42) {
    throw new Error(`Managed export returned ${result} instead of 42`);
}
const exitcode = await runtime.runMain(config.mainAssemblyName, []);
const report = {
    schema: 1,
    created: new Date().toISOString(),
    environment: "Node",
    assembly: config.mainAssemblyName,
    result,
    exitcode,
    tiktok: "not tested"
};
savejson(path.join(port, "generated", "managedcheck.json"), report);
console.log(JSON.stringify(report, null, 4));
runtime.exit(exitcode);
