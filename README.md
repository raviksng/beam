# Beam

A voice remote for the living-room Apple TV that lives on our phones.

Say "Dune in Netflix" or "GTA 6 on YouTube". Beam wakes the Apple TV, opens the app and types the search. "Movie time" wakes the TV and opens the app you marked as your favourite. Each phone knows whose it is, so "my profile" picks the right profile.

## Why

We kept losing the Apple TV remote, and reaching a show took seven clicks across apps.

## What is here

| Folder | What it is |
|---|---|
| `ios/` | Native iPhone app (SwiftUI). Talks to the Apple TV directly over home Wi-Fi, so the Mac can sleep. Voice is recognised on the phone. |
| `tvos/` | Apple TV app. |
| `mac/` | Mac controller and web remote (Python), plus the Alexa bridge. |
| `androidtv/` | Android TV app. |
| `memories/` | Local photo gallery: search a photo collection on the Mac and show the matches on the TV. |
| `screen/` | Earlier local web remote and stream server. |
| `renew/` | Helper that renews the iPhone build's signing profile. |
| `docs/` | The two user guides. |

## State on 30 December 2026

- Works at home on one Apple TV. It is a personal development build and is not in an app store.
- Commands are matched against fixed phrases. There is no language model yet.
- For most apps Beam opens the app and types the search. It does not yet land on a specific episode.

## Not in this repository

Pairing keys, the signing certificate and its password, device lists, logs, build output and the installer bundles. They stay on the Mac.

## Third-party code

The iPhone app uses [itsytv-core](https://github.com/nickustinov/itsytv-core) by Nick Ustinov (MIT licence). It is not copied here. To build, clone it at commit `9ec6f29a2925c44839fae1a19de150ea0f94b1f5` into `ios/ItsytvCore` and apply `ios/itsytv-core-local-changes.patch` (three files changed, to allow HTTPS app links).

The Mac controller uses [pyatv](https://pyatv.dev).

## Licence

MIT. See [LICENSE](LICENSE).

The names in the code and the guides are placeholders. Set your own household in `ios/Source/Beam.swift`.
