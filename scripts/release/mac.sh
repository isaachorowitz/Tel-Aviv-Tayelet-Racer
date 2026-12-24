#!/bin/bash
# Turn the packaged public game into a signed, notarized disk image: mac.sh <version>, for example mac.sh 1.0.0
# Needs: RELEASE=1 scripts/race/package.sh first, the Developer ID certificate in the keychain, and
# ASC_KEY_ID, ASC_ISSUER_ID and ASC_PRIVATE_KEY_PATH in the environment for Apple's notary service.
# SIGN_ONLY=1 stops after signing, for a test run of the signed game.
set -euo pipefail
cd "$(dirname "$0")/../.."
version="${1:?Give a version, for example 1.0.0}"
. ./release.env; identity="$SIGN_IDENTITY"
built=$(echo unreal/Release/Mac/*.app); dist="unreal/Release/dist"; app="$dist/Tayelet Racer.app"; dmg="$dist/TayeletRacer-$version.dmg"
[[ -d "$built" ]] || { echo "No packaged game in unreal/Release/Mac" >&2; exit 1; }
mkdir -p "$dist"; rm -rf "$dist/Tayelet Racer.app"; rm -f "$dist/TayeletRacer-$version.dmg"; cp -Rc "$built" "$app"

plist="$app/Contents/Info.plist"
put() { plutil -replace "$1" "-$2" "$3" "$plist"; }
put CFBundleName string "Tayelet Racer"; put CFBundleDisplayName string "Tayelet Racer"
put CFBundleShortVersionString string "$version"; put CFBundleVersion string "$version"
# The game only ships Shader Model 6, which the engine allows on macOS 15 with an M2 or newer.
put LSMinimumSystemVersion string "15.0"
put NSAppTransportSecurity json '{"NSAllowsLocalNetworking":true}'

# Unreal does not pack its list of trusted certificates, and without it the race rooms' secure sockets never open.
certs="$app/Contents/UE/TayeletRacer/Content/Certificates"; mkdir -p "$certs"
cp "${UE_ROOT:-/Users/Shared/Epic Games/UE_5.9}/Engine/Content/Certificates/ThirdParty/cacert.pem" "$certs/"

find "$app/Contents/UE" -type f \( -name '*.dylib' -o -perm +111 \) -print0 | while IFS= read -r -d '' f; do
    if file -b "$f" | grep -q Mach-O; then codesign --force --timestamp --options runtime --sign "$identity" "$f"; fi
done
# Signed with no entitlements: the development build's debugger permission is not allowed in a public one.
codesign --force --timestamp --options runtime --sign "$identity" "$app"
codesign --verify --deep --strict "$app"
if [[ -n "${SIGN_ONLY:-}" ]]; then echo "Signed $app"; exit 0; fi

notary=(--key "$ASC_PRIVATE_KEY_PATH" --key-id "$ASC_KEY_ID" --issuer "$ASC_ISSUER_ID")
stage=$(mktemp -d); trap 'rm -rf "${stage:?}"' EXIT
cp -Rc "$app" "$stage/"; ln -s /Applications "$stage/Applications"
hdiutil create -quiet -volname "Tayelet Racer" -srcfolder "$stage" -fs APFS -format ULFO "$dmg"
codesign --force --timestamp --sign "$identity" "$dmg"
xcrun notarytool submit "$dmg" "${notary[@]}" --wait --output-format json | tee "$dist/notary.json"
grep -q '"Accepted"' "$dist/notary.json" || { id=$(plutil -extract id raw "$dist/notary.json"); xcrun notarytool log "$id" "${notary[@]}"; exit 1; }
xcrun stapler staple "$dmg"
spctl --assess --type open --context context:primary-signature --verbose=2 "$dmg"
shasum -a 256 "$dmg" | tee "$dmg.sha256"; stat -f '%z bytes' "$dmg"
