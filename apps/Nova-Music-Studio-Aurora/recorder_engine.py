#!/usr/bin/env python3
"""Nova Audio Recorder — isolated application audio capture on PipeWire/PulseAudio."""
import json
import math
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import time

from PySide6.QtCore import Qt, QTimer, QProcess
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QFileDialog,
    QFrame, QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMessageBox,
    QPushButton, QProgressBar, QVBoxLayout, QWidget)

def pactl(*args):
    return subprocess.run(["pactl", *map(str, args)], check=True, text=True,
                          capture_output=True, timeout=5).stdout.strip()

def items(kind):
    return json.loads(pactl("-f", "json", "list", kind))

def sink_name(index):
    return next((s["name"] for s in items("sinks") if s["index"] == index), None)

def streams():
    return items("sink-inputs")

def label(s):
    p = s.get("properties", {})
    return f'{p.get("application.name", "Application")} — {p.get("media.name", "Playback")}   (#{s["index"]})'

def identity(s):
    p = s.get("properties", {})
    return tuple(p.get(k) for k in ("application.name", "application.process.id", "object.serial"))

# Match exact browser identities, never arbitrary substring matches or the default sink.
# (Display label, application names, process binaries, desktop/Flatpak identifiers.)
BROWSERS = {
    "firefox": ("Firefox", ("firefox", "mozilla firefox", "firefox web browser", "firefox developer edition"), ("firefox", "firefox-bin", "firefox-esr", "firefox-devedition"), ("firefox", "firefox-esr", "org.mozilla.firefox", "firefox_firefox")),
    "chromium": ("Chromium", ("chromium", "chromium browser", "chromium web browser"), ("chromium", "chromium-browser", "chrome"), ("chromium", "chromium-browser", "org.chromium.Chromium", "chromium_chromium")),
    "chrome": ("Google Chrome", ("google chrome", "google chrome beta", "google chrome dev"), ("chrome", "google-chrome", "google-chrome-stable", "google-chrome-beta", "google-chrome-unstable"), ("google-chrome", "google-chrome-stable", "com.google.Chrome")),
    "brave": ("Brave", ("brave", "brave browser", "brave web browser"), ("brave", "brave-browser", "brave-browser-stable", "chrome"), ("brave-browser", "brave-browser-stable", "com.brave.Browser")),
    "edge": ("Microsoft Edge", ("microsoft edge", "microsoft edge browser"), ("msedge", "microsoft-edge", "microsoft-edge-stable"), ("microsoft-edge", "microsoft-edge-stable", "com.microsoft.Edge")),
    "vivaldi": ("Vivaldi", ("vivaldi", "vivaldi browser"), ("vivaldi", "vivaldi-bin", "vivaldi-stable"), ("vivaldi", "vivaldi-stable", "com.vivaldi.Vivaldi")),
    "opera": ("Opera", ("opera", "opera browser"), ("opera", "opera-stable"), ("opera", "com.opera.Opera")),
    "librewolf": ("LibreWolf", ("librewolf",), ("librewolf", "librewolf-bin"), ("librewolf", "io.gitlab.librewolf-community")),
    "waterfox": ("Waterfox", ("waterfox",), ("waterfox", "waterfox-bin"), ("waterfox", "net.waterfox.waterfox")),
}
def browser_family(s):
    p = s.get("properties", {})
    app = str(p.get("application.name", "")).casefold()
    binary = Path(str(p.get("application.process.binary", ""))).name.casefold()
    appid = str(p.get("application.id", "")).casefold().removesuffix(".desktop")
    for key, (_, names, binaries, ids) in BROWSERS.items():
        if binary in binaries and (app in names or appid in {i.casefold() for i in ids}):
            return key
    return None

