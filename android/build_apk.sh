#!/usr/bin/env bash
set -euo pipefail

PROJ="/home/leonardo/LeoraNotas-Android"
DEV="/home/leonardo/.local/share/android-dev"
export JAVA_HOME="$DEV/jdk17"
export PATH="$JAVA_HOME/bin:$PATH"
JDK="$DEV/jdk17/bin"
BT="$DEV/sdk/build-tools/34.0.0"
PLATFORM="$DEV/sdk/platforms/android-34/android.jar"
BUILD="$PROJ/build"
KS="/home/leonardo/LeoraDeck-Android/leoradeck-release.jks"

rm -rf "$BUILD"
mkdir -p "$BUILD/res_compiled" "$BUILD/gen" "$BUILD/classes" "$BUILD/dex"

"$BT/aapt2" compile --dir "$PROJ/res" -o "$BUILD/res_compiled/"
"$BT/aapt2" link \
  -o "$BUILD/unaligned.apk" \
  -I "$PLATFORM" \
  -A "$PROJ/assets" \
  --manifest "$PROJ/AndroidManifest.xml" \
  --java "$BUILD/gen" \
  "$BUILD/res_compiled/"*.flat

"$JDK/javac" --release 8 -cp "$PLATFORM" -d "$BUILD/classes" \
  "$PROJ/src/org/leoraos/notas/"*.java \
  "$BUILD/gen/org/leoraos/notas/R.java"

"$BT/d8" --min-api 21 --lib "$PLATFORM" --output "$BUILD/dex" \
  "$BUILD/classes/org/leoraos/notas/"*.class

(cd "$BUILD/dex" && zip -q "$BUILD/unaligned.apk" classes.dex)
"$BT/zipalign" -p -f 4 "$BUILD/unaligned.apk" "$BUILD/aligned.apk"

OUT_APK="$PROJ/LeoraNotas-Android.apk"
rm -f "$OUT_APK" "$OUT_APK.idsig"
"$BT/apksigner" sign \
  --ks "$KS" \
  --ks-pass pass:leoradeck2026 \
  --key-pass pass:leoradeck2026 \
  --ks-key-alias leoradeck \
  --out "$OUT_APK" \
  "$BUILD/aligned.apk"

"$BT/apksigner" verify --verbose "$OUT_APK"
mkdir -p "$HOME/leoos-build/apks" "$HOME/LeoraOS-Web/site/downloads"
cp -f "$OUT_APK" "$HOME/leoos-build/apks/LeoraNotas-Android.apk"
cp -f "$OUT_APK" "$HOME/LeoraOS-Web/site/downloads/LeoraNotas-Android.apk"
ls -lh "$OUT_APK"
echo "LEORANOTAS_APK_BUILT_AND_SIGNED_OK"
