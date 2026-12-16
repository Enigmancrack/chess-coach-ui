#!/usr/bin/env bash
# Build a self-contained, offline APK: Python + chess + Stockfish inside.
#
# Requirements on the build machine:
#   * JDK 17 (AGP 8.7 / Gradle 8.9 do not run on JDK 25)
#   * Android SDK command-line tools + platform 35 + build-tools 35.0.0
#   * Gradle 8.9 (or let this script use android/third_party/gradle-8.9)
#   * network only for the first Gradle/Chaquopy/Stockfish download
#
# The APK runs the same chesscoach server on 127.0.0.1:8770 inside the app and
# shows it in a WebView. No PC, no Termux, no network needed at runtime.
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/.." && pwd)"
ANDROID="$HERE"
THIRD="$ANDROID/third_party"
SDK="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-$HOME/android-sdk}}"
if [ -z "${JAVA_HOME:-}" ]; then
  for candidate in /usr/lib/jvm/java-17-openjdk-amd64 /usr/lib/jvm/java-21-openjdk-amd64; do
    [ -x "$candidate/bin/java" ] && JAVA_HOME="$candidate" && break
  done
fi
JAVA_HOME="${JAVA_HOME:-/usr/lib/jvm/java-17-openjdk-amd64}"
GRADLE="${GRADLE:-$THIRD/gradle-8.9/bin/gradle}"
if ! [ -x "$GRADLE" ] && command -v "$GRADLE" >/dev/null 2>&1; then
  GRADLE="$(command -v "$GRADLE")"
fi
SDKMANAGER="$SDK/cmdline-tools/latest/bin/sdkmanager"
if ! [ -x "$SDKMANAGER" ] && command -v sdkmanager >/dev/null 2>&1; then
  SDKMANAGER="$(command -v sdkmanager)"
fi
SF_TAR="$THIRD/sf.tar.gz"
PY_SRC="$ANDROID/app/src/main/python"
JNI="$ANDROID/app/src/main/jniLibs/arm64-v8a"

log() { printf '\033[1m==> %s\033[0m\n' "$*"; }
die() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }

[ -x "$JAVA_HOME/bin/java" ] || die "JDK 17/21 not found at $JAVA_HOME (set JAVA_HOME)"
[ -x "$GRADLE" ] || die "Gradle not found at $GRADLE (set GRADLE)"
[ -x "$SDKMANAGER" ] || die "Android cmdline-tools not found under $SDK"
[ -f "$SF_TAR" ] || die "Stockfish tarball missing: $SF_TAR"

log "Accepting SDK licences and installing platform 35 / build-tools 35"
yes | "$SDKMANAGER" --licenses >/dev/null 2>&1 || true
"$SDKMANAGER" --install \
  "platform-tools" "platforms;android-35" "build-tools;35.0.0" >/dev/null
printf 'sdk.dir=%s\n' "$SDK" > "$ANDROID/local.properties"

log "Vendoring the chesscoach package and python-chess"
rm -rf "$PY_SRC/chesscoach" "$PY_SRC/chess"
mkdir -p "$PY_SRC"
cp -a "$REPO/chesscoach" "$PY_SRC/chesscoach"
find "$PY_SRC/chesscoach" -name '__pycache__' -type d -prune -exec rm -rf {} +
CHESS_PKG="$(python3 -c 'import chess, pathlib; print(pathlib.Path(chess.__file__).parent)')"
cp -a "$CHESS_PKG" "$PY_SRC/chess"
find "$PY_SRC/chess" -name '__pycache__' -type d -prune -exec rm -rf {} +
[ -f "$PY_SRC/chess/__init__.py" ] || die "python-chess was not vendored"

log "Extracting the Stockfish arm64 binary"
rm -rf "$THIRD/sf" "$JNI"
mkdir -p "$THIRD/sf" "$JNI"
tar -xzf "$SF_TAR" -C "$THIRD/sf"
SF_BIN="$(find "$THIRD/sf" -type f -name 'stockfish*' -perm -u+x | head -1)"
[ -n "$SF_BIN" ] || SF_BIN="$(find "$THIRD/sf" -type f -name 'stockfish*' ! -name '*.nnue' | head -1)"
[ -n "$SF_BIN" ] || die "no Stockfish executable inside $SF_TAR"
cp "$SF_BIN" "$JNI/libstockfish.so"
chmod 755 "$JNI/libstockfish.so"
file "$JNI/libstockfish.so"

log "Building the debug APK (installable, debug-signed)"
export JAVA_HOME
export ANDROID_HOME="$SDK"
export ANDROID_SDK_ROOT="$SDK"
(cd "$ANDROID" && "$GRADLE" --no-daemon -q assembleDebug)

APK="$ANDROID/app/build/outputs/apk/debug/app-debug.apk"
[ -f "$APK" ] || die "Gradle did not produce $APK"
mkdir -p "$REPO/dist"
VERSION="$(sed -n 's/^__version__ = "\(.*\)"/\1/p' "$REPO/chesscoach/__init__.py")"
[ -n "$VERSION" ] || die "could not read chesscoach.__version__"
OUT="$REPO/dist/chess-coach-$VERSION-arm64.apk"
cp "$APK" "$OUT"
log "APK ready: $OUT ($(du -h "$OUT" | cut -f1))"
