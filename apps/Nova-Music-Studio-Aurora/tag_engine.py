import sys,io,shutil,tempfile,subprocess,os,re
from pathlib import Path
from datetime import datetime
from PIL import Image,ImageOps
from mutagen.id3 import ID3,ID3NoHeaderError,APIC,COMM,Frames
from PySide6.QtWidgets import *
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap,QIcon
FIELDS=dict(Title='TIT2',Artist='TPE1',Album='TALB',Genre='TCON',Year='TDRC',Track='TRCK',Disc='TPOS',Composer='TCOM',Comments='COMM')
FIELDS['Album artist']='TPE2'
BACKUP=Path.home()/'Nova Music Tag Backups'
def tags(p):
    try:return ID3(p)
    except ID3NoHeaderError:return ID3()
def audiohash(p):
    return subprocess.check_output(['ffmpeg','-v','error','-i',str(p),'-map','0:a:0','-c','copy','-f','hash','-hash','sha256','-'])
def save(p,edits,art):
    before=audiohash(p)
    with tempfile.TemporaryDirectory(dir=p.parent) as d:
        q=Path(d)/p.name
        shutil.copy2(p,q)
        t=tags(q)
        for k,v in edits.items():
            t.delall(k)
            if v:t.add(COMM(encoding=1,lang='eng',desc='',text=[v]) if k=='COMM' else Frames[k](encoding=1,text=[v]))
        if art is not None:
            t.delall('APIC')
            if art:t.add(APIC(encoding=1,mime='image/jpeg',type=3,desc='Cover',data=art))
        t.save(q,v2_version=3)
        if audiohash(q)!=before:raise ValueError('Audio verification failed')
        dest=BACKUP/datetime.now().strftime('%Y%m%d-%H%M%S-%f')/p.name
        dest.parent.mkdir(parents=True)
        shutil.copy2(p,dest)
        os.replace(q,p)
