# Nova Cinema 1.0.1

Original local Linux video player: PySide6, Qt Quick and Qt Multimedia's
FFmpeg backend. Designed to complement Nova Player, not replicate VLC.

## Start
Run ./launch.sh or install desktop/menu shortcuts with bash install.sh.
Uses the distribution's Python and PySide6 (Qt Multimedia FFmpeg plugin).
No accounts, network streams, or downloads; plays local media. Does not
modify media files. Saved playlist and resume state live in
~/.config/NovaCinema/state.json. To test with isolated settings, set
NOVA_CINEMA_CONFIG to a new path.

## Controls
Open files or drop them onto the video view; Folder adds local videos.
Double-click a playlist item to play. Space toggles playback, Left/Right
jump ten seconds, M mutes, Ctrl+O opens videos, F or Ctrl+F toggles
fullscreen, Escape exits fullscreen. Fullscreen controls hide after three
seconds and appear when the pointer moves. Starts in Mini mode by default; Expand restores the full player. Mini is an always-on-top
compact viewer (window manager support varies). Choose Fit/Crop/Stretch,
playback speed, audio/subtitle tracks and Aurora/Ember/Ice themes.
Load external SRT/VTT subtitles, then use Options to adjust timing.
Enable or disable remembering the position of each video in Options.

## Format support
Qt FFmpeg chooses hardware decoding where available; software decoding
is used where supported. Actual support depends on the installed FFmpeg
backend and media profile. Tested on Nobara 44 with synthetic samples:
H.264 MP4/MKV/MPEG-TS, HEVC MOV, VP9 WebM, MPEG-4 AVI, MPEG-2 MPG,
WMV and AV1 MKV. Multi-track MKV audio and embedded SRT selection tested.
No DVD/Blu-ray navigation, DRM, external ASS/SSA, or manual audio offset
adjustment in 1.0. External SRT/VTT subtitle offset is supported.

## Tests
QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software python3 test_cinema.py
Test fixtures are generated in a temporary directory, only silent audio
and synthetic test images are used, and source hashes are checked.

Aurora suite appearance update: shared deep navy surfaces, cyan default accents, blue-violet highlights and consistent controls. Existing playback, recording, settings and alternate themes are unchanged.

1.0.1: Video windows fit native video dimensions within the available desktop; Expand sits beside volume in compact mode. Audio playback displays embedded cover art when available. External subtitles use white outlined text without an opaque background.
