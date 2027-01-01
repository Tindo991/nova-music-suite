import sys,random,os,math,time
from pathlib import Path
from PySide6.QtCore import Qt,QUrl,QTimer,QThread,Signal,QSettings,QSize,QRect,QRectF,QPointF,QEvent,QByteArray,QItemSelectionModel
from PySide6.QtGui import QPixmap,QFont,QIcon,QColor,QPainter,QPolygonF,QPen,QLinearGradient
from PySide6.QtWidgets import *
from PySide6.QtMultimedia import QMediaPlayer,QAudioOutput,QAudioBufferOutput
from library import *
from spectrum import Spectrum
STYLE="""
QWidget{background:#07101e;color:#e8f2ff;font-size:14px}
QMainWindow{background:#050b16}
QFrame#panel{background:#0a1526;border:1px solid #254765;border-radius:9px}
QFrame#auroraHeader{border:1px solid #22577a;border-radius:9px;background:qlineargradient(x1:0,y1:0,x2:1,y2:0.35,stop:0 #091421,stop:0.27 #0b2441,stop:0.48 #132b56,stop:0.64 #125061,stop:0.76 #15486c,stop:0.88 #302959,stop:1 #101d32)}
QLabel#brand{font-size:25px;font-weight:700;color:#eafaff;background:transparent}
QFrame#auroraHeader QLabel{background:transparent}
QLabel#edition{color:#5ddfff;font-size:13px;font-weight:600}
QLabel#section{font-size:17px;font-weight:700;color:#dcfaff}
QLabel#muted{color:#91a7be}
QPushButton,QToolButton{background:#102237;border:1px solid #2a506d;border-radius:6px;padding:8px 13px;color:#d6faff}
QPushButton:hover,QToolButton:hover{border:1px solid #00d5f5;background:#123950}
QPushButton:checked{color:#00eaff;border:1px solid #00eaff;background:#10364b}
QPushButton#play{font-size:22px;font-weight:bold;border:2px solid #00dcef;border-radius:25px;color:#65f4ff;padding:5px;min-width:43px;min-height:43px}
QLineEdit,QTextEdit,QComboBox,QSpinBox{background:#06101d;border:1px solid #294965;border-radius:5px;padding:6px;selection-background-color:#155a79}
QListWidget,QTableWidget{background:#081221;alternate-background-color:#0c1a2b;border:0;outline:0;gridline-color:#1a3046}
QListWidget::item{padding:9px 7px;border-bottom:1px solid #142538}
QListWidget::item:selected,QTableWidget::item:selected{background:#126078;color:#f3fdff}
QHeaderView::section{background:#0c2034;color:#9fcde5;border:0;border-right:3px solid #000000;border-bottom:1px solid #35556e;padding:8px}
QTabWidget::pane{border:1px solid #233f59;border-radius:5px}
QTabBar::tab{background:#102037;padding:8px 13px;color:#a8bfd4}
QTabBar::tab:selected{color:#76efff;border-bottom:2px solid #00dcef}
QSlider::groove:horizontal{height:5px;background:#28445d;border-radius:2px}
QSlider::sub-page:horizontal{background:#00dcef;border-radius:2px}
QSlider::handle:horizontal{width:14px;margin:-5px 0;border-radius:7px;background:#4ef5ff}
QScrollBar:vertical{background:#0a1526;width:12px} QScrollBar::handle:vertical{background:#35536c;border-radius:5px;min-height:24px}
QScrollBar:horizontal{background:#0a1526;height:12px} QScrollBar::handle:horizontal{background:#35536c;border-radius:5px;min-width:24px}
QSplitter::handle:horizontal{background:#254765;width:8px;border-left:2px solid #0a1526;border-right:2px solid #0a1526}
QSplitter::handle:horizontal:hover{background:#54cbe6}
QMenuBar,QMenu{background:#0b1829} QMenu::item:selected{background:#15516b}
"""
def human_duration(seconds):
    minutes=int(float(seconds or 0))//60
    h,m=divmod(minutes,60)
    return f"{h} {'hour' if h==1 else 'hours'}, {m} {'minute' if m==1 else 'minutes'}" if h else f"{m} {'minute' if m==1 else 'minutes'}"
class PlayButton(QPushButton):
    def __init__(self,parent=None):
        super().__init__(parent);self.setFixedSize(58,58);self.setCursor(Qt.CursorShape.PointingHandCursor);self.playing=False
        self.set_playing(False)
    def set_playing(self,playing):
        self.playing=bool(playing);name="Pause" if self.playing else "Play"
        self.setAccessibleName(name);self.setToolTip(name);self.update()
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        cx=self.width()/2;cy=self.height()/2
        fill="#123950" if self.underMouse() else "#102237"
        if self.isDown():fill="#15516b"
        p.setBrush(QColor(fill));p.setPen(QPen(QColor("#00dcef"),2))
        p.drawEllipse(QRectF(1,1,self.width()-2,self.height()-2))
        p.setPen(Qt.PenStyle.NoPen);p.setBrush(QColor("#65f4ff"))
        if self.playing:
            for offset in (-7,2):p.drawRoundedRect(QRectF(cx+offset,cy-10,5,20),.8,.8)
        else:
            # Center the triangle by its area centroid, not the bounding box.
            p.drawPolygon(QPolygonF([QPointF(cx-7,cy-10),QPointF(cx+14,cy),QPointF(cx-7,cy+10)]))
        if self.hasFocus():
            pen=QPen(QColor("#72f6ff"),1,Qt.PenStyle.DotLine);p.setPen(pen);p.setBrush(Qt.BrushStyle.NoBrush);p.drawEllipse(QRectF(4,4,self.width()-8,self.height()-8))
