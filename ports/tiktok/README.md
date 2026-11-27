# Cut the Rope DX for TikTok Mini Games

Experimental native port. Original gameplay, menus, saved progress, tutorial layout, advancement from 1-1 to 1-2, and skin selection run on the tested Android TikTok client. Background/resume retains interaction, and the user confirms audible music and sounds. The content set includes the first box and skin dependencies. Broader fidelity checks remain pending.

The current host source caps tall screens to a centered 9:16 game area and uses a fixed mobile camera window so wider maps scroll without shrinking the candy. Touch input accounts for the bars. Native validation of this camera update is pending.

- [Port plan and source mapping](docs/plan.md)
- [Tracked task and acceptance checks](docs/task.md)
- [Platform references](docs/sources.md)

The content inventory accepts `--menu`, `--box`, and `--skins` after its three positional arguments. These include original menu packs and music, all maps and scanner dependencies in the first box, skin-catalog animations and atlases, shared preview effects, and the trace-selection atlas. Build expanded content with `node scripts/nativebuild.mjs --clientkey YOURCLIENTKEY --level --assetsurl https://YOURASSETHOST/PATH`. Images and audio then load into a device cache verified by byte count and SHA-256 before the managed game starts. `--localcontent RECEIPT` optionally retains a previous verified content set inside the package. `levelcontent.mjs --fastimages` reduces lossless compression effort for newly encoded assets while retaining decoded pixel checks.

For a USB-only developer preview, use `--assetsurl http://127.0.0.1:3214 --previewassets`, run `node scripts/serveassets.mjs`, and use `adb reverse tcp:3214 tcp:3214`. Enable DevTool's **Disable domain check** for this local preview. The server binds only to loopback and serves receipt-listed assets. Release assets require HTTPS and configured request domains. All executable code stays packaged.

## Local checks

Node.js 22 or newer is sufficient for the native probe. Its build, audit, and tests do not need an npm installation.

```powershell
Set-Location "C:\Users\Admin\Documents\GitHub\cuttherope-dxe\ports\tiktok"
npm test
npm run audit
npm run build
```

The build prints a new package directory and its SHA-256 receipt. Outputs stay in ignored `generated/` folders. Each build gets a new directory, preserving previous artifacts. Files and receipts are flushed on write.

The source audit records the checkout revision, project dependencies, source hashes, and candidates for Unity compatibility work. Its pattern matches are inspection leads, not compiler diagnostics.

## Native runtime probe

Build with your TikTok Mini Game Client Key when available:

```powershell
node scripts\build.mjs --clientkey YOURCLIENTKEY
```

Without a key, the package is explicitly unconfigured. The Client Key is an app identifier, not the Client Secret. Secrets do not belong in the package.

Use the printed package directory with TikTok's DevTool. The inspected CLI package version was `@ttmg/cli@0.4.6`; it is not installed by this project. After installing the CLI and configuring developer access:

```powershell
Set-Location "PATHPRINTEDBYBUILD"
ttmg login
ttmg dev
```

The generated configuration and package compile successfully in CLI 0.4.6's local DevTool. A local compilation and a mock boot do not establish that the TikTok client executes it. Use the native mode; do not pass `--h5`. In the browser IDE, select **Client preview** before scanning to execute code on the phone. **Remote debug** runs game logic in the PC browser and is separate coverage.

The probe checks Canvas 2D, graphics clear/readback on separate WebGL 1 and WebGL 2 canvases, temporary storage, and integer-add, SIMD, and exception-handling WASM fixtures through `TTWebAssembly`. The feature fixture sources are in `experiments/features/`; their compiled bytes ship with the builder. Touch and lifecycle entries remain waiting until events arrive. Audio reports API presence only. Console records use `ctrdx-tiktok-report`; retain those with device model, OS, TikTok version, and SDK version for the runtime decision.

The constructor check separately exercises `Module` and `Instance` with in-memory WASM bytes and inventories related APIs in both namespaces. File-based fixture success does not establish that these constructors work.

Scan with TikTok's own QR scanner. An external browser can land on a 404 without entering the client runtime. If the native container waits for its debug server, use DevTool's network diagnostics and fill the IP, HTTP port, and WS port displayed on the phone. This manual connection was needed for the first Android probe run.

Each WASM result proves only that its tiny fixture executes. The separate SIMD and exception fixtures check those specific instructions. They do not prove .NET, Skia, threading, or full game compatibility. No game assets or account login are included, and this diagnostic package is not ready for platform submission.

## Managed boot experiment

`experiments/dotnet/` contains a minimal .NET 10 single-threaded AOT project with a managed `add` export and a startup log. It deliberately has no Skia or gameplay dependency. It still requires adaptation of the generated .NET loader for TikTok.

With the repository's required SDK and WebAssembly workload installed:

```powershell
dotnet workload install wasm-tools
dotnet publish experiments\dotnet\dotnetprobe.csproj -c Release -o generated\dotnet
```

This produces experiment output, not a TikTok package. Keep all generated executable code local to the final package or its subpackages.

After publication, inspect the emitted artifacts and verify managed startup in Node:

```powershell
npm run managedaudit
npm run managedcheck
```

