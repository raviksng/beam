# Beam for Living Room

**Keep the Mac awake and signed in.** Leave the TV on HDMI 3. The Mac hosts Beam, and the wedding gallery reads from an external drive.

## Install on Apple TV

1. On this Mac, double-click **Install Beam.command**. Leave the window open.
2. Use the [Beam remote](http://127.0.0.1:18765/) on this Mac or your paired iPhone. Choose **Settings → Remotes and Devices → Remote App and Devices** on Apple TV and stay there.
3. In Device Hub on the Mac, choose **+ → Pair Nearby Device → Apple TV**. Choose **Living Room (2)**, click **Next** and enter the TV code in Device Hub. Follow any Apple prompts. The installer checks for up to five minutes. Run it again if the window timed out.
4. When Beam opens on the TV, allow local network access. Choose **Our photos**, **YouTube** or an installed streaming app.

This is a personal development build. If signing expires, run the installer again on this Mac. The file uses Xcode and the local Beam service. It has no embedded passwords, TV pairing credentials or photos. Xcode may need your Apple Account under Settings → Accounts. [Apple’s pairing guide](https://developer.apple.com/documentation/xcode/managing-your-simulated-and-physical-devices-in-device-hub/)

## Use it right now

- **iPhone** — Refresh your existing Beam page. For a new device, open [Beam](http://127.0.0.1:18765/) on this Mac, choose Set up and scan the QR code. In Safari, choose Share → Add to Home Screen. Keep the QR code private.
- **Apple Watch** — Use the built-in Remote app and select Living Room. For optional voice commands, open Beam’s setup on the iPhone, copy the private shortcut URL and install the signed shortcut there. Paste the URL during setup. Run Beam TV once and enable Show on Apple Watch.
- **Mac** — Use the arrow keys, Enter, Escape, H and Space in the remote. Or choose Watch on the phone. Try “Open Netflix”, “Play jazz on YouTube” or a direct streaming link. The streaming app controls playback and may require sign-in.
- **Photos** — Check the 14 reference pictures in the [private gallery](http://127.0.0.1:18769/). Choose “These are us” only if they match. Search “us dancing”, “just us”, “day 2” or “April”. Use Exclude to hide a mismatch. No original is changed.
- **Before TV installation** — Enable Beam control in the Mac gallery and use Control Center → Screen Mirroring → Living Room (2). Mirroring shares your entire screen. Close private windows first. Once installed, the native TV app can show the wedding gallery directly.
- **Privacy** — Use Beam only on trusted home Wi-Fi. Local HTTP is unencrypted. The gallery and processing stay on this Mac. The TV app can request wedding matches only. Anyone using the installed TV app can view those matches. YouTube searches go to YouTube and voice dictation may use Apple services.

The Mac starts both services at login. Keep the project folder, local model files and original photo drive in place. To stop the services, use System Settings → General → Login Items & Extensions to manage the background items, or ask for Beam to be removed.