def installed_browsers():
    data_dirs = [Path(os.environ.get("XDG_DATA_HOME", str(Path.home()/".local/share")))]
    data_dirs += [Path(p) for p in os.environ.get("XDG_DATA_DIRS", "/usr/local/share:/usr/share").split(":") if p]
    data_dirs += [Path.home()/".local/share/flatpak/exports/share", Path("/var/lib/flatpak/exports/share"), Path("/var/lib/snapd/desktop")]
    return {key for key, (_, _, binaries, ids) in BROWSERS.items()
            if any(shutil.which(b) for b in binaries if b != "chrome" or key == "chrome")
            or any((d/"applications"/(i+".desktop")).is_file() for d in data_dirs for i in ids)}

def is_chrome(s):
    return browser_family(s) == "chrome"

class Route:
    def __init__(self, monitor=True):
        self.name = "nova_capture_" + secrets.token_hex(5)
        self.module = self.loop = self.selected = self.original = self.signature = None
        self.monitor = monitor
        self.chrome = False  # compatibility for the legacy recorder window
        self.browser = None
        self.originals = {}
        self.index = None
    def matches(self, s):
        return browser_family(s) == self.browser if self.browser else s["index"] == self.selected and identity(s) == self.signature
    def open(self, stream=None, chrome=False, monitor_sink=None, browser=None):
        self.browser = browser or ("chrome" if chrome else None)
        if self.browser is not None and self.browser not in BROWSERS:
            raise ValueError("Unknown browser audio source")
        self.chrome = self.browser == "chrome"
        default = pactl("get-default-sink")
        if stream:
            self.selected = stream["index"]
            self.original = sink_name(stream["sink"])
            self.signature = identity(stream)
        if self.browser and not self.original:
            initial = next((s for s in streams() if self.matches(s)), None)
            if initial: self.original = sink_name(initial["sink"])
        self.original = self.original or default
        try:
            self.module = pactl("load-module", "module-null-sink", "sink_name="+self.name,
                                "sink_properties=device.description=Nova_Audio_Recorder",
                                "rate=48000", "channels=2")
            if pactl("get-default-sink") == self.name:
                pactl("set-default-sink", default)
            self.index = next(s["index"] for s in items("sinks") if s["name"] == self.name)
            pactl("set-sink-volume", self.name, "100%")
            pactl("set-sink-mute", self.name, "0")
            if self.monitor:
                self.loop = pactl("load-module", "module-loopback", "source="+self.name+".monitor",
                                  "sink="+(monitor_sink or self.original), "latency_msec=50",
                                  "source_dont_move=true", "sink_dont_move=true")
            active = self.sync()
            if stream and not self.browser and not active:
                raise RuntimeError("That playback stream has ended. Refresh and select it again.")
        except Exception:
            self.close()
            raise
    def inputs(self):
        return [s for s in streams() if s["sink"] == self.index]
    def sync(self):
        all_streams = streams()
        if any(s["sink"] == self.index and not self.matches(s) for s in all_streams):
            raise RuntimeError("An unrelated playback stream entered the recording channel.")
        matching = [s for s in all_streams if self.matches(s)]
        for s in matching:
            key = (s["index"], identity(s))
            if s["sink"] != self.index:
                self.originals.setdefault(key, sink_name(s["sink"]) or self.original)
                try:
                    pactl("move-sink-input", s["index"], self.name)
                except subprocess.CalledProcessError:
                    # A browser may remove a stream between enumeration and the move.
                    if any(x["index"] == s["index"] and identity(x) == identity(s) for x in streams()):
                        raise
            else:
                self.originals.setdefault(key,self.original)
        active = self.inputs()
        if any(not self.matches(s) for s in active):
            raise RuntimeError("An unrelated playback stream entered the recording channel.")
        return active
    def close(self):
        warnings = []
        if self.module is not None:
            try:
                for s in self.inputs():
                    if not self.matches(s): continue
                    dest = self.originals.get((s["index"],identity(s)),self.original)
                    try:
                        pactl("move-sink-input", s["index"], dest or pactl("get-default-sink"))
                    except Exception as e:
                        warnings.append(str(e))
            except Exception as e:
                warnings.append(str(e))
        for m in (self.loop, self.module):
            if m is not None:
                try:
                    pactl("unload-module", m)
                except Exception as e:
                    warnings.append(str(e))
        self.loop = self.module = None
        return warnings

