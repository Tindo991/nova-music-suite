# Testing and compatibility

## 1.0.1 verification

On Nobara 44, the Player wheel regression uses 200 synthetic playlist entries and actual GStreamer playback routed to a temporary private audio sink. It verifies immediate three-row steps, bursts, reverse scrolling, bounds and continued live spectrum updates. The existing Player integration suite was also rerun successfully. Cinema sizing, Expand, artwork and outlined SRT captions were manually tested by the project owner on Nobara. The complete Cinema integration suite was rerun successfully, including supported synthetic video fixtures, subtitle timing, seeking, resume and fullscreen. The Nobara installer prerequisite check passed. Ubuntu and Mint results below apply to the 1.0.0 baseline; the 1.0.1 changes have not been retested on those distributions.

## 1.0.0 verification

The 1.0.0 application code is the same as the RC2-r5 candidate. The stable release installer naming and documentation are release packaging changes.

| System | Scope | Result |
|---|---|---|
| Ubuntu, GNOME, x86-64 KVM guest | Fresh candidate dependency install; four application functional checks; revision-five EQ and recording destination retest | User-confirmed pass |
| Linux Mint, Cinnamon, x86-64 KVM guest | Fresh candidate dependency install; four application functional checks; revision-five EQ and recording destination retest | User-confirmed pass |
| Nobara 44, KDE, x86-64 host | Earlier candidate manual use; revision-five Player and Studio automated real-audio and UI regression tests, GStreamer and VLC fallback; stable installer and four launch/close smoke tests in an isolated user directory | Pass within tested scope |

Exact Ubuntu/Mint versions were not captured in this test record. Fresh Fedora installation, other distro versions and architectures, hardware acceleration, all codecs and all desktop compositors remain unverified. VM display/clipboard issues are separate from the suite. No claim of complete certification is made.

## Run regression tests locally
Install the suite with `bash install.sh`. Use the installed suite virtual environment (`.venv/bin/python` in the installation root). For each app, run its `test_*.py` from its app directory. Tests generate their own fixtures; no song downloads are needed. Some tests use temporary PulseAudio/PipeWire sinks and restore audio routing on exit; do not run those during a recording. Use temporary `XDG_CONFIG_HOME` and `XDG_DATA_HOME` to isolate settings. For headless Qt runs, use `QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software`. Player can be tested with `NOVA_PLAYER_AUDIO_ENGINE=gstreamer` and `NOVA_PLAYER_AUDIO_ENGINE=vlc` separately.

Manual smoke tests: install and launch all four apps; playback and seeking; Player EQ, spectrum and panel toggles; Library scan, artwork, lyrics, metadata, geometry and shutdown; Studio browser detection, capture, save folder changes, trimming and MP3 export; Cinema video, audio and fullscreen.
