#!/usr/bin/env python3
"""Nova Cinema 1.0.1 — local video playback using Qt Multimedia / FFmpeg."""
import os, sys, json, re, tempfile, base64
from pathlib import Path
os.environ.setdefault("QT_MEDIA_BACKEND","ffmpeg")
os.environ.setdefault("QT_QUICK_CONTROLS_STYLE","Basic")
from PySide6.QtCore import QObject, Signal, Slot, Property, QUrl, QTimer, Qt
from PySide6.QtGui import QIcon, QImage
from PySide6.QtCore import QBuffer, QIODevice
from mutagen import File as TagFile
from PySide6.QtWidgets import QApplication, QFileDialog
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput, QMediaMetaData, QVideoSink

HERE=Path(__file__).resolve().parent
VERSION="1.0.1"
VIDEO={".mp4",".m4v",".mkv",".avi",".mov",".webm",".mpeg",".mpg",".mpe",".m2v",".ts",".m2ts",".mts",".wmv",".asf",".flv",".ogv",".3gp",".3g2",".vob",".divx",".rm",".rmvb",".f4v",".mxf",".nut",".mp3",".m4a",".aac",".flac",".wav",".ogg",".opus",".wma"}
def stamp(ms):
    s=max(0,int(ms)//1000); h,s=divmod(s,3600); m,s=divmod(s,60)
    return f"{h}:{m:02}:{s:02}" if h else f"{m:02}:{s:02}"
def read_subtitles(path):
    text=Path(path).read_text(encoding="utf-8-sig",errors="replace").replace("\r\n","\n")
    def ms(v):
        p=v.replace(",",".").split(":")
        return int(round(sum(float(x)*60**i for i,x in enumerate(reversed(p)))*1000))
    cues=[]
    for block in re.split(r"\n\s*\n",text):
        rows=block.splitlines()
        for i,row in enumerate(rows):
            match=re.match(r"^\s*((?:\d+:)?\d{2}:\d{2}[,.]\d{3})\s*-->\s*((?:\d+:)?\d{2}:\d{2}[,.]\d{3})",row)
            if match:
                caption=re.sub(r"<[^>]+>","", "\n".join(rows[i+1:])).strip()
                if caption:cues.append((ms(match[1]),ms(match[2]),caption))
                break
    return sorted(cues)

class Cinema(QObject):
    changed=Signal();queueChanged=Signal();positionChanged=Signal();tracksChanged=Signal();captionChanged=Signal();nativeSize=Signal(int,int)
    def __init__(self):
        super().__init__()
        self.media=QMediaPlayer(self);self.audio=QAudioOutput(self);self.media.setAudioOutput(self.audio)
        self.config=Path(os.environ.get("NOVA_CINEMA_CONFIG",str(Path.home()/".config/NovaCinema/state.json")))
        self._queue=[];self._index=-1;self._resume={};self._resume_pending=None;self._theme="Aurora";self._rate=1.;self._volume=65;self._muted=False
        self._status="Ready";self._caption="";self._cues=[];self._external="";self._external_active=False;self._subtitle_delay=0
        self._closed=False;self._completed=False;self._switching=False;self._remember=True;self._last_media="";self._size_pending=False;self._art=""
        self.media.positionChanged.connect(self.on_position)
        self.media.durationChanged.connect(lambda *_:self._on_duration())
        self.media.seekableChanged.connect(lambda *_:self._on_duration())
        self.media.playbackStateChanged.connect(lambda *_:self.changed.emit())
        self.media.mediaStatusChanged.connect(self.on_status)
        self.media.errorOccurred.connect(self.on_error)
        self.media.tracksChanged.connect(self.tracksChanged.emit)
        self.media.activeTracksChanged.connect(self.tracksChanged.emit)
        self.media.metaDataChanged.connect(self.changed.emit)
        self.media.hasVideoChanged.connect(lambda *_:self.changed.emit())
        self.load_settings()
        self.audio.setVolume(self._volume/100.);self.audio.setMuted(self._muted);self.media.setPlaybackRate(self._rate)
        self.timer=QTimer(self);self.timer.setInterval(5000);self.timer.timeout.connect(self.persist);self.timer.start()
    def read_art(self,path):
        try:
            f=TagFile(path)
            if f is None:return ""
            pictures=list(getattr(f,"pictures",[]) or [])
            tags=f.tags or {}
            if hasattr(tags,"getall"):pictures+=tags.getall("APIC")
            pictures.sort(key=lambda x:getattr(x,"type",0)!=3)
            raw=pictures[0].data if pictures else None
            if raw is None and tags.get("covr"):raw=bytes(tags["covr"][0])
            if raw is None and tags.get("metadata_block_picture"):
                from mutagen.flac import Picture
                raw=Picture(base64.b64decode(tags["metadata_block_picture"][0])).data
            if not raw:return ""
            img=QImage.fromData(raw)
            if img.isNull():return ""
            img=img.scaled(1600,1600,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation)
            buf=QBuffer();buf.open(QIODevice.OpenModeFlag.WriteOnly);img.save(buf,"PNG")
            return "data:image/png;base64,"+base64.b64encode(bytes(buf.data())).decode("ascii")
        except Exception:return ""
    @Property(str,notify=changed)
    def artwork(self):return self._art if self.path() and (Path(self.path()).suffix.lower() in {".mp3",".m4a",".aac",".flac",".wav",".ogg",".opus",".wma"} or not self.media.hasVideo()) else ""
    @Property("QVariantMap",notify=changed)
    def state(self):
        path=self.path()
        data=self.media.metaData()
        res=data.value(QMediaMetaData.Key.Resolution)
        detail=""
        if res and hasattr(res,"width") and res.width()>0:detail=f"{res.width()} × {res.height()}"
        return dict(index=self._index,path=path,title=Path(path).name if path else "No video selected",playing=self.media.playbackState()==QMediaPlayer.PlaybackState.PlayingState,
                    paused=self.media.playbackState()==QMediaPlayer.PlaybackState.PausedState,duration=self.media.duration(),seekable=self.media.isSeekable(),
                    volume=self._volume,muted=self._muted,rate=self._rate,theme=self._theme,status=self._status,detail=detail,remember=self._remember,
                    external=self._external,externalActive=self._external_active,subtitleDelay=self._subtitle_delay)
    @Property("QVariantList",notify=queueChanged)
    def queue(self):return self._queue
    @Property(int,notify=positionChanged)
    def position(self):return self.media.position()
    @Property(str,notify=positionChanged)
    def elapsed(self):return stamp(self.media.position())
    @Property(str,notify=changed)
    def total(self):return stamp(self.media.duration())
    @Property(str,notify=captionChanged)
    def caption(self):return self._caption
    def track_label(self,track,index,prefix):
        values=[]
        for key in (QMediaMetaData.Key.Title,QMediaMetaData.Key.Language,QMediaMetaData.Key.AudioCodec):
            try:
                v=track.stringValue(key)
                if v and v not in values and v.lower() not in ("unknown","any language","undetermined"):values.append(v)
            except Exception:pass
        return f"{prefix} {index+1}"+(" · "+ " · ".join(values) if values else "")
    @Property("QVariantList",notify=tracksChanged)
    def audioOptions(self):
        return [self.track_label(t,i,"Audio") for i,t in enumerate(self.media.audioTracks())] or ["No audio"]
    @Property(int,notify=tracksChanged)
    def audioIndex(self):return max(0,self.media.activeAudioTrack())
    @Property("QVariantList",notify=tracksChanged)
    def subtitleOptions(self):
        items=["Subtitles off"]+[self.track_label(t,i,"Subtitle") for i,t in enumerate(self.media.subtitleTracks())]
        if self._external:items.append("External · "+Path(self._external).name)
        return items
    @Property(int,notify=tracksChanged)
    def subtitleIndex(self):
        return len(self.media.subtitleTracks())+1 if self._external_active else max(0,self.media.activeSubtitleTrack()+1)
    def path(self):
        return self._queue[self._index]["path"] if 0<=self._index<len(self._queue) else ""
    def item(self,p):
        p=Path(p).expanduser().resolve()
        return dict(path=str(p),title=p.name,format=p.suffix.upper().lstrip("."))
    def load_settings(self):
        try:
            d=json.loads(self.config.read_text());self._resume={str(k):max(0,int(v)) for k,v in d.get("resume",{}).items()}
            self._queue=[self.item(p) for p in d.get("queue",[]) if Path(p).is_file()];self._volume=max(0,min(100,int(d.get("volume",65))))
            self._theme=d.get("theme","Aurora") if d.get("theme") in ("Aurora","Ember","Ice") else "Aurora"
            self._remember=bool(d.get("remember",True))
            self._rate=max(.25,min(3.,float(d.get("rate",1.))))
        except (OSError,ValueError,TypeError):pass
    def remember_position(self):
        p=self.path()
        if self.media.playbackState()==QMediaPlayer.PlaybackState.StoppedState:return
        if self._remember and p and not self._completed and not self._switching and self._resume_pending is None:
            pos=self.media.position();dur=self.media.duration()
            if pos>=2000 and (dur<=0 or pos<dur-1500):self._resume[p]=pos
            elif pos>=0 and dur>0 and (pos<2000 or pos>=dur-1500):self._resume.pop(p,None)
    @Slot()
    def persist(self):
        if self._closed:return
        self.remember_position()
        d=dict(queue=[x["path"] for x in self._queue],resume=self._resume,volume=self._volume,theme=self._theme,rate=self._rate,remember=self._remember)
        try:
            self.config.parent.mkdir(parents=True,exist_ok=True)
            fd,tmp=tempfile.mkstemp(dir=self.config.parent,prefix=".nova-cinema-")
            with os.fdopen(fd,"w") as f:json.dump(d,f,indent=2)
            os.replace(tmp,self.config)
        except OSError as e:self._status="Settings could not be saved: "+str(e);self.changed.emit()
    @Slot(QObject)
    def attachVideo(self,sink):
        if isinstance(sink,QVideoSink):
            self.media.setVideoSink(sink);sink.videoFrameChanged.connect(self.on_frame)
    def on_frame(self,frame):
        if self._size_pending and not self.artwork and frame.isValid() and frame.width()>0 and frame.height()>0:
            self._size_pending=False;self.nativeSize.emit(frame.width(),frame.height())
    def clean_paths(self,paths):
        found=[];seen={x["path"] for x in self._queue}
        for raw in paths:
            p=Path(raw).expanduser()
            candidates=sorted(x for x in p.rglob("*") if x.is_file() and x.suffix.lower() in VIDEO) if p.is_dir() else [p]
            for f in candidates:
                if f.is_file():
                    item=self.item(f)
                    if item["path"] not in seen:seen.add(item["path"]);found.append(item)
        return found
    def add_paths(self,paths,play=True):
        items=self.clean_paths(paths);old=len(self._queue)
        if items:self._queue.extend(items);self.queueChanged.emit()
        if play and paths:
            target=str(Path(paths[0]).expanduser().resolve())
            idx=next((i for i,x in enumerate(self._queue) if x["path"]==target),old if items else -1)
            if idx>=0:self.playIndex(idx)
        self.persist()
    @Slot()
    def openFiles(self):
        paths,_=QFileDialog.getOpenFileNames(None,"Open videos",str(Path.home()),"Media files ("+" ".join("*"+x for x in sorted(VIDEO))+");;All files (*)")
        if paths:self.add_paths(paths)
    @Slot()
    def addFolder(self):
        folder=QFileDialog.getExistingDirectory(None,"Add a video folder",str(Path.home()))
        if folder:self.add_paths([folder],self._index<0)
    @Slot("QVariantList")
    def addUrls(self,urls):
        paths=[]
        for u in urls:
            q=u if isinstance(u,QUrl) else QUrl(str(u))
            if q.isLocalFile():paths.append(q.toLocalFile())
        if paths:self.add_paths(paths)
    def select(self,index,play=True):
        if not 0<=index<len(self._queue):return
        self.remember_position();self._switching=True
        self.media.stop();self._index=index;self._completed=False;self._size_pending=True
        self._cues=[];self._external="";self._external_active=False;self._subtitle_delay=0;self._caption=""
        self.captionChanged.emit()
        path=self.path();self._art=self.read_art(path);self._resume_pending=self._resume.get(path,0) if self._remember else 0
        self._status="Opening video…";self.media.setSource(QUrl.fromLocalFile(path))
        self.media.setPlaybackRate(self._rate);self._switching=False
        self.tracksChanged.emit();self.changed.emit()
        if play:self.media.play()
        self.apply_resume();self.persist()
    @Slot(int)
    def playIndex(self,index):self.select(index,True)
    @Slot()
    def toggle(self):
        if self._index<0:
            if self._queue:self.select(0,True)
            else:self.openFiles()
        elif self.media.playbackState()==QMediaPlayer.PlaybackState.PlayingState:self.media.pause()
        else:
            if self._completed:self._completed=False;self.media.setPosition(0)
            self.media.play()
    @Slot()
    def stop(self):
        self.remember_position();self.persist();self._switching=True;self.media.stop();self._switching=False
        self._status="Stopped";self.changed.emit()
    @Slot()
    def next(self):
        if self._index+1<len(self._queue):self.select(self._index+1)
    @Slot()
    def previous(self):
        if self.media.position()>3000:self.seek(0)
        elif self._index>0:self.select(self._index-1)
    @Slot(int)
    def remove(self,index):
        if not 0<=index<len(self._queue):return
        if index==self._index:
            self.remember_position();self._switching=True;self.media.stop();self.media.setSource(QUrl());self._switching=False;self._index=-1;self._resume_pending=None;self._caption="";self._cues=[];self._external="";self._external_active=False
            self.tracksChanged.emit();self.captionChanged.emit()
        elif index<self._index:self._index-=1
        self._queue.pop(index);self.queueChanged.emit();self.changed.emit();self.persist()
    @Slot()
    def clear(self):
        self.remember_position();self._switching=True;self.media.stop();self.media.setSource(QUrl());self._queue=[];self._index=-1;self._resume_pending=None;self._switching=False
        self._caption="";self._external="";self._cues=[];self._external_active=False
        self.queueChanged.emit();self.tracksChanged.emit();self.captionChanged.emit();self.changed.emit();self.persist()
    @Slot(int)
    def seek(self,ms):
        if self.media.isSeekable():
            self._resume_pending=None;self._completed=False;self.media.setPosition(max(0,min(int(ms),self.media.duration())))
    @Slot(int)
    def jump(self,ms):self.seek(self.media.position()+ms)
    @Slot(int)
    def volume(self,n):
        self._volume=max(0,min(100,n));self.audio.setVolume(self._volume/100.)
        if self._volume>0 and self._muted:self._muted=False;self.audio.setMuted(False)
        self.changed.emit()
    @Slot()
    def mute(self):
        self._muted=not self._muted;self.audio.setMuted(self._muted);self.changed.emit()
    @Slot(float)
    def rate(self,n):
        self._rate=max(.25,min(3.,n));self.media.setPlaybackRate(self._rate);self.changed.emit();self.persist()
    @Slot(str)
    def theme(self,name):
        if name in ("Aurora","Ember","Ice"):self._theme=name;self.changed.emit();self.persist()
    @Slot(bool)
    def remember(self,b):self._remember=b;self.changed.emit();self.persist()
    @Slot(int)
    def audioTrack(self,i):
        if 0<=i<len(self.media.audioTracks()):self.media.setActiveAudioTrack(i)
    @Slot(int)
    def subtitleTrack(self,i):
        count=len(self.media.subtitleTracks())
        self._external_active=bool(self._external and i==count+1)
        self.media.setActiveSubtitleTrack(-1 if self._external_active else i-1 if 0<=i<=count else -1)
        self.update_caption(self.media.position());self.tracksChanged.emit();self.changed.emit()
    def load_subtitle(self,path):
        cues=read_subtitles(path)
        if not cues:raise ValueError("No valid SRT/VTT captions found")
        self._cues=cues;self._external=str(Path(path).resolve());self._subtitle_delay=0;self._external_active=True
        self.media.setActiveSubtitleTrack(-1);self.update_caption(self.media.position());self.tracksChanged.emit();self.changed.emit()
    @Slot()
    def openSubtitle(self):
        path,_=QFileDialog.getOpenFileName(None,"Open subtitle file",str(Path.home()),"Subtitle files (*.srt *.vtt)")
        if path:
            try:self.load_subtitle(path)
            except (OSError,ValueError) as e:self._status="Subtitle: "+str(e);self.changed.emit()
    @Slot(int)
    def subtitleDelay(self,ms):
        self._subtitle_delay=max(-30000,min(30000,int(ms)));self.update_caption(self.media.position());self.changed.emit()
    def update_caption(self,pos):
        t=pos-self._subtitle_delay
        text="\n".join(c for a,b,c in self._cues if a<=t<b) if self._external_active else ""
        if text!=self._caption:self._caption=text;self.captionChanged.emit()
    def on_position(self,pos):
        self.positionChanged.emit();self.update_caption(pos)
    def _on_duration(self):
        self.apply_resume();self.changed.emit()
    def apply_resume(self):
        if self._resume_pending is not None and self.media.isSeekable() and self.media.duration()>0:
            pos=self._resume_pending;self._resume_pending=None
            if 0<pos<self.media.duration()-1000:self.media.setPosition(pos)
    def on_status(self,status):
        M=QMediaPlayer.MediaStatus
        if status in (M.LoadedMedia,M.BufferedMedia):self.apply_resume();self._status="Ready"
        elif status==M.LoadingMedia:self._status="Opening video…"
        elif status==M.BufferingMedia:self._status="Buffering…"
        elif status==M.EndOfMedia and not self._switching:
            self._completed=True;self._resume.pop(self.path(),None);self._status="Finished";self.persist()
            if self._index+1<len(self._queue):QTimer.singleShot(0,self.next)
        elif status==M.InvalidMedia:self._status="Unsupported or unreadable media"
        self.changed.emit()
    def on_error(self,error,message):
        self._status="Playback: "+message;self.changed.emit()
    @Slot()
    def shutdown(self):
        if self._closed:return
        self.persist();self._closed=True;self.timer.stop();self.media.stop()

def main():
    app=QApplication(sys.argv);app.setApplicationName("Nova Cinema");app.setApplicationVersion(VERSION);app.setWindowIcon(QIcon(str(HERE/"nova-cinema.svg")))
    controller=Cinema();engine=QQmlApplicationEngine();engine.rootContext().setContextProperty("cinema",controller)
    engine.load(QUrl.fromLocalFile(str(HERE/"Main.qml")))
    if not engine.rootObjects():return 1
    app.aboutToQuit.connect(controller.shutdown)
    args=[a for a in sys.argv[1:] if not a.startswith("--")]
    if args:controller.add_paths(args)
    if "--smoke" in sys.argv:QTimer.singleShot(800,app.quit)
    return app.exec()
if __name__=="__main__":sys.exit(main())
