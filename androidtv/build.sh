#!/bin/bash
set -eu
cd "$(dirname "$0")"
W="$PWD/../../work"
export JAVA_HOME="$(echo "$W"/sdk/jdk-*/Contents/Home)"
export PATH="$JAVA_HOME/bin:$W/sdk/android-16:$PATH"
A="$W/sdk/android-35/android.jar"
B="$W/build"
mkdir -p "$B/classes" "$B/dex"
aapt2 compile --dir res -o "$B/res.zip"
aapt2 link -I "$A" --manifest AndroidManifest.xml -o "$B/raw.apk" "$B/res.zip"
javac --release 8 -classpath "$A" -d "$B/classes" Main.java
d8 --lib "$A" --min-api 26 --output "$B/dex" "$B"/classes/local/beam/tv/*.class
zip -qj "$B/raw.apk" "$B/dex/classes.dex"
zipalign -f 4 "$B/raw.apk" "$B/aligned.apk"
if [ ! -f "$W/beam.p12" ]; then
 umask 077
 openssl rand -hex 24 > "$W/signpass"
 keytool -genkeypair -keystore "$W/beam.p12" -storepass:file "$W/signpass" -alias beam -keyalg RSA -keysize 3072 -validity 10000 -dname 'CN=Beam Local'
 umask 022
fi
apksigner sign --ks "$W/beam.p12" --ks-pass "file:$W/signpass" --v4-signing-enabled false --out ../Beam.apk "$B/aligned.apk"
apksigner verify --verbose ../Beam.apk
aapt2 dump badging ../Beam.apk | grep -E 'package:|launchable|leanback'
