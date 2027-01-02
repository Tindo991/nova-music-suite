# Nova Music Suite — Aurora Edition
**Version 1.0.1 — Aurora Edition**

An independent, local-first collection of Linux audio/video applications from Steven, developed with the assistance of Nova (ChatGPT).
- Nova Music Studio 1.2.2 — recording, editing, artwork, metadata and manual lyrics.
- Nova Player 1.2.7 — compact music playback, equalizer, spectrum and lyrics.
- Nova Music Library 1.3.9 — collection management and library-only metadata.
- Nova Cinema 1.0.1 — video playback.

No browser integrations, required accounts, telemetry or bundled codecs. Local media recording/editing should be performed only with authorization. The apps do not supply music or video.

## Screenshots

### Nova Music Studio

Live stereo capture with waveform, peak levels, output settings and automatic edge trimming.

![Nova Music Studio recording view](docs/screenshots/studio-capture.webp)

### Nova Player

Music playback with album artwork, spectrum analyzer, equalizer and a collapsible playlist.

<img src="docs/screenshots/player-playlist.webp" alt="Nova Player with playlist" width="360"> <img src="docs/screenshots/player-compact.webp" alt="Nova Player with playlist hidden" width="360">

### Nova Music Library

Searchable music collection, responsive track list, playback artwork and metadata details.

![Nova Music Library with artwork and details](docs/screenshots/library-artwork.webp)

[Expanded song list view](docs/screenshots/library-expanded.webp)

### Nova Cinema

Video playback with playlist, subtitle, audio and playback-speed controls.

![Nova Cinema with expanded controls](docs/screenshots/cinema-expanded.webp)

[Compact playback view](docs/screenshots/cinema-compact.webp)

The screenshots use demonstration media supplied by the project owner. The underlying music and video files are not distributed with the suite.

## License
Original Nova code in this release is offered under **GPL-3.0-or-later**, as selected by the project owner. See LICENSE for the GPLv3 text and THIRD-PARTY-NOTICES.md for dependency licensing. Third-party dependencies retain their respective licenses.

## Prerequisites and testing plan
Use a clean Linux VM. Python 3.10+ and Qt 6.8+ are required; the installer creates a local virtual environment and retrieves Python dependencies from their normal package provider. Installation can require network access.
OS dependencies: FFmpeg/FFprobe with a usable MP3 encoder and PulseAudio input, pactl/parec, a working PipeWire/PulseAudio desktop, GStreamer base/good + compatible Python GI or libVLC 3 fallback, and normal graphics/Qt dependencies.

Ubuntu/Mint prerequisites (the installer offers to install missing packages):
    sudo apt update
    sudo apt install python3 python3-venv ffmpeg pulseaudio-utils python3-gi gir1.2-gstreamer-1.0 gstreamer1.0-plugins-base gstreamer1.0-plugins-good libvlc5 vlc-plugin-base libxcb-cursor0 libxkbcommon-x11-0 libegl1 libgl1 desktop-file-utils

For Fedora/Nobara, use the distribution's package manager for Python (including venv), FFmpeg (or compatible ffmpeg-free where appropriate), pulseaudio-utils, python3-gobject-base, gstreamer1-plugins-base, gstreamer1-plugins-good, vlc-libs and appropriate VLC plugins. Do not replace an already functioning multimedia stack. See TESTING.md for validated systems and remaining coverage.

The installer detects Ubuntu/Mint/Debian and Fedora/Nobara, checks for missing system packages and asks before running the distribution package manager via sudo. No packages are installed if permission is declined. It does not enable third-party repositories or replace a working FFmpeg stack. If the distribution's FFmpeg lacks MP3 encoding or PulseAudio support, follow your distro's documentation before retrying. Use `bash install.sh --check` for a read-only system prerequisite check. Python dependencies are then installed into a private virtual environment and Qt's multimedia API is verified.

## Install
Open the source folder in a terminal and run:
    bash install.sh

It installs a versioned copy under ~/.local/opt and creates application-menu entries for all four applications. Nova Player and Nova Cinema advertise supported file types through their desktop entries; existing default MIME associations are not explicitly changed. Reinstalling or upgrading preserves existing user settings and media; previous installation folders are retained, and previous public menu entries are backed up under the new installation. If you run multiple versions, they share user-level settings; use a separate desktop user or a VM for isolated tests.

## First launch: Nova Music Library
If no library folders have been configured and `~/Music` exists, Nova Music Library automatically adds that folder to its local index and scans for music. It also refreshes configured folders at startup. The first displayed track is selected when no track is already selected, to show artwork and details; it does not start playback. Nova Player has its own independent playlist. Library scanning reads the files and does not move, copy or modify the originals. To add another location, choose **File > Add Music** and select the folder.

## Highlights in 1.0.1
- Nova Player: immediate three-track mouse-wheel scrolling, including during active playback; rapid notches accumulate without interfering with the analyzer.
- Nova Cinema: fits the video’s native dimensions where the screen permits, otherwise scales down to the available desktop; Expand is beside the volume control.
- Nova Cinema: displays embedded album artwork for audio files and uses readable white outlined subtitles without an opaque black caption box.

## Highlights in 1.0.0
- Source picker discovers installed supported browsers and active audio streams, updates without a restart, follows playback for the chosen browser and remembers the last browser selected.
- Capture remains isolated to selected matching browser streams (including other tabs in that browser), or one selected application stream. No microphone or mixed system audio capture is added.
- Native dependency installation prompts for permission; multimedia file associations are advertised without forcing defaults.
- Nova Player 1.2.5 matches Library's analyzer calibration and 33 ms timing, adds adjacent EQ and Playlist panel toggles, and preserves playback and saved playlist size when hiding panels.

- Nova Music Studio 1.2.2 allows changing the final MP3 output folder during capture or review, without moving the recovery recording.
- Nova Player 1.2.6 automatically enables EQ processing when a band or preamp is adjusted, retaining explicit bypass.
- Nova Music Library 1.3.9 safely handles closing while the initial scan is finishing.

## Tested systems and known limitations
Functional testing was performed on Ubuntu (GNOME) and Linux Mint (Cinnamon) VMs, and on Nobara 44 (KDE). See [TESTING.md](TESTING.md) for test scope. Other distributions, architectures, advanced codecs and GPU configurations are not certified. Window placement and always-on-top behavior depend on the desktop environment. The suite is designed for Linux; Windows and macOS are not supported. MP3 recording captures authorized playback, not the microphone; select a suitable source and avoid other audio in the selected browser.

## Updating or uninstalling
To update, extract a new release and run its `install.sh` as your regular user. Menu entries are updated to the new version, but old application folders are kept. To uninstall, close all four apps and remove only the Nova `nova-public-studio.desktop`, `nova-public-player.desktop`, `nova-public-library.desktop` and `nova-public-cinema.desktop` entries under your user applications folder (`~/.local/share/applications` by default), then remove the exact versioned installation directory shown by the installer under `~/.local/opt`. Keep your music and settings directories; the Library database is under `~/.local/share/nova-music-library` by default. Do not remove packages shared with other applications. You may back up settings and media before uninstalling.

## Getting help and contributing
When reporting an issue, include the affected application and version, distribution, desktop session, audio backend if relevant, and steps to reproduce. Use synthetic or otherwise authorized sample files; never post credentials, personal library databases, browser profiles or private paths. See [TESTING.md](TESTING.md) and [CHANGELOG.md](CHANGELOG.md).

This is a source release. No third-party runtime binaries, music, recordings, keys, browser profiles, browser extensions or personal library databases are included. The installer downloads dependencies from their respective package providers.
