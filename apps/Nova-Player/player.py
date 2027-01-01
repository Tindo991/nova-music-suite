#!/usr/bin/env python3
"""Nova Player — independent local music player with GStreamer, VLC fallback and Qt Quick."""
import base64, ctypes as C, ctypes.util, io, json, os, random, select, subprocess, sys, tempfile, threading, time
from pathlib import Path
import numpy as np
import mutagen
from PIL import Image
from PySide6.QtCore import QObject, Signal, Slot, Property, QTimer, QUrl
from PySide6.QtWidgets import QApplication, QFileDialog
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtGui import QIcon
from PySide6.QtQuick import QQuickWindow

HERE=Path(__file__).resolve().parent
AUDIO={".mp3",".flac",".wav",".ogg",".opus",".m4a",".aac",".aiff",".aif",".wma",".ape",".wv"}
PLAYLIST={".m3u",".m3u8"}
PRESETS={"Flat":[0]*10,"Bass":[6,5,3,1,0,0,0,0,0,0],"Vocal":[-3,-2,-1,0,2,4,3,1,0,-1],"Rock":[4,3,1,-1,-2,0,2,3,4,3],"Treble":[0,0,0,0,0,0,1,3,5,6]}
BANDS=["31","63","125","250","500","1k","2k","4k","8k","16k"]
def mmss(value):
    value=max(0,int(value));return f"{value//60:02}:{value%60:02}"

class Engine:
    """Bindings to installed libVLC 3.0; no global audio configuration changes."""
    backend_name="VLC"
    def __init__(self):
        self.v=C.CDLL(ctypes.util.find_library("vlc") or "libvlc.so.5")
        P=C.c_void_p; I=C.c_int; L=C.c_int64; S=C.c_char_p; F=C.c_float; U=C.c_uint
        def bind(n,args,result):
            f=getattr(self.v,n);f.argtypes=args;f.restype=result;setattr(self,n.removeprefix("libvlc_"),f)
        for n,args,ret in [
            ("libvlc_new",[I,C.POINTER(S)],P),("libvlc_release",[P],None),
            ("libvlc_media_new_path",[P,S],P),("libvlc_media_release",[P],None),
            ("libvlc_media_player_new",[P],P),("libvlc_media_player_release",[P],None),
            ("libvlc_media_player_set_media",[P,P],None),("libvlc_media_player_play",[P],I),
            ("libvlc_media_player_set_pause",[P,I],None),("libvlc_media_player_stop",[P],None),
            ("libvlc_media_player_get_state",[P],I),("libvlc_media_player_get_time",[P],L),
            ("libvlc_media_player_get_length",[P],L),("libvlc_media_player_set_time",[P,L],None),
            ("libvlc_audio_set_volume",[P,I],I),("libvlc_audio_get_volume",[P],I),
            ("libvlc_audio_equalizer_new",[],P),("libvlc_audio_equalizer_release",[P],None),
            ("libvlc_audio_equalizer_set_preamp",[P,F],I),
            ("libvlc_audio_equalizer_set_amp_at_index",[P,F,U],I),
            ("libvlc_media_player_set_equalizer",[P,P],I)
        ]:bind(n,args,ret)
        args=[b"--no-video",b"--no-media-library",b"--no-metadata-network-access",b"--no-stats",b"--quiet",b"--aout=pulse"]
        self.instance=self.new(len(args),(S*len(args))(*args))
        if not self.instance:raise RuntimeError("Cannot initialize libVLC")
        self.player=self.media_player_new(self.instance)
        if not self.player:raise RuntimeError("Cannot create VLC player")
    def load(self,path):
        self.stop()
        media=self.media_new_path(self.instance,os.fsencode(path))
        if not media:raise RuntimeError("Cannot open audio file")
        self.media_player_set_media(self.player,media);self.media_release(media)
    def play(self):
        if self.media_player_play(self.player)!=0:raise RuntimeError("Playback could not start")
    def pause(self,b=True):self.media_player_set_pause(self.player,int(b))
    def stop(self):
        if self.player:self.media_player_stop(self.player)
    def state(self):return self.media_player_get_state(self.player)
    def position(self):return max(0,self.media_player_get_time(self.player))/1000.
    def duration(self):return max(0,self.media_player_get_length(self.player))/1000.
    def seek(self,s):self.media_player_set_time(self.player,int(max(0,s)*1000))
    def volume(self,n):return self.audio_set_volume(self.player,int(max(0,min(100,n))))
    def eq(self,enabled,preamp,gains):
        q=self.audio_equalizer_new() if enabled else None
        try:
            if q:
                self.audio_equalizer_set_preamp(q,float(preamp))
                for i,value in enumerate(gains):self.audio_equalizer_set_amp_at_index(q,float(value),i)
            if self.media_player_set_equalizer(self.player,q)!=0:raise RuntimeError("Equalizer rejected by audio backend")
        finally:
            if q:self.audio_equalizer_release(q)
    def close(self):
        if self.player:self.stop();self.media_player_release(self.player);self.player=None
        if self.instance:self.release(self.instance);self.instance=None

