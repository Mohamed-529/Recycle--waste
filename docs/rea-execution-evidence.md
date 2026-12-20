# REA execution and evidence

## Installation and host

Windows x64, Node v24.24.0, npm 11.21.3 and Java Temurin 21.0.11. npm registry metadata for rea-agents 7.2.0 allows Node ^22.23.4, ^24.22.1 or >=26.12.1. No rea executable was initially found on PATH. The package-manager install stalled while processing the package. The official 7.2.0 npm tarball was downloaded, unpacked in work/rea-unpacked and used via its scripts/rea.mjs entry point. SHA-512 was matched to the official registry integrity value. This workspace copy is also the Antigravity launcher. Official setup dry run returned planned. Applied setup returned ready and updated the Antigravity registration with the workflow skill disabled. No interactive Antigravity post-restart handshake was tested. Analysis used the equivalent CLI.

Sources checked include [official repository](https://github.com/morluto/rea), [installation](https://github.com/morluto/rea/blob/main/docs/getting-started/installation.md), [CLI and evidence](https://github.com/morluto/rea/blob/main/docs/getting-started/cli.md) and [supported targets](https://github.com/morluto/rea/blob/main/docs/reference/supported-targets.md).

## Completed command evidence

Commands below use `node <REA>` for the unpacked package launcher. `<APK>` stands for the independently checksum-pinned release and scoped folders are under the workspace work directory.

| Command | Exit | Observation |
|---|---:|---|
| node <REA> --version | 0 | 7.2.0 |
| node <REA> setup --client antigravity --skill=false --dry-run --json | 0 | Planned user-level MCP update |
| node <REA> setup --client antigravity --skill=false --yes --json | 0 | Ready, configure_client applied |
| node <REA> analyze-javascript-application <raw eslint config> --json | 1 each | Single file unsupported for this application command; it expects directory or ASAR |
| node <REA> analyze-javascript-application <js-slice> --json | 0 | Parsed two original JS configs and three transpiled web capture modules, 5 files, 0 parse failures. [REA record](evidence/rea/js-slice.json) |
| node <REA> analyze-javascript-application <server-focused> --semantic-analysis structure-only --analysis-timeout-ms 45000 --json | 0 | Structural pass on transpiled report intake, report and cleanup pipelines, vote service and site merge. [REA record](evidence/rea/server-focused.json) |
| node <REA> analyze-javascript-application <apk-js folder> --json | 0 | Zero JS files selected. Standalone JS/HTML did not appear in the APK asset inventory. [REA record](evidence/rea/apk-js.json) |
| node <REA> inspect-artifact <APK> --json | 0 | Android archive inventory view covered 2,008 entries. [REA record](evidence/rea/apk-archive.json) |
| node <REA> doctor --provider jadx --json | 0 | Provider configuration invocation finished. The independently verified headless JAR is v0.8.0, SHA-256 4b9a01c23845c123c217840182d2b5f2c26a7ca20dec3d08810b310fc80a2372 |
| node <REA> inspect-android-package <APK> --json | 1 | Initial Java bridge startup timeout. [REA diagnostics](evidence/rea/android-package.json) |
| node <REA> inspect-android-package <APK> --json with REA_JADX_OPERATION_TIMEOUT_MS=240000 and REA_JADX_HEAP_MIB=1024 | 0 | Package com.junksnap.app; 1,531 classes observed. [REA record](evidence/rea/android-retry.json) |

The APK was not installed or executed. Manifest/class coverage does not establish runtime permissions, network behavior or native Rust control flow. The archive includes classes.dex and arm64-v8a and armeabi-v7a native libraries. The APK and source ZIP are independently pinned. The JS slice was generated via TypeScript 6.0.3 transpileModule using ESNext modules, ES2022 and React JSX output. This confirms static JS analysis on derived application modules. It does not establish equivalence to a release bundle. No cloud endpoint calls or model inference results are asserted.

The committed JSON files project genuine CLI metadata, counts, coverage, and limits, with private paths sanitized and original stdout digests included. Full local outputs remain in work/rea-results and the REA retained evidence store. The repository excludes raw APK, third-party implementations, compiled models and any full analysis bodies. The [source inventory](evidence/rea/source-inventory.tsv) and [source import index](evidence/rea/source-import-index.tsv) were generated from the archive independently of REA. The import index includes visible imports and declarations. Dynamic dependencies and type-level/runtime distinctions require source review.

Broader, uncapped REA analysis jobs on the frontend source and transpiled directories did not return usable output during this review. The bounded frontend and server selections above are the completed JS analyses. They do not stand in for complete application coverage.
