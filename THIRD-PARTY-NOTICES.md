# Third-party dependency notices
Nova's original source is GPL-3.0-or-later. This source distribution does not redistribute dependency binaries or source. The dependency installation uses the distribution repositories and normal Python package provider. Each dependency retains its own licenses, terms and copyright notices.

| Dependency | License family | Upstream |
|---|---|---|
| CPython | PSF and bundled third-party notices | https://www.python.org/psf/license/ |
| PySide6 / Shiboken / Qt | LGPLv3, GPLv3, commercial options; module-specific terms | https://doc.qt.io/qtforpython-6/ |
| NumPy | BSD-3-Clause and included permissive components | https://numpy.org/doc/stable/license.html |
| Pillow | MIT-CMU and bundled notices | https://github.com/python-pillow/Pillow |
| Mutagen | GPL-2.0-or-later | https://github.com/quodlibet/mutagen |
| FFmpeg / FFprobe | LGPL or GPL depending on build; codec-specific conditions | https://ffmpeg.org/legal.html |
| GStreamer / PyGObject | principally LGPL; plugin-specific terms | https://gstreamer.freedesktop.org/documentation/frequently-asked-questions/licensing.html |
| VLC / libVLC | GPL/LGPL and module-specific terms | https://www.videolan.org/ |
| PipeWire / PulseAudio | primarily MIT / LGPL; component-specific | https://pipewire.org/ / https://www.freedesktop.org/wiki/Software/PulseAudio/ |

This release includes no bundled multimedia runtimes, package archives or third-party codecs. If a future release contains binaries, perform an exact-version dependency inventory, corresponding-source and license-notice review, plus codec/patent review as applicable.

This document is a starting inventory rather than an exhaustive legal compliance determination.
