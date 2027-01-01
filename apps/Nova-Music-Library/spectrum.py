import numpy as np
from PySide6.QtCore import Qt,QTimer,QRectF
from PySide6.QtGui import QPainter,QColor
from PySide6.QtWidgets import QWidget
from PySide6.QtMultimedia import QAudioFormat
STOPS=[(0,"#00eaff"),(.34,"#2674ff"),(.67,"#b24cff"),(1,"#ff304e")]
def color_at(v):
    v=max(0,min(1,v))
    for (a,c),(b,d) in zip(STOPS,STOPS[1:]):
        if v<=b:
            p=(v-a)/(b-a); x=QColor(c);y=QColor(d)
            return QColor(*[round(i+(j-i)*p) for i,j in zip(x.getRgb()[:3],y.getRgb()[:3])])
    return QColor(STOPS[-1][1])
class Spectrum(QWidget):
    def __init__(self,parent=None):
        super().__init__(parent); self.n=64; self.level=np.zeros(self.n); self.peaks=self.level.copy(); self.hold=self.level.copy(); self.target=self.level.copy()
        self.samples=np.empty(0,dtype=np.float32);self.sample_rate=0;self.frames=0;self.maximum=0
        self.setMinimumSize(250,80);self.setToolTip("Segmented LED spectrum · 40 Hz–16 kHz · peak hold · +14 dB display gain (audio unchanged)")
        self.timer=QTimer(self);self.timer.timeout.connect(self.tick);self.timer.start(33)
    def reset(self):
        self.target[:]=0;self.samples=np.empty(0,dtype=np.float32)
    def receive(self,b):
        if not b.isValid() or not b.frameCount(): self.reset();return
        f=b.format(); sf=f.sampleFormat()
        types={QAudioFormat.SampleFormat.Float:(np.float32,1),QAudioFormat.SampleFormat.Int16:(np.int16,32768),QAudioFormat.SampleFormat.Int32:(np.int32,2147483648),QAudioFormat.SampleFormat.UInt8:(np.uint8,128)}
        if sf not in types:return
        dt,scale=types[sf]
        data=np.frombuffer(b.constData(),dtype=dt,count=b.sampleCount()).astype(np.float32)/scale
        if sf==QAudioFormat.SampleFormat.UInt8:data-=1
        if f.channelCount()>1:data=data.reshape(-1,f.channelCount()).mean(axis=1)
        if self.sample_rate!=f.sampleRate():self.samples=np.empty(0,dtype=np.float32);self.sample_rate=f.sampleRate()
        self.samples=np.concatenate((self.samples,data))[-4096:]
        x=self.samples
        if len(x)<256:return
        win=np.hanning(len(x)); spec=np.abs(np.fft.rfft(x*win,n=4096))*2/max(win.sum(),1)
        freq=np.fft.rfftfreq(4096,1/self.sample_rate); edges=np.geomspace(40,min(16000,self.sample_rate/2),self.n+1)
        vals=[]
        for a,z in zip(edges,edges[1:]):
            bins=spec[(freq>=a)&(freq<z)]
            v=float(bins.max()) if len(bins) else float(np.interp((a+z)/2,freq,spec))
            vals.append(np.clip((20*np.log10(max(v,1e-8))+76)/62,0,1))
        self.target=np.array(vals);self.frames+=1;self.maximum=max(self.maximum,float(self.target.max()))
    def tick(self):
        self.level=np.maximum(self.target,self.level-.055)
        rising=self.level>=self.peaks
        self.peaks=np.where(rising,self.level,np.maximum(self.level,self.peaks-np.where(self.hold>0,0,.018)))
        self.hold=np.where(rising,16,np.maximum(0,self.hold-1));self.target*=.91
        self.update()
    def paintEvent(self,e):
        p=QPainter(self);p.fillRect(self.rect(),QColor("#070f1c"))
        left=6; w=self.width()-12; bottom=self.height()-18; top=5; h=max(10,bottom-top)
        rows=16; dx=w/self.n; dy=h/rows
        # Pixel-aligned cells have a dark gap on every edge, like a real LED matrix.
        colors=[color_at(j/(rows-1)) for j in range(rows)]
        off=QColor("#122235");off_top=QColor("#192638")
        for i,(value,peak) in enumerate(zip(self.level,self.peaks)):
            x1=round(left+i*dx); x2=round(left+(i+1)*dx)-1
            bw=max(1,x2-x1)
            active=min(rows,max(0,int(np.ceil(value*rows)))) if value>.006 else 0
            for j in range(rows):
                y1=round(bottom-(j+1)*dy);y2=round(bottom-j*dy)-1
                rect=QRectF(x1,y1,bw,max(1,y2-y1))
                p.fillRect(rect,colors[j] if j<active else (off_top if j%4==3 else off))
            if peak>.012:
                # The holding marker retains its own height and exact gradient color.
                py=max(top,min(bottom-2,round(bottom-peak*h)))
                p.fillRect(QRectF(x1,py,bw,2),color_at(peak))
        p.setPen(QColor("#849eb8"))
        p.drawText(left,self.height()-4,"40 Hz")
        p.drawText(self.width()//2-13,self.height()-4,"1 kHz")
        p.drawText(self.width()-45,self.height()-4,"16 kHz")
