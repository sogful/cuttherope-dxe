# Port plan

Source inspected: `a5186b2ab7a26c558e46da9c03edb49c4e16b038`, 2026-10-31. Paths below are relative to the repository root. Run `npm run audit` after source changes.

## Runtime decision

Use the direct single-threaded .NET AOT and Skia host. It runs the original level and menus in Android TikTok Client preview, records three-star wins, and restores source progress across fresh game instances. Tutorial wrapping, audible audio, themed skin sounds and interaction after background/resume are verified. The first-level layout and three-star path have been compared against the original Browser host at the tested portrait viewport, with rasterization differences recorded in the task. Keep gameplay in `src/CutTheRopeDX.Core` and TikTok services beside this port. Remaining work includes failure/retry capture, other device ratios, wider content coverage and other devices.

Do not select Unity just because both projects use C#. The documented TikTok Unity route currently uses Unity 2021 or 2022. The DX core targets .NET 10, uses collection expressions and `System.Threading.Lock`, and has internal host-facing interfaces. A Unity route needs a compiler/API compatibility pass, a renderer, and platform adapters before reuse can be measured. [Unity requirements](https://developers.tiktok.com/docs/en/build-mini-games-with-unity)

| Route | Benefit | Evidence needed before commitment |
| --- | --- | --- |
| Direct .NET AOT and Skia | Preserve core and potentially the renderer | Managed boot, JS interop, usable graphics, supported WASM features, acceptable package size |
| Direct .NET AOT and a new renderer | Preserve the core if Skia is the blocker | Managed boot plus a complete `IRenderBackend`/asset implementation |
| Unity host and compatible C# core | Use TikTok's documented engine integration | Successful core compilation, renderer parity, IL2CPP build, device boot |
| TypeScript gameplay port | Avoid the managed runtime dependency | A larger source translation and explicit physics fidelity checks |

The native diagnostic has Android Client preview evidence: Canvas, storage, WebGL 1/2 readback, buffered WASM constructors, integer-add WASM, SIMD, and legacy exception fixtures pass on TikTok 47.6.3 / SDK 0.47.0. Managed startup passes after loading a regular subpackage and applying the adaptations below. The original Core and full SkiaRenderBackend now execute gameplay on the client. See the tracked task for acceptance evidence and remaining gaps.

The first managed experiment now publishes with SDK 10.0.302 / wasm-tools 10.0.10 and returns 42 from both its managed entry and JS export in Node. Its native WASM is 5,502,208 bytes and contains SIMD and exception handling. This narrows the direct route to a subpackage plus native loader adaptation and explicit client feature checks. It does not resolve TikTok compatibility.

The loader adaptation has a bounded first result: static bundling and .NET's module/resource callbacks boot the same probe in a controlled VM without DOM, process, fetch, require, or a dynamic module loader. A CommonJS export container exposes the bridge to the check. No generated source patches are needed for that check. The VM still supplies Node's full WASM implementation. Inspection shows the default loader compiles the native module from bytes, and the runtime contains in-memory WASM trampoline generation. Verify the relevant compilation, memory, table, and exception APIs on the client before treating file-based `TTWebAssembly.instantiate` success as enough for .NET.

The native package now includes bounded SDK filesystem reads and regular-subpackage loading. Its first Android managed run exposed a missing URL API. A targeted, licensed `core-js-pure` implementation supplies it. The client also fails the async timer-callback check while ordinary callbacks work; a tested animation-frame clock supplies the missing scheduling behavior. With those adaptations, the actual client compiles and instantiates the full native module, initializes .NET, calls the exported C# add function returning 42, and runs the managed entry point with exit code 0. The successful package is 7,272,820 bytes overall and 691,196 bytes in the main package. These adaptations remain isolated from gameplay and the renderer.

`experiments/graphics` links the existing browser `SkiaSurface` source and `ISkiaSurface` interface. It replaces DOM canvas acquisition with a TikTok canvas and registers its WebGL 2 context through Emscripten's existing GL layer. The experiment embeds an original candy atlas, metadata, and font, and checks an opaque framebuffer pixel after drawing. Compilation, Android drawing and framebuffer readback have passed. Full original Core and Skia gameplay also runs on Android. First-level image comparison against the original Browser host is recorded in the task; other device coverage remains pending.

## Source mapping