def metadata(path):
    p=Path(path);title=p.stem;artist="";album="";duration=0.
    try:
        f=mutagen.File(p,easy=True)
        if f:
            duration=float(getattr(f.info,"length",0.) or 0.)
            title=str((f.get("title") or [p.stem])[0]);artist=str((f.get("artist") or [""])[0]);album=str((f.get("album") or [""])[0])
    except Exception:pass
    return dict(path=str(p),title=title,artist=artist,album=album,duration=duration,time=mmss(duration))
def lyrics_for(path):
    """Read embedded unsynchronized lyrics without touching the file."""
    try:
        f=mutagen.File(path)
        tags=getattr(f,"tags",None)
        if tags is None:return ""
        if hasattr(tags,"getall"):
            frames=tags.getall("USLT")
            if frames:return str(frames[0].text)
        for key in ("lyrics","unsyncedlyrics","©lyr"):
            value=tags.get(key)
            if value:return str(value[0] if isinstance(value,list) else value)
    except Exception:pass
    return ""

def art_for(path):
    try:
        f=mutagen.File(path);data=None
        if f is None:return ""
        if getattr(f,"pictures",None):data=f.pictures[0].data
        elif getattr(f,"tags",None):
            if hasattr(f.tags,"getall"):
                pics=f.tags.getall("APIC")
                if pics:data=pics[0].data
            elif f.tags.get("covr"):data=bytes(f.tags["covr"][0])
        if not data:return ""
        im=Image.open(io.BytesIO(data)).convert("RGB");im.thumbnail((400,400))
        buff=io.BytesIO();im.save(buff,format="JPEG",quality=85)
        return "data:image/jpeg;base64,"+base64.b64encode(buff.getvalue()).decode()
    except Exception:return ""

def collect(paths):
    result=[];seen=set()
    def add(p):
        try:
            p=Path(p).expanduser()
            if p.is_dir():
                for f in sorted(p.rglob("*")):
                    if f.is_file() and f.suffix.casefold() in AUDIO:add(f)
            elif p.is_file():
                p=p.resolve();ext=p.suffix.casefold()
                if ext in AUDIO and str(p) not in seen:
                    seen.add(str(p));result.append(metadata(p))
                elif ext in PLAYLIST:
                    # Local-only M3U; no remote streams and no recursive playlist imports.
                    for line in p.read_text(encoding="utf-8-sig",errors="replace").splitlines():
                        line=line.strip()
                        if not line or line.startswith("#") or "://" in line:continue
                        v=Path(line);v=p.parent/v if not v.is_absolute() else v
                        if v.suffix.casefold() in AUDIO:add(v)
        except OSError:pass
    for p in paths:add(p)
    return result

SPECTRUM_BANDS=64

