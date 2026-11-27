# Platform references

Checked 2026-10-31. Recheck platform-dependent requirements before deciding an engine or uploading a package.

| Reference | Use |
| --- | --- |
| [Mini Games technical overview](https://developers.tiktok.com/docs/en/mini-games-technical-overview) | Native runtime, engine routes, package layout, asset/code boundary |
| [HTML runtime migration](https://developers.tiktok.com/docs/en/migrate-from-html-to-native-runtime) | HTML5 retirement; the web build is not a supported direct upload |
| [Canvas](https://developers.tiktok.com/docs/en/mini-games-sdk-canvas) | First canvas is displayed, later canvases are offscreen; documented contexts are 2D and WebGL 1 |
| [Touch](https://developers.tiktok.com/docs/en/mini-games-sdk-touch) | Touch event subscriptions and changed-touch batches |
| [System information](https://developers.tiktok.com/docs/en/mini-games-sdk-system) | Window metrics and pixel ratio |
| [Lifecycle events](https://developers.tiktok.com/docs/en/mini-games-sdk-event) | Show/hide subscriptions |
| [Filesystem](https://developers.tiktok.com/docs/en/mini-games-sdk-file) | Binary `readFile` data without a text encoding |
| [Network request](https://developers.tiktok.com/docs/en/mini-games-sdk-network-request) | Asset downloads; temporary paths and HTTP status |
| [SDK changelog](https://developers.tiktok.com/docs/en/mini-games-base-library-update-log) | `TTWebAssembly` availability; feature presence is not .NET compatibility |
| [Debug your Mini Game](https://developers.tiktok.com/docs/en/debug-your-mini-game) | DevTool, configuration, package prechecks, test users and device preview |
| [Build Mini Games with Unity](https://developers.tiktok.com/docs/en/build-mini-games-with-unity) | Documented Unity version/build path and package constraints |
| [Development troubleshooting](https://developers.tiktok.com/docs/en/mini-games-development-troubleshooting) | Native namespaces, permission failures and launch requirements |
| [Business verification](https://developers.tiktok.com/docs/en/verify-your-business) | Publishing prerequisites |
| [CLI package](https://www.npmjs.com/package/@ttmg/cli/v/0.4.6) | Inspected package metadata/readme; no global installation or authenticated session performed |
| [core-js](https://github.com/zloirock/core-js/blob/master/README.md) | Pure URL and URLSearchParams implementation for the native managed-loader experiment |

Use TikTok's global Mini Games documentation. Douyin exports and APIs are not evidence that the same build works in TikTok. The foundation requires `TTMinis.game` so an unrelated `tt`/`wx` environment cannot accidentally pass its native-host check.

The probe's generated configuration compiles in local DevTool 0.4.6. Its file-loading WASM fixtures and WebGL 2 readback pass on the tested Android client. The absence of a documented WebGL 2 guarantee still leaves other client versions and iOS unverified.

Rechecked remote asset support on 2026-11-01. The technical overview permits remote image/audio/config assets, requires HTTPS and configured request domains for release, and requires executable code to remain packaged. Filesystem `getFileInfo` supports SHA-256 and byte counts. The private Android preview downloads, verifies, copies, and rereads 31 receipt-listed menu assets through these native APIs, using loopback HTTP over USB with the debug domain check disabled.