class Artwork(QWidget):
    def __init__(self):
        super().__init__();self._pm=QPixmap()
        self.setMinimumHeight(75);self.setMaximumHeight(330)
        self.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Expanding)
    def sizeHint(self):return QSize(260,250)
    def setPixmap(self,pm):self._pm=pm;self.update()
    def pixmap(self):return self._pm
    def paintEvent(self,e):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setBrush(QColor("#0e2136"));p.setPen(QColor("#27516e"));p.drawRoundedRect(self.rect().adjusted(0,0,-1,-1),8,8)
        if not self._pm.isNull():
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            scaled=self._pm.size();scaled.scale(self.width()-12,self.height()-12,Qt.AspectRatioMode.KeepAspectRatio)
            target=QRect((self.width()-scaled.width())//2,(self.height()-scaled.height())//2,scaled.width(),scaled.height())
            p.drawPixmap(target,self._pm)
        else:
            p.setPen(QColor("#3acbe7"));font=p.font();font.setPointSize(40);p.setFont(font);p.drawText(self.rect(),Qt.AlignmentFlag.AlignCenter,"♫")
def label(t,kind=""):
    x=QLabel(t)
    if kind:x.setObjectName(kind)
    return x
def panel():
    x=QFrame();x.setObjectName("panel");return x
def button(text,callback,layout=None,check=False):
    b=QPushButton(text);b.setCheckable(check);b.clicked.connect(callback)
    if layout:layout.addWidget(b)
    return b
class ScanThread(QThread):
    done=Signal(int,int,str)
    def __init__(self,folders):super().__init__();self.folders=folders
    def run(self):
        try:a,b=scan(self.folders);self.done.emit(a,b,"")
        except Exception as e:self.done.emit(0,0,str(e))
class CoverThread(QThread):
    done=Signal(int,str)
    def __init__(self,row):super().__init__();self.row=row
    def run(self):self.done.emit(self.row["id"],cover_path(self.row))
class NowPlayingDelegate(QStyledItemDelegate):
    """Paint a continuous row-wide Aurora glow, independent of selection."""
    def __init__(self,table):
        super().__init__(table);self.table=table;self.playing_id=None
        self.started=0.0;self.phase=0.0
        self.timer=QTimer(self);self.timer.setInterval(45);self.timer.timeout.connect(self.tick)
    def sync(self,track_id,playing):
        target=track_id if playing else None
        if target==self.playing_id:return
        self.playing_id=target;self.started=time.monotonic();self.phase=0.0
        if target is None:self.timer.stop()
        else:self.timer.start()
        self.table.viewport().update()
    def tick(self):
        self.phase=(1-math.cos((time.monotonic()-self.started)*2*math.pi/2.4))/2
        # Update only the playing row if it is visible. Its ID survives sorting/filtering.
        view=self.table.viewport();y=view.rect().top();bottom=view.rect().bottom()
        while y<=bottom:
            row=self.table.rowAt(y)
            if row<0:break
            item=self.table.item(row,0);h=self.table.rowHeight(row);top=self.table.rowViewportPosition(row)
            if item and item.data(Qt.ItemDataRole.UserRole)==self.playing_id:
                view.update(QRect(0,top,view.width(),h));break
            y=max(y+1,top+h)
    @staticmethod
    def mix(a,b,t):
        return QColor(round(a.red()+(b.red()-a.red())*t),round(a.green()+(b.green()-a.green())*t),round(a.blue()+(b.blue()-a.blue())*t))
    def paint(self,painter,option,index):
        if self.playing_id is None or index.data(Qt.ItemDataRole.UserRole)!=self.playing_id:
            super().paint(painter,option,index);return
        opt=QStyleOptionViewItem(option);self.initStyleOption(opt,index)
        t=self.phase
        gradient=QLinearGradient(0,0,max(1,self.table.viewport().width()),0)
        gradient.setColorAt(0,self.mix(QColor("#086078"),QColor("#087e99"),t))
        gradient.setColorAt(.5,self.mix(QColor("#124e91"),QColor("#126ab0"),t))
        gradient.setColorAt(1,self.mix(QColor("#173b83"),QColor("#2359b4"),t))
        painter.save();painter.setClipRect(opt.rect)
        painter.fillRect(opt.rect,gradient)
        painter.setFont(opt.font);painter.setPen(QColor("#ffffff"))
        bounds=opt.rect.adjusted(3,0,-3,0)
        text=opt.fontMetrics.elidedText(opt.text,opt.textElideMode,max(0,bounds.width()))
        painter.drawText(bounds,int(opt.displayAlignment|Qt.AlignmentFlag.AlignVCenter),text)
        painter.restore()

class Window(QMainWindow):
    def __init__(self,autosc=True):
        super().__init__();self.setWindowTitle("Nova Music Library — Aurora Edition");self.resize(1510,880);self.setMinimumSize(1000,650)
        self.db=connect();self.settings=QSettings("NovaMusicLibrary","Aurora")
        self.current=None;self.selected=None;self.queue=[];self.scan_job=None;self.cover_jobs=[];self.rows={};self.seeking=False;self.play_counted=False;self.art_id=None;self.closing=False
        self.player=QMediaPlayer(self);self.audio=QAudioOutput(self);self.audio.setVolume(float(self.settings.value("volume",.55)));self.player.setAudioOutput(self.audio)
        self.buffer=QAudioBufferOutput(self);self.player.setAudioBufferOutput(self.buffer)
        root=QWidget();self.setCentralWidget(root);v=QVBoxLayout(root);v.setContentsMargins(12,10,12,12);v.setSpacing(9)
        banner=QFrame();banner.setObjectName("auroraHeader");header=QHBoxLayout(banner);header.setContentsMargins(12,6,12,6);logo=label("◈  NOVA MUSIC LIBRARY","brand");header.addWidget(logo);header.addWidget(label("AURORA EDITION   /   1.3.9","edition"));header.addStretch();v.addWidget(banner)
        menu=self.menuBar();f=menu.addMenu("File");f.addAction("Add Music",self.add_folder);f.addAction("Export M3U",self.export_list);f.addAction("Exit",self.close)
        p=menu.addMenu("Playlist");p.addAction("New Playlist",self.create_playlist);p.addAction("Add to Playlist",self.add_to_playlist);p.addAction("Remove selected songs from playlist",self.remove_from_playlist)
        lib=menu.addMenu("Library");lib.addAction("Scan Library",self.start_scan);lib.addAction("Edit Metadata",self.edit_metadata);lib.addAction("Backup library database",self.backup);lib.addSeparator();self.art_panel_action=lib.addAction("Show Artwork && Details");self.art_panel_action.setCheckable(True);self.art_panel_action.setChecked(True);self.art_panel_action.triggered.connect(self.set_art_panel_visible);lib.addAction("Reset Panel Widths",self.reset_panel_widths)
        split=QSplitter(Qt.Orientation.Horizontal);self.split=split;split.setHandleWidth(8);split.setChildrenCollapsible(False);v.addWidget(split,1)
        left=panel();lv=QVBoxLayout(left);lv.addWidget(label("LIBRARY","section"));self.search=QLineEdit();self.search.setPlaceholderText("Search music…");self.search.setToolTip("Search title, artist, album or genre");self.search.setClearButtonEnabled(True);lv.addWidget(self.search);self.search.textChanged.connect(self.load_rows);self.nav=QListWidget();lv.addWidget(self.nav,1)
        self.group=QComboBox();self.group.addItems(["All categories","Artist","Album","Genre","Year"]);lv.addWidget(self.group);self.group_value=QComboBox();lv.addWidget(self.group_value);self.group.currentIndexChanged.connect(self.group_changed);self.group_value.currentIndexChanged.connect(self.load_rows)
        self.stats=label("","muted");self.stats.setWordWrap(True);lv.addWidget(self.stats);split.addWidget(left)
        mid=panel();mv=QVBoxLayout(mid);head=QHBoxLayout();self.heading=label("All Music","section");head.addWidget(self.heading);head.addStretch();self.count=label("","muted");head.addWidget(self.count);mv.addLayout(head)
        self.table=QTableWidget(0,7);self.table.setHorizontalHeaderLabels(["Title","Artist","Album","Genre","Time","Rating","Plays"]);self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows);self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers);self.table.setAlternatingRowColors(True);self.table.setShowGrid(False);self.table.verticalHeader().hide();self.table.verticalHeader().setDefaultSectionSize(30)
        self.now_playing_delegate=NowPlayingDelegate(self.table);self.table.setItemDelegate(self.now_playing_delegate)
        self.table.setSortingEnabled(True);self.table.sortItems(0,Qt.SortOrder.AscendingOrder);hh=self.table.horizontalHeader();hh.setSectionResizeMode(QHeaderView.ResizeMode.Interactive);hh.setStretchLastSection(False);hh.setCascadingSectionResizes(False);hh.setMinimumSectionSize(45);hh.setLayoutDirection(Qt.LayoutDirection.LeftToRight);self.table.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.default_column_widths=[370,115,150,110,72,90,65]
        self.preferred_widths=[max(45,self.settings.value(f'playlistColumnWidth/{i}',w,type=int)) for i,w in enumerate(self.default_column_widths)]
        self.fitting_columns=False;self.manual_column=None
        self.column_timer=QTimer(self);self.column_timer.setSingleShot(True);self.column_timer.timeout.connect(self.fit_columns)
        for i,w in enumerate(self.preferred_widths):self.table.setColumnWidth(i,w)
        self.restore_columns();self.restore_sort();hh.sortIndicatorChanged.connect(self.save_sort);hh.sectionResized.connect(self.save_column_width);hh.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu);hh.customContextMenuRequested.connect(self.show_columns_menu);hh.setToolTip('Drag the black divider to resize; right-click to show or hide columns')
        self.table.viewport().installEventFilter(self);self.column_timer.start(0)
        mv.addWidget(self.table,1);self.table.itemSelectionChanged.connect(self.selection);self.table.cellDoubleClicked.connect(lambda r,c:self.play_id(self.id_at(r)));self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu);self.table.customContextMenuRequested.connect(self.show_track_menu)
        footer=QHBoxLayout();self.total=label("","muted");footer.addWidget(self.total);footer.addStretch();button("Remove from playlist",self.remove_from_playlist,footer);mv.addLayout(footer);split.addWidget(mid)
        right=panel();rv=QVBoxLayout(right);self.art_heading=label("SELECTED TRACK","section");rv.addWidget(self.art_heading)
        self.art=Artwork();rv.addWidget(self.art,2)
        self.tabs=QTabWidget();self.tabs.setMinimumHeight(120);details=QWidget();form=QFormLayout(details);form.setContentsMargins(7,7,7,7);form.setVerticalSpacing(5);self.fields={}
        for key in ("title","artist","album","genre","year","track"):
            x=label("—");x.setWordWrap(True);self.fields[key]=x;form.addRow(key.capitalize()+":",x)
        self.rating=QComboBox();self.rating.addItems(["Not rated","★","★★","★★★","★★★★","★★★★★"]);self.rating.currentIndexChanged.connect(self.rate);form.addRow("Rating:",self.rating)
        scroll=QScrollArea();scroll.setWidgetResizable(True);scroll.setFrameShape(QFrame.Shape.NoFrame);scroll.setWidget(details);self.tabs.addTab(scroll,"Details");self.lyrics=QTextEdit();self.lyrics.setReadOnly(True);self.lyrics.setAcceptRichText(False);self.lyrics.setFont(QFont("Sans Serif",13));self.tabs.addTab(self.lyrics,"Lyrics");rv.addWidget(self.tabs,3);self.edit_button=button("Edit library metadata",self.edit_metadata,rv);split.addWidget(right)
        left.setMinimumWidth(170);right.setMinimumWidth(290);split.setCollapsible(2,True);split.setStretchFactor(1,1);split.setSizes([205,925,355]);split.handle(1).setToolTip('Drag to resize the library sidebar');split.handle(2).setToolTip('Drag to resize or restore artwork and details');self.last_art_width=max(290,self.settings.value('lastArtworkPanelWidth',355,type=int));self.panels_restored=False;split.splitterMoved.connect(self.panel_moved)
        bottom=panel();bl=QVBoxLayout(bottom);bar=QHBoxLayout();bl.addLayout(bar);self.mini=label("♫");self.mini.setFixedSize(68,68);self.mini.setAlignment(Qt.AlignmentFlag.AlignCenter);bar.addWidget(self.mini)
        info=QVBoxLayout();self.now=label("Nothing playing","section");self.now.setWordWrap(True);self.by=label("Double-click a track to play","muted");info.addWidget(self.now);info.addWidget(self.by);bar.addLayout(info,1)
        self.shuffle=button("⤨",lambda:None,bar,True);self.shuffle.setToolTip("Shuffle");button("⏮",lambda:self.advance(-1),bar);self.play=PlayButton();self.play.clicked.connect(self.toggle);bar.addWidget(self.play);button("⏭",lambda:self.advance(1),bar);self.repeat=button("↻",lambda:None,bar,True);self.repeat.setToolTip("Repeat current playlist")
        self.spectrum=Spectrum();self.spectrum.setMaximumWidth(640);bar.addWidget(self.spectrum,3);bar.addWidget(label("Vol"));self.vol=QSlider(Qt.Orientation.Horizontal);self.vol.setRange(0,100);self.vol.setValue(round(self.audio.volume()*100));self.vol.setFixedWidth(100);self.vol.valueChanged.connect(lambda n:self.audio.setVolume(n/100));bar.addWidget(self.vol)
        seek=QHBoxLayout();self.elapsed=label("0:00","muted");seek.addWidget(self.elapsed);self.seek=QSlider(Qt.Orientation.Horizontal);self.seek.setRange(0,0);seek.addWidget(self.seek,1);self.length=label("0:00","muted");seek.addWidget(self.length);bl.addLayout(seek);v.addWidget(bottom)
        self.seek.sliderPressed.connect(lambda:setattr(self,"seeking",True));self.seek.sliderReleased.connect(self.seek_to);self.seek.sliderMoved.connect(lambda n:self.elapsed.setText(fmt(n/1000)))
        self.player.positionChanged.connect(self.position);self.player.durationChanged.connect(self.duration);self.player.playbackStateChanged.connect(self.state);self.player.mediaStatusChanged.connect(self.media_status);self.player.errorOccurred.connect(lambda e,s:self.statusBar().showMessage(s,12000));self.buffer.audioBufferReceived.connect(self.spectrum.receive)
        self.nav.currentItemChanged.connect(self.load_rows);self.refresh_nav();self.group_changed();self.statusBar().showMessage("Ready · Original files are read-only")
        geometry=self.settings.value("mainWindowGeometry")
        if isinstance(geometry,QByteArray) and not geometry.isEmpty():self.restoreGeometry(geometry)
        if autosc:
            if not self.db.execute("SELECT 1 FROM folders").fetchone() and (Path.home()/"Music").is_dir():
                self.db.execute("INSERT INTO folders VALUES(?)",(str(Path.home()/"Music"),));self.db.commit()
            QTimer.singleShot(250,self.start_scan)
    def showEvent(self,event):
        super().showEvent(event)
        if not self.panels_restored:
            self.panels_restored=True
            QTimer.singleShot(0,self.restore_panel_widths)
    def restore_panel_widths(self):
        saved=self.settings.value("mainPanelWidths",[])
        if isinstance(saved,(list,tuple)) and len(saved)==3:
            try:
                left,_,right=map(int,saved)
                total=sum(self.split.sizes())
                self.split.setSizes([max(170,left),max(1,total-max(170,left)-max(0,right)),max(0,right)])
            except (ValueError,TypeError):pass
        self.sync_panel_action()
    def sync_panel_action(self):
        sizes=self.split.sizes()
        if len(sizes)!=3:return
        if sizes[2]>0:self.last_art_width=sizes[2]
        self.art_panel_action.setChecked(sizes[2]>0)
    def save_panel_widths(self):
        sizes=self.split.sizes()
        if len(sizes)==3 and sum(sizes)>0:
            self.sync_panel_action()
            self.settings.setValue("mainPanelWidths",sizes)
            self.settings.setValue("lastArtworkPanelWidth",self.last_art_width)
    def panel_moved(self,*args):
        self.save_panel_widths()
    def set_art_panel_visible(self,visible):
        left,middle,right=self.split.sizes()
        if visible and not right:
            target=max(290,self.last_art_width)
            self.split.setSizes([left,max(1,middle-target),target])
        elif not visible and right:
            self.last_art_width=right
            self.split.setSizes([left,middle+right,0])
        self.save_panel_widths()
    def reset_panel_widths(self):
        total=sum(self.split.sizes())
        self.split.setSizes([205,max(1,total-205-355),355])
        self.save_panel_widths()
    def restore_sort(self):
        col=self.settings.value("playlistSortColumn",0,type=int)
        desc=self.settings.value("playlistSortDescending",False,type=bool)
        if not 0<=col<self.table.columnCount() or self.table.isColumnHidden(col):col=0;desc=False
        order=Qt.SortOrder.DescendingOrder if desc else Qt.SortOrder.AscendingOrder
        self.table.sortItems(col,order)
    def save_sort(self,col,order):
        if 0<=col<self.table.columnCount():
            self.settings.setValue("playlistSortColumn",col)
            self.settings.setValue("playlistSortDescending",order==Qt.SortOrder.DescendingOrder)
            self.settings.sync()
    def eventFilter(self,obj,event):
        if hasattr(self,"column_timer") and obj is self.table.viewport() and event.type()==QEvent.Type.Resize and event.size().width()!=event.oldSize().width():
            self.column_timer.start(0)
        return super().eventFilter(obj,event)
    def fit_columns(self):
        visible=[i for i in range(self.table.columnCount()) if not self.table.isColumnHidden(i)]
        available=self.table.viewport().width()
        if not visible or available<=0:return
        minimum=45
        widths={}
        flex=[i for i in visible if i!=4]
        if 4 in visible:widths[4]=max(60,min(96,self.preferred_widths[4]))
        budget=max(minimum*len(flex),available-sum(widths.values()))
        manual=self.manual_column;self.manual_column=None
        if manual in flex and len(flex)>1:
            widths[manual]=min(max(minimum,self.preferred_widths[manual]),budget-minimum*(len(flex)-1))
            budget-=widths[manual];flex.remove(manual)
        if flex:
            extra=budget-minimum*len(flex)
            weights=[max(1,self.preferred_widths[i]-minimum) for i in flex]
            remaining=extra;total=sum(weights)
            for i,weight in zip(flex,weights):
                share=round(remaining*weight/total) if total else 0
                widths[i]=minimum+share;remaining-=share;total-=weight
        self.fitting_columns=True
        try:
            for i,w in widths.items():
                if self.table.columnWidth(i)!=w:self.table.setColumnWidth(i,w)
        finally:self.fitting_columns=False
    def save_column_width(self,i,old,new):
        if not self.fitting_columns and new>=45 and not self.table.isColumnHidden(i):
            # Capture user drag widths, never temporary automatic geometry.
            for col in range(self.table.columnCount()):
                if not self.table.isColumnHidden(col):
                    width=self.table.columnWidth(col)
                    self.preferred_widths[col]=max(45,width)
                    self.settings.setValue(f"playlistColumnWidth/{col}",self.preferred_widths[col])
            self.manual_column=i;self.column_timer.start(120)
    def reset_column_widths(self):
        self.preferred_widths=self.default_column_widths[:]
        for i,w in enumerate(self.preferred_widths):self.settings.setValue(f"playlistColumnWidth/{i}",w)
        self.manual_column=None;self.fit_columns();self.settings.sync()
    def restore_columns(self):
        mask=self.settings.value("playlistHiddenColumns",0,type=int)
        for i in range(1,self.table.columnCount()):
            self.table.setColumnHidden(i,bool(mask & (1<<i)))
    def save_columns(self):
        mask=sum(1<<i for i in range(1,self.table.columnCount()) if self.table.isColumnHidden(i))
        self.settings.setValue("playlistHiddenColumns",mask);self.settings.sync()
    def set_column_visible(self,i,visible):
        if i<=0 or i>=self.table.columnCount():return
        self.fitting_columns=True
        try:self.table.setColumnHidden(i,not visible)
        finally:self.fitting_columns=False
        self.manual_column=None;self.fit_columns()
        if not visible and self.table.horizontalHeader().sortIndicatorSection()==i:
            self.table.sortItems(0,Qt.SortOrder.AscendingOrder)
        self.save_columns()
    def show_all_columns(self):
        for i in range(1,self.table.columnCount()):
            if self.table.isColumnHidden(i):self.set_column_visible(i,True)
        self.save_columns()
    def column_menu(self):
        menu=QMenu(self)
        title=menu.addAction("Playlist columns");title.setEnabled(False)
        menu.addSeparator()
        for i in range(self.table.columnCount()):
            action=menu.addAction(self.table.horizontalHeaderItem(i).text())
            action.setCheckable(True);action.setChecked(not self.table.isColumnHidden(i))
            if i==0:action.setEnabled(False);action.setToolTip("Title is always visible")
            else:action.toggled.connect(lambda visible,col=i:self.set_column_visible(col,visible))
        menu.addSeparator()
        menu.addAction("Show all columns",self.show_all_columns)
        menu.addAction("Reset column widths",self.reset_column_widths)
        return menu
    def show_columns_menu(self,point):
        menu=self.column_menu();menu.exec(self.table.horizontalHeader().viewport().mapToGlobal(point));menu.deleteLater()
    def show_track_menu(self,point):
        index=self.table.indexAt(point)
        if not index.isValid():return
        track_id=self.id_at(index.row())
        if track_id is None:return
        self.table.setCurrentCell(index.row(),index.column(),QItemSelectionModel.SelectionFlag.ClearAndSelect|QItemSelectionModel.SelectionFlag.Rows)
        menu=QMenu(self.table)
        menu.addAction("Edit Metadata",lambda:self.edit_metadata_for(track_id))
        menu.exec(self.table.viewport().mapToGlobal(point));menu.deleteLater()
    def refresh_nav(self):
        old=self.nav.currentItem().data(Qt.ItemDataRole.UserRole) if self.nav.currentItem() else "all"
        self.nav.blockSignals(True);self.nav.clear()
        for name,key in [("♫  All Music","all"),("◷  Recently Added","recent"),("◴  Recently Played","played"),("♥  Favorites","favorites")]+[(f"≡  {r['name']}",r["id"]) for r in self.db.execute("SELECT * FROM playlists ORDER BY name COLLATE NOCASE")]:
            item=QListWidgetItem(name);item.setData(Qt.ItemDataRole.UserRole,key);self.nav.addItem(item)
            if key==old:self.nav.setCurrentItem(item)
        if not self.nav.currentItem():self.nav.setCurrentRow(0)
        self.nav.blockSignals(False);self.load_rows()
    def group_changed(self,*args):
        k=["","artist","album","genre","year"][self.group.currentIndex()];self.group_value.blockSignals(True);self.group_value.clear();self.group_value.addItem("All",None)
        if k:
            for r in self.db.execute("SELECT DISTINCT "+k+" FROM tracks WHERE "+k+"<>'' ORDER BY "+k+" COLLATE NOCASE"):self.group_value.addItem(r[0],r[0])
        self.group_value.setEnabled(bool(k));self.group_value.blockSignals(False);self.load_rows()
    def nav_key(self):return self.nav.currentItem().data(Qt.ItemDataRole.UserRole) if self.nav.currentItem() else "all"
    def load_rows(self,*args):
        key=self.nav_key();q="SELECT tracks.* FROM tracks";terms=[];params=[]
        if isinstance(key,int):q+=" JOIN members ON tracks.id=members.track";terms.append("members.playlist=?");params.append(key)
        elif key=="favorites":terms.append("rating>=4")
        elif key=="played":terms.append("last_played IS NOT NULL")
        elif key=="recent":terms.append("added>=datetime('now','-30 days')")
        k=["","artist","album","genre","year"][self.group.currentIndex()]
        if k and self.group_value.currentData() is not None:terms.append(k+"=?");params.append(self.group_value.currentData())
        s=self.search.text().strip()
        if s:terms.append("(title LIKE ? OR artist LIKE ? OR album LIKE ? OR genre LIKE ?)");params.extend(["%"+s+"%"]*4)
        if terms:q+=" WHERE "+" AND ".join(terms)
        q+=" ORDER BY "+("members.position" if isinstance(key,int) else "last_played DESC" if key=="played" else "added DESC" if key=="recent" else "title COLLATE NOCASE")
        rows=list(self.db.execute(q,params));self.rows={r["id"]:r for r in rows};selected=self.selected
        self.table.blockSignals(True);self.table.setSortingEnabled(False);self.table.setRowCount(len(rows));found=-1
        for j,r in enumerate(rows):
            if r["id"]==selected:found=j
            for i,x in enumerate([r["title"],r["artist"],r["album"],r["genre"],fmt(r["duration"]),"★"*r["rating"],r["plays"]]):
                it=SortItem(str(x));it.setData(Qt.ItemDataRole.UserRole,r["id"]);it.setData(Qt.ItemDataRole.UserRole+1,r["duration"] if i==4 else r["rating"] if i==5 else r["plays"] if i==6 else str(x).casefold())
                it.setData(Qt.ItemDataRole.UserRole+2,[r['title'].casefold(),r['id']])
                if i==5:it.setForeground(QColor("#f8d56d"))
                self.table.setItem(j,i,it)
        self.table.setSortingEnabled(True)
        if found>=0:
            for j in range(self.table.rowCount()):
                if self.id_at(j)==selected:self.table.selectRow(j);break
        elif rows:self.table.selectRow(0)
        self.table.blockSignals(False);self.selection()
        self.heading.setText(self.nav.currentItem().text() if self.nav.currentItem() else "All Music")
        self.count.setText(f"{len(rows)} tracks");self.total.setText(f"{human_duration(sum(r['duration'] for r in rows))} total  ·  {sum(r['size'] for r in rows)/1048576:.1f} MB")
        a=self.db.execute("SELECT COUNT(*),COALESCE(SUM(size),0),COALESCE(SUM(duration),0) FROM tracks").fetchone();self.stats.setText(f"{a[0]} songs in library\n{a[1]/1048576:.1f} MB · {human_duration(a[2])}")
    def id_at(self,i):
        item=self.table.item(i,0);return item.data(Qt.ItemDataRole.UserRole) if item else None
    def selected_ids(self):return list(dict.fromkeys(self.id_at(x.row()) for x in self.table.selectionModel().selectedRows() if self.id_at(x.row())))
    def selection(self):
        ids=self.selected_ids();self.selected=ids[0] if ids else None;r=self.rows.get(self.selected)
        for k,w in self.fields.items():w.setText(r[k] or "—" if r else "—")
        self.rating.blockSignals(True);self.rating.setCurrentIndex(r["rating"] if r else 0);self.rating.blockSignals(False)
        self.lyrics.setPlainText(r["lyrics"] or "No lyrics stored for this track." if r else "Select a track.");self.sync_artwork()
    def sync_artwork(self):
        if self.closing:return
        active=self.current is not None and self.player.playbackState()!=QMediaPlayer.PlaybackState.StoppedState
        target=self.current if active else self.selected
        self.art_heading.setText("NOW PLAYING" if active else "SELECTED TRACK")
        if target==self.art_id:return
        self.art_id=target;self.art.setPixmap(QPixmap())
        r=self.db.execute("SELECT * FROM tracks WHERE id=?",(target,)).fetchone()
        if r:self.request_cover(r)
    def request_cover(self,r):
        if any(j.row["id"]==r["id"] and j.isRunning() for j in self.cover_jobs):return
        job=CoverThread(dict(r));self.cover_jobs.append(job);job.done.connect(self.apply_cover);job.finished.connect(lambda:self.cover_jobs.remove(job) if job in self.cover_jobs else None);job.start()
    def apply_cover(self,id,path):
        if self.closing:return
        pm=QPixmap(path) if path else QPixmap()
        if id==self.art_id:self.art.setPixmap(pm)
        if id==self.current and not pm.isNull():self.mini.setPixmap(pm.scaled(68,68,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation))
    def rate(self,n):
        if self.selected:self.db.execute("UPDATE tracks SET rating=? WHERE id=?",(n,self.selected));self.db.commit();self.load_rows()
    def add_folder(self):
        path=QFileDialog.getExistingDirectory(self,"Add music folder",str(Path.home()/"Music"))
        if path:self.db.execute("INSERT OR IGNORE INTO folders VALUES(?)",(path,));self.db.commit();self.start_scan()
    def start_scan(self):
        if self.closing:return
        if self.scan_job and self.scan_job.isRunning():return
        folders=[r[0] for r in self.db.execute("SELECT path FROM folders")]
        if not folders:self.add_folder();return
        self.statusBar().showMessage("Scanning music folders…")
        self.scan_job=ScanThread(folders);self.scan_job.done.connect(self.scan_done);self.scan_job.start()
    def scan_done(self,n,errors,msg):
        # A queued worker signal can arrive after closeEvent has closed SQLite.
        if self.closing:return
        self.group_changed();self.statusBar().showMessage(msg or f"Scan complete: {n} audio files · {errors} unreadable",12000)
    def create_playlist(self):
        name,ok=QInputDialog.getText(self,"New playlist","Name:")
        if ok and name.strip():
            try:self.db.execute("INSERT INTO playlists(name) VALUES(?)",(name.strip(),));self.db.commit();self.refresh_nav()
            except sqlite3.IntegrityError:self.statusBar().showMessage("Playlist name already exists",5000)
    def add_to_playlist(self):
        ids=self.selected_ids();lists=list(self.db.execute("SELECT * FROM playlists ORDER BY name"))
        if not ids:return
        if not lists:self.create_playlist();lists=list(self.db.execute("SELECT * FROM playlists ORDER BY name"))
        if not lists:return
        name,ok=QInputDialog.getItem(self,"Add selected songs","Playlist:",[r["name"] for r in lists],0,False)
        if ok:
            pid=next(r["id"] for r in lists if r["name"]==name)
            pos=self.db.execute("SELECT COALESCE(MAX(position),0) FROM members WHERE playlist=?",(pid,)).fetchone()[0]
            for j,id in enumerate(ids):self.db.execute("INSERT OR IGNORE INTO members VALUES(?,?,?)",(pid,id,pos+j+1))
            self.db.commit();self.load_rows()
    def remove_from_playlist(self):
        key=self.nav_key()
        if not isinstance(key,int):self.statusBar().showMessage("Choose a playlist first; music files are never removed.",5000);return
        for id in self.selected_ids():self.db.execute("DELETE FROM members WHERE playlist=? AND track=?",(key,id))
        self.db.commit();self.load_rows()
    def edit_metadata(self):
        self.edit_metadata_for(self.selected)
    def edit_metadata_for(self,track_id):
        r=self.rows.get(track_id)
        if not r:return
        d=QDialog(self);d.setWindowTitle("Edit metadata — library only");d.resize(560,480);form=QFormLayout(d);widgets={}
        form.addRow(label("Changes stay in Nova's database. Original audio files are untouched."))
        for k in FIELDS:
            w=QTextEdit() if k=="lyrics" else QLineEdit();w.setPlainText(r[k] or "") if k=="lyrics" else w.setText(r[k] or "");widgets[k]=w;form.addRow(k.capitalize(),w)
        bb=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel);form.addRow(bb);bb.accepted.connect(d.accept);bb.rejected.connect(d.reject)
        if d.exec():
            self.db.execute("UPDATE tracks SET "+",".join(k+"=?" for k in FIELDS)+",edited=1 WHERE id=?",tuple(w.toPlainText() if k=="lyrics" else w.text() for k,w in widgets.items())+(r["id"],));self.db.commit();self.load_rows()
    def backup(self):
        path,_=QFileDialog.getSaveFileName(self,"Backup SQLite library",str(Path.home()/"Nova-Library-backup.sqlite"),"SQLite (*.sqlite)")
        if path:
            with sqlite3.connect(path) as dest:self.db.backup(dest)
            self.statusBar().showMessage("Library database backed up",5000)
    def export_list(self):
        path,_=QFileDialog.getSaveFileName(self,"Export displayed tracks",str(Path.home()/"Nova-Playlist.m3u8"),"M3U playlist (*.m3u8)")
        if path:
            with open(path,"w",encoding="utf8") as f:
                f.write("#EXTM3U\n")
                for i in range(self.table.rowCount()):
                    r=self.rows[self.id_at(i)];f.write(f"#EXTINF:{int(r['duration'])},{r['title']}\n{r['path']}\n")
    def play_id(self,id,keep=False):
        r=self.db.execute("SELECT * FROM tracks WHERE id=?",(id,)).fetchone()
        if not r:return
        if not Path(r["path"]).is_file():self.statusBar().showMessage("Missing file: "+r["path"],10000);return
        if not keep:self.queue=[self.id_at(i) for i in range(self.table.rowCount())]
        self.current=id;self.play_counted=False;self.now.setText(r["title"]);self.by.setText(r["artist"] or r["album"] or "");self.mini.setPixmap(QPixmap());self.mini.setText("♫");self.request_cover(r);self.spectrum.reset();self.player.setSource(QUrl.fromLocalFile(r["path"]));self.player.play();self.sync_artwork();self.now_playing_delegate.sync(self.current,self.player.playbackState()==QMediaPlayer.PlaybackState.PlayingState)
    def toggle(self):
        if self.player.playbackState()==QMediaPlayer.PlaybackState.PlayingState:self.player.pause()
        elif self.current:self.player.play()
        elif self.selected:self.play_id(self.selected)
    def advance(self,step):
        if not self.queue:
            if self.selected:self.play_id(self.selected)
            return
        at=self.queue.index(self.current) if self.current in self.queue else -1
        if self.shuffle.isChecked() and len(self.queue)>1:i=random.choice([j for j in range(len(self.queue)) if j!=at])
        else:i=at+step
        if i<0 or i>=len(self.queue):
            if not self.repeat.isChecked():return
            i%=len(self.queue)
        self.play_id(self.queue[i],True)
    def state(self,s):
        self.play.set_playing(s==QMediaPlayer.PlaybackState.PlayingState)
        self.now_playing_delegate.sync(self.current,s==QMediaPlayer.PlaybackState.PlayingState);self.sync_artwork()
        if s!=QMediaPlayer.PlaybackState.PlayingState:self.spectrum.reset()
    def media_status(self,s):
        if s==QMediaPlayer.MediaStatus.EndOfMedia:self.advance(1)
    def position(self,n):
        if not self.seeking:self.seek.setValue(n);self.elapsed.setText(fmt(n/1000))
        if self.current and not self.play_counted and n>=min(10000,max(1000,self.player.duration()//2)):
            self.play_counted=True;self.db.execute("UPDATE tracks SET plays=plays+1,last_played=CURRENT_TIMESTAMP WHERE id=?",(self.current,));self.db.commit()
    def duration(self,n):self.seek.setRange(0,n);self.length.setText(fmt(n/1000))
    def seek_to(self):self.player.setPosition(self.seek.value());self.seeking=False;self.spectrum.reset()
    def closeEvent(self,e):
        self.settings.setValue("mainWindowGeometry",self.saveGeometry())
        self.closing=True;self.player.stop()
        if self.scan_job and self.scan_job.isRunning():self.scan_job.wait()
        for j in self.cover_jobs[:]:j.wait()
        self.save_panel_widths();self.settings.setValue("volume",self.audio.volume());self.settings.sync();self.db.close();super().closeEvent(e)
class SortItem(QTableWidgetItem):
    def __lt__(self,o):
        a,b=self.data(Qt.ItemDataRole.UserRole+1),o.data(Qt.ItemDataRole.UserRole+1)
        if a!=b:return a<b
        # Stable secondary title/id ordering for equal album, artist, genre, rating, etc.
        return tuple(self.data(Qt.ItemDataRole.UserRole+2))<tuple(o.data(Qt.ItemDataRole.UserRole+2))
if __name__=="__main__":
    app=QApplication(sys.argv);app.setApplicationName("Nova Music Library");app.setStyle("Fusion");app.setStyleSheet(STYLE);app.setWindowIcon(QIcon(str(Path(__file__).parent/"nova-library.svg")))
    w=Window();w.show();sys.exit(app.exec())
