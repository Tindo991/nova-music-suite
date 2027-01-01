import hashlib, io, os, subprocess, tempfile, time
from pathlib import Path
import numpy as np
from PIL import Image
from mutagen.id3 import ID3,TIT2,TPE1,TALB,APIC
from mutagen.flac import FLAC
from PySide6.QtCore import QUrl,QMetaObject,qInstallMessageHandler,QObject,QPointF,Qt
from PySide6.QtCore import QEvent, QCoreApplication
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickWindow
from player import Player,HERE,collect,SpectrumPeaks,SPECTRUM_BANDS,SpectrumAnalysis
def pactl(*args):return subprocess.check_output(["pactl",*args],text=True).strip()
def visual_find(item,name):
    if item.objectName()==name:return item
    for child in item.childItems():
        found=visual_find(child,name)
        if found is not None:return found
    return None
def mouse(win,kind,pos,button,buttons):
    loc=QPointF(pos);global_pos=QPointF(win.mapToGlobal(pos))
    event=QMouseEvent(kind,loc,global_pos,button,buttons,Qt.KeyboardModifier.NoModifier)
    QCoreApplication.sendEvent(win,event)
def spin(app,t):
    end=time.monotonic()+t
    while time.monotonic()<end:app.processEvents();time.sleep(.014)
def wait(app,predicate,timeout=6):
    end=time.monotonic()+timeout
    while time.monotonic()<end:
        spin(app,.04)
        if predicate():return
    raise AssertionError("Wait timed out")
