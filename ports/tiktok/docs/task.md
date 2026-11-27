# Tracked task: TikTok Mini Games port

Status: active. Native Android gameplay, menus, three-star wins, restored progress, tutorial wrapping, advancement from 1-1 to 1-2, skin selection, audible audio and interaction after background/resume are verified. The 9:16 viewport, translated input, camera scrolling, hint bulb alignment and native failure/retry run on Android. Broader fidelity and device checks remain pending.

Goal: run the original DX gameplay through a maintainable TikTok native host, starting with one original playable level and retaining source physics and level data.

Workspace: `ports/tiktok`.

## Foundation

- [x] Map core services and browser-specific dependencies.
- [x] Add a standalone native runtime probe and isolated package builder.
- [x] Add a source audit with revision and source hashes.
- [x] Verify packaged entry, WASM fixture, input/lifecycle cleanup, and storage isolation in controlled Node tests.
- [x] Add a single-threaded managed boot experiment source project.
- [x] Compile the managed boot experiment with SDK 10.0.302 and wasm-tools 10.0.10.
- [x] Run managed startup and the C# export in Node, returning 42 with exit code 0.
- [x] Bundle the generated loader and run the C# probe in a controlled VM without DOM, process, fetch, require, or a dynamic module loader.
- [x] Pass the TikTok CLI's static configuration, entry, and package-size checks for the native probe.
- [x] Create the user-approved developer organization and Mini Game app; build with its Client Key.
- [x] Start the configured DevTool server and compile the native probe successfully.
- [x] Validate the probe's configuration and compilation in local TikTok DevTool.
- [x] Link a TikTok account with debugging and testing permission.
- [x] Run the native probe in Android TikTok Client preview and capture its screen results.
- [x] Verify buffered WASM constructors in Android Client preview.
- [x] Implement bounded native binary reads and regular managed-subpackage packaging.
- [x] Load the managed subpackage and reach .NET initialization in Android Client preview.
- [x] Complete managed startup and the exported C# call in Android Client preview.
- [ ] Capture structured Android reports and complete coordinate/lifecycle checks.
- [ ] Capture probe results on iOS.

## Managed runtime milestone

1. Obtain the TikTok Mini Game Client Key and developer/test-account access. Build the probe with that identifier. Keep Client Secrets outside this port and its artifacts.
2. Run `ttmg dev` in the printed package directory and resolve configuration errors using the installed CLI's diagnostics. Retain exact errors instead of treating a missing account or failed request as absence of runtime support.
3. Execute the probe in the TikTok app, including touch/drag, hide/show, and graphics checks. Preserve the console report and device/app/SDK versions.
4. Use .NET SDK 10.0.302 and the WebAssembly workload. A portable toolchain is installed for this investigation; its local paths are recorded in repository `.claude/tiktok/toolchain.json`.
5. Publish the isolated managed experiment, inventory the loader's imports, and make the smallest supported native host adaptation. Keep the core and Skia out until managed startup is demonstrated.
6. Record a route decision in `docs/plan.md`: direct managed host, managed host with another renderer, Unity compatibility work, or source translation. A failure report must identify a concrete incompatibility or remaining prerequisite.

Acceptance: managed startup and the exported add function execute inside an actual TikTok client, with package size and exact runtime/tool versions recorded. No DOM emulation or browser-only preview counts as this result.

Passed on the tested Android device. iOS remains untested.

## Renderer proof

- [x] Add an isolated single-threaded Skia experiment linked to the existing browser `SkiaSurface` source.
- [x] Include an original candy sprite, atlas metadata, and font through the experiment's resource manifest.
- [x] Compile the Skia experiment and inventory its package size.
- [x] Draw the sprite, transformed image, clipped alpha overlap, diagnostic path, and text in Android Client preview.
- [x] Verify an opaque framebuffer pixel in Android Client preview.
- [x] Exercise the full SkiaRenderBackend and source rope geometry in native Android gameplay.
- [x] Complete image comparison against DX for original 1-1 at the tested portrait viewport.

## Current milestone: one playable original level

- [x] Install core platform services and a working renderer.
- [x] Run the source level scanner, expand source music packs, and hash the original first-level assets.
- [x] Build a measured content package with verified lossless image encoding.
- [x] Load the original level and its real assets in Android Client preview.
- [x] Reuse original physics and drive the source update through a 60 Hz host step with bounded catch-up.
- [ ] Verify success, failure, stars, restart, input at multiple DPRs, audio, saved progress, and hide/show.
- [x] Compare first-level rope cutting, three-star completion and visuals against the existing DX host.
- [x] Record native three-star wins, source save writes, and restored progress in a fresh game instance.
- [x] Include dependencies for the exercised original menus and verify leaving and returning to gameplay.
- [x] Correct and verify tutorial prompt clipping in the tall phone viewport.
- [x] Include all 25 first-box maps and scanner dependencies; verify Next loads the distinct 1-2 map.
- [x] Verify candy, rope, animated Om Nom, and trace selection grids on Android.
- [x] Restore the selected candy and Om Nom skin in a fresh native game instance.
- [x] Record a controlled background/resume cycle and verify interaction afterward.
- [x] Confirm audible music and sounds, and native themed skin sound playback without errors.
- [x] Verify the requested 9:16 height cap, centered bars, translated input and mobile camera scrolling on Android.
- [x] Verify native candy loss and automatic retry on 1-2.
- [x] Align the hint bulb and text in the scrolling camera window and verify on Android.

Progress evidence belongs in ignored `generated/` or repository `.claude/tiktok/` reports. Update task checkboxes only for the validation surface actually exercised. Keep review drafts current after each coherent edit batch.
