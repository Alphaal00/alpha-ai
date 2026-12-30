#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
CORE_MANIFEST="$ROOT/core/alpha-core/Cargo.toml"
CORE_INCLUDE="$ROOT/core/alpha-core/include"
DEVICE_TARGET="aarch64-apple-ios"
SIM_TARGET="aarch64-apple-ios-sim"
OUTPUT="$ROOT/platforms/apple/build/AlphaCore.xcframework"

command -v xcodebuild >/dev/null 2>&1 || {
  echo "Xcode command-line tools are required." >&2
  exit 1
}
command -v rustup >/dev/null 2>&1 || {
  echo "Rust and rustup are required." >&2
  exit 1
}

rustup target add "$DEVICE_TARGET" "$SIM_TARGET"
cargo build --manifest-path "$CORE_MANIFEST" --release --locked --target "$DEVICE_TARGET"
cargo build --manifest-path "$CORE_MANIFEST" --release --locked --target "$SIM_TARGET"

rm -rf "$OUTPUT"
mkdir -p "$(dirname "$OUTPUT")"
xcodebuild -create-xcframework \
  -library "$ROOT/core/alpha-core/target/$DEVICE_TARGET/release/libalpha_core.a" \
  -headers "$CORE_INCLUDE" \
  -library "$ROOT/core/alpha-core/target/$SIM_TARGET/release/libalpha_core.a" \
  -headers "$CORE_INCLUDE" \
  -output "$OUTPUT"

echo "Created: $OUTPUT"
