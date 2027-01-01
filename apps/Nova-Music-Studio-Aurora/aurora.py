#!/usr/bin/env python3
"""Nova Music Studio Aurora — native Qt Quick front end for Nova's proven engines."""
import array, base64, io, math, os, re, secrets, shutil, subprocess, sys, tempfile, time
from pathlib import Path
from PySide6.QtCore import QObject, Property, Signal, Slot, QTimer, QUrl, QProcess, QSettings, Qt
from PySide6.QtWidgets import QApplication, QFileDialog
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickWindow
from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput
from PIL import Image, ImageOps
import recorder_engine as rec
import tag_engine as tag

HERE = Path(__file__).resolve().parent
def unique(folder, stem):
    p = folder / (rec.clean_name(stem) + ".mp3")
    n = 2
    while p.exists():
        p = folder / (rec.clean_name(stem) + f" ({n}).mp3"); n += 1
    return p

class StereoReader(rec.PeakReader):
    pattern = re.compile(rb"lavfi\.astats\.(1|2|Overall)\.Peak_level=([^\s]+)")
    def __init__(self):
        super().__init__(); self.history = []; self.left = self.right = -math.inf; self.last_frame=0.; self.batch=[-math.inf,-math.inf]
    def poll(self):
        data = self.tail + self.reader.read()
        lines = data.split(b"\n"); self.tail = lines.pop()
        peaks = []; self.batch=[-math.inf,-math.inf]
        for channel, value in self.pattern.findall(b"\n".join(lines)):
            try: v = float(value)
            except ValueError: continue
            if channel == b"1": self.left = v
            elif channel == b"2": self.right = v
            else:
                peaks.append(v)
                self.history.append([amplitude(self.left), amplitude(self.right)])
                self.batch=[max(self.batch[0],self.left),max(self.batch[1],self.right)]
        self.history = self.history[-360:]
        if peaks: self.last_frame = time.monotonic()
        if peaks:
            self.last_peak = max(peaks); self.max_peak = max(self.max_peak, self.last_peak)
            if self.last_peak > -85: self.last_audio = time.monotonic()
        return self.last_peak

def amplitude(db):
    return min(1., 10**(db/20)) if math.isfinite(db) else 0.
def meter(db):
    return max(0., min(1., (db+60)/60)) if math.isfinite(db) else 0.
def stereo_command(source, path, bitrate, title, artist):
    cmd = rec.record_command(source,path,bitrate,title,artist)
    cmd[cmd.index("-i"):cmd.index("-i")] = ["-fragment_size","4096"]
    cmd[cmd.index("-af")+1] = "aformat=sample_rates=44100:channel_layouts=stereo,asetnsamples=n=1470:p=0,astats=metadata=1:reset=1:measure_perchannel=Peak_level:measure_overall=Peak_level,ametadata=mode=print"
    return cmd