class Studio(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Nova's Music Tag Studio")
        self.resize(1150,800)
        self.setWindowIcon(QIcon(str(Path(__file__).with_name('icon.png'))))
        self.art=None
        root=QWidget();self.setCentralWidget(root);layout=QVBoxLayout(root)
        bar=QHBoxLayout();layout.addLayout(bar)
        for n,f in [('Open MP3s',self.open),('Open folder',self.folder),('Music folder',lambda:self.load((Path.home()/'Music').rglob('*'))),('Clean filenames',self.clean)]:
            b=QPushButton(n);b.clicked.connect(f);bar.addWidget(b)
        split=QSplitter();layout.addWidget(split,1)
        self.files=QListWidget();self.files.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection);split.addWidget(self.files)
        pane=QWidget();split.addWidget(pane);right=QVBoxLayout(pane)
        self.info=QLabel('Select a song');right.addWidget(self.info)
        form=QFormLayout();right.addLayout(form);self.ed={};self.check={}
        for n,k in FIELDS.items():
            row=QHBoxLayout();c=QCheckBox();e=QLineEdit();row.addWidget(c);row.addWidget(e);form.addRow(n,row)
            self.ed[k]=e;self.check[k]=c;e.textEdited.connect(lambda _,c=c:c.setChecked(True))
        self.preview=QLabel('No artwork');self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter);right.addWidget(self.preview,1)
        row=QHBoxLayout();right.addLayout(row)
        self.size=QComboBox();self.size.addItems(['512','1024','Original']);row.addWidget(self.size)
        for n,f in [('Add / replace art',self.addart),('Remove art',self.removeart),('Extract art',self.extract)]:
            b=QPushButton(n);b.clicked.connect(f);row.addWidget(b)
        self.artstatus=QLabel('Artwork unchanged');right.addWidget(self.artstatus)
        b=QPushButton('Save checked fields / artwork');b.clicked.connect(self.commit);right.addWidget(b)
        split.setSizes([440,710]);self.files.itemSelectionChanged.connect(self.select)
        self.statusBar().showMessage('Backups and audio verification enabled')
    def selected(self):return [Path(i.data(Qt.ItemDataRole.UserRole)) for i in self.files.selectedItems()]
    def open(self):
        p,_=QFileDialog.getOpenFileNames(self,'Open MP3s',str(Path.home()/'Music'),'MP3 (*.mp3 *.MP3)')
        if p:self.load(p)
    def folder(self):
        p=QFileDialog.getExistingDirectory(self,'Open folder',str(Path.home()))
        if p:self.load(Path(p).rglob('*'))
    def load(self,paths):
        self.files.clear()
        for p in sorted(set(Path(p) for p in paths if Path(p).is_file() and Path(p).suffix.lower()=='.mp3')):
            i=QListWidgetItem(p.name);i.setToolTip(str(p));i.setData(Qt.ItemDataRole.UserRole,str(p));self.files.addItem(i)
        if self.files.count():self.files.setCurrentRow(0)
        self.statusBar().showMessage(f'{self.files.count()} MP3 files loaded')
    def showart(self,data):
        pix=QPixmap()
        if data and pix.loadFromData(data):self.preview.setPixmap(pix.scaled(210,210,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation))
        else:self.preview.clear();self.preview.setText('No artwork')
    def select(self):
        self.art=None;self.artstatus.setText('Artwork unchanged')
        ps=self.selected();self.info.setText(f'{len(ps)} selected — check only fields to change')
        try:
            ts=[tags(p) for p in ps]
            for k,e in self.ed.items():
                vs={str(t.getall(k)[0]) if t.getall(k) else '' for t in ts}
                e.setText(next(iter(vs)) if len(vs)==1 else '');e.setPlaceholderText('Mixed values' if len(vs)>1 else '');self.check[k].setChecked(False)
            a=ts[0].getall('APIC') if len(ts)==1 else [];self.showart(a[0].data if a else None)
        except Exception as e:QMessageBox.warning(self,'Read error',str(e))
    def addart(self):
        p,_=QFileDialog.getOpenFileName(self,'Choose artwork',str(Path.home()/'Downloads'),'Images (*.png *.jpg *.jpeg *.webp *.bmp)')
        if not p:return
        try:
            im=ImageOps.exif_transpose(Image.open(p)).convert('RGB')
            if self.size.currentText()!='Original':
                n=int(self.size.currentText());im=ImageOps.fit(im,(n,n))
            out=io.BytesIO();im.save(out,format='JPEG',quality=94);self.art=out.getvalue();self.showart(self.art);self.artstatus.setText('Replacement staged')
        except Exception as e:QMessageBox.warning(self,'Image error',str(e))
    def removeart(self):
        self.art=b'';self.showart(None);self.artstatus.setText('Removal staged')
    def extract(self):
        ps=self.selected()
        if len(ps)!=1:return
        a=tags(ps[0]).getall('APIC')
        if not a:return
        p,_=QFileDialog.getSaveFileName(self,'Extract artwork',str(ps[0].with_suffix('.png' if a[0].mime=='image/png' else '.jpg')))
        if p:Path(p).write_bytes(a[0].data)
    def commit(self):
        ps=self.selected();edits={k:e.text() for k,e in self.ed.items() if self.check[k].isChecked()}
        if not ps or (not edits and self.art is None):return
        if QMessageBox.question(self,'Confirm save',f'Apply changes to {len(ps)} files?')!=QMessageBox.StandardButton.Yes:return
        errors=[]
        for p in ps:
            try:save(p,edits,self.art)
            except Exception as e:errors.append(f'{p.name}: {e}')
        QMessageBox.information(self,'Result',f'{len(ps)-len(errors)} saved and verified.\n'+'\n'.join(errors));self.select()
    def clean(self):
        changes=[]
        for p in self.selected():
            stem=re.sub(r'[<>:"/\\|?*\x00-\x1f]','_',p.stem).strip(' .')
            if stem.upper() in {'CON','PRN','AUX','NUL',*[f'COM{i}' for i in range(1,10)],*[f'LPT{i}' for i in range(1,10)]}:stem='_'+stem
            q=p.with_name((stem or 'Untitled')+p.suffix)
            if p!=q:changes.append((p,q))
        if not changes:QMessageBox.information(self,'Cleanup','No invalid filenames found');return
        if QMessageBox.question(self,'Rename','\n'.join(f'{p.name!r} → {q.name}' for p,q in changes))!=QMessageBox.StandardButton.Yes:return
        for p,q in changes:
            if q.exists():QMessageBox.warning(self,'Skipped',str(q));continue
            p.rename(q)
            for i in range(self.files.count()):
                it=self.files.item(i)
                if it.data(Qt.ItemDataRole.UserRole)==str(p):it.setData(Qt.ItemDataRole.UserRole,str(q));it.setText(q.name);it.setToolTip(str(q))
if __name__=='__main__':
    app=QApplication(sys.argv);app.setStyle('Fusion');app.setStyleSheet('QWidget {font-size: 15px;} QPushButton {padding: 7px;} QLineEdit {padding: 4px;}');w=Studio();w.show();sys.exit(app.exec())
