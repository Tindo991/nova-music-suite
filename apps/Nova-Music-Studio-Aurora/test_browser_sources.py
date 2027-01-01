"""RC2 source-selection and routing regression tests; no real browser audio is captured."""
import os
from unittest.mock import patch
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QUrl, QObject
from PySide6.QtQml import QQmlApplicationEngine
import aurora as a
import recorder_engine as r

def stream(index, name, binary, sink=1, appid=""):
    return {"index":index,"sink":sink,"properties":{"application.name":name,
        "application.process.binary":binary,"application.id":appid,
        "application.process.id":str(100+index),"object.serial":str(index+1000)}}
def main():
    app=QApplication([])
    firefox=stream(10,"Firefox","firefox")
    chrome=stream(11,"Google Chrome","chrome")
    chromium=stream(12,"Chromium","chromium")
    brave=stream(13,"Brave Browser","brave")
    other=stream(14,"Firefox helper notification","firefox")
    player=stream(15,"Nova Player","python")
    assert [r.browser_family(x) for x in (firefox,chrome,chromium,brave,other,player)] == ["firefox","chrome","chromium","brave",None,None]
    assert r.browser_family(stream(19,"Firefox","python")) is None
    assert r.browser_family(stream(20,"Firefox Web Browser","/usr/lib/firefox/firefox-bin")) == "firefox"
    route=r.Route(False); route.browser="firefox"
    assert route.matches(firefox) and not any(route.matches(x) for x in (chrome,chromium,brave,other,player))
    # Emulate PulseAudio module loading/moving; verify follow playback, reconnect, isolation and cleanup.
    playing=[]; moved=[]
    sinks=[{"index":1,"name":"speakers"}]
    def pactl(*args):
        if args[0]=="get-default-sink": return "speakers"
        if args[0]=="load-module":
            if args[1]=="module-null-sink":
                sinks.append({"index":2,"name":route.name}); return "1"
            return "2"
        if args[0]=="move-sink-input":
            s=next(s for s in playing if s["index"]==args[1])
            moved.append((s["index"],args[2]))
            s["sink"]=2 if args[2]==route.name else 1
        if args[0]=="unload-module": sinks[:]=sinks[:1]
        return ""
    with patch.object(r,"streams",lambda:list(playing)),patch.object(r,"items",lambda kind:sinks if kind=="sinks" else list(playing)),patch.object(r,"pactl",pactl):
        route.open(browser="firefox")
        assert not route.sync()
        playing.extend([firefox,chrome,player])
        assert [s["index"] for s in route.sync()]==[10] and chrome["sink"]==1 and player["sink"]==1
        playing.remove(firefox)
        again=stream(30,"Firefox","firefox-bin")
        playing.append(again)
        assert [s["index"] for s in route.sync()]==[30]
        chrome["sink"]=2
        try: route.sync(); raise AssertionError("unrelated stream accepted")
        except RuntimeError: pass
        chrome["sink"]=1
        assert not route.close() and again["sink"]==1
    print("PASS explicit browser identity, late playback, reconnect, isolation, route cleanup",flush=True)
    playing.clear()
    with patch.object(r,"streams",lambda:list(playing)),patch.object(r,"installed_browsers",lambda:{"firefox","chrome"}):
        studio=a.Studio(); studio.sourceSettings.clear(); studio.preferredBrowser=""; studio.refresh()
        assert set(studio.available)=={"browser:firefox","browser:chrome"}
        studio.selectSource("browser:firefox")
        assert studio.selectedSource=="browser:firefox"
        engine=QQmlApplicationEngine(); engine.rootContext().setContextProperty("studio",studio)
        engine.load(QUrl.fromLocalFile(str(a.HERE/"Main.qml"))); assert engine.rootObjects()
        win=engine.rootObjects()[0]; app.processEvents()
        combo=win.findChild(QObject,"captureSource"); assert combo and combo.property("currentValue")=="browser:firefox"
        playing.append(player)
        # Simulate timer firing, rather than a restart.
        studio.sourceTimer.timeout.emit(); app.processEvents()
        assert str(player["index"]) in studio.available and studio.selectedSource=="browser:firefox"
        assert combo.property("currentValue")=="browser:firefox"
        win.hide(); studio.sourceTimer.stop(); studio.shutdown()
        restored=a.Studio(); assert restored.selectedSource=="browser:firefox"
        restored.sourceTimer.stop(); restored.shutdown()
        studio.sourceSettings.clear()
        print("PASS idle browser discovery, refresh, stable QML selection and remembered browser",flush=True)
if __name__=="__main__": main()
