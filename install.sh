#!/usr/bin/env bash
# Nova Music Suite 1.0.1 source installer; no bundled runtime or RPMs.
set -euo pipefail
here="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
if [[ "$(uname -s)" != Linux ]]; then echo "Linux is required."; exit 1; fi
if [[ $# -gt 1 || ( $# -eq 1 && "$1" != --check ) ]]; then echo "Usage: bash install.sh [--check]"; exit 2; fi
check_only=false
[[ ${1:-} == --check ]] && check_only=true
if [[ $EUID == 0 && "$check_only" == false ]]; then echo "Run as your normal desktop user, not root."; exit 1; fi
ID=unknown; ID_LIKE=
if [[ -r /etc/os-release ]]; then . /etc/os-release; fi
family=unknown; packages=(); missing=()
case " $ID $ID_LIKE " in
  *" ubuntu "*|*" linuxmint "*|*" debian "*) family=apt
    packages=(python3 python3-venv ffmpeg pulseaudio-utils python3-gi gir1.2-gstreamer-1.0 gstreamer1.0-plugins-base gstreamer1.0-plugins-good libvlc5 vlc-plugin-base libxcb-cursor0 libxkbcommon-x11-0 libegl1 libgl1 desktop-file-utils)
    for pkg in "${packages[@]}"; do
      [[ "$(dpkg-query -W -f='${db:Status-Status}' "$pkg" 2>/dev/null || true)" == installed ]] || missing+=("$pkg")
    done ;;
  *" fedora "*|*" nobara "*) family=dnf
    packages=(python3 python3-pip pulseaudio-utils python3-gobject-base gstreamer1-plugins-base gstreamer1-plugins-good vlc-libs vlc-plugins-base libxcb xcb-util-cursor libxkbcommon-x11 mesa-libEGL mesa-libGL desktop-file-utils)
    if ! command -v ffmpeg >/dev/null || ! command -v ffprobe >/dev/null; then packages+=(ffmpeg-free); fi
    for pkg in "${packages[@]}"; do rpm -q "$pkg" >/dev/null 2>&1 || missing+=("$pkg"); done ;;
esac
printf 'Detected distribution: %s (package family: %s)\n' "$ID" "$family"
if (("${#missing[@]}")); then
  printf 'Missing system packages: %s\n' "${missing[*]}"
  if "$check_only"; then echo 'Check only: no changes made.'; exit 1; fi
  if [[ ! -t 0 ]]; then echo 'Run interactively to approve system package installation.'; exit 1; fi
  read -r -p "Install these packages from your distribution's repositories? [y/N] " answer
  case "$answer" in
    y|Y|yes|YES) ;;
    *) echo "No system packages installed. See README.md."; exit 1 ;;
  esac
  if [[ "$family" == apt ]]; then sudo apt-get update; sudo apt-get install -- "${missing[@]}";
  else sudo dnf install -- "${missing[@]}"; fi
elif [[ "$family" == unknown ]]; then
  echo 'Unrecognized distribution: automatic system package installation is unavailable. See README.md.'
else
  echo 'Required system packages are installed.'
fi
for cmd in python3 ffmpeg ffprobe pactl parec; do
 command -v "$cmd" >/dev/null || { echo "Missing $cmd. See README.md for distribution dependencies."; exit 1; }
done
python3 -c 'import sys, venv; assert sys.version_info >= (3,10), "Python 3.10+ required"'
encoders="$(ffmpeg -hide_banner -encoders 2>/dev/null)"
devices="$(ffmpeg -hide_banner -devices 2>/dev/null)"
grep -Eq '[[:space:]]libmp3lame[[:space:]]' <<< "$encoders" || { echo 'FFmpeg needs the libmp3lame MP3 encoder. See README.md; existing multimedia packages will not be replaced automatically.'; exit 1; }
grep -Eq '[[:space:]]pulse[[:space:]]' <<< "$devices" || { echo 'FFmpeg needs PulseAudio input support. See README.md.'; exit 1; }
if "$check_only"; then echo 'System prerequisite check passed; no changes made.'; exit 0; fi
opt="$HOME/.local/opt"
menu="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
mkdir -p "$opt" "$menu"
dest="$(mktemp -d "$opt/Nova-Music-Suite-1.0.1.XXXXXX")"
cp -R "$here/apps" "$dest/apps"
cp "$here/README.md" "$here/LICENSE" "$here/THIRD-PARTY-NOTICES.md" "$here/requirements.txt" "$here/VERSION" "$here/CHANGELOG.md" "$here/TESTING.md" "$dest/"
python3 -m venv --system-site-packages "$dest/.venv"
"$dest/.venv/bin/python" -m pip install --disable-pip-version-check -r "$dest/requirements.txt"
"$dest/.venv/bin/python" - <<'PY'
import numpy, mutagen
from PIL import Image
from PySide6.QtCore import qVersion
from PySide6.QtWidgets import QApplication
from PySide6.QtMultimedia import QAudioBufferOutput
from PySide6.QtQml import QQmlApplicationEngine
print("Python dependencies verified; Qt", qVersion())
PY
write_entry(){
  local id="$1" folder="$2" name="$3" icon="$4" category="$5" args="$6" mime="${7:-}"
  local entry="$menu/nova-public-$id.desktop"
  if [[ -e "$entry" ]]; then
    mkdir -p "$dest/previous-launchers"
    cp -p "$entry" "$dest/previous-launchers/"
  fi
  cat > "$entry" <<EOF
[Desktop Entry]
Type=Application
Name=$name
Exec="$dest/apps/$folder/launch.sh"$args
Icon=$dest/apps/$folder/$icon
Path=$dest/apps/$folder
Terminal=false
Categories=$category
StartupNotify=true
EOF
  if [[ -n "$mime" ]]; then printf 'MimeType=%s\n' "$mime" >> "$entry"; fi
}
write_entry studio Nova-Music-Studio-Aurora "Nova Music Studio - Aurora" aurora.svg "AudioVideo;Audio;AudioVideoEditing;" ""
write_entry player Nova-Player "Nova Player" nova-player.svg "AudioVideo;Audio;Player;" " %F" "audio/mpeg;audio/flac;audio/x-flac;audio/wav;audio/x-wav;audio/ogg;audio/opus;audio/x-opus+ogg;audio/mp4;audio/aac;audio/x-aiff;audio/x-ms-wma;audio/x-ape;audio/x-wavpack;audio/x-mpegurl;application/vnd.apple.mpegurl;"
write_entry cinema Nova-Cinema "Nova Cinema" nova-cinema.svg "AudioVideo;Video;Player;" " %F" "video/mp4;video/x-m4v;video/x-matroska;video/x-msvideo;video/quicktime;video/webm;video/mpeg;video/mp2t;video/x-ms-wmv;video/x-flv;video/ogg;video/3gpp;video/3gpp2;video/x-ms-asf;"
write_entry library Nova-Music-Library "Nova Music Library" nova-library.svg "AudioVideo;Audio;Player;" ""
command -v update-desktop-database >/dev/null && update-desktop-database "$menu" || true
printf '\nInstalled Nova Music Suite 1.0.1 at %s\n' "$dest"
echo "Previous suite application folders and user media were not changed. Existing public menu entries were updated; their prior copies, if any, are under previous-launchers in this installation."