class SpectrumPeaks:
    """Independent peak markers with Nova Music Library's timing."""
    HOLD_SECONDS=16*.033
    FALL_PER_SECOND=.018/.033
    def __init__(self):
        self.reset()
    def reset(self):
        self.values=[0.]*SPECTRUM_BANDS
        self.until=[0.]*SPECTRUM_BANDS
        self.last=None
    def update(self,levels,bars,now):
        previous=now if self.last is None else self.last
        self.last=now
        for i,(level,bar) in enumerate(zip(levels,bars)):
            if level>0 and level>=self.values[i]:
                self.values[i]=level
                self.until[i]=now+self.HOLD_SECONDS
            else:
                elapsed=max(0.,now-max(previous,self.until[i]))
                self.values[i]=max(0.,level,bar,self.values[i]-elapsed*self.FALL_PER_SECOND)


class SpectrumAnalysis:
    """Same 40 Hz–16 kHz band mapping and display gain as Music Library.
    Use per-channel maxima rather than summing stereo, to avoid phase cancellation.
    """
    def __init__(self, sample_rate=44100):
        self.rate=sample_rate; self.n=4096
        self.freq=np.fft.rfftfreq(self.n,1/sample_rate)
        self.edges=np.geomspace(40,min(16000,sample_rate/2),SPECTRUM_BANDS+1)
        self.bins=np.searchsorted(self.freq,self.edges)
        self.windows={}
    def levels(self,samples):
        length=len(samples)
        if length<256:return np.zeros(SPECTRUM_BANDS)
        window=self.windows.get(length)
        if window is None:
            window=np.hanning(length)
            self.windows[length]=window
        data=np.asarray(samples).reshape(length,-1)
        spec=np.max(np.abs(np.fft.rfft(data*window[:,None],n=self.n,axis=0)),axis=1)*2/max(window.sum(),1)
        vals=np.array([float(spec[lo:hi].max()) if hi>lo else float(np.interp((a+z)/2,self.freq,spec))
                       for lo,hi,a,z in zip(self.bins,self.bins[1:],self.edges,self.edges[1:])])
        return np.clip((20*np.log10(np.maximum(vals,1e-8))+76)/62,0,1)

def live_spectrum(stop,emit):
    """Monitor only this process's PulseAudio/PipeWire sink input, after playback EQ."""
    sr=44100;n=4096;hop=512;bands=SPECTRUM_BANDS
    analysis=SpectrumAnalysis(sr);filled=0
    pid=str(os.getpid());proc=None;current=None;last_probe=0.;pending=bytearray()
    history=np.zeros((n,2),dtype=np.float32)
    def find_stream():
        try:
            inputs=json.loads(subprocess.check_output(["pactl","-f","json","list","sink-inputs"],timeout=2))
            stream=next((v for v in inputs if str(v.get("properties",{}).get("application.process.id"))==pid),None)
            if stream is None:return None
            sinks=json.loads(subprocess.check_output(["pactl","-f","json","list","sinks"],timeout=2))
            sink=next((v for v in sinks if v["index"]==stream["sink"]),None)
            if sink:return str(stream["index"]),sink.get("monitor_source_name") or sink["name"]+".monitor"
        except (OSError,ValueError,subprocess.SubprocessError):pass
        return None
    def close_proc(p):
        if p:
            if p.poll() is None:p.terminate()
            try:p.wait(timeout=1)
            except subprocess.TimeoutExpired:p.kill();p.wait()
            p.stdout.close()
    try:
        while not stop.is_set():
            now=time.monotonic()
            if now-last_probe>=(.65 if proc else .1) or (proc and proc.poll() is not None):
                last_probe=now;target=find_stream()
                if target!=current or (proc and proc.poll() is not None):
                    close_proc(proc);proc=None;current=None;history.fill(0);pending.clear();filled=0
                    if target and not stop.is_set():
                        try:
                            proc=subprocess.Popen(["parec","--raw","--device="+target[1],"--monitor-stream="+target[0],"--format=float32le","--rate="+str(sr),"--channels=2","--latency-msec=15"],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,bufsize=0)
                            current=target
                        except OSError:pass
                    if proc is None:emit(bytes(bands))
            if proc is None:
                stop.wait(.08);continue
            ready,_,_=select.select([proc.stdout],[],[],.12)
            if not ready:continue
            raw=os.read(proc.stdout.fileno(),hop*8)
            if not raw:continue
            pending.extend(raw)
            while len(pending)>=hop*8 and not stop.is_set():
                stereo=np.frombuffer(bytes(pending[:hop*8]),dtype="<f4").reshape(hop,2)
                del pending[:hop*8]
                history[:-hop]=history[hop:];history[-hop:]=stereo
                filled=min(n,filled+hop)
                emit(np.round(analysis.levels(history[-filled:])*255).astype(np.uint8).tobytes())
    finally:close_proc(proc)