The audit records hashes, WASM imports/exports, declared features when present, and host API text references for inspection. The managed check boots the published runtime, calls the C# export, and runs the managed entry point. These checks do not validate the TikTok host.

The isolated loader bundle needs the pinned development dependencies:

```powershell
npm ci
npm run managedbundle
npm run managedvmcheck
node scripts\managedvmcheck.mjs --sdkglobals
node scripts\nativebuild.mjs --clientkey YOURCLIENTKEY
```

The bundle statically includes the generated loader, native glue, and runtime glue, and copies the WASM resources into a new directory with a hash receipt. The bridge uses .NET's configuration and resource callbacks. It does not modify the generated runtime sources. Missing `URL` and `URLSearchParams` implementations are supplied by the pinned `core-js-pure` package, with its license included in the output. The URL check failed in the first actual Android managed run; the targeted implementation gets past that check.

The bundled runtime explicitly binds WASM and timers to the inspected `globalThis` APIs, so TikTok's module sandbox cannot substitute a different namespace. The controlled VM also tests conflicting lexical bindings. On the tested phone, the standard WASM constructors pass; the `TTWebAssembly` constructor path fails even though its file-based fixtures work.

The VM check verifies those hashes and executes the C# probe with `window`, `document`, `process`, `fetch`, `require`, and `importScripts` absent. The additional `--sdkglobals` check supplies an empty `window` object while retaining those other absences, to exercise .NET's browser detection without a DOM. A supplied byte reader replaces host resource loading. Both checks pass with Node's WASM engine; they do not validate TikTok's WASM engine or filesystem.

`nativebuild` verifies the bundle receipt and emits a separate TikTok package. It keeps the bridge in the main package and places WASM resources in the regular `managed` subpackage. Startup checks buffered WASM constructors, loads the subpackage, and reads allowlisted files through `TTMinis.game.getFileSystemManager()`. Reads enforce exact byte lengths and bounded callbacks. Start DevTool in the directory it prints, using Client preview. The diagnostic displays managed startup stages and errors.

Managed startup passes on the tested Android client: the exported C# call returns 42 and the managed entry point exits with code 0. This needs a second host adaptation besides URL support. The client passes ordinary timer callbacks but fails the async-callback check; the adapter tests both and supplies a frame clock when necessary. The successful package is 7,272,820 bytes with a 691,196-byte main package. Skia and gameplay remain separate gates, tracked in `docs/task.md`.

## Skia surface experiment

With the original content tree available locally:

```powershell
dotnet publish experiments\graphics\graphicsprobe.csproj -c Release -o generated\graphics
node scripts\managedbundle.mjs --graphics
node scripts\nativebuild.mjs --clientkey YOURCLIENTKEY --graphics
```

This profile links the existing browser `SkiaSurface` and embeds the original candy atlas, metadata, and GoodDog font. Its native bridge registers the TikTok canvas with Emscripten's GL layer. It draws transformed sprites, clipping, alpha overlap, a path and text, then checks an opaque framebuffer pixel. It does not run the gameplay renderer or physics yet.

The first compiled graphics package is 13,601,648 bytes overall, with an 812,996-byte main package and an 11,276,193-byte native WASM module. Android Client preview renders the source sprite and font, transformed candy, diagnostic path and clipped alpha overlap. Native vConsole reports final graphics status pass, managed result 42, exit code 0, framebuffer pixel [226,70,63,255] and GL error 0. Full gameplay rendering remains a separate check.

## First-level experiment

```powershell
dotnet run --project tools\content\content.csproj -c Release -- CONTENTROOT 1_1.xml generated\levelresources.json
node scripts\levelcontent.mjs --music 160k
dotnet publish experiments\level\level.csproj -c Release -o generated\level
node scripts\managedbundle.mjs --level
node scripts\nativebuild.mjs --clientkey YOURCLIENTKEY --level
```

The content tool executes the source scanner and controller resource packs, expands source music packs, resolves the English font through source configuration, and hashes the raw files. It currently targets original box zero, including its cover, shared UI and unconditional scene initialization resources. Skin sound overrides pass through the original sound resolver to include their themed files. The encoder requires FFmpeg and verifies lossless WebP pixels, with hidden RGB at alpha zero normalized. It retains original WAV effects and encodes original lossless music as AAC; the current first-level profile uses 160 kbps. The user confirms audible music and sounds on Android. The expanded first-box and skin profile contains 71,585,231 encoded asset bytes. For subsequent builds, `--reuse` validates cached source and encoded hashes before reusing unchanged files.

The first-level host references the original Core and Skia renderer projects and links the browser asset loader and Skia surface. Its assembly has scoped friend access. It enters the original first-level GameController without custom-level mode, retaining source simulation calls and preference blobs. Android Client preview verifies gameplay, menu transitions, skin selection, native audio playback events, restored progress and interaction after a controlled Home/Recents resume. A centered 9:16 gameplay area preserves touch alignment. The 960-unit camera window retains scrolling across wider maps. Native checks cover the opening pan, candy tracking, three-star completion and failure with automatic retry. Hint bulbs and text fit together inside the scrolling viewport, with spacing verified on Android. Broader fidelity and device checks remain pending. See `docs/task.md`. WASM resources are gzip-compressed inside the package and expanded locally with the pinned, licensed fflate implementation.
