# Nova Player 1.2.7
An independent, original compact Linux music player. Python, Qt Quick/QML, GStreamer with native libVLC 3 fallback, and FFmpeg/NumPy audio analysis. Designed for simple local playback, not a reproduction of another application's interface.

## Use
- Launch from the desktop or application menu, or run ./launch.sh. Add local files/folders or drop them into the window; double-click a track or select it and press Play. MP3, FLAC, WAV, Ogg/Opus, AAC/M4A and other formats supported by the selected backend.
- Play/pause, previous/next, stop, seek, volume, shuffle, repeat off/all/one. Space, Ctrl+O, Ctrl+Left/Right shortcuts.
- Playlist search, clickable Song Title and Album sort columns (click again to reverse), remove, reorder using up/down, clear, import local M3U/M3U8, and save a new M3U8. Sorting preserves the current track and its playback position; manual reordering clears the sort indicator. Lists save automatically to ~/.config/NovaPlayer/state.json. Playlist actions never delete or modify music.
- EQ uses a ten-band audio equalizer, with preamp, +/-12 dB, presets, and bypass. Presets reduce preamp for positive gains to reduce clipping risk. Adjusting a band or preamp automatically enables processing; explicit bypass remains available until the next adjustment.
- The 64-band spectrum uses actual live stereo PCM from the player's own sink input via PulseAudio/PipeWire's per-stream monitor (parec), after equalization. The monitor never changes the output routing and does not capture the default system mix. The Aurora LED-style spectrum uses 16 segmented rows, with colors progressing cyan, blue, purple and red with signal level. Each band has a peak marker matching the bar gradient at its height. The display uses Nova Music Library's calibration, 33 ms refresh, bar release and approximately 0.53-second peak hold. Per-channel maxima retain the player's stereo-safe post-EQ analysis. If the monitor is unavailable, the display remains dark.
- The player has a fixed width; drag its bottom edge in Playlist view to change playlist height. Equalizer, hidden-panel deck and Mini views have fixed dimensions. The adjacent EQ and Playlist buttons toggle their own panel; hiding the panel retains the saved playlist height, current playback and queue. Mini retains its separate always-on-top behavior. Mini shrinks the app into a topmost deck where supported. Three color themes are included (Aurora, Ember, Ice), not a full custom-skin format.
- The Edit in Aurora button opens the selected MP3 in the existing Aurora Studio, without editing or overwriting files itself. Changes made there require explicit export. Nova Player remains independent and works without Aurora.
- No automatic media scan, account, networking, ads or downloads. The only file writes are settings, new playlists explicitly saved by the user, and test fixtures.

## Audio engine
GStreamer is preferred when available; it uses pulsesink to preserve the post-EQ per-stream analyzer. VLC remains available as the initialization fallback. Set NOVA_PLAYER_AUDIO_ENGINE=vlc before launching to explicitly select VLC, or =gstreamer to require GStreamer. No system audio settings are changed. GStreamer requires PyGObject (matching Python version) and playbin3, equalizer-nbands, volume, audioconvert, audioresample and pulsesink plugins.

## Reinstall
Keep the source folder together. Install Python 3, venv, PySide6 Qt Quick/Widgets, libVLC 3 with PulseAudio and audio-filter plugins, FFmpeg, pactl and parec. Run bash install.sh from the suite root, which creates a shared venv and installs missing mutagen, Pillow and NumPy if needed. It updates the public suite menu entries, retaining backups of previous public entries.

## 1.2.1 maintenance
- The seek control holds the chosen position and progress fill while dragging, previews the time, and commits on release.
- The equalizer keeps its slider delegates stable, uses half-dB steps and writes settings once after a brief idle interval; audio changes remain immediate. GStreamer only updates changed gain properties.

Aurora suite appearance update: shared deep navy surfaces, cyan default accents, blue-violet highlights and consistent controls. Existing playback, recording, settings and alternate themes are unchanged.

1.2.2: Aurora title banner and edition/version label, LED-style spectrum, and legacy launcher forwarding.

1.2.3: Playlist selection is solid teal; the actively playing track uses the matching 2.4-second cyan-to-blue pulsing gradient and white text, independently of selection and sorting. Pause or stop removes the playing highlight.

1.2.4: The expanded playlist height is saved in the existing player settings and restored on launch. Mini and Equalizer keep their fixed dimensions without overwriting the saved playlist height.

Lyrics button opens the current track’s embedded unsynchronized lyrics; it follows the current song and does not alter files.

1.2.5: Matched Music Library spectrum response and consolidated panel controls; EQ processing can still be enabled or bypassed in the equalizer panel.

1.2.6: Adjusting EQ band gain or preamp automatically activates processing, with a clear bypass status.

1.2.7: Mouse-wheel scrolling advances three tracks per standard detent, immediately and without changing playback or selection. Native scrollbar and touchpad handling are retained.