PEAK_PATTERN = re.compile(rb"lavfi\.astats\.Overall\.Peak_level=([^\s]+)")

def record_command(source, path, bitrate, title="", artist=""):
    # Measure the same PCM frames sent to the MP3 encoder, not a separate audio source.
    filt = "asetnsamples=n=4410:p=0,astats=metadata=1:reset=1:measure_perchannel=none:measure_overall=Peak_level,ametadata=mode=print:key=lavfi.astats.Overall.Peak_level"
    return ["ffmpeg", "-hide_banner", "-loglevel", "info", "-nostats", "-n",
            "-f", "pulse", "-i", source, "-ac", "2", "-ar", "44100",
            "-af", filt, "-c:a", "libmp3lame", "-b:a", bitrate+"k",
            "-metadata", "title="+title, "-metadata", "artist="+artist,
            "-id3v2_version", "3", str(path)]

class PeakReader:
    def __init__(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="nova-level-")
        path = Path(self.tmp.name)/"ffmpeg.log"
        self.writer = open(path,"w+b")
        self.reader = open(path,"rb")
        self.tail = b""
        self.max_peak = -math.inf
        self.last_peak = -math.inf
        self.last_audio = 0.0
    def poll(self):
        data = self.tail + self.reader.read()
        lines = data.split(b"\n")
        self.tail = lines.pop()
        values = []
        for value in PEAK_PATTERN.findall(b"\n".join(lines)):
            try: values.append(float(value))
            except ValueError: pass
        if values:
            self.last_peak = max(values)
            self.max_peak = max(self.max_peak, self.last_peak)
            if self.last_peak > -85: self.last_audio = time.monotonic()
        else:
            self.last_peak = -math.inf
        return self.last_peak
    def errors(self):
        self.writer.seek(0)
        return self.writer.read().decode(errors="replace")
    def close(self):
        self.reader.close(); self.writer.close(); self.tmp.cleanup()

def clean_name(text):
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", text).strip(" .")
    return name[:150] or time.strftime("Recording %Y-%m-%d %H-%M-%S")

# Silence is measured only at the recording edges. Never remove internal pauses.
SILENCE_LEVEL_DB = -70
SILENCE_MIN_SECONDS = 0.35
EDGE_TOLERANCE = 0.12
PACKET_MARGIN = 0.03

def probe_duration(path):
    command = ["ffprobe", "-v", "error", "-show_entries", "format=duration",
               "-of", "default=noprint_wrappers=1:nokey=1", str(path)]
    duration = float(subprocess.check_output(command, text=True, timeout=15).strip())
    if not math.isfinite(duration) or duration <= 0:
        raise RuntimeError("Recording duration is invalid.")
    return duration

def edge_silences(path):
    duration = probe_duration(path)
    proc = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path),
                           "-af", f"silencedetect=noise={SILENCE_LEVEL_DB}dB:d={SILENCE_MIN_SECONDS}",
                           "-f", "null", "-"],
                          capture_output=True, text=True, timeout=120, check=True)
    intervals = []
    start = None
    for line in proc.stderr.splitlines():
        m = re.search(r"silence_start:\s*([-+\d.eE]+)", line)
        if m:
            start = float(m.group(1))
            continue
        m = re.search(r"silence_end:\s*([-+\d.eE]+)", line)
        if m and start is not None:
            intervals.append((max(0.0,start),float(m.group(1))))
            start = None
    if start is not None:
        intervals.append((max(0.0,start),duration))
    leading = 0.0
    trailing = duration
    if intervals and intervals[0][0] <= 0.002:
        leading = min(duration, intervals[0][1])
    if intervals and intervals[-1][1] >= duration - EDGE_TOLERANCE:
        trailing = max(0.0, intervals[-1][0])
    return duration, leading, trailing