def create_engine():
    choice=os.environ.get("NOVA_PLAYER_AUDIO_ENGINE","auto").lower()
    if choice not in ("auto","gstreamer","vlc"):
        raise ValueError("Unknown NOVA_PLAYER_AUDIO_ENGINE: "+choice)
    if choice!="vlc":
        try:
            from gst_engine import GStreamerEngine
            return GStreamerEngine()
        except Exception as exc:
            if choice=="gstreamer":raise
            print("GStreamer unavailable; using VLC fallback: "+str(exc),file=sys.stderr,flush=True)
    return Engine()

class Player(QObject):
    changed=Signal();queueChanged=Signal();eqChanged=Signal();visualChanged=Signal()
    collected=Signal(object);spectrumReady=Signal(int,bytes)
    def __init__(self):
        super().__init__()
        self.engine=create_engine()
        print("Nova Player audio engine: "+self.engine.backend_name,flush=True)
        self.config=Path(os.environ.get("NOVA_PLAYER_CONFIG",str(Path.home()/".config/NovaPlayer/state.json")))
        self._queue=[];self._state=dict(index=-1,title="No track selected",artist="",album="",path="",art="",position=0.,duration=0.,elapsed="00:00",total="00:00",playing=False,paused=False,volume=65,shuffle=False,repeat="Off",theme="Aurora",sortKey="",sortDescending=False,playlistHeight=770,status="Add files or drop a music folder")
        self._eq=dict(enabled=False,preamp=0.,gains=[0.]*10,preset="Flat",bands=BANDS)
        self._spectrum=[0.]*SPECTRUM_BANDS;self._live=[0.]*SPECTRUM_BANDS;self._peak_pending=[0.]*SPECTRUM_BANDS;self._peaks=SpectrumPeaks();self._live_time=0.;self.generation=0;self.analysisStop=None;self.analysisThread=None
        self._loading=False;self._closed=False;self._ended=False;self._last_status=0.;self._bag=[];self._history=[];self._seek_target=None;self._seek_deadline=0.
        self.settingsTimer=QTimer(self);self.settingsTimer.setSingleShot(True);self.settingsTimer.setInterval(350);self.settingsTimer.timeout.connect(self.persist)
        self.collected.connect(self.accept_entries);self.spectrumReady.connect(self.accept_spectrum)
        self.load_settings()
        self.timer=QTimer(self);self.timer.setInterval(33);self.timer.timeout.connect(self.tick);self.timer.start()
    @Property("QVariantMap",notify=changed)
    def state(self):return self._state
    @Property("QVariantList",notify=queueChanged)
    def queue(self):return self._queue
    @Property("QVariantMap",notify=eqChanged)
    def equalizer(self):return self._eq
    @Property("QVariantList",notify=visualChanged)
    def spectrum(self):return self._spectrum
    @Property("QVariantList",notify=visualChanged)
    def spectrumPeaks(self):return self._peaks.values
    def update(self,**kwargs):
        self._state.update(kwargs);self.changed.emit()
    def report(self,text):self.update(status=text)
    def load_settings(self):
        try:
            saved=json.loads(self.config.read_text())
            self._queue=collect(saved.get("paths",[]))
            for k in ("volume","shuffle","repeat","theme","sortKey","sortDescending"):
                if k in saved:self._state[k]=saved[k]
            try:self._state["playlistHeight"]=max(665,min(1500,int(saved.get("playlistHeight",770))))
            except (TypeError,ValueError,OverflowError):pass
            e=saved.get("eq",{})
            if len(e.get("gains",[]))==10:self._eq.update({k:e[k] for k in ("enabled","preamp","gains","preset") if k in e})
            if self._state["sortKey"] in ("title","album"):self._sort_queue()
            if self._queue:self.select(0,False)
            self.engine.volume(self._state["volume"]);self.apply_eq()
        except FileNotFoundError:pass
        except Exception as exc:self.report("Settings could not be loaded: "+str(exc))
    def persist(self):
        self.settingsTimer.stop()
        try:
            payload=dict(paths=[e["path"] for e in self._queue],eq={k:self._eq[k] for k in ("enabled","preamp","gains","preset")})
            payload.update({k:self._state[k] for k in ("volume","shuffle","repeat","theme","sortKey","sortDescending","playlistHeight")})
            self.config.parent.mkdir(parents=True,exist_ok=True)
            fd,tmp=tempfile.mkstemp(prefix=".nova-player-",dir=self.config.parent)
            with os.fdopen(fd,"w") as f:json.dump(payload,f,indent=2)
            os.replace(tmp,self.config)
        except OSError as exc:self.report("Could not save player settings: "+str(exc))
    @Slot(int)
    def setPlaylistHeight(self,height):
        height=max(665,min(1500,int(height)))
        if self._state["playlistHeight"]!=height:
            self._state["playlistHeight"]=height;self.settingsTimer.start()
    def add_paths(self,paths):
        if self._loading:return
        self._loading=True;self.report("Reading local music…")
        def work():
            try:self.collected.emit(collect(paths))
            except Exception:self.collected.emit([])
        threading.Thread(target=work,daemon=True).start()
    @Slot(object)
    def accept_entries(self,entries):
        self._loading=False
        existing={e["path"] for e in self._queue};added=[e for e in entries if e["path"] not in existing]
        self._queue.extend(added)
        if self._state["sortKey"]:self._sort_queue()
        self.queueChanged.emit();self._bag=[];self._history=[];self.changed.emit()
        if self._state["index"]<0 and self._queue:self.select(0,False)
        self.report(f"Added {len(added)} · {len(self._queue)} tracks in playlist")
        self.persist()
    @Slot()
    def addFiles(self):
        paths,_=QFileDialog.getOpenFileNames(None,"Add local audio",str(Path.home()/"Music"),"Audio and playlists (*.mp3 *.flac *.wav *.ogg *.opus *.m4a *.aac *.aiff *.wma *.ape *.wv *.m3u *.m3u8);;All files (*)")
        if paths:self.add_paths(paths)
    @Slot()
    def addFolder(self):
        path=QFileDialog.getExistingDirectory(None,"Add music folder",str(Path.home()/"Music"))
        if path:self.add_paths([path])
    @Slot("QVariantList")
    def addUrls(self,urls):
        paths=[]
        for u in urls:
            url=u if isinstance(u,QUrl) else QUrl(str(u))
            if url.isLocalFile():paths.append(url.toLocalFile())
        if paths:self.add_paths(paths)
    @Slot()
    def addPlaylist(self):
        f,_=QFileDialog.getOpenFileName(None,"Import local playlist",str(Path.home()),"M3U playlist (*.m3u *.m3u8)")
        if f:self.add_paths([f])
    @Slot()
    def savePlaylist(self):
        if not self._queue:return
        f,_=QFileDialog.getSaveFileName(None,"Save playlist",str(Path.home()/"Music"/"Nova Playlist.m3u8"),"M3U8 playlist (*.m3u8)")
        if f:
            p=Path(f)
            if p.suffix.casefold() not in PLAYLIST:p=p.with_suffix(".m3u8")
            try:
                with open(p,"x",encoding="utf-8") as out:
                    out.write("#EXTM3U\n")
                    for item in self._queue:
                        if "\n" not in item["path"] and "\r" not in item["path"]:out.write(item["path"]+"\n")
                self.report("Playlist saved")
            except FileExistsError:self.report("Playlist already exists. Choose a new name.")
            except OSError as ex:self.report(str(ex))
    def cancel_analysis(self):
        if self.analysisStop:self.analysisStop.set()
        self.generation+=1;self._live=[0.]*SPECTRUM_BANDS;self._live_time=0.;self._spectrum=[0.]*SPECTRUM_BANDS;self._peak_pending=[0.]*SPECTRUM_BANDS;self._peaks.reset();self.visualChanged.emit()
    def analyze(self,path):
        self.cancel_analysis();gen=self.generation;ev=threading.Event();self.analysisStop=ev
        def work():
            try:live_spectrum(ev,lambda batch:self.spectrumReady.emit(gen,batch))
            except Exception:pass
        self.analysisThread=threading.Thread(target=work,daemon=True);self.analysisThread.start()
    @Slot(int,bytes)
    def accept_spectrum(self,generation,batch):
        if generation==self.generation and len(batch)==SPECTRUM_BANDS:
            self._live=[v/255 for v in batch];self._live_time=time.monotonic()
            self._peak_pending=[max(a,b) for a,b in zip(self._peak_pending,self._live)]
    def select(self,index,play=True):
        if not 0<=index<len(self._queue):return
        e=self._queue[index]
        try:
            self.engine.load(e["path"]);self._ended=False;self._seek_target=None
            self.update(index=index,title=e["title"],artist=e["artist"],album=e["album"],path=e["path"],art=art_for(e["path"]),position=0.,duration=e["duration"],elapsed="00:00",total=e["time"],playing=False,paused=False,status="Ready")
            self.analyze(e["path"])
            self.engine.volume(self._state["volume"]);self.apply_eq()
            if play:self.engine.play();self.update(playing=True,status="Playing")
        except Exception as ex:self.report("Playback: "+str(ex))
    @Slot(str,result=str)
    def lyricsFor(self,path):
        return lyrics_for(path) if path else ""
    @Slot(int)
    def playIndex(self,index):
        if 0<=index<len(self._queue):
            cur=self._state["index"]
            if cur>=0 and cur!=index:self._history.append(cur)
            self.select(index,True)
    @Slot()
    def togglePlay(self):
        i=self._state["index"]
        if i<0:
            if self._queue:self.playIndex(0)
            return
        try:
            state=self.engine.state()
            if state in (1,2,3):self.engine.pause();self.update(playing=False,paused=True,status="Paused")
            elif state==4:self.engine.pause(False);self.update(playing=True,paused=False,status="Playing")
            else:
                self._ended=False;self.engine.play();self.update(playing=True,paused=False,status="Playing")
        except Exception as e:self.report(str(e))
    @Slot()
    def stop(self):
        self.engine.stop();self._ended=True;self._seek_target=None;self._spectrum=[0.]*SPECTRUM_BANDS;self._live=[0.]*SPECTRUM_BANDS;self._live_time=0.;self._peak_pending=[0.]*SPECTRUM_BANDS;self._peaks.reset();self.visualChanged.emit()
        self.update(playing=False,paused=False,position=0.,elapsed="00:00",status="Stopped")
    @Slot(float)
    def seek(self,value):
        if self._state["index"]<0:return
        if self.engine.state() in (2,3,4):
            value=max(0,min(self._state["duration"],value))
            try:
                self.engine.seek(value)
                # A flushing seek may briefly return an old or zero position.
                self._seek_target=value;self._seek_deadline=time.monotonic()+1.5
                self.update(position=value,elapsed=mmss(value))
            except Exception as exc:self.report("Seek: "+str(exc))
    @Slot()
    def next(self):self.advance(False)
    def advance(self,automatic):
        if not self._queue:return
        i=self._state["index"];mode=self._state["repeat"]
        if automatic and mode=="One" and i>=0:self.select(i,True);return
        if self._state["shuffle"]:
            if not self._bag:
                if automatic and self._history and mode=="Off":self.stop();return
                self._bag=[n for n in range(len(self._queue)) if n!=i];random.shuffle(self._bag)
            if self._bag:target=self._bag.pop()
            elif mode=="All" or not automatic:target=max(0,i)
            else:self.stop();return
        elif i+1<len(self._queue):target=i+1
        elif mode=="All" or not automatic:target=0
        else:self.stop();return
        self.playIndex(target)
    @Slot()
    def previous(self):
        if self._state["position"]>3:self.seek(0);return
        if self._state["shuffle"] and self._history:
            n=self._history.pop()
            if 0<=n<len(self._queue):self.select(n,True)
        elif self._queue:self.select(max(0,self._state["index"]-1),True)
    @Slot(int)
    def setVolume(self,v):
        self.engine.volume(v);self.update(volume=max(0,min(100,v)));self.persist()
    @Slot()
    def toggleShuffle(self):
        self._bag=[];self._history=[];self.update(shuffle=not self._state["shuffle"]);self.persist()
    @Slot()
    def cycleRepeat(self):
        options=["Off","All","One"];self.update(repeat=options[(options.index(self._state["repeat"])+1)%3]);self.persist()
    @Slot(str)
    def setTheme(self,value):
        if value in ("Aurora","Ember","Ice"):self.update(theme=value);self.persist()
    def _sort_queue(self):
        key=self._state["sortKey"];current=self._state["path"]
        if key not in ("title","album"):return
        self._queue.sort(key=lambda e:(e[key].casefold(),e["title"].casefold(),e["path"].casefold()),reverse=self._state["sortDescending"])
        self._state["index"]=next((i for i,e in enumerate(self._queue) if e["path"]==current),-1)
        self._bag=[];self._history=[]
    @Slot(str,int,result=int)
    def sortQueue(self,key,selected):
        if key not in ("title","album"):return selected
        selected_path=self._queue[selected]["path"] if 0<=selected<len(self._queue) else ""
        descending=not self._state["sortDescending"] if self._state["sortKey"]==key else False
        self._state.update(sortKey=key,sortDescending=descending)
        self._sort_queue();self.queueChanged.emit();self.changed.emit();self.persist()
        return next((i for i,e in enumerate(self._queue) if e["path"]==selected_path),-1)
    @Slot(int,int)
    def move(self,index,direction):
        target=index+direction
        if not (0<=index<len(self._queue) and 0<=target<len(self._queue)):return
        self._state.update(sortKey="",sortDescending=False)
        current=self._state["path"];self._queue[index],self._queue[target]=self._queue[target],self._queue[index]
        self._state["index"]=next((i for i,e in enumerate(self._queue) if e["path"]==current),-1)
        self._bag=[];self._history=[];self.queueChanged.emit();self.changed.emit();self.persist()
    @Slot(int)
    def remove(self,index):
        if not 0<=index<len(self._queue):return
        current=self._state["path"];removed=self._queue.pop(index);self._bag=[];self._history=[]
        self.queueChanged.emit()
        if removed["path"]==current:
            self.stop();self.cancel_analysis()
            if self._queue:self.select(min(index,len(self._queue)-1),False)
            else:self.update(index=-1,title="No track selected",artist="",album="",art="",path="",duration=0.,total="00:00",status="Playlist empty")
        else:self.update(index=next((i for i,e in enumerate(self._queue) if e["path"]==current),-1))
        self.persist()
    @Slot()
    def clearQueue(self):
        self.stop();self.cancel_analysis();self._queue=[];self._bag=[];self._history=[];self.queueChanged.emit()
        self.update(index=-1,title="No track selected",artist="",album="",art="",path="",duration=0.,total="00:00",status="Playlist cleared · files untouched");self.persist()
    def apply_eq(self):self.engine.eq(self._eq["enabled"],self._eq["preamp"],self._eq["gains"])
    @Slot(bool)
    def enableEQ(self,value):
        self._eq["enabled"]=bool(value);self.apply_eq();self.eqChanged.emit();self.persist()
    @Slot(float)
    def setPreamp(self,value):
        value=round(max(-12,min(12,value)),1)
        if self._eq["preamp"]==value:return
        self._eq["preamp"]=value;self._eq["preset"]="Custom";self._eq["enabled"]=True;self.apply_eq();self.eqChanged.emit();self.settingsTimer.start()
    @Slot(int,float)
    def setBand(self,band,value):
        if 0<=band<10:
            value=round(max(-12,min(12,value)),1)
            if self._eq["gains"][band]==value:return
            self._eq["gains"][band]=value;self._eq["preset"]="Custom";self._eq["enabled"]=True;self.apply_eq();self.eqChanged.emit();self.settingsTimer.start()
    @Slot(str)
    def preset(self,name):
        if name in PRESETS:
            gains=list(PRESETS[name]);self._eq.update(gains=gains,preamp=-max(gains) if max(gains)>0 else 0.,preset=name,enabled=True)
            self.apply_eq();self.eqChanged.emit();self.persist()
    @Slot()
    def openLocation(self):
        if self._state["path"]:subprocess.Popen(["xdg-open",str(Path(self._state["path"]).parent)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    @Slot()
    def openAurora(self):
        p=self._state["path"];aurora=HERE.parent/"Nova-Music-Studio-Aurora"
        if not p.lower().endswith(".mp3"):return
        if not (aurora/"aurora.py").is_file():self.report("Aurora Studio isn't installed");return
        try:
            subprocess.Popen([sys.executable,str(HERE/"open_in_aurora.py"),str(aurora),p],cwd=str(aurora),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
            self.report("Opened MP3 for read-only review in Aurora")
        except OSError as e:self.report(str(e))
    def tick(self):
        if self._closed or self._state["index"]<0:return
        state=self.engine.state();pos=self.engine.position();duration=self.engine.duration() or self._state["duration"]
        if state==6 and not self._ended:
            self._ended=True;self.advance(True);return
        if state==7:
            if not self._ended:self._ended=True;self.update(playing=False,paused=False,status="Playback failed"+(": "+self.engine.last_error if getattr(self.engine,"last_error","") else ""))
            return
        playing=state in (1,2,3);paused=state==4
        if state in (0,5) and not self._state["playing"]:pos=0.
        now=time.monotonic()
        if self._seek_target is not None:
            if state in (0,5,6,7) or now>=self._seek_deadline or abs(pos-self._seek_target)<.8:
                self._seek_target=None
            else:
                pos=self._seek_target
                if state==2:playing=self._state["playing"];paused=self._state["paused"]
        if now-self._last_status>.12 or (playing!=self._state["playing"] or paused!=self._state["paused"]):
            self._last_status=now
            self.update(position=pos,duration=duration,elapsed=mmss(pos),total=mmss(duration),playing=playing,paused=paused)
        target=[max(a,b) for a,b in zip(self._live,self._peak_pending)] if playing and now-self._live_time<.4 else [0.]*SPECTRUM_BANDS
        self._spectrum=[max(v,p-.055) for v,p in zip(target,self._spectrum)]
        self._live=[v*.91 for v in self._live]
        self._peak_pending=[0.]*SPECTRUM_BANDS
        self._peaks.update(target,self._spectrum,now)
        self.visualChanged.emit()
    @Slot()
    def shutdown(self):
        if self._closed:return
        self._closed=True;self.timer.stop();self.cancel_analysis();self.persist();self.engine.close()
        if self.analysisThread:self.analysisThread.join(timeout=4.5)

def main():
    os.environ.setdefault("QT_QUICK_CONTROLS_STYLE","Basic")
    app=QApplication(sys.argv);app.setApplicationName("Nova Player");app.setWindowIcon(QIcon(str(HERE/"nova-player.svg")))
    from PySide6.QtCore import qInstallMessageHandler
    qInstallMessageHandler(lambda mode,ctx,msg:print(msg,file=sys.stderr,flush=True))
    player=Player();engine=QQmlApplicationEngine();engine.rootContext().setContextProperty("player",player)
    engine.load(QUrl.fromLocalFile(str(HERE/"Main.qml")))
    if not engine.rootObjects():player.shutdown();return 1
    files=[s for s in sys.argv[1:] if not s.startswith("--")]
    if files:player.add_paths(files)
    app.aboutToQuit.connect(player.shutdown)
    if "--smoke" in sys.argv:QTimer.singleShot(850,app.quit)
    rc=app.exec();del engine;return rc
if __name__=="__main__":sys.exit(main())
