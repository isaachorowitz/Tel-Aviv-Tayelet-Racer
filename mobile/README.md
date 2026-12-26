# Tayelet Racer Quick Race

Both apps package the game in `site/public/quick/` at build time. The race, settings, controller input, audio, records and guest XP work without a server. “Send the full game to my computer” opens the share sheet. The native hosts send a random installation ID and menu or race state to the game counter over HTTPS while the game is in use. The response supplies aggregate all-time and online totals. The Android Internet permission supports this fixed endpoint. The packaged WebView still serves local assets only. A network failure leaves the race playable. Share uses the system sheet.

The full asset checkout includes the game's WAV library. To update the mix, run `.venv/bin/python scripts/race/mix_audio.py <recordings-folder> --quick` with the eight original recordings, NumPy and FFmpeg. This refreshes the WAV sources and the offline `race-bank.js`. Run `scripts/ue.sh python scripts/race/import_audio.py` to import changed WAVs into Unreal, then `.venv/bin/python scripts/race/check_audio.py` to check the sources, package headers and decoded demo clips. The public source checkout uses simple engine and event tones when the bank is absent.

Quick Race compresses the full survey into short arcade sprints. It has its own clock and never posts times or rewards to Race Club. It runs in a local WKWebView on iOS and Android System WebView on Android. Both hosts pause on backgrounding, use private local storage for the profile and accept `tayelet://quick?course=4&ride=13`. Share links use the public web equivalent, `https://tayelet.ziplyne.agency/quick/?course=4&ride=13`. Custom scheme links work with the installed app. HTTPS links open the site.

## Refresh and check

From the repository root, regenerate the compact data whenever the Unreal survey changes. These checks need only Python 3 and Node 22 or newer.

```sh
python3 scripts/web/quick/courses.py
node --test scripts/web/quick/*.test.mjs mobile/links.test.mjs
```

## Build offline

Use Xcode with the iOS SDK and XcodeGen, plus JDK 17, Android SDK 36, Gradle 9.9.2 and Android Gradle Plugin 9.5.2 in the Gradle cache. Set `ANDROID_HOME` to the installed SDK. No JavaScript package installation or Unreal mobile platform is required. Run these commands from the repository root with Gradle 9.9.2 on PATH.

```sh
(cd mobile/android && gradle --offline --no-daemon assembleDebug)
(cd mobile/ios && xcodegen generate && xcodebuild -project TayeletQuick.xcodeproj \
  -scheme TayeletQuick -destination 'generic/platform=iOS' -configuration Debug \
  -derivedDataPath build -disableAutomaticPackageResolution CODE_SIGNING_ALLOWED=NO build)
python3 scripts/web/quick/check_bundles.py \
  --apk mobile/android/build/outputs/apk/debug/TayeletQuick-debug.apk \
  --app mobile/ios/build/Build/Products/Debug-iphoneos/TayeletQuick.app
```

The generic iOS build is unsigned. For a signed build, choose a team and provisioning profile for `agency.ziplyne.tayelet.quick` in the generated Xcode project. Generated projects and build products stay outside version control.

## Controls

Use left and right, A and D, touch arrows or the left stick to steer. Hold Space, Drift, controller A or the right bumper while turning, then release to boost. E, the item button or controller X uses a pickup. Escape, P or Start pauses. In the pause menu, use up and down to select Resume, Garage or Restart Race, then press A. B resumes a paused race or returns to the garage after a finish. In the garage, controller left and right change course, up and down change ride, and A or Start begins the race.