def trim_recorded_mp3(path, destination, trim_start=True, trim_end=True, start_pad=.5, end_pad=1.0):
    """Return (path to finalize, seconds removed at start, seconds removed at end).
    The source stays intact; stream copy preserves the existing encoded audio."""
    if not (trim_start or trim_end):
        return path, 0.0, 0.0
    duration, leading, trailing = edge_silences(path)
    if leading >= trailing:
        return path, 0.0, 0.0
    start = max(0.0, leading - max(0.0, start_pad) - PACKET_MARGIN) if trim_start else 0.0
    end = min(duration, trailing + max(0.0, end_pad) + PACKET_MARGIN) if trim_end else duration
    if start <= PACKET_MARGIN: start = 0.0
    if duration - end <= PACKET_MARGIN: end = duration
    if start == 0.0 and end == duration:
        return path, 0.0, 0.0
    if end - start <= PACKET_MARGIN:
        raise RuntimeError("Trimming would leave no audio.")
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-n", "-i", str(path),
           "-ss", f"{start:.6f}", "-t", f"{end-start:.6f}", "-map", "0:a:0",
           "-map_metadata", "0", "-c:a", "copy", "-id3v2_version", "3", str(destination)]
    subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=120)
    written = probe_duration(destination)
    if abs(written - (end-start)) > 0.16:
        raise RuntimeError("Trimmed MP3 duration did not match the requested range.")
    return destination, start, duration-end


