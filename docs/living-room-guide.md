# Beam in the living room

## Ravi’s iPhone 16 Pro

Open **Beam**. Ravi’s phone is paired. Beam wakes Apple TV and reconnects automatically. Quick actions shows whether the pairing is saved and lets you switch off automatic wake. On a new phone, allow Local Network and select **Living Room (2)**. Enter the code from HDMI 3 on that phone and tap Pair. If the code disappeared, tap Request new code. Use home Wi-Fi and keep Apple TV powered. HDMI 3 is the Apple TV input on the LG.

The native iPhone app talks directly to Apple TV. The Mac can sleep. You can tell the native app from the Safari remote by its **Remote**, **Apps** and **Quick actions** tabs.

- Swipe or tap the edges to move. Tap OK to select. Use the gear for Apple TV Settings.
- Tap **Apps** and hold a favorite to set it as the Movie Time app. **Quick actions → Movie Time** sends wake and launches the favorite.
- Tap the mic to speak “Open Netflix”, “Open Disney Plus”, “Movie time”, “Louder” or “Go home”. Choose microphone and speech permissions if prompted. Beam requests on-device English recognition. Use text if the language model is unavailable.
- Tap the mic again and say the next search. It replaces the previous query. Say “Clear search” to empty an active search Beam entered. Switching apps from a Beam app tile also attempts to clear the matching query.
- Type a title and press Search or speak it into the mic. Beam opens Apple TV Search for a plain title. For “GTA 6 on YouTube” or “Dune in Netflix”, Beam opens the named app and looks for an available text field for about 30 seconds. Some apps require opening Search yourself. “On TV” means the field text matched. The app decides what results appear.
- **Quick actions → Apple TV profile** defaults to Ravi on an iPhone 16 Pro and Sam on a 15 Pro. Choose Manual for a guest. Apple TV and individual streaming apps have separate profiles.
- When Netflix shows profiles, say “My profile” after opening Netflix in Beam or tap the profile button. The preset assumes Ravi is second and Sam is first in a vertical list. Only use it on the profile screen. If positions change, adjust them in **Quick actions → App profiles → Netflix**.
- For YouTube or another app, open **Quick actions → App profiles**, choose the app, and set the position. Rows count down from the top. Columns count from the left. Alternatively tap **Read names with camera** and point the phone upright at the TV. This assumes the first two profiles are Ravi and Sam. Check the suggested position before selecting. No photos are saved. Use the direction pad for any other profile.

## Install on a second iPhone or renew

The initial profile expires December 28, 2026. The Mac renewal helper checks every 30 minutes while logged in. In the final 48 hours it tries to get a later profile from Xcode and update Ravi’s build 12 over Wi-Fi. It skips other phones, other versions and removed apps. Keep the Mac signed in to Xcode, online and near the iPhone periodically. Apple can require unlocking, a cable, or signing in again. Automatic renewal is best effort. Check ~/Library/Application Support/Beam/Renew/status.txt on the Mac. If needed, use **Install Beam on iPhone.command** to refresh manually. Keep the app installed and use the same team and bundle ID to preserve pairing. To disable automatic updates run `launchctl bootout gui/$(id -u)/local.beam.renew` and move ~/Library/LaunchAgents/local.beam.renew.plist out of LaunchAgents.

For the 15 Pro, connect the unlocked phone by cable with its owner’s approval. Approve Trust if prompted. On the Mac, double-click **Install Beam on iPhone.command**. Choose the number beside the correct phone. If Xcode opens, select the physical phone at the top and press Command-R. Follow Apple’s device prompts for Developer Mode if required. Each phone pairs separately with Living Room.

## Mac and wedding pictures

Open [Beam on the Mac](http://127.0.0.1:18765/) or the [wedding slideshow](http://127.0.0.1:18769/?tv). The Mac and external drive must be available for the local wedding collection. The native phone app's Photos button opens Apple TV’s own Photos app. For the indexed wedding gallery use the Mac or its paired phone web remote.

## Optional Alexa bridge

Keep the Mac awake on trusted home Wi-Fi. Double-click **Start Alexa.command** in the Beam/Alexa folder. Say “Alexa, discover devices” within three minutes. Type YES in the Terminal window only for the Echo you intended to connect. Repeat discovery once if needed. Close the Terminal window or press Control-C to stop sharing.

The bridge uses local Hue-compatible discovery, which some Echo models do not support. It checks the approved device’s local IP address. If the address changes, re-pair before using the bridge. It does not send your private photos to Alexa. Amazon processes Alexa voice requests separately.

| Say “Alexa, turn on…” | On | Off |
|---|---|---|
| Movie Time | Netflix | Sleep Apple TV |
| Beam TV | Wake Apple TV | Sleep Apple TV |
| Video Time | YouTube | Home |
| Disney Time | Disney+ | Home |
| Prime Time | Prime Video | Home |
| Living Room Playback | Play | Pause |

Alexa’s Movie Time uses Netflix independently of each phone’s favorite. Apple TV power and volume control of the LG depend on the TV and audio configuration.