def hashfile(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rms_capture(app,sink,out):
    proc=subprocess.Popen(["ffmpeg","-v","error","-y","-f","pulse","-fragment_size","4096","-i",sink+".monitor","-t","0.85","-ac","2","-ar","48000","-f","f32le",str(out)],stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
    wait(app,lambda:proc.poll() is not None,10)
    if proc.returncode:raise RuntimeError(proc.stderr.read().decode())
    raw=np.fromfile(out,dtype="<f4")
    assert len(raw)>10000,len(raw)
    return float(np.sqrt(np.mean(raw**2)))
def test_peak_hold():
    p=SpectrumPeaks();zero=[0.]*SPECTRUM_BANDS
    levels=zero.copy();levels[0]=.9;levels[1]=.4
    p.update(levels,levels,10.)
    assert p.values[:2]==[.9,.4] and p.values[2:]==zero[2:]
    p.update(zero,zero,10.5)
    assert p.values[:2]==[.9,.4]
    p.update(zero,zero,10.65)
    assert .8<p.values[0]<.9 and .3<p.values[1]<.4
    old=p.values[0]
    p.update(zero,zero,10.8)
    assert p.values[0]<old
    levels[0]=.95
    p.update(levels,levels,10.9)
    assert p.values[0]==.95
    p.update(zero,zero,16.)
    assert p.values==zero
    p.reset()
    assert p.values==zero
    print("PASS per-band peak hold, decay, new peaks and reset",flush=True)

def test_library_calibration():
    import importlib.util
    from PySide6.QtCore import QByteArray
    from PySide6.QtMultimedia import QAudioBuffer,QAudioFormat
    spec=importlib.util.spec_from_file_location("library_spectrum",HERE.parent/"Nova-Music-Library"/"spectrum.py")
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    library=module.Spectrum();library.timer.stop()
    fmt=QAudioFormat();fmt.setSampleRate(44100);fmt.setChannelCount(1);fmt.setSampleFormat(QAudioFormat.SampleFormat.Float)
    analysis=SpectrumAnalysis(44100)
    for freq in (60,440,1000,8000):
        library.reset()
        signal=(.12*np.sin(2*np.pi*freq*np.arange(4096)/44100)).astype("<f4")
        buffer=QAudioBuffer(QByteArray(signal.tobytes()),fmt)
        assert buffer.isValid()
        library.receive(buffer)
        player=analysis.levels(np.column_stack((signal,signal)))
        assert np.allclose(player,library.target,atol=1e-6),(freq,np.max(np.abs(player-library.target)))
        assert np.allclose(analysis.levels(np.column_stack((signal,-signal))),player,atol=1e-6)
    library.close()
    print("PASS Music Library spectrum calibration for identical signals, plus stereo cancellation protection",flush=True)

def click_item(win,item):
    pos=item.mapToScene(QPointF(item.width()/2,item.height()/2)).toPoint()
    mouse(win,QEvent.Type.MouseButtonPress,pos,Qt.MouseButton.LeftButton,Qt.MouseButton.LeftButton)
    mouse(win,QEvent.Type.MouseButtonRelease,pos,Qt.MouseButton.LeftButton,Qt.MouseButton.NoButton)

def main():
    test_peak_hold()
    os.environ["QT_QUICK_CONTROLS_STYLE"]="Basic"
    messages=[];qInstallMessageHandler(lambda mode,ctx,msg:messages.append(msg))
    app=QApplication([])
    test_library_calibration()
    with tempfile.TemporaryDirectory(prefix="nova-player-test-") as td:
        root=Path(td);os.environ["NOVA_PLAYER_CONFIG"]=str(root/"settings.json")
        dests=[root/"Synthetic Alpha.mp3",root/"Synthetic Beta.flac",root/"Synthetic Gamma.wav"]
        for file,freq,fmt in zip(dests,[1000,440,660],["libmp3lame","flac","pcm_s16le"]):
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i",f"aevalsrc=0.15*sin(2*PI*{freq}*t)|0.15*sin(2*PI*{freq}*t):s=44100:d=20","-c:a",fmt,str(file)],check=True)
        t=ID3(dests[0]);t.add(TIT2(encoding=3,text=["Synthetic Alpha"]));t.add(TPE1(encoding=3,text=["Nova Test"]));t.add(TALB(encoding=3,text=["Audio Test Suite"]))
        cover=Image.new("RGB",(220,220),(23,130,154));b=io.BytesIO();cover.save(b,"JPEG");t.add(APIC(encoding=3,mime="image/jpeg",type=3,data=b.getvalue()));t.save(dests[0])
        f=FLAC(dests[1]);f["album"]="A Test Album";f.save()
        original={str(p):hashfile(p) for p in dests}
        m3u=root/"list.m3u8";m3u.write_text("#EXTM3U\nSynthetic Alpha.mp3\nSynthetic Beta.flac\nhttps://invalid.invalid/music.mp3\n")
        assert len(collect([m3u]))==2
        default=pactl("get-default-sink");sink="nova_player_test_"+str(os.getpid())
        module=pactl("load-module","module-null-sink","sink_name="+sink,"rate=48000","channels=2")
        if pactl("get-default-sink")!=default:pactl("set-default-sink",default)
        os.environ["PULSE_SINK"]=sink
        player=None
        try:
            player=Player();print("Backend:",player.engine.backend_name,flush=True);assert os.environ.get("NOVA_PLAYER_AUDIO_ENGINE","auto").lower() in ("auto",player.engine.backend_name.lower());engine=QQmlApplicationEngine();engine.rootContext().setContextProperty("player",player);engine.load(QUrl.fromLocalFile(str(HERE/"Main.qml")))
            assert engine.rootObjects(),messages
            win=engine.rootObjects()[0];spin(app,.2)
            assert player.timer.interval()==33
            player.addUrls([QUrl.fromLocalFile(str(f)) for f in dests])
            wait(app,lambda:len(player.queue)==3)
            assert player.state["title"]=="Synthetic Alpha" and player.state["art"].startswith("data:")
            player.add_paths([m3u]);wait(app,lambda:not player._loading)
            assert len(player.queue)==3
            print("PASS MP3/FLAC/WAV queue, artwork, ID3 tags, local M3U and duplicate prevention",flush=True)
            player.playIndex(0);wait(app,lambda:player.engine.state()==3 and player.engine.position()>.2)
            import json
            sink_index=next(s["index"] for s in json.loads(pactl("-f","json","list","sinks")) if s["name"]==sink)
            assert any(s["sink"]==sink_index for s in json.loads(pactl("-f","json","list","sink-inputs"))),"Engine not routed to isolated test sink"
            wait(app,lambda:max(player.spectrum)>.3)
            assert len(player.spectrum)==64
            assert len(player.spectrumPeaks)==64 and all(p>=v for p,v in zip(player.spectrumPeaks,player.spectrum))
            print("PASS actual audio playback through private audio sink and 64-band live spectrum",max(player.spectrum),flush=True)
            # Actual mouse drag; hold across multiple playback clock updates.
            seek=win.findChild(QObject,"seekSlider")
            handle=seek.property("handle")
            start=handle.mapToScene(QPointF(handle.width()/2,handle.height()/2)).toPoint()
            dest=seek.mapToScene(QPointF(seek.width()*.58,seek.height()/2)).toPoint()
            mouse(win,QEvent.Type.MouseButtonPress,start,Qt.MouseButton.LeftButton,Qt.MouseButton.LeftButton)
            mouse(win,QEvent.Type.MouseMove,dest,Qt.MouseButton.NoButton,Qt.MouseButton.LeftButton)
            spin(app,.45)
            assert seek.property("pressed")
            drag_value=seek.property("value")
            assert 9<drag_value<14,("seek thumb reset during drag",drag_value)
            fill=seek.findChild(QObject,"railFill")
            assert fill and fill.property("width")>seek.property("width")*.4, "Progress fill disappeared while dragging"
            mouse(win,QEvent.Type.MouseButtonRelease,dest,Qt.MouseButton.LeftButton,Qt.MouseButton.NoButton)
            wait(app,lambda:abs(player.engine.position()-drag_value)<1.0)
            fill=seek.findChild(QObject,"railFill")
            assert fill and fill.property("width")>seek.property("width")*.4
            player.seek(0);wait(app,lambda:player.engine.position()<1)
            print("PASS seek slider stays at dragged position across playback timer updates",flush=True)
            current=player.state["path"];pos=player.engine.position()
            win.setProperty("selectedPath",str(dests[1]))
            player.sortQueue("title",1)
            assert [e["title"] for e in player.queue]==["Synthetic Alpha","Synthetic Beta","Synthetic Gamma"]
            player.sortQueue("title",1)
            assert [e["title"] for e in player.queue]==["Synthetic Gamma","Synthetic Beta","Synthetic Alpha"]
            assert player.state["index"]==2 and player.state["path"]==current and player.engine.state()==3 and player.engine.position()>=pos
            player.sortQueue("album",1)
            assert [e["album"] for e in player.queue]==["","A Test Album","Audio Test Suite"]
            player.sortQueue("album",1)
            assert [e["album"] for e in player.queue]==["Audio Test Suite","A Test Album",""]
            player.sortQueue("title",1)
            assert win.property("selected")==1 and player.state["index"]==0
            assert win.minimumWidth()==win.maximumWidth()==590
            assert win.minimumHeight()<win.maximumHeight()
            win.resize(590,920);spin(app,.15);assert win.height()==920
            playlist=visual_find(win.contentItem(),"playlistPanelButton")
            eqbutton=visual_find(win.contentItem(),"eqPanelButton")
            panel=visual_find(win.contentItem(),"panelCard")
            assert playlist and eqbutton and panel and playlist.x()>eqbutton.x()
            track=player.state["path"]; queue=list(player.queue); pos=player.engine.position()
            click_item(win,playlist);spin(app,.15)
            assert win.property("page")==2 and not panel.isVisible() and win.height()==440
            assert player.state["playlistHeight"]==920
            assert player.state["path"]==track and player.queue==queue and player.engine.state()==3
            click_item(win,playlist);spin(app,.15)
            assert win.property("page")==0 and panel.isVisible() and win.height()==920
            click_item(win,eqbutton);spin(app,.15)
            assert win.property("page")==1 and win.minimumHeight()==win.maximumHeight()==740
            click_item(win,eqbutton);spin(app,.15)
            assert win.property("page")==2 and not panel.isVisible()
            click_item(win,playlist);spin(app,.15)
            assert win.property("page")==0 and win.height()==920 and player.state["playlistHeight"]==920
            assert player.state["path"]==track and player.engine.position()>=pos
            win.resize(590,770);spin(app,.15)
            print("PASS adjacent panel buttons toggle playlist/EQ while preserving playback, queue, and playlist size",flush=True)
            print("PASS ascending/descending title and album sorting, uninterrupted playback, selection and resize constraints",flush=True)
            player.setVolume(70)
            spin(app,.3)
            baseline=rms_capture(app,sink,root/"baseline.raw")
            assert baseline>.01,baseline
            live_before=max(player.spectrum)
            assert not player.equalizer["enabled"], "Fresh EQ should be bypassed"
            player.setPreamp(-12);assert player.equalizer["enabled"], "Preamp adjustment did not activate EQ"
            spin(app,.35)
            reduced=rms_capture(app,sink,root/"equalized.raw")
            assert reduced<baseline*.65,(baseline,reduced)
            wait(app,lambda:max(player.spectrum)<live_before-.10)
            print("PASS live spectrum tracks post-EQ attenuation",round(live_before,3),round(max(player.spectrum),3),flush=True)
            print("PASS actual audio equalizer attenuation",round(baseline,5),round(reduced,5),flush=True)
            foreign=subprocess.Popen(["paplay","--device="+sink,str(dests[2])],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            try:
                spin(app,.7)
                peaks=[]
                for _ in range(12):spin(app,.08);peaks.append(max(player.spectrum))
                assert max(peaks)<live_before-.10,(live_before,max(peaks))
                print("PASS spectrum ignores separate playback stream on same sink",round(max(peaks),3),flush=True)
            finally:
                if foreign.poll() is None:foreign.terminate()
                foreign.wait(timeout=3)
            # Drag actual EQ control through multiple gains, not just backend slots.
            win.setProperty("page",1);spin(app,.2)
            player.enableEQ(False);assert not player.equalizer["enabled"] and player.equalizer["preamp"]==-12
            slider=visual_find(win.contentItem(),"eqSlider-1k")
            handle=slider.property("handle")
            start=handle.mapToScene(QPointF(handle.width()/2,handle.height()/2)).toPoint()
            first=slider.mapToScene(QPointF(slider.width()/2,slider.height()*.25)).toPoint()
            second=slider.mapToScene(QPointF(slider.width()/2,slider.height()*.75)).toPoint()
            player.persist();mtime=player.config.stat().st_mtime_ns
            mouse(win,QEvent.Type.MouseButtonPress,start,Qt.MouseButton.LeftButton,Qt.MouseButton.LeftButton)
            mouse(win,QEvent.Type.MouseMove,first,Qt.MouseButton.NoButton,Qt.MouseButton.LeftButton)
            spin(app,.06)
            assert slider.property("pressed") and player.equalizer["gains"][5]>3
            assert player.equalizer["enabled"], "Dragging a band while bypassed did not activate EQ"
            assert visual_find(win.contentItem(),"eqSlider-1k")==slider
            mouse(win,QEvent.Type.MouseMove,second,Qt.MouseButton.NoButton,Qt.MouseButton.LeftButton)
            spin(app,.06)
            assert slider.property("pressed") and player.equalizer["gains"][5]<-3
            assert player.config.stat().st_mtime_ns==mtime, "Settings written during drag"
            if player.engine.backend_name=="GStreamer":
                assert player.engine.bands[5].get_property("gain")==player.equalizer["gains"][5]
            mouse(win,QEvent.Type.MouseButtonRelease,second,Qt.MouseButton.LeftButton,Qt.MouseButton.NoButton)
            spin(app,.45)
            assert player.config.stat().st_mtime_ns!=mtime
            import json
            saved_eq=json.loads(player.config.read_text())["eq"]
            assert saved_eq["enabled"] and saved_eq["gains"][5]==player.equalizer["gains"][5]
            print("PASS automatic EQ activation from bypass, stable slider drag, immediate gain and debounced settings write",flush=True)
            win.setProperty("page",0);spin(app,.15)
            player.preset("Bass");player.setBand(2,4)
            assert player.equalizer["enabled"] and player.equalizer["gains"][2]==4
            player.togglePlay();wait(app,lambda:player.engine.state()==4)
            pos=player.engine.position();spin(app,.3);assert abs(player.engine.position()-pos)<.15
            # Clicking a new position while paused must work without resuming.
            click=seek.mapToScene(QPointF(seek.width()*.36,seek.height()/2)).toPoint()
            mouse(win,QEvent.Type.MouseButtonPress,click,Qt.MouseButton.LeftButton,Qt.MouseButton.LeftButton)
            mouse(win,QEvent.Type.MouseButtonRelease,click,Qt.MouseButton.LeftButton,Qt.MouseButton.NoButton)
            wait(app,lambda:player.engine.state()==4 and 6<player.engine.position()<8.5)
            assert 6<seek.property("value")<8.5,seek.property("value")
            assert fill.property("width")>seek.property("width")*.25
            print("PASS paused click-to-seek and visible progress fill",flush=True)
            player.seek(10);spin(app,.2);player.togglePlay();wait(app,lambda:player.engine.state()==3 and player.engine.position()>9)
            print("PASS pause, seeking, resume, volume and EQ presets",flush=True)
            shots=HERE/"test-screens";shots.mkdir(exist_ok=True)
            win.grabWindow().save(str(shots/"playlist.png"))
            win.setProperty("page",1);spin(app,.25);win.grabWindow().save(str(shots/"equalizer.png"))
            QMetaObject.invokeMethod(win,"toggleMini");spin(app,.25);win.grabWindow().save(str(shots/"mini.png"))
            assert win.property("mini") and win.height()==340 and win.minimumHeight()==win.maximumHeight()==340
            QMetaObject.invokeMethod(win,"toggleMini");spin(app,.2)
            player.next();wait(app,lambda:player.engine.state()==3 and player.state["index"]==1)
            player.next();wait(app,lambda:player.engine.state()==3 and player.state["index"]==2)
            player.seek(0);spin(app,.2);player.previous();wait(app,lambda:player.state["index"]==1 and player.engine.state()==3)
            player.stop();assert not player.state["playing"] and not any(player.spectrumPeaks)
            print("PASS next/previous, stop, FLAC and WAV playback, compact mode",flush=True)
            current=player.state["path"];player.move(1,-1);assert player.state["path"]==current and player.state["index"]==0
            player.toggleShuffle();player.cycleRepeat();player.setTheme("Ice");player.next();wait(app,lambda:player.engine.state()==3)
            assert player.state["path"]!=current
            player.stop();player.remove(2);assert len(player.queue)==2
            assert {str(p):hashfile(p) for p in dests}==original
            player.persist();assert (root/"settings.json").exists()
            print("PASS playlist reordering, shuffle, repeat setting, removal, theme and source hashes unchanged",flush=True)
            bad=[m for m in messages if any(x in m for x in ("TypeError","ReferenceError","Binding loop","Cannot assign"))]
            assert not bad,bad
            win.hide();player.shutdown();engine.deleteLater();spin(app,.15)
            print("PASS QML runtime, settings persistence and source protection",flush=True)
        finally:
            if player:player.shutdown()
            pactl("unload-module",module)
            if pactl("get-default-sink")!=default:pactl("set-default-sink",default)
    print("ALL TESTS PASSED")
if __name__=="__main__":main()