class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Nova Audio Recorder 1.2")
        self.resize(740, 860)
        self.setMinimumWidth(570)
        self.route = self.proc = self.log = self.partial = self.target = None
        self.peaks = None
        self.subscription = QProcess(self)
        self.subscription.readyReadStandardOutput.connect(self.on_audio_event)
        self.started = 0
        self.available = {}
        root = QWidget(); self.setCentralWidget(root)
        layout = QVBoxLayout(root); layout.setContentsMargins(26,26,26,26); layout.setSpacing(13)
        top=QHBoxLayout()
        title=QLabel("Nova Audio Recorder"); title.setObjectName("heading"); top.addWidget(title)
        top.addStretch(); self.state=QLabel("● READY"); self.state.setObjectName("state"); top.addWidget(self.state)
        layout.addLayout(top)
        subtitle=QLabel("Record a single application's playback directly to MP3.")
        subtitle.setObjectName("muted"); layout.addWidget(subtitle)
        layout.addWidget(QLabel("Audio source"))
        row=QHBoxLayout()
        self.source=QComboBox(); self.source.setMinimumContentsLength(25)
        row.addWidget(self.source,1)
        self.refresh_button=QPushButton("Refresh"); self.refresh_button.clicked.connect(self.refresh); row.addWidget(self.refresh_button)
        layout.addLayout(row)
        tip=QLabel("Chrome can be selected before playback. Only Chrome audio is routed; audio from other Chrome tabs may also be included.")
        tip.setWordWrap(True); tip.setObjectName("muted"); layout.addWidget(tip)
        self.listen=QCheckBox("Keep listening through my speakers"); self.listen.setChecked(True); layout.addWidget(self.listen)
        line=QFrame(); line.setFrameShape(QFrame.Shape.HLine); layout.addWidget(line)
        layout.addWidget(QLabel("Song title / file name"))
        self.title=QLineEdit(); self.title.setPlaceholderText("Enter a title (optional)"); layout.addWidget(self.title)
        row=QHBoxLayout()
        a=QVBoxLayout(); a.addWidget(QLabel("Artist (optional)")); self.artist=QLineEdit(); self.artist.setPlaceholderText("Artist"); a.addWidget(self.artist); row.addLayout(a,2)
        b=QVBoxLayout(); b.addWidget(QLabel("MP3 quality")); self.quality=QComboBox(); self.quality.addItems(["320", "256", "192", "128"]); b.addWidget(self.quality); row.addLayout(b,1)
        layout.addLayout(row)
        layout.addWidget(QLabel("Save to"))
        row=QHBoxLayout(); self.folder=QLineEdit(str(Path.home()/"Downloads")); row.addWidget(self.folder,1)
        browse=QPushButton("Browse…"); browse.clicked.connect(self.choose_folder); row.addWidget(browse); self.browse=browse; layout.addLayout(row)
        trim_heading=QLabel("Automatic silence trimming"); trim_heading.setObjectName("muted"); layout.addWidget(trim_heading)
        trim_row=QHBoxLayout()
        self.trim_start=QCheckBox("Beginning"); self.trim_start.setChecked(True); trim_row.addWidget(self.trim_start)
        self.start_pad=QComboBox()
        for n in (0,0.25,0.5,1,2): self.start_pad.addItem(f"{n:g} s kept",float(n))
        self.start_pad.setCurrentIndex(2); trim_row.addWidget(self.start_pad,1)
        self.trim_end=QCheckBox("End"); self.trim_end.setChecked(True); trim_row.addWidget(self.trim_end)
        self.end_pad=QComboBox()
        for n in (0,0.25,0.5,1,2): self.end_pad.addItem(f"{n:g} s kept",float(n))
        self.end_pad.setCurrentIndex(3); trim_row.addWidget(self.end_pad,1)
        layout.addLayout(trim_row)
        self.trim_start.toggled.connect(self.start_pad.setEnabled); self.trim_end.toggled.connect(self.end_pad.setEnabled)
        self.clock=QLabel("00:00:00"); self.clock.setAlignment(Qt.AlignmentFlag.AlignCenter); self.clock.setObjectName("clock"); layout.addWidget(self.clock)
        meter_row = QHBoxLayout()
        meter_row.addWidget(QLabel("Input level"))
        self.meter_text = QLabel("No signal"); self.meter_text.setObjectName("muted")
        meter_row.addStretch(); meter_row.addWidget(self.meter_text)
        layout.addLayout(meter_row)
        self.meter = QProgressBar(); self.meter.setRange(0, 600); self.meter.setValue(0); self.meter.setTextVisible(False)
        self.meter.setFixedHeight(15); layout.addWidget(self.meter)
        row=QHBoxLayout()
        self.start=QPushButton("●  Record"); self.start.setObjectName("record"); self.start.clicked.connect(self.begin); row.addWidget(self.start,1)
        self.stop=QPushButton("■  Stop & Save"); self.stop.setObjectName("stop"); self.stop.clicked.connect(self.finish); self.stop.setEnabled(False); row.addWidget(self.stop,1)
        layout.addLayout(row)
        self.status=QLabel("Choose an active playback stream."); self.status.setWordWrap(True); self.status.setObjectName("muted"); layout.addWidget(self.status)
        self.open_folder=QPushButton("Open output folder"); self.open_folder.clicked.connect(self.open_output); layout.addWidget(self.open_folder)
        layout.addStretch()
        self.timer=QTimer(self); self.timer.setInterval(250); self.timer.timeout.connect(self.tick)
        self.refresh()
    def refresh(self):
        old=self.source.currentData()
        self.source.clear(); self.available={}
        try:
            self.source.addItem("Google Chrome — follow playback", "chrome")
            self.available["chrome"] = None
            for s in streams():
                if is_chrome(s): continue
                self.available[s["index"]]=s
                self.source.addItem(label(s),s["index"])
            index=self.source.findData(old)
            if index>=0: self.source.setCurrentIndex(index)
            else: self.source.setCurrentIndex(0)
            self.start.setEnabled(bool(self.available))
            self.status.setText("Select Chrome and click Record, then play your audio. Watch the input level.")
        except Exception as e:
            self.status.setText(str(e)); self.start.setEnabled(False)
    def choose_folder(self):
        path=QFileDialog.getExistingDirectory(self,"Save recordings",self.folder.text())
        if path: self.folder.setText(path)
    def open_output(self):
        path=Path(self.folder.text()).expanduser()
        if path.is_dir(): subprocess.Popen(["xdg-open",str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    def controls(self, recording):
        for w in (self.source,self.refresh_button,self.listen,self.title,self.artist,self.quality,self.folder,self.browse,self.start,self.trim_start,self.trim_end,self.start_pad,self.end_pad):
            w.setEnabled(not recording)
        self.start_pad.setEnabled(not recording and self.trim_start.isChecked())
        self.end_pad.setEnabled(not recording and self.trim_end.isChecked())
        self.stop.setEnabled(recording)
        self.state.setText("● RECORDING" if recording else "● READY")
        self.state.setStyleSheet("color:#ff818c;" if recording else "color:#8de9cd;")
    def begin(self):
        try:
            folder=Path(self.folder.text()).expanduser()
            if not folder.is_dir(): raise RuntimeError("Choose an existing output folder.")
            chrome = self.source.currentData() == "chrome"
            stream=self.available.get(self.source.currentData())
            if not chrome and not stream: raise RuntimeError("Refresh and choose an active audio stream.")
            title=self.title.text().strip()
            stem=clean_name(title)
            self.target=folder/(stem+".mp3")
            n=2
            while self.target.exists():
                self.target=folder/(stem+f" ({n}).mp3"); n+=1
            self.partial=folder/("."+self.target.stem+".recording-"+secrets.token_hex(4)+".mp3")
            self.route=Route(self.listen.isChecked()); self.route.open(stream,chrome=chrome)
            self.peaks=PeakReader()
            self.proc=subprocess.Popen(record_command(self.route.name+".monitor",self.partial,self.quality.currentText(),title,self.artist.text().strip()),
                                        stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=self.peaks.writer)
            self.started=time.monotonic(); self.clock.setText("00:00:00"); self.controls(True)
            self.status.setText("Recording to "+self.target.name+" — play or restart your audio now.")
            self.subscription.start("pactl", ["subscribe"])
            self.timer.start()
        except Exception as e:
            if self.proc: self.proc.terminate(); self.proc.wait(); self.proc=None
            if self.route: self.route.close(); self.route=None
            if self.peaks: self.peaks.close(); self.peaks=None
            self.controls(False); self.refresh()
            self.status.setText("Could not start: "+str(e))
    def on_audio_event(self):
        data=bytes(self.subscription.readAllStandardOutput())
        if self.proc and b"Event 'new' on sink-input" in data:
            try: self.route.sync()
            except Exception as e: self.finish("Audio connection lost: "+str(e))
    def tick(self):
        if not self.proc: return
        seconds=int(time.monotonic()-self.started)
        self.clock.setText(f"{seconds//3600:02}:{seconds//60%60:02}:{seconds%60:02}")
        if self.proc.poll() is not None:
            self.finish("FFmpeg ended unexpectedly."); return
        try:
            active=self.route.sync()
            peak=self.peaks.poll()
            self.meter.setValue(max(0,min(600,int((peak+60)*10))) if math.isfinite(peak) else 0)
            self.meter_text.setText(f"{peak:.1f} dBFS" if math.isfinite(peak) and peak > -85 else "No signal")
            if not active:
                self.status.setText("Waiting for playback — Chrome will reconnect automatically." if self.route.chrome else "Source disconnected. Stop & Save, then refresh.")
            elif time.monotonic()-self.peaks.last_audio > 2:
                self.status.setText("No audio detected. Check playback and volume before continuing.")
            else:
                self.status.setText("Recording to "+self.target.name)
        except Exception as e:
            self.finish("Audio connection lost: "+str(e))
    def finish(self, warning=None):
        if not self.proc: return
        self.timer.stop()
        proc=self.proc; self.proc=None
        self.subscription.terminate()
        if not self.subscription.waitForFinished(500): self.subscription.kill(); self.subscription.waitForFinished(500)
        try:
            if proc.poll() is None:
                proc.stdin.write(b"q"); proc.stdin.flush()
                proc.wait(timeout=5)
        except (OSError, subprocess.TimeoutExpired):
            proc.terminate()
            try: proc.wait(timeout=3)
            except subprocess.TimeoutExpired: proc.kill(); proc.wait()
            warning=warning or "Recorder was interrupted."
        finally:
            if proc.stdin: proc.stdin.close()
            route_warnings=self.route.close() if self.route else []
            self.route=None
        self.peaks.poll()
        max_peak=self.peaks.max_peak
        errors=self.peaks.errors(); self.peaks.close(); self.peaks=None
        if max_peak <= -85 and not warning:
            warning="No audible audio was detected. Recording was not finalized."
        self.meter.setValue(0); self.meter_text.setText("No signal")
        self.controls(False); self.refresh()
        try:
            if proc.returncode==0 and not warning and self.partial.exists() and self.partial.stat().st_size>0:
                final_source = self.partial
                trim_note = ""
                if self.trim_start.isChecked() or self.trim_end.isChecked():
                    self.state.setText("● SAVING"); self.status.setText("Checking silence at the recording edges…")
                    self.state.repaint(); self.status.repaint()
                    trimmed=self.partial.with_name(self.partial.stem+"-trimmed.mp3")
                    try:
                        final_source, first, last = trim_recorded_mp3(
                            self.partial, trimmed, self.trim_start.isChecked(),
                            self.trim_end.isChecked(), self.start_pad.currentData(), self.end_pad.currentData())
                        if first or last: trim_note=f" — trimmed {first:.2f} s beginning, {last:.2f} s end."
                        else: trim_note=" — no excess edge silence."
                    except Exception as e:
                        final_source=self.partial
                        trim_note=" — trim failed; original audio saved ("+str(e)+")."
                # A hard link makes finalization atomic and never overwrites another file.
                os.link(final_source,self.target)
                if final_source != self.partial: final_source.unlink()
                self.partial.unlink()
                self.state.setText("● READY")
                self.status.setText("Saved: "+str(self.target)+trim_note)
            else:
                self.status.setText((warning or ("FFmpeg failed (see final lines): "+ "\n".join(errors.splitlines()[-3:])) or "No audio saved.")+(" Partial file: "+str(self.partial) if self.partial.exists() else ""))
        except OSError as e:
            self.state.setText("● READY")
            self.status.setText("Could not finalize: "+str(e)+" — partial file: "+str(self.partial))
        if route_warnings: self.status.setText(self.status.text()+"  Audio cleanup warning: "+"; ".join(route_warnings))
    def closeEvent(self,event):
        if self.proc:
            self.finish()
        event.accept()

STYLE = """
QWidget { background:#121827; color:#e9edf6; font-size:15px; }
QLabel#heading {font-size:26px; font-weight:700; color:#f2f5ff;}
QLabel#muted {color:#aebbd1; font-size:14px;}
QLabel#state {color:#8de9cd; font-size:13px; font-weight:700;}
QLabel#clock {font-size:46px; color:#9edcff; font-weight:600; padding:9px;}
QLineEdit,QComboBox {background:#1e293b; border:1px solid #42516b; border-radius:7px; padding:9px;}
QPushButton {background:#26364d; border:1px solid #435773; border-radius:7px; padding:10px 16px;}
QPushButton:hover {background:#344b69;}
QPushButton#record {background:#a32443; border-color:#c8516d; font-size:19px; font-weight:600; padding:13px;}
QPushButton#stop {background:#304a67; font-size:19px; font-weight:600; padding:13px;}
QPushButton:disabled {background:#202b3d; color:#69778d; border-color:#29394e;}
QFrame {color:#42516b;}
QCheckBox {spacing:9px;}
QProgressBar {background:#26364d; border:1px solid #42516b; border-radius:5px;}
QProgressBar::chunk {background:#8de9cd; border-radius:4px;}
"""
def main():
    app=QApplication(sys.argv)
    app.setStyle("Fusion"); app.setStyleSheet(STYLE)
    window=Window(); window.show()
    sys.exit(app.exec())

if __name__=="__main__":
    main()
