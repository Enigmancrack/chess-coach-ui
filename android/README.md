# Chess Coach — Android APK

A self-contained, offline APK: CPython (Chaquopy), python-chess, the
`chesscoach` server and a Stockfish arm64 binary all inside one app. At runtime
nothing leaves the phone: the server listens on `127.0.0.1:8770` and a WebView
shows the same UI as the desktop version. No PC, no Termux, no network.

## What is inside

| Part | How |
|---|---|
| Python | Chaquopy 17.2, app Python 3.12, arm64-v8a only |
| chess rules | `chess` package vendored into `app/src/main/python/chess` by the build script |
| coach server | `chesscoach` package copied into `app/src/main/python/chesscoach` |
| engine | official Stockfish 19 Android arm64 binary as `jniLibs/arm64-v8a/libstockfish.so` |
| UI | the desktop `chesscoach/static` (PWA shell included) |
| storage | app-private `files/games` (atomic snapshots, same format as desktop) |

`EngineBridge.java` speaks UCI to the child process; `chesscoach/android_engine.py`
adapts it to the same `EngineLike` interface used on the desktop, so `game.py`,
`review.py` and `importer.py` are unchanged.

## Build

```bash
# one-time
sudo apt install openjdk-17-jdk-headless
# Gradle 8.9 and Android cmdline-tools:
#   android/third_party/gradle-8.9
#   ~/android-sdk/cmdline-tools/latest
# Stockfish 19 arm64 tarball:
#   android/third_party/sf.tar.gz
#   https://github.com/official-stockfish/Stockfish/releases/download/sf_19/stockfish-android-arm64-universal.tar.gz

./android/build-apk.sh
# -> dist/chess-coach-1.0.0-arm64.apk
```

The script installs SDK platform 35 / build-tools 35, vendors Python packages,
extracts Stockfish, and runs `gradle assembleDebug`. The APK is debug-signed,
which is fine for sideloading.

## Install on the phone

```bash
adb install -r dist/chess-coach-1.0.0-arm64.apk
# or copy the APK to the phone and open it (allow install from this source)
```

Requirements: Android 7.0+ (minSdk 24), **arm64-v8a** device. x86 emulators and
32-bit phones are not packaged.

## Notes

- The first start takes a few seconds (Python + server); the app shows a
  "starting" screen until `127.0.0.1:8770` answers.
- The app keeps the screen on during play. Back navigates the WebView.
- The engine is a real Stockfish process; analysis depth is the same as the
  desktop defaults (`COACH_DEPTH=10`, review 12) and can be slow on a phone.
- Stockfish is GPL-3.0-or-later. The APK bundles it unchanged; source and
  licence are in the Stockfish release tarball and this repository.
- The vendored chess.com artwork is for personal local use only; do not publish
  this APK on a store (`NOTICE-assets.md`).
- This is a sideload build, not a Play Store package: no signing config, no
  bundle, no store metadata.
