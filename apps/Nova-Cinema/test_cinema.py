"""Integration tests using synthetic video and silent audio only."""
import os,sys,time,tempfile,subprocess,hashlib
from pathlib import Path
from PySide6.QtCore import QUrl,QMetaObject,qInstallMessageHandler
from PySide6.QtWidgets import QApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickWindow
from PySide6.QtMultimedia import QMediaPlayer
from cinema import Cinema,HERE,read_subtitles

def spin(app,t):
    end=time.monotonic()+t
    while time.monotonic()<end:app.processEvents();time.sleep(.01)
def wait(app,predicate,timeout=12):
    end=time.monotonic()+timeout
    while time.monotonic()<end:
        spin(app,.04)
        if predicate():return
    raise AssertionError("Timed out")
def ff(*args):
    subprocess.run(["ffmpeg","-v","error","-nostdin","-y",*args],check=True,stdout=subprocess.DEVNULL)
def make(root):
    srt=root/"captions.srt"
    srt.write_text("1\n00:00:01,000 --> 00:00:06,000\nA synthetic subtitle\n\n2\n00:00:07,000 --> 00:00:09,000\nEnd of test\n")
    mkv=root/"multi-track.mkv"
    ff("-f","lavfi","-i","testsrc2=size=320x180:rate=24:duration=10","-f","lavfi","-i","anullsrc=r=48000:cl=stereo","-f","lavfi","-i","anullsrc=r=48000:cl=stereo","-i",str(srt),"-map","0:v","-map","1:a","-map","2:a","-map","3:s","-c:v","libx264","-preset","ultrafast","-c:a","aac","-c:s","srt","-metadata:s:a:0","title=First audio","-metadata:s:a:1","title=Second audio","-t","10",str(mkv))
    files=[mkv]
    for filename,codec,opts in [
        ("h264.mp4","libx264",["-preset","ultrafast"]),
        ("hevc.mov","libx265",["-preset","ultrafast","-x265-params","pools=1:frame-threads=1:log-level=error","-tag:v","hvc1"]),
        ("vp9.webm","libvpx-vp9",["-deadline","realtime","-cpu-used","8"]),
        ("mpeg4.avi","mpeg4",[]),
        ("mpeg2.mpg","mpeg2video",[]),
        ("wmv.wmv","wmv2",[]),
        ("av1.mkv","libaom-av1",["-cpu-used","8","-threads","2"]),
        ("h264.ts","libx264",["-preset","ultrafast"])
    ]:
        p=root/filename
        ff("-f","lavfi","-i","testsrc2=size=320x180:rate=24:duration=4","-c:v",codec,*opts,"-pix_fmt","yuv420p","-an",str(p));files.append(p)
    return files,srt
def main():
    app=QApplication([]);messages=[];qInstallMessageHandler(lambda mode,ctx,msg:messages.append(msg))
    with tempfile.TemporaryDirectory(prefix="nova-cinema-test-") as td:
        root=Path(td);os.environ["NOVA_CINEMA_CONFIG"]=str(root/"settings.json")
        files,srt=make(root);hashes={p:hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
        p=Cinema();engine=QQmlApplicationEngine();engine.rootContext().setContextProperty("cinema",p);engine.load(QUrl.fromLocalFile(str(HERE/"Main.qml")))
        assert engine.rootObjects(),messages
        win=engine.rootObjects()[0];spin(app,.2);assert win.property('mini') and win.width()==520 and win.height()==370
        QMetaObject.invokeMethod(win,'toggleMini');spin(app,.2);assert not win.property('mini') and win.width()==1120
        print('PASS starts in Mini mode and expands to normal size',flush=True)
        sink=p.media.videoSink();assert sink is not None
        frames=[];sink.videoFrameChanged.connect(lambda f:frames.append(f.size()) if f.isValid() else None)
        p.add_paths([str(f) for f in files]);wait(app,lambda:p.media.hasVideo() and p.media.position()>100 and len(frames)>0)
        assert len(p.media.audioTracks())==2 and len(p.media.subtitleTracks())==1
        p.audioTrack(1);assert p.audioIndex==1;p.subtitleTrack(1);assert p.subtitleIndex==1
        print("PASS MKV H.264, dual audio tracks and embedded subtitle selection",flush=True)
        p.load_subtitle(srt);assert p.state["externalActive"] and p.subtitleIndex==2
        p.subtitleDelay(1000);p.seek(3500);wait(app,lambda:p.position>=3400 and "synthetic" in p.caption)
        p.toggle();wait(app,lambda:p.media.playbackState()==QMediaPlayer.PlaybackState.PausedState)
        pos=p.position;spin(app,.3);assert abs(p.position-pos)<150
        p.persist();assert p._resume[p.path()]>=3000
        p.rate(1.5);assert abs(p.media.playbackRate()-1.5)<.01;p.rate(1.)
        p.volume(40);assert abs(p.audio.volume()-.4)<.01;p.mute();assert p.audio.isMuted();p.mute()
        p.theme("Ice");assert p.state["theme"]=="Ice"
        print("PASS seek, pause, speed, volume, external subtitles and subtitle timing",flush=True)
        shots=HERE/"test-screens";shots.mkdir(exist_ok=True);spin(app,.1);win.grabWindow().save(str(shots/"playing.png"))
        for i,path in enumerate(files[1:],1):
            before=len(frames);p.playIndex(i)
            wait(app,lambda:len(frames)>before and p.path()==str(path) and p.media.hasVideo() and p.position>100)
            assert p.media.error()==QMediaPlayer.Error.NoError,(path,p.media.errorString())
            print("PASS playback",path.name,flush=True)
        p.playIndex(0);wait(app,lambda:p.position>=3000)
        print("PASS per-file resume",p.position,flush=True)
        assert QMetaObject.invokeMethod(win,"toggleMini");spin(app,.2);assert win.property("mini");win.grabWindow().save(str(shots/"mini.png"))
        QMetaObject.invokeMethod(win,"toggleMini");spin(app,.2);assert not win.property("mini")
        QMetaObject.invokeMethod(win,"showFull");wait(app,lambda:win.property("full"))
        wait(app,lambda:not win.property("controlsVisible"),8)
        QMetaObject.invokeMethod(win,"revealControls");assert win.property("controlsVisible")
        QMetaObject.invokeMethod(win,"showFull");wait(app,lambda:not win.property("full"))
        print("PASS fullscreen and automatic control visibility",flush=True)
        p.stop();spin(app,.2);p.persist();assert p._resume.get(str(files[0]),0)>=3000
        p.remove(2);assert len(p.queue)==len(files)-1
        assert all(hashlib.sha256(f.read_bytes()).hexdigest()==h for f,h in hashes.items())
        print("PASS compact mode, playlist removal, persistence and source integrity",flush=True)
        p.shutdown();win.hide();engine.deleteLater();spin(app,.2)
        bad=[m for m in messages if any(x in m for x in ("TypeError","ReferenceError","Cannot assign","Binding loop"))]
        assert not bad,bad
        print("ALL NOVA CINEMA TESTS PASSED",flush=True)
if __name__=="__main__":main()
