# Nova Music Library — Aurora Edition 1.3.9
Standalone native Linux Qt application. No other Nova applications required.
Run bash install.sh from the suite root. Requires Python 3 with PySide6 (Qt 6.8+), NumPy, FFmpeg and ffprobe. No root access needed. On Nobara these dependencies are already present.
Launch Nova Music Library from the application menu or its installed launch.sh. Source can also run with the suite Python environment.
First launch: when no library folders have been configured, the app automatically adds `~/Music` if it exists and scans it. The app also refreshes configured folders at startup. When there is no existing selection, the first displayed track is selected for artwork and details, not automatically played. The library is independent of Nova Player’s playlist. File > Add Music adds another folder. Library > Scan Library refreshes the index. Double-click a track to play. Select tracks and add to a named playlist. Columns sort numerically where appropriate; category filter supports artist, album, genre, year. Favorites are ratings of four or five stars. Export M3U exports the displayed list. Database backup is in Library menu.
Music files are read-only: metadata, lyrics, ratings and play counts are stored in the separate SQLite database, not written into tags. Artwork is extracted to a private cache. The analyzer uses QAudioBufferOutput and FFT, with fixed vertical cyan/blue/purple/red gradient and position-matched peak holds.
1.3.8: Right-click any song in the playlist to open Edit Metadata for that exact track. The existing library-only metadata editor remains unchanged; right-clicking the column headers still opens column controls.
1.3.7: Main window geometry and maximized state persist between normal closes and launches, while the window manager controls placement on Wayland.
1.3.6: Main panel widths and collapsed artwork state persist between launches. The wider, highlighted splitter grip and Library > Show Artwork & Details restore a collapsed panel; Reset Panel Widths restores the default layout.
1.3.5: Responsive playlist columns fill the viewport, with compact Time, preserved manual widths and column visibility. Search is in the sidebar; all toolbar actions are in File, Playlist and Library menus. Artwork follows the playing or paused track and returns to selected artwork when stopped. Details, lyrics and rating remain selection-based.
1.3.4: Now-playing row uses a smooth pulsing cyan-to-blue gradient with white text, independent of the selected row. The pulse follows the playing track through sorting and filtering and stops on pause or stop.
1.3.3: Wide 64-band, 16-segment LED matrix analyzer with the existing vertical color scheme, real PCM audio input, and independently colored peak-hold markers.
1.3.2: Persistent playlist sort column and direction, with deterministic title/id ordering for ties across restarts and scans.
1.3.1: Precisely centered vector play and pause icons in a circular transport button.
1.3: Black header dividers, independent left-to-right resizing, persistent column widths and a Reset column widths menu option.
1.2: Right-click any playlist column header to show or hide Artist, Album, Genre, Time, Rating and Plays. Title remains visible; preferences persist across restarts. Show all columns resets visibility.
1.1: Responsive artwork, scrollable details, brighter selection, aurora-gradient header, human-readable duration totals, and +14 dB spectrum display gain (audio volume unchanged).
Library state: ~/.local/share/nova-music-library (or XDG_DATA_HOME). Settings: NovaMusicLibrary/Aurora. App files: the suite installation under ~/.local/opt. The Library has its own data and settings.
For suite uninstallation, follow the root README. To hide only the Library, remove its nova-public-library.desktop menu entry; leave the shared installation and library database intact.
Not yet implemented: device sync, audio conversion, smart playlist rule editor, duplicate detection, bulk file tag writing, automated file watching, gapless playback, full EQ.

The existing Lyrics tab now recognizes language-qualified FFmpeg USLT tags (such as lyrics-eng) from newly scanned tracks. Library-only edits remain preserved.

1.3.9: Safely ignore queued scan and artwork callbacks once the window is closing; no changes to the library database or media files.
