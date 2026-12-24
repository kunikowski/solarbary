#!/bin/bash
# Build solarbary.apk with the plain Android build tools (no Gradle).
# Needs: JDK (javac, keytool), $SDK/build-tools/<v>/{aapt2,d8,zipalign,apksigner}, $SDK/platforms/android-35/android.jar
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
SDK=${ANDROID_SDK:-$HOME/android-sdk}
BT=$(ls -d "$SDK"/build-tools/* | sort -V | tail -1)
JAR=$SDK/platforms/android-35/android.jar
KEY=${SOLARBARY_KEY:-$HOME/.android/solarbary.keystore}
: "${SOLARBARY_KEYPASS:?set SOLARBARY_KEYPASS to the password of your signing key (6+ characters)}"
export SOLARBARY_KEYPASS
VERSION_CODE=${VERSION_CODE:-1}
VERSION_NAME=${VERSION_NAME:-1.0}
B=$HERE/build
rm -rf "$B"; mkdir -p "$B/gen" "$B/classes" "$B/dex"

python3 "$HERE/../tools/make_android_assets.py"
python3 "$HERE/make_icon.py"

"$BT/aapt2" compile --dir "$HERE/app/res" -o "$B/res.zip"
"$BT/aapt2" link -o "$B/base.apk" -I "$JAR" --manifest "$HERE/app/AndroidManifest.xml" \
    -A "$HERE/app/assets" --java "$B/gen" --min-sdk-version 26 --target-sdk-version 35 \
    --version-code "$VERSION_CODE" --version-name "$VERSION_NAME" -0 bin "$B/res.zip"
javac -nowarn -Xlint:-options -source 11 -target 11 -classpath "$JAR" -d "$B/classes" \
    $(find "$HERE/app/src" "$B/gen" -name '*.java')
"$BT/d8" --release --min-api 26 --lib "$JAR" --output "$B/dex" $(find "$B/classes" -name '*.class')
cp "$B/base.apk" "$B/unaligned.apk"
(cd "$B/dex" && zip -q -j "$B/unaligned.apk" classes.dex)
"$BT/zipalign" -f -p 4 "$B/unaligned.apk" "$B/aligned.apk"

if [ ! -f "$KEY" ]; then
    mkdir -p "$(dirname "$KEY")"
    keytool -genkeypair -keystore "$KEY" -storepass:env SOLARBARY_KEYPASS -keypass:env SOLARBARY_KEYPASS -alias solarbary \
        -keyalg RSA -keysize 3072 -validity 20000 -dname "CN=solarbary" >/dev/null
fi
"$BT/apksigner" sign --ks "$KEY" --ks-pass env:SOLARBARY_KEYPASS --key-pass env:SOLARBARY_KEYPASS \
    --out "$HERE/solarbary.apk" "$B/aligned.apk"
"$BT/apksigner" verify "$HERE/solarbary.apk"
ls -la "$HERE/solarbary.apk"
