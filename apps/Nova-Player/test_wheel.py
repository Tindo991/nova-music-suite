import os,sys,tempfile,time,subprocess
from pathlib import Path
from PySide6.QtCore import QPoint,QPointF,Qt,QUrl,QCoreApplication,QObject
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import QApplication
from PySide6.QtQml import QQmlApplicationEngine
HERE=Path(__file__).resolve().parent
from player import Player,collect
from test_player import spin,wait,pactl
app=QApplication([])
with tempfile.TemporaryDirectory(prefix="nova-wheel-test-") as td:
    root=Path(td)
    os.environ["NOVA_PLAYER_CONFIG"]=str(root/"state.json")
    os.environ["QT_QUICK_CONTROLS_STYLE"]="Basic"
    f=root/"tone.wav"
    subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","sine=frequency=440:duration=40","-c:a","pcm_s16le",str(f)],check=True)
    default=pactl("get-default-sink")
    sink="nova_wheel_test_"+str(os.getpid())
    module=pactl("load-module","module-null-sink","sink_name="+sink,"rate=48000","channels=2")
    if pactl("get-default-sink")!=default:pactl("set-default-sink",default)
    os.environ["PULSE_SINK"]=sink
    p=None
    try:
        p=Player()
        entry=collect([str(f)])[0]
        p._queue=[entry]+[dict(entry,path=str(root/f"track-{n}.wav"),title=f"Track {n:03d}") for n in range(1,200)]
        p.queueChanged.emit()
        eng=QQmlApplicationEngine();eng.rootContext().setContextProperty("player",p)
        eng.load(QUrl.fromLocalFile(str(HERE/"Main.qml")))
        assert eng.rootObjects()
        win=eng.rootObjects()[0];lst=win.findChild(QObject,"playlistView")
        spin(app,.2)
        assert lst.property("count")==200
        pos=lst.mapToScene(QPointF(lst.width()/2,lst.height()/2)).toPoint()
        def wheel(delta):
            event=QWheelEvent(QPointF(pos),QPointF(win.mapToGlobal(pos)),QPoint(),QPoint(0,delta),Qt.MouseButton.NoButton,Qt.KeyboardModifier.NoModifier,Qt.ScrollPhase.NoScrollPhase,False)
            QCoreApplication.sendEvent(win,event)
        def y():return float(lst.property("contentY"))
        def measure(label):
            lst.setProperty("contentY",lst.property("originY"));spin(app,.2)
            start=y();wheel(-120);immediate=y()-start;spin(app,.25);settled=y()-start
            before=y()
            for _ in range(5):wheel(-120)
            spin(app,.3);burst=y()-before
            before=y();wheel(120);spin(app,.25);reverse=y()-before
            print(f"{label}: one notch immediate={immediate:.1f}px settled={settled:.1f}px five-notch burst={burst:.1f}px reverse={reverse:.1f}px",flush=True)
            if "--baseline" not in sys.argv:
                assert abs(immediate-138)<2 and abs(settled-138)<2 and abs(burst-690)<2 and abs(reverse+138)<2
        measure("Idle")
        p.playIndex(0);wait(app,lambda:p.engine.state()==3 and max(p.spectrum)>.2)
        before=p.engine.position();active=p.state["path"]
        visual_count=[0];p.visualChanged.connect(lambda:visual_count.__setitem__(0,visual_count[0]+1))
        measure("Playback")
        assert p.engine.state()==3 and p.engine.position()>before and p.state["path"]==active
        assert visual_count[0]>10 and len(p.spectrum)==len(p.spectrumPeaks)==64 and max(p.spectrum)>.2
        print("PASS playback continued; live spectrum frames",visual_count[0], "peak",max(p.spectrum))
        if "--baseline" not in sys.argv:
            lst.setProperty("contentY",lst.property("originY"));wheel(120);assert abs(y()-lst.property("originY"))<1
            for _ in range(100):wheel(-120)
            spin(app,.1)
            assert abs(y()-(lst.property("originY")+lst.property("contentHeight")-lst.height()))<2
            wheel(-120);assert abs(y()-(lst.property("originY")+lst.property("contentHeight")-lst.height()))<2
            print("PASS upper and lower scroll bounds")
        win.hide();p.shutdown()
    finally:
        if p:p.shutdown()
        pactl("unload-module",module)
        if pactl("get-default-sink")!=default:pactl("set-default-sink",default)
