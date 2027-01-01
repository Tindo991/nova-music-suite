import hashlib, io, math, os, re, subprocess, tempfile, time
from pathlib import Path
from PySide6.QtCore import QTimer, QUrl, QMetaObject, Qt, qInstallMessageHandler
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickWindow
from PySide6.QtWidgets import QApplication
from PIL import Image
import aurora as a
import recorder_engine as r
import tag_engine as t

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def spin(app, seconds):
    until=time.monotonic()+seconds
    while time.monotonic()<until:
        app.processEvents();time.sleep(.035)

def main():
    os.environ["QT_QUICK_CONTROLS_STYLE"]="Basic"
    messages=[]
    qInstallMessageHandler(lambda mode,ctx,msg:messages.append(msg))
    app=QApplication([])
    with tempfile.TemporaryDirectory(prefix="aurora-test-") as td:
        p=Path(td);t.BACKUP=p/"tag-backups"
        during=p/"during-capture";during.mkdir();final=p/"final-output";final.mkdir()
        wav=p/"synthetic.wav"
        # 4s silence, 3s stereo signal, 2s silence, 2s signal, 3s silence
        expr="(0.28*between(t,4,7)+0.95*between(t,9,11))*sin(2*PI*440*t)|(0.12*between(t,4,7)+0.65*between(t,9,11))*sin(2*PI*660*t)"
        subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i",f"aevalsrc='{expr}':s=44100:d=14","-c:a","pcm_s16le",str(wav)],check=True)
        default=r.pactl("get-default-sink")
        module=r.pactl("load-module","module-null-sink","sink_name=aurora_test_source","rate=48000","channels=2")
        process=None;s=None
        try:
            play_started=time.monotonic();process=subprocess.Popen(["paplay","--device=aurora_test_source",str(wav)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            spin(app,.25)
            s=a.Studio()
            source=next((x for x in r.streams() if r.sink_name(x["sink"])=="aurora_test_source"),None)
            assert source, "Synthetic stream not found"
            s.refresh()
            engine=QQmlApplicationEngine();engine.rootContext().setContextProperty("studio",s)
            engine.load(QUrl.fromLocalFile(str(a.HERE/"Main.qml")))
            assert engine.rootObjects(),messages
            win=engine.rootObjects()[0];spin(app,.2)
            if not isinstance(win,QQuickWindow):
                import shiboken6
                win=shiboken6.wrapInstance(shiboken6.getCppPointer(win)[0],QQuickWindow)
            combo=win.findChild(type(win).__mro__[-3],"captureSource") if False else None
            from PySide6.QtCore import QObject
            combo=win.findChild(QObject,"captureSource")
            assert combo and combo.property("count")>=2
            # Metadata and artwork can be staged before recording and edited after Stop.
            cover=p/"cover.png";Image.new("RGB",(512,512),(14,160,180)).save(cover)
            s.setFilename("Synthetic capture")
            s.setDraftTag("Title","Synthetic final title")
            s.setDraftTag("Album","Aurora test album")
            s.stageCaptureArt(cover)
            assert s.draft["art"].startswith("data:image/jpeg")
            QMetaObject.invokeMethod(win,"showDetails");spin(app,.2)
            details=win.findChild(QObject,"recordingDetails")
            assert details.property("visible")
            win.grabWindow().save(str(a.HERE/"test-screens"/"recording-details-v11.png"))
            QMetaObject.invokeMethod(details,"close");spin(app,.1)
            s.start(str(source["index"]),"Synthetic capture","Aurora Test","320",str(p),False,True,True,.5,1.)
            assert s.state["recording"],s.state
            partial=s.partial;proc=s.proc
            assert win.findChild(QObject,"captureFolderBrowse").property("enabled")
            assert s.setOutputFolder(str(during)) and s.state["folder"]==str(during)
            spin(app,.05)
            assert win.findChild(QObject,"captureFolder").property("text")==str(during)
            assert s.partial==partial and s.proc is proc and proc.poll() is None
            assert not s.setOutputFolder(str(p/"missing")) and s.state["folder"]==str(during)
            observed=[];first_signal=None
            for _ in range(31):
                spin(app,.2); observed.append((s.state["left"],s.state["right"],s.state["leftDb"],s.state["rightDb"]))
                if first_signal is None and s.state["left"]>.5:
                    first_signal=time.monotonic()-play_started
                    win.grabWindow().save(str(a.HERE/"test-screens"/"live-meter-v11.png"))
            assert any(l>rr>0 for l,rr,_,_ in observed),observed
            assert s.reader.max_peak>-30
            assert len(s.reader.history)>90, len(s.reader.history)
            assert s.visual["leftHold"]>s.visual["rightHold"]>0
            assert s.timer.interval()==33
            print("PASS 33ms meter cadence and 30fps measured audio frames",len(s.reader.history),flush=True)
            s.setDraftTag("Genre","Test while recording")
            win.grabWindow().save(str(a.HERE/"test-screens"/"live-meter-v11.png"))
            assert any(l>rr>0 for l,rr in s.state["history"]),s.state["history"]
            print("PASS actual routed capture, stereo waveform and levels",max(observed),flush=True)
            QMetaObject.invokeMethod(win,"changeMode");spin(app,.3)
            assert win.property("compact") and win.width()==510, (win.width(),win.property("compact"))
            assert s.state["recording"]
            print("PASS compact recording mode while capture continues",flush=True)
            QMetaObject.invokeMethod(win,"changeMode");high=[];captured_high=False
            for _ in range(38):
                spin(app,.2);high.append((s.visual["left"],s.visual["right"]))
                if not captured_high and s.visual["left"]>=58/60 and 54/60<=s.visual["right"]<58/60:
                    win.grabWindow().save(str(a.HERE/"test-screens"/"high-meter-v11.png"));captured_high=True
            assert captured_high, high
            print("PASS actual orange and red meter levels",max(high),flush=True)
            QMetaObject.invokeMethod(win,"stopCapture");spin(app,.25)
            assert s.state["pending"] and details.property("visible"),s.state
            assert not any(f.suffix==".mp3" and not f.name.startswith(".") for f in p.iterdir()),list(p.iterdir())
            assert s.pendingSource.exists() and s.pendingSource.parent==p
            assert win.findChild(QObject,"detailsFolderBrowse").property("enabled")
            assert s.setOutputFolder(str(final)) and s.state["folder"]==str(final)
            assert s.pendingSource.parent==p and s.pendingSource.exists()
            pending_audio=t.audiohash(s.pendingSource)
            s.setDraftTag("Comments","Updated after recording")
            existing=final/"Existing.mp3";existing.write_bytes(b"protected")
            s.setFilename("Existing")
            assert not s.saveRecording(0,1)
            assert existing.read_bytes()==b"protected" and s.state["pending"]
            s.setFilename("Synthetic capture.mp3")
            win.grabWindow().save(str(a.HERE/"test-screens"/"save-recording-v11.png"))
            assert s.saveRecording(0,1),s.state
            QMetaObject.invokeMethod(details,"close");spin(app,.2)
            out=final/"Synthetic capture.mp3"
            assert out.exists() and not s.state["pending"],s.state
            assert t.audiohash(out)==pending_audio
            assert not any(f.name.startswith(".aurora-") for f in p.iterdir()),list(p.iterdir())
            stored=t.tags(out)
            assert str(stored["TIT2"])=="Synthetic final title" and str(stored["TALB"])=="Aurora test album"
            assert str(stored["TCON"])=="Test while recording" and "Updated after recording" in str(stored.getall("COMM")[0])
            assert stored.getall("APIC") and not (p/"tag-backups").exists()
            assert len([f for f in final.glob("*.mp3") if f.name!="Existing.mp3"])==1
            assert not list(p.glob("*.mp3")) and not list(during.glob("*.mp3"))
            print("PASS destination changes during live capture and review, recovery preserved, exactly one final MP3",flush=True)
            print("PASS single save with staged filename, before/during/after metadata and artwork; collision rejected",flush=True)
            duration,leading,trailing=r.edge_silences(out)
            assert 7.6<duration<9.0,(duration,leading,trailing,s.state)
            assert .35<leading<.75,(leading,duration,trailing)
            assert .8<duration-trailing<1.25,(duration-trailing,duration,leading)
            logs=subprocess.run(["ffmpeg","-hide_banner","-i",str(out),"-af","silencedetect=noise=-55dB:d=0.5","-f","null","-"],capture_output=True,text=True).stderr
            assert any(1.95<float(x)<2.05 for x in re.findall(r"silence_duration: ([\d.]+)",logs)),logs
            print("PASS automatic trim and preserved internal silence",round(duration,3),round(leading,3),round(duration-trailing,3),flush=True)
            assert r.pactl("get-default-sink")==default
            assert not any(v["name"].startswith("nova_capture_") for v in r.items("sinks"))
            print("PASS route cleanup and default audio sink restored",flush=True)
            original=sha(out); original_audio=t.audiohash(out)
            s.add_files([str(out)]);assert s.track["path"]==str(out)
            assert len(s.track["wave"])==320 and max(s.track["wave"])>.1
            win.setProperty("page",1);spin(app,.25)
            s.output.setVolume(0);s.togglePlay();spin(app,.6)
            assert s.position>0,s.position
            s.togglePlay()
            print("PASS decoded waveform, file collection and playback preview",flush=True)
            im=Image.new("RGB",(512,512),(14,160,180));buff=io.BytesIO();im.save(buff,format="JPEG")
            tagged=p/"tagged.mp3"
            a.export_copy(out,tagged,{"TIT2":"Edited Test","TPE1":"Test Artist"},buff.getvalue())
            assert sha(out)==original and t.audiohash(tagged)==original_audio
            tags=t.tags(tagged);assert str(tags["TIT2"])=="Edited Test" and tags.getall("APIC")
            s.load(str(tagged));win.setProperty("page",2);spin(app,.25)
            assert s.track["art"].startswith("data:image/jpeg")
            trimmed=p/"manual.mp3";a.export_copy(tagged,trimmed,{},None,.15,.75)
            assert abs(r.probe_duration(trimmed)-r.probe_duration(tagged)*.6)<.2
            assert t.tags(trimmed).getall("APIC") and sha(out)==original
            try:a.export_copy(out,tagged,{},None);raise AssertionError("Overwrite permitted")
            except FileExistsError:pass
            win.setProperty("page",3);spin(app,.15)
            print("PASS metadata/artwork export, untouched source/bitstream, manual trim, overwrite protection",flush=True)
            # Capture UI image files outside the music library for later inspection.
            screenshots=a.HERE/"test-screens";screenshots.mkdir(exist_ok=True)
            for index,name in enumerate(["capture","edit","artwork","collection"]):
                win.setProperty("page",index);spin(app,.2);win.grabWindow().save(str(screenshots/(name+".png")))
            bad=[m for m in messages if "TypeError" in m or "ReferenceError" in m or "Binding loop" in m]
            assert not bad,bad
            print("PASS QML runtime across all four pages",flush=True)
            win.hide();s.shutdown();engine.deleteLater();spin(app,.2)
        finally:
            if s and s.proc:s.finish("Test stopped")
            if process and process.poll() is None:process.terminate();process.wait()
            r.pactl("unload-module",module)
            if r.pactl("get-default-sink")!=default:r.pactl("set-default-sink",default)
    print("ALL TESTS PASSED")
if __name__=="__main__":main()
