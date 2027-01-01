"""GStreamer playback engine for Nova Player; no global audio changes."""
import os
import sys
from pathlib import Path

def load_gst():
    # The offline runtime has Gst libraries but no plugin directory of its own.
    if (Path(sys.prefix)/"lib64/libgstreamer-1.0.so.0").exists():
        system_plugins=Path("/usr/lib64/gstreamer-1.0")
        scanner=Path("/usr/libexec/gstreamer-1.0/gst-plugin-scanner")
        if system_plugins.is_dir() and scanner.is_file():
            os.environ.setdefault("GST_PLUGIN_SYSTEM_PATH_1_0",str(system_plugins))
            os.environ.setdefault("GST_PLUGIN_SCANNER",str(scanner))
            cache=Path(os.environ.get("XDG_CACHE_HOME",str(Path.home()/".cache")))
            cache.mkdir(parents=True,exist_ok=True)
            os.environ.setdefault("GST_REGISTRY",str(cache/"nova-player-gstreamer-registry.bin"))
    try:
        import gi
    except ModuleNotFoundError:
        # The offline suite bundles Python, but Nobara supplies ABI-matched PyGObject.
        site=Path(f"/usr/lib64/python{sys.version_info.major}.{sys.version_info.minor}/site-packages")
        if site.is_dir() and str(site) not in sys.path:
            sys.path.append(str(site))
        import gi
    gi.require_version("Gst","1.0")
    from gi.repository import Gst
    Gst.init(None)
    return Gst

class GStreamerEngine:
    backend_name="GStreamer"
    def __init__(self):
        self.Gst=Gst=load_gst()
        def make(name):
            element=Gst.ElementFactory.make(name)
            if element is None:
                raise RuntimeError(f"GStreamer plugin missing: {name}")
            return element
        self.player=make("playbin3")
        self.player.set_property("flags",0x12) # local audio, software volume; no video or subtitles
        self.filter=Gst.Bin.new("nova-audio-output")
        self.preamp=make("volume")
        self.equalizer=make("equalizer-nbands")
        self.equalizer.set_property("num-bands",10)
        # Keep the same nominal octave centres as the existing Nova Player EQ.
        self.bands=[self.equalizer.get_child_by_index(i) for i in range(10)]
        for band,hz in zip(self.bands,(31.25,62.5,125,250,500,1000,2000,4000,8000,16000)):
            band.set_property("freq",hz)
            band.set_property("bandwidth",hz*0.70710678)
        self.sink=make("pulsesink")
        self.sink.set_property("client-name","Nova Player")
        if os.environ.get("PULSE_SINK"):
            self.sink.set_property("device",os.environ["PULSE_SINK"])
        elements=[make("audioconvert"),make("audioresample"),self.preamp,self.equalizer,make("audioconvert"),self.sink]
        for element in elements:
            self.filter.add(element)
        for a,b in zip(elements,elements[1:]):
            if not a.link(b):
                raise RuntimeError("Cannot link GStreamer audio chain")
        if not self.filter.add_pad(Gst.GhostPad.new("sink",elements[0].get_static_pad("sink"))):
            raise RuntimeError("Cannot create GStreamer audio sink")
        self.player.set_property("audio-sink",self.filter)
        self.bus=self.player.get_bus()
        self._mode=0
        self._path=None
        self.last_error=""
        self._applied_eq=None
    def _set(self,state):
        if self.player.set_state(state)==self.Gst.StateChangeReturn.FAILURE:
            self._mode=7
            raise RuntimeError("GStreamer playback state change failed")
    def load(self,path):
        self.stop()
        self.player.set_property("uri",Path(path).resolve().as_uri())
        self._path=path
        self._mode=5
    def play(self):
        if not self._path:
            raise RuntimeError("No track loaded")
        if self._mode==6:
            self.stop()
        self.last_error=""
        self._mode=3
        self._set(self.Gst.State.PLAYING)
    def pause(self,b=True):
        if b:
            self._mode=4
            self._set(self.Gst.State.PAUSED)
        else:
            self.play()
    def stop(self):
        if self.player:
            self.player.set_state(self.Gst.State.NULL)
        self._mode=5 if self._path else 0
        self.last_error=""
    def state(self):
        if self._mode in (3,4):
            Gst=self.Gst
            message=self.bus.pop_filtered(Gst.MessageType.ERROR|Gst.MessageType.EOS)
            if message:
                if message.type==Gst.MessageType.ERROR:
                    error,debug=message.parse_error()
                    self.last_error=error.message
                    self._mode=7
                    self.player.set_state(Gst.State.NULL)
                else:
                    self._mode=6
                return self._mode
            _,actual,pending=self.player.get_state(0)
            if self._mode==3 and actual!=Gst.State.PLAYING:
                return 2
            if self._mode==4 and actual!=Gst.State.PAUSED:
                return 2
        return self._mode
    def position(self):
        if self._mode in (0,5,7):
            return 0.
        ok,value=self.player.query_position(self.Gst.Format.TIME)
        return max(0.,value/self.Gst.SECOND) if ok else 0.
    def duration(self):
        ok,value=self.player.query_duration(self.Gst.Format.TIME)
        return max(0.,value/self.Gst.SECOND) if ok else 0.
    def seek(self,s):
        if not self.player.seek_simple(self.Gst.Format.TIME,self.Gst.SeekFlags.FLUSH|self.Gst.SeekFlags.ACCURATE,int(max(0,s)*self.Gst.SECOND)):
            raise RuntimeError("GStreamer could not seek in this track")
    def volume(self,n):
        self.player.set_property("volume",max(0.,min(100.,n))/100.)
    def eq(self,enabled,preamp,gains):
        values=(10**(preamp/20) if enabled else 1.,*(float(v) if enabled else 0. for v in gains))
        old=self._applied_eq
        if old is None or old[0]!=values[0]:self.preamp.set_property("volume",values[0])
        for i,band in enumerate(self.bands,1):
            if old is None or old[i]!=values[i]:band.set_property("gain",values[i])
        self._applied_eq=values
    def close(self):
        if self.player:
            self.stop()
            self.player=None
