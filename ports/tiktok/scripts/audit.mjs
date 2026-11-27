import {readFileSync as readfile, readdirSync as readdirectory,
    existsSync as exists} from "node:fs";
import {spawnSync as spawn} from "node:child_process";
import path from "node:path";
import {repo, port, savejson, digest} from "./files.mjs";

const projects = [
    "src/CutTheRopeDX.Core/CutTheRopeDX.Core.csproj",
    "src/CutTheRopeDX.Rendering.Skia/CutTheRopeDX.Rendering.Skia.csproj",
    "src/CutTheRopeDX.Browser/CutTheRopeDX.Browser.csproj"
];
const anchors = [
    "src/CutTheRopeDX.Core/CtrBootstrap.cs",
    "src/CutTheRopeDX.Core/Framework/Platform/PlatformServices.cs",
    "src/CutTheRopeDX.Core/Framework/Platform/IRenderBackend.cs",
    "src/CutTheRopeDX.Core/Framework/Platform/IAssetPlatform.cs",
    "src/CutTheRopeDX.Core/Framework/Platform/IContentStore.cs",
    "src/CutTheRopeDX.Core/Framework/Platform/ViewportLayout.cs",
    "src/CutTheRopeDX.Core/Framework/Core/IPreferenceStore.cs",
    "src/CutTheRopeDX.Core/Framework/Media/IAudioBackend.cs",
    "src/CutTheRopeDX.Core/Framework/Physics/ConstraintSystem.cs",
    "src/CutTheRopeDX.Core/Framework/Physics/ConstraintedPoint.cs",
    "src/CutTheRopeDX.Core/GameMain/Bungee.cs",
    "src/CutTheRopeDX.Browser/Browser/GameLoop.cs",
    "src/CutTheRopeDX.Browser/Browser/InputRouter.cs",
    "src/CutTheRopeDX.Browser/Native/ctrdxhost.cpp"
];
const patterns = [
    ["generated regex", /\[GeneratedRegex\(/],
    ["collection expressions", /(?:=|return)\s*\[/],
    ["modern runtime APIs", /\b(?:CollectionsMarshal|SearchValues|FrozenDictionary|FrozenSet|Int128|UInt128)\b|\bLock\s+\w+\s*=/],
    ["modern parsing APIs", /\b(?:EnumerateLines|EnumerateMatches|EnumerateSplits|GetAlternateLookup)\(/],
    ["unsafe code", /\b(?:unsafe|stackalloc)\b/]
];
const findings = [];

/*//////////////////////////////////////////////////////////////////////*/

function scan(directory) {
    for (const entry of readdirectory(directory, {withFileTypes: true})) {
        if (entry.isSymbolicLink() || ["bin", "obj", "node_modules", ".git"].includes(entry.name)) {
            continue;
        }
        const filename = path.join(directory, entry.name);
        if (entry.isDirectory()) {
            scan(filename);
        } else if (entry.name.endsWith(".cs")) {
            const lines = readfile(filename, "utf8").split(/\r?\n/);
            for (const [index, line] of lines.entries()) {
                if (line.trim().startsWith("//")) {
                    continue;
                }
                for (const [kind, pattern] of patterns) {
                    if (pattern.test(line)) {
                        findings.push({kind, path: path.relative(repo, filename).replaceAll("\\", "/"),
                            line: index + 1, excerpt: line.trim()});
                    }
                }
            }
        }
    }
}

function inventory(relative) {
    const filename = path.join(repo, relative);
    if (!exists(filename)) {
        return {path: relative, missing: true};
    }
    const contents = readfile(filename);
    return {path: relative, bytes: contents.length, sha256: digest(contents)};
}

/*//////////////////////////////////////////////////////////////////////*/

try {
    const head = spawn("git", ["-C", repo, "rev-parse", "HEAD"], {
        encoding: "utf8", timeout: 10000, windowsHide: true
    });
    if (head.status !== 0) {
        throw new Error(head.error?.message || head.stderr || "Cannot identify source revision");
    }
    scan(path.join(repo, "src", "CutTheRopeDX.Core"));
    const report = {
        schema: 1,
        created: new Date().toISOString(),
        revision: head.stdout.trim(),
        scope: "source inspection; no compilation or runtime compatibility claim",
        projects: projects.map(relative => {
            const text = readfile(path.join(repo, relative), "utf8");
            return {...inventory(relative),
                target: text.match(/<TargetFramework>([^<]+)<\/TargetFramework>/)?.[1] || null,
                packages: Array.from(text.matchAll(/<PackageReference Include="([^"]+)"/g), match => match[1]),
                references: Array.from(text.matchAll(/<ProjectReference Include="([^"]+)"/g), match => match[1])};
        }),
        anchors: anchors.map(inventory),
        findings,
        unresolved: [
            "Boot .NET 10 and its Emscripten imports in TikTok native runtime",
            "WebGL 2 requested by browser host; TikTok documents WebGL 1",
            "Measure actual runtime and content package sizes",
            "Compile a Unity-compatible core before choosing the Unity fallback",
            "Validate DevTool project schema and run on a physical TikTok client"
        ]
    };
    const output = path.join(port, "generated", "sourceaudit.json");
    savejson(output, report);
    console.log(JSON.stringify({output, revision: report.revision,
        findings: findings.length,
        missing: report.anchors.filter(anchor => anchor.missing)}, null, 4));
} catch (error) {
    console.error(error.message);
    process.exitCode = 1;
}