| Concern | Existing source | TikTok work |
| --- | --- | --- |
| Startup | `src/CutTheRopeDX.Core/CtrBootstrap.cs`; `src/CutTheRopeDX.Browser/Program.cs` | Install all required services before bootstrap; preload synchronous content dependencies |
| Service registration | `src/CutTheRopeDX.Core/Framework/Platform/PlatformServices.cs` | Dedicated TikTok host with optional desktop services absent |
| Drawing | `src/CutTheRopeDX.Core/Framework/Platform/IRenderBackend.cs`; `src/CutTheRopeDX.Rendering.Skia/SkiaRenderBackend.cs` | Reuse Skia only after surface/context proof; otherwise implement all drawing state, clipping, blending, text, and texture operations |
| Graphics context | `src/CutTheRopeDX.Browser/Native/ctrdxhost.cpp`; `src/CutTheRopeDX.Browser/Browser/SkiaSurface.cs` | Replace DOM canvas lookup and Emscripten context binding; browser host currently requests WebGL 2 |
| Textures and fonts | `src/CutTheRopeDX.Core/Framework/Platform/IAssetPlatform.cs`; `src/CutTheRopeDX.Browser/Browser/BrowserAssetPlatform.cs` | Package-local image/font access, decoding/upload lifecycle, tint regions, and disposal |
| Content bytes | `src/CutTheRopeDX.Core/Framework/Platform/IContentStore.cs`; `src/CutTheRopeDX.Browser/Browser/BrowserContentStore.cs` | Preloaded byte cache or supported synchronous file reads; remote asset loading before core requests it |
| Preferences | `src/CutTheRopeDX.Core/Framework/Core/IPreferenceStore.cs`; `src/CutTheRopeDX.Browser/Browser/LocalStoragePreferenceStore.cs` | Synchronous SDK storage preserving blobs and per-box slot enumeration; distinguish missing values from failures |
| Sound and music | `src/CutTheRopeDX.Core/Framework/Media/IAudioBackend.cs`; `src/CutTheRopeDX.Browser/Browser/WebAudioBackend.cs` | Sound instances, looping music, volume/state, pause/resume, supported codecs, cleanup |
| Input | `src/CutTheRopeDX.Browser/Browser/InputRouter.cs`; `src/CutTheRopeDX.Core/Framework/Core/TouchLocation.cs` | Stable touch identifiers and cancellation; send surface pixels to core, avoiding a second logical-space conversion |
| Layout | `src/CutTheRopeDX.Core/Framework/Platform/ViewportLayout.cs`; `ScreenPresentation.cs` in the same folder | Preserve 2560 x 1440 design space and existing responsive layout; measure backing size, DPR, safe area, orientation changes |
| Mobile camera | `src/CutTheRopeDX.Core/GameMain/GameplayCamera.cs`; `IHostApp.gameplaywidth` | TikTok requests a 960-unit camera window and a centered game area no taller than 9:16; keep original tracking and physics, translate touches around the bars |
| Time and lifecycle | `src/CutTheRopeDX.Browser/Browser/GameLoop.cs`; `src/CutTheRopeDX.Core/Commons/CtrRenderer.cs` | Retain 1/60 fixed steps and at most five catch-up steps; pause on hide, release contacts, save, and reset elapsed time on show |
| Physics and rope cuts | `src/CutTheRopeDX.Core/Framework/Physics/`; `src/CutTheRopeDX.Core/GameMain/Bungee.cs`; `GameScene.Input.cs` in the same folder | Reuse source behavior and timestep; do not substitute engine physics by default |
| Host actions | `src/CutTheRopeDX.Core/Framework/Platform/IHostApp.cs`; browser host implementation | No browser tabs, updater, Discord presence, editor transport, or file watcher assumptions; use supported navigation/exit capabilities only |
| Movies | `src/CutTheRopeDX.Core/Framework/Media/IVideoPlayer.cs` | Explicitly scope intro playback after the first gameplay milestone; preserve progression behavior when omitted in an experiment |

The interfaces are internal. The first-level experiment adds the ctrdxtiktok friend assembly to the Core and Rendering.Skia projects so it can reuse their platform interfaces and implementations.

## Gated milestones

1. **Native host evidence.** Run this port's probe through DevTool on Android and iOS. Record the actual API results, graphics readback, input positions, lifecycle transitions, and app versions. A browser remote-debug session is separate evidence from phone execution.
2. **Managed startup.** Publish `experiments/dotnet/`, inventory its imports and feature requirements, replace the loader's unsupported host operations, and package all executable dependencies. Obtain `ctrdx-dotnet-probe: 42` in the TikTok client and call the managed export through .NET's JS interop. A tiny native WASM fixture does not satisfy this gate.
3. **Renderer proof.** Draw a real sprite with alpha, rotated/scaled quads, rope geometry, clipping, and text. Compare to DX. Resolve WebGL 1 versus WebGL 2 explicitly; context creation alone is insufficient.
4. **One original level.** Use the source level loader and the existing fixed-step loop. Verify rope cutting, candy trajectories, star collection, feeding, failure, restart, and completion. Check drag coordinates at screen edges and multiple device ratios.
5. **Persistence and lifecycle.** Test local progress across quit/relaunch, hide during a cut, interrupted audio, and resize/orientation. Record pending writes and failure handling. Require no catch-up simulation after a hidden interval.
6. **Content and release integration.** Expand boxes by mechanic, choose content delivery, integrate required platform capabilities, validate package budgets and startup time, then perform platform preview/review preparation. Check current portal requirements before adding monetization or engagement behavior.

## Packaging boundaries

The native package has a `game.js` entry and configuration files. It does not load the PWA shell, service worker, editor iframe/preview bridge, or arbitrary remote JavaScript. Permitted remote assets require configured HTTPS domains. [Runtime and asset model](https://developers.tiktok.com/docs/en/mini-games-technical-overview)

The initial non-Unity budgets are 4 MB for the main package and 30 MB overall, checked conservatively in decimal bytes by the probe builder. Unity's documented total is 60 MB. Larger content needs a measured subpackage/remote-asset plan; already compressed images/audio are not expected to shrink enough by ZIP alone. Recheck DevTool's calculations before upload. [Package checks](https://developers.tiktok.com/docs/en/debug-your-mini-game), [Unity package requirements](https://developers.tiktok.com/docs/en/build-mini-games-with-unity)

Keep diagnostics separate from gameplay and preserve source asset coordinates. Do not reduce dimensions, frame rate, physics precision, or level content to conceal a runtime problem.