def waveform(path, duration, count=320):
    # Actual audio decoded to 8 kHz PCM; bounded memory, no music modification.
    peaks = [0.] * count
    proc = subprocess.Popen(["ffmpeg","-v","error","-i",str(path),"-map","0:a:0","-ac","1","-ar","8000","-f","s16le","-"],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
    pos = 0; total = max(1,int(duration*8000))
    try:
        while chunk := proc.stdout.read(8192):
            samples = array.array("h"); samples.frombytes(chunk)
            start = 0
            while start < len(samples):
                i = min(count-1,(pos+start)*count//total)
                end = min(len(samples), max(start+1,((i+1)*total+count-1)//count-pos))
                peaks[i] = max(peaks[i],max(abs(x) for x in samples[start:end])/32768)
                start=end
            pos+=len(samples)
        if proc.wait(timeout=15): raise RuntimeError("Could not decode waveform")
    finally:
        proc.stdout.close()
        if proc.poll() is None: proc.kill(); proc.wait()
    return peaks

def art_url(data):
    if not data: return ""
    im = Image.open(io.BytesIO(data)).convert("RGB"); im.thumbnail((650,650))
    out=io.BytesIO(); im.save(out,format="JPEG",quality=88)
    return "data:image/jpeg;base64,"+base64.b64encode(out.getvalue()).decode()

def export_copy(source,target,edits,art,lower=0.,upper=1.):
    # Never overwrite: stage everything in the target folder, then atomically link.
    with tempfile.TemporaryDirectory(prefix=".aurora-",dir=target.parent) as td:
        staged=Path(td)/target.name
        if lower > 0.0001 or upper < 0.9999:
            duration=rec.probe_duration(source)
            if (upper-lower)*duration < .1: raise ValueError("Select at least 0.1 seconds")
            subprocess.run(["ffmpeg","-v","error","-n","-i",str(source),"-ss",str(lower*duration),"-t",str((upper-lower)*duration),"-map","0:a:0","-c:a","copy",str(staged)],capture_output=True,check=True,timeout=120)
            t=tag.tags(source); t.save(staged,v2_version=3)
        else: shutil.copy2(source,staged)
        if edits or art is not None:
            # Same verified tag transaction; backup of staged copy only.
            tag.save(staged,edits,art)
        os.link(staged,target)

def recording_copy(source,target,fields,art,lower=0.,upper=1.):
    """Finalize one new MP3 atomically, without making a redundant tag backup."""
    with tempfile.TemporaryDirectory(prefix=".aurora-final-",dir=target.parent) as td:
        staged=Path(td)/target.name
        if lower > .0001 or upper < .9999:
            duration=rec.probe_duration(source)
            if (upper-lower)*duration<.1:raise ValueError("Select at least 0.1 seconds")
            subprocess.run(["ffmpeg","-v","error","-n","-i",str(source),"-ss",str(lower*duration),"-t",str((upper-lower)*duration),"-map","0:a:0","-c:a","copy",str(staged)],capture_output=True,check=True,timeout=120)
        else:shutil.copy2(source,staged)
        before=tag.audiohash(staged)
        t=tag.tags(staged)
        for name,k in tag.FIELDS.items():
            val=str(fields.get(name,"")).strip()
            t.delall(k)
            if val:
                t.add(tag.COMM(encoding=1,lang="eng",desc="",text=[val]) if k=="COMM" else tag.Frames[k](encoding=1,text=[val]))
        t.delall("USLT")
        lyrics=str(fields.get("Lyrics","")).strip()
        if lyrics:t.add(tag.Frames["USLT"](encoding=1,lang="eng",desc="",text=lyrics))
        t.delall("APIC")
        if art:t.add(tag.APIC(encoding=1,mime="image/jpeg",type=3,desc="Cover",data=art))
        t.save(staged,v2_version=3)
        if tag.audiohash(staged)!=before:raise RuntimeError("Audio verification failed")
        os.link(staged,target)

class Studio(QObject):
    changed=Signal()
    fileChanged=Signal()
    positionChanged=Signal()
    draftChanged=Signal()
    visualChanged=Signal()
    sourcesChanged=Signal()
    def __init__(self):
        super().__init__()
        self._state=dict(recording=False,saving=False,pending=False,recoveryPath="",status="Ready. Choose a browser or an active audio stream.",clock="00:00:00",left=0.,right=0.,leftDb="—",rightDb="—",history=[],sources=[],folder=str(Path.home()/"Downloads"),lastFile="")
        self._file=dict(path="",name="",duration=0.,wave=[],tags={},art="",artNote="",files=[])
        self.available={}; self.route=self.proc=self.reader=None
        self._sources=[]; self._sourceKey=""
        self.sourceSettings=QSettings("Nova Suite", "Music Studio Public RC2")
        self.preferredBrowser=self.sourceSettings.value("recording/browser", "", str)
        self.art=None; self.target=self.partial=self.pendingSource=None; self.started=0; self.trim=(True,True,.5,1.)
        self.captureArt=None; self._draft=self.blankDraft(); self._visual=dict(history=[],left=0.,right=0.,leftDb="—",rightDb="—",leftHold=0.,rightHold=0.)
        self.holds=[-60.,-60.];self.holdTimes=[0.,0.];self.displayPeaks=[-60.,-60.];self.meterTime=0.;self.activeStreams=[]
        self.player=QMediaPlayer(self); self.output=QAudioOutput(self); self.player.setAudioOutput(self.output)
        self.output.setVolume(.75); self.player.positionChanged.connect(self.positionChanged)
        self.player.playbackStateChanged.connect(self.positionChanged)
        self.player.errorOccurred.connect(lambda *x:self.report("Playback: "+self.player.errorString()))
        self.timer=QTimer(self); self.timer.setInterval(33); self.timer.timeout.connect(self.tick)
        self.routeTimer=QTimer(self); self.routeTimer.setInterval(300); self.routeTimer.timeout.connect(self.routeTick)
        self.subscription=QProcess(self); self.subscription.readyReadStandardOutput.connect(self.audio_event)
        self.refresh()
        self.sourceTimer=QTimer(self); self.sourceTimer.setInterval(1500)
        self.sourceTimer.timeout.connect(self.refresh); self.sourceTimer.start()
    @Property("QVariantList",notify=sourcesChanged)
    def sources(self): return self._sources
    @Property(str,notify=sourcesChanged)
    def selectedSource(self): return self._sourceKey
    @Slot(str)
    def selectSource(self,key):
        if key not in self.available: return
        self._sourceKey=key
        self.preferredBrowser=key if key.startswith("browser:") else ""
        self.sourceSettings.setValue("recording/browser",self.preferredBrowser)
        self.sourceSettings.sync()
        self.sourcesChanged.emit()
    @Property("QVariantMap",notify=changed)
    def state(self): return self._state
    @Property("QVariantMap",notify=draftChanged)
    def draft(self): return self._draft
    @Property("QVariantMap",notify=visualChanged)
    def visual(self):return self._visual
    def blankDraft(self):return dict(filename="",tags={name:"" for name in tag.FIELDS},lyrics="",art="",artNote="No artwork selected")
    @Slot(str)
    def setDraftLyrics(self,value):
        if self._draft["lyrics"]!=value:
            self._draft["lyrics"]=value;self.draftChanged.emit()
    @Slot(str)
    def setFilename(self,value):
        if self._draft["filename"]!=value:
            self._draft["filename"]=value; self.draftChanged.emit()
    @Slot(str,str)
    def setDraftTag(self,name,value):
        if name in tag.FIELDS and self._draft["tags"].get(name)!=value:
            self._draft["tags"][name]=value; self.draftChanged.emit()
    @Slot(str)
    def pickCaptureArt(self,size):
        p,_=QFileDialog.getOpenFileName(None,"Choose recording artwork",str(Path.home()/"Downloads"),"Images (*.png *.jpg *.jpeg *.webp *.bmp)")
        if p:self.stageCaptureArt(p,size)
    def stageCaptureArt(self,path,size="512"):
        try:
            im=ImageOps.exif_transpose(Image.open(path)).convert("RGB")
            if size!="Original":im=ImageOps.fit(im,(int(size),int(size)))
            out=io.BytesIO();im.save(out,format="JPEG",quality=94);self.captureArt=out.getvalue()
            self._draft.update(art=art_url(self.captureArt),artNote="Cover ready to embed")
            self.draftChanged.emit()
        except Exception as e:self.report("Artwork: "+str(e))
    @Slot()
    def clearCaptureArt(self):
        self.captureArt=None;self._draft.update(art="",artNote="No artwork selected");self.draftChanged.emit()
    @Property("QVariantMap",notify=fileChanged)
    def track(self): return self._file
    @Property(float,notify=positionChanged)
    def position(self): return self.player.position()/1000.
    @Property(bool,notify=positionChanged)
    def playing(self): return self.player.playbackState()==QMediaPlayer.PlaybackState.PlayingState
    def update(self,**values): self._state.update(values); self.changed.emit()
    def report(self,msg): self.update(status=str(msg))
    def update_file(self,**values): self._file.update(values); self.fileChanged.emit()
    @Slot()
    def refresh(self):
        if self.proc or self._state["saving"] or self._state["pending"]: return
        try:
            streams=rec.streams()
            active={rec.browser_family(s) for s in streams} - {None}
            browsers=rec.installed_browsers() | active
            available={}; options=[]; active_keys=[]
            for browser,(name,*_) in sorted(rec.BROWSERS.items(),key=lambda item:item[1][0].casefold()):
                key="browser:"+browser
                if browser not in browsers: continue
                available[key]=None
                options.append({"key":key,"label":name+" · follow playback"})
                if browser in active: active_keys.append(key)
            for s in streams:
                if rec.browser_family(s): continue
                key=str(s["index"]); available[key]=s
                options.append({"key":key,"label":rec.label(s)})
                active_keys.append(key)
            old=self._sourceKey
            if self.preferredBrowser in available and (not old or old not in available):
                selected=self.preferredBrowser
            elif old in available:
                selected=old
            else:
                selected=next(iter(active_keys or list(available)), "")
            self.available=available
            if options!=self._sources or selected!=old:
                self._sources=options; self._sourceKey=selected
                self._state["sources"]=options
                self.sourcesChanged.emit()
        except Exception as e:
            self.report("Audio routing unavailable: "+str(e))
    @Slot(str,result=bool)
    def setOutputFolder(self,path):
        # The active recovery file stays in its original location; only the final save changes.
        if self._state["saving"]:return False
        try:
            p=Path(path).expanduser()
            if not path.strip() or not p.is_dir():raise ValueError("Choose an existing output folder")
            p=p.resolve()
            if not os.access(p,os.W_OK|os.X_OK):raise ValueError("Choose a writable output folder")
            self.update(folder=str(p))
            return True
        except (OSError,ValueError) as e:
            self.report(str(e));return False
    @Slot()
    def chooseFolder(self):
        if self._state["saving"]:return
        p=QFileDialog.getExistingDirectory(None,"Choose final MP3 output folder",self._state["folder"])
        if p:self.setOutputFolder(p)
    @Slot(str)
    def openFolder(self,path):
        if Path(path).is_dir():subprocess.Popen(["xdg-open",path],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    @Slot(str,str,str,str,str,bool,bool,bool,float,float)
    def start(self,key,title,artist,quality,folder,listen,trim_start,trim_end,start_pad,end_pad):
        if self.proc or self._state["saving"] or self._state["pending"]: return
        self.player.stop()
        try:
            p=Path(folder).expanduser()
            if not p.is_dir(): raise ValueError("Choose an existing output folder")
            if key not in self.available: raise ValueError("Refresh and select an audio source")
            if quality not in ("320","256","192","128"):raise ValueError("Invalid bitrate")
            self.setFilename(title);self.setDraftTag("Artist",artist)
            self.target=None; self.partial=p/(".aurora-recording-"+secrets.token_hex(8)+".mp3")
            self.trim=(trim_start,trim_end,start_pad,end_pad)
            self.selectSource(key)
            browser=key.split(":",1)[1] if key.startswith("browser:") else None
            self.route=rec.Route(listen); self.route.open(self.available[key],browser=browser)
            self.reader=StereoReader()
            self.proc=subprocess.Popen(stereo_command(self.route.name+".monitor",self.partial,quality,title,artist),stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=self.reader.writer)
            self.started=time.monotonic(); self.activeStreams=[];self.holds=[-60.,-60.];self.holdTimes=[0.,0.];self.displayPeaks=[-60.,-60.];self.meterTime=self.started
            self._visual.update(history=[],left=0.,right=0.,leftDb="—",rightDb="—",leftHold=0.,rightHold=0.);self.visualChanged.emit()
            self.update(recording=True,history=[],clock="00:00:00",left=0.,right=0.,leftDb="—",rightDb="—",folder=str(p),status="Recording · waiting for audio")
            self.subscription.start("pactl",["subscribe"]); self.timer.start();self.routeTimer.start();self.routeTick()
        except Exception as e:
            self.cleanup(); self.proc=None
            if self.reader:self.reader.close();self.reader=None
            self.update(recording=False,saving=False,status="Could not record: "+str(e))
    def audio_event(self):
        data=bytes(self.subscription.readAllStandardOutput())
        if self.proc and b"Event 'new' on sink-input" in data:
            try:self.activeStreams=self.route.sync()
            except Exception as e:self.finish("Routing interrupted: "+str(e))
    def routeTick(self):
        if not self.proc:return
        try:
            if self.proc.poll() is not None:self.finish("Recorder ended unexpectedly");return
            self.activeStreams=self.route.sync()
            sec=int(time.monotonic()-self.started)
            quiet=time.monotonic()-self.reader.last_audio>2
            status="Waiting for playback · browser reconnects automatically" if not self.activeStreams and self.route.browser else ("Source disconnected · stop and refresh" if not self.activeStreams else ("No signal detected · check playback" if quiet else "Recording · "+(self._draft["filename"] or "Untitled")))
            self.update(clock=f"{sec//3600:02}:{sec//60%60:02}:{sec%60:02}",status=status)
        except Exception as e:self.finish("Audio connection lost: "+str(e))
    def tick(self):
        if not self.proc:return
        try:
            self.reader.poll()
            now=time.monotonic();dt=max(.001,min(.2,now-self.meterTime));self.meterTime=now
            fresh=now-self.reader.last_frame<.15
            raw=[max(self.reader.left,self.reader.batch[0]),max(self.reader.right,self.reader.batch[1])] if fresh else [-math.inf,-math.inf]
            for i,v in enumerate(raw):
                db=max(-60.,min(0.,v)) if math.isfinite(v) else -60.
                self.displayPeaks[i]=max(db,self.displayPeaks[i]-42*dt)
                if db>=self.holds[i]:
                    self.holds[i]=db;self.holdTimes[i]=now+.85
                elif now>self.holdTimes[i]:
                    self.holds[i]=max(db,self.holds[i]-20*dt)
            fmt=lambda n:f"{n:.1f} dBFS" if math.isfinite(n) and n>-85 else "—"
            values=dict(history=self.reader.history[:],left=meter(self.displayPeaks[0]),right=meter(self.displayPeaks[1]),leftDb=fmt(raw[0]),rightDb=fmt(raw[1]),leftHold=meter(self.holds[0]),rightHold=meter(self.holds[1]))
            self._state.update(values);self._visual.update(values);self.visualChanged.emit()
        except Exception as e:self.finish("Audio analysis interrupted: "+str(e))
    def cleanup(self):
        self.timer.stop();self.routeTimer.stop()
        if self.subscription.state()!=QProcess.ProcessState.NotRunning:
            self.subscription.terminate()
            if not self.subscription.waitForFinished(500):self.subscription.kill();self.subscription.waitForFinished(500)
        if self.proc:
            if self.proc.poll() is None:
                try:self.proc.stdin.write(b"q");self.proc.stdin.flush();self.proc.wait(timeout=6)
                except (OSError,subprocess.TimeoutExpired):
                    self.proc.terminate()
                    try:self.proc.wait(timeout=3)
                    except subprocess.TimeoutExpired:self.proc.kill();self.proc.wait()
            if self.proc.stdin:self.proc.stdin.close()
        warnings=self.route.close() if self.route else []
        self.route=None
        return warnings
    @Slot()
    def stop(self):self.finish()
    def finish(self,warning=""):
        if not self.proc:return
        self.timer.stop();self.routeTimer.stop()
        self.update(recording=False,saving=True,status="Preparing recording · checking edge silence…")
        QApplication.processEvents()
        proc=self.proc; warnings=self.cleanup(); self.proc=None
        self.reader.poll(); peak=self.reader.max_peak; errors=self.reader.errors(); self.reader.close();self.reader=None
        try:
            if warning or proc.returncode!=0 or peak<=-85:
                raise RuntimeError(warning or ("No audible audio detected" if peak<=-85 else errors[-400:]))
            src=self.partial
            note=""
            try:
                src,a,b=rec.trim_recorded_mp3(src,src.with_name(src.stem+"-trimmed.mp3"),*self.trim)
                note=f" · trimmed {a:.2f}s start / {b:.2f}s end"
            except Exception as e:note=" · trim failed; original audio kept ("+str(e)+")"
            self.pendingSource=src
            self.reviewPending()
            self.update(pending=True,recoveryPath=str(src),status="Ready to save one MP3"+note)
        except Exception as e:self.report(str(e)+(" · recovered partial: "+str(self.partial) if self.partial.exists() else ""))
        finally:
            empty=dict(left=0.,right=0.,leftDb="—",rightDb="—",leftHold=0.,rightHold=0.)
            self._visual.update(empty);self.visualChanged.emit();self.update(saving=False,**empty)
            if warnings:self.report(self._state["status"]+" · routing warning: "+"; ".join(warnings))
            self.refresh()
    @Slot()
    def reviewPending(self):
        if not self.pendingSource:return
        p=self.pendingSource;self.player.stop()
        duration=rec.probe_duration(p);self.player.setSource(QUrl.fromLocalFile(str(p)))
        self.update_file(path=str(p),name=(self._draft["filename"] or "Untitled recording")+" (unsaved)",duration=duration,wave=waveform(p,duration),tags=dict(self._draft["tags"]),art="",artNote="Recording artwork is staged separately")
    @Slot(float,float,result=bool)
    def saveRecording(self,lower=0.,upper=1.):
        if not self._state["pending"] or self._state["saving"]:return False
        try:
            raw=self._draft["filename"].strip()
            if raw.lower().endswith(".mp3"):raw=raw[:-4].strip()
            if not raw:raise ValueError("Enter a filename before saving")
            folder=Path(self._state["folder"])
            if not folder.is_dir():raise ValueError("Choose an existing output folder; the unsaved recording is retained")
            target=folder/(rec.clean_name(raw)+".mp3")
            if target.exists():raise ValueError("That filename already exists. Choose a different filename; no duplicate or overwrite was created.")
            fields=dict(self._draft["tags"]);fields["Lyrics"]=self._draft["lyrics"]
            if not fields.get("Title","").strip():fields["Title"]=raw
            self.update(saving=True,status="Saving audio, metadata and artwork together…")
            QApplication.processEvents()
            self.player.stop(); self.player.setSource(QUrl())
            recording_copy(self.pendingSource,target,fields,self.captureArt,lower,upper)
            for p in {self.partial,self.pendingSource}:
                if p and p.exists():
                    try:p.unlink()
                    except OSError:pass
            self.partial=self.pendingSource=None
            self.captureArt=None;self._draft=self.blankDraft();self.draftChanged.emit()
            self.update(pending=False,recoveryPath="",lastFile=str(target),status="Saved "+target.name+" · audio, tags and artwork")
            self.load(str(target))
            self.report("Saved "+target.name+" · audio, tags and artwork")
            return True
        except Exception as e:
            self.report("Save failed: "+str(e))
            if self.pendingSource:self.player.setSource(QUrl.fromLocalFile(str(self.pendingSource)))
            return False
        finally:self.update(saving=False)
    @Slot()
    def openLast(self):
        if not self._state["pending"] and self._state["lastFile"]:self.load(self._state["lastFile"])
    @Slot()
    def openFiles(self):
        if self._state["pending"] or self.proc:return
        files,_=QFileDialog.getOpenFileNames(None,"Open MP3 files",str(Path.home()),"MP3 audio (*.mp3 *.MP3)")
        if files:self.add_files(files)
    @Slot()
    def openCollection(self):
        if self._state["pending"] or self.proc:return
        folder=QFileDialog.getExistingDirectory(None,"Browse MP3 folder (read only)",str(Path.home()))
        if folder:self.add_files([str(p) for p in sorted(Path(folder).rglob("*")) if p.is_file() and p.suffix.lower()==".mp3"])
    def add_files(self,paths):
        entries=[dict(name=Path(p).name,path=str(p)) for p in paths]
        self.update_file(files=entries)
        if entries:self.load(entries[0]["path"])
        else:self.report("No MP3 files found")
    @Slot(str)
    def load(self,path):
        if self.proc or self._state["pending"]:return
        try:
            p=Path(path); self.player.stop()
            if not p.is_file() or p.suffix.lower()!=".mp3":raise ValueError("Select an MP3")
            t=tag.tags(p); duration=rec.probe_duration(p); data=t.getall("APIC")
            vals={name:str(t.getall(k)[0]) if t.getall(k) else "" for name,k in tag.FIELDS.items()}
            self.art=None; self.player.setSource(QUrl.fromLocalFile(str(p)))
            self.update_file(path=str(p),name=p.name,duration=duration,wave=waveform(p,duration),tags=vals,art=art_url(data[0].data) if data else "",artNote="Embedded cover" if data else "No embedded cover")
            self.report("Opened "+p.name+" · original unchanged")
        except Exception as e:self.report("Open failed: "+str(e))
    @Slot()
    def togglePlay(self):
        if self.proc or not self._file["path"]:return
        if self.playing:self.player.pause()
        else:self.player.play()
    @Slot(float)
    def seek(self,value):self.player.setPosition(max(0,int(value*1000)))
    @Slot(str)
    def pickArt(self,size):
        if self._state["pending"]:self.pickCaptureArt(size);return
        if not self._file["path"]:return
        p,_=QFileDialog.getOpenFileName(None,"Choose cover artwork",str(Path.home()/"Downloads"),"Images (*.png *.jpg *.jpeg *.webp *.bmp)")
        if not p:return
        try:
            im=ImageOps.exif_transpose(Image.open(p)).convert("RGB")
            if size!="Original":im=ImageOps.fit(im,(int(size),int(size)))
            out=io.BytesIO();im.save(out,format="JPEG",quality=94);self.art=out.getvalue()
            self.update_file(art=art_url(self.art),artNote="Replacement staged · export to apply")
        except Exception as e:self.report("Artwork: "+str(e))
    @Slot()
    def removeArt(self):
        if self._state["pending"]:self.clearCaptureArt();return
        if self._file["path"]:self.art=b"";self.update_file(art="",artNote="Removal staged · export to apply")
    @Slot()
    def extractArt(self):
        if not self._file["path"]:return
        try:
            a=tag.tags(Path(self._file["path"])).getall("APIC")
            if not a:return self.report("No embedded cover to extract")
            ext=".png" if a[0].mime=="image/png" else ".jpg"
            p,_=QFileDialog.getSaveFileName(None,"Extract embedded artwork",str(Path.home()/"Downloads"/(Path(self._file["path"]).stem+ext)),"Image (*"+ext+")")
            if p:
                with open(p,"xb") as f:f.write(a[0].data)
                self.report("Artwork extracted")
        except Exception as e:self.report("Extract: "+str(e))
    @Slot("QVariantMap",float,float)
    def export(self,fields,lower,upper):
        if self._state["pending"]:self.saveRecording(lower,upper);return
        if not self._file["path"] or self.proc:return
        try:
            source=Path(self._file["path"]); self.player.pause()
            dest,_=QFileDialog.getSaveFileName(None,"Export a new MP3 copy",str(unique(Path(self._state["folder"]),source.stem+" - Aurora")),"MP3 audio (*.mp3)")
            if not dest:return
            p=Path(dest)
            if p.suffix.lower()!=".mp3":p=p.with_suffix(".mp3")
            if p.exists():raise ValueError("Choose a new filename; existing files are never overwritten")
            edits={k:str(fields.get(name,"")) for name,k in tag.FIELDS.items() if name in fields and str(fields[name])!=self._file["tags"].get(name,"")}
            export_copy(source,p,edits,self.art,lower,upper)
            self.update(lastFile=str(p),status="Exported "+p.name+" · source unchanged")
        except Exception as e:self.report("Export failed: "+str(e))
    @Slot()
    def shutdown(self):
        if self.proc:self.finish()
        self.player.stop()

def main():
    os.environ.setdefault("QT_QUICK_CONTROLS_STYLE","Basic")
    app=QApplication(sys.argv); app.setApplicationName("Nova Music Studio Aurora")
    from PySide6.QtCore import qInstallMessageHandler
    qInstallMessageHandler(lambda mode,ctx,msg: print(msg,file=sys.stderr,flush=True))
    from PySide6.QtGui import QIcon
    app.setWindowIcon(QIcon(str(HERE/"aurora.svg")))
    studio=Studio(); engine=QQmlApplicationEngine(); engine.rootContext().setContextProperty("studio",studio)
    engine.load(QUrl.fromLocalFile(str(HERE/"Main.qml")))
    if not engine.rootObjects():return 1
    app.aboutToQuit.connect(studio.shutdown)
    if "--smoke" in sys.argv:QTimer.singleShot(800,app.quit)
    result=app.exec()
    del engine
    return result
if __name__=="__main__":sys.exit(main())
