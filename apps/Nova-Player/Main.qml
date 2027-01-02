import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

ApplicationWindow {
    id: root
    visible: true
    title: "Nova Player — Aurora Edition 1.2.7"
    width: 590; height: 770
    minimumWidth: 590; maximumWidth: 590
    minimumHeight: mini ? 340 : page===1 ? 740 : page===2 ? 440 : 665
    maximumHeight: mini ? 340 : page===1 ? 740 : page===2 ? 440 : 1500
    flags: Qt.Window | Qt.FramelessWindowHint | (mini ? Qt.WindowStaysOnTopHint : 0)
    color: "#07101e"
    property bool mini: false
    property int oldHeight: 770
    property bool sizingReady: false
    property bool sizingTransition: false
    property int page: 0
    property string selectedPath: ""
    property real playingPulse:0
    function mixColor(a,b,t){
        var left=Qt.color(a),right=Qt.color(b)
        return Qt.rgba(left.r+(right.r-left.r)*t,left.g+(right.g-left.g)*t,left.b+(right.b-left.b)*t,1)
    }
    SequentialAnimation on playingPulse {
        running:player.state.playing&&!root.mini&&root.page===0
        loops:Animation.Infinite
        NumberAnimation{from:0;to:1;duration:1200;easing.type:Easing.InOutSine}
        NumberAnimation{from:1;to:0;duration:1200;easing.type:Easing.InOutSine}
    }
    readonly property int selected: player.queue.findIndex(function(e){return e.path===root.selectedPath})
    property color accent: player.state.theme==="Ember"?"#ffb278":player.state.theme==="Ice"?"#91c6ff":"#00eaff"
    property color secondary: player.state.theme==="Ember"?"#fa8194":player.state.theme==="Ice"?"#caa7ff":"#b24cff"
    property color ink: "#e9f2fa"
    property color muted: "#98abc1"
    property color line: "#254765"
    property color panel: "#0a1526"
    function rememberPlaylistHeight(){
        if(!sizingReady||sizingTransition||mini||page!==0)return
        oldHeight=Math.max(665,Math.min(1500,height))
        player.setPlaylistHeight(oldHeight)
    }
    Component.onCompleted:{
        oldHeight=player.state.playlistHeight
        height=oldHeight
        sizingReady=true
    }
    onHeightChanged:rememberPlaylistHeight()
    onClosing:rememberPlaylistHeight()
    function toggleMini(){
        rememberPlaylistHeight()
        sizingTransition=true
        if(!mini){mini=true;height=340}
        else{mini=false;height=page===1?740:page===2?440:oldHeight}
        sizingTransition=false
    }
    function showPage(p){
        if(page===p)return
        rememberPlaylistHeight()
        sizingTransition=true
        page=p
        height=mini?340:p===1?740:p===2?440:oldHeight
        sizingTransition=false
    }
    function togglePanel(p) {
        if(mini){toggleMini();showPage(p);return}
        showPage(page===p?2:p)
    }
    function timeLabel(value) {
        var s=Math.floor(Math.max(0,value))
        return Math.floor(s/60).toString().padStart(2,"0")+":"+(s%60).toString().padStart(2,"0")
    }
    Shortcut {sequence:"Space";enabled:!search.activeFocus;onActivated:player.togglePlay()}
    Shortcut {sequence:"Ctrl+O";onActivated:player.addFiles()}
    Shortcut {sequence:"Ctrl+Right";onActivated:player.next()}
    Shortcut {sequence:"Ctrl+Left";onActivated:player.previous()}
    component DeckButton: Button{
        id: b
        property bool active:false
        property bool primary:false
        property string hint:""
        implicitHeight:36;implicitWidth:Math.max(42,caption.implicitWidth+20)
        font.pixelSize:14;font.weight:Font.DemiBold
        contentItem:Text{id:caption;text:b.text;font:b.font;horizontalAlignment:Text.AlignHCenter;verticalAlignment:Text.AlignVCenter;color:!b.enabled?"#586d83":b.primary?"#07101e":b.active?root.accent:root.ink;elide:Text.ElideRight}
        background:Rectangle{radius:7;color:!b.enabled?"#122134":b.primary?root.accent:b.down?"#126078":b.hovered?"#18344b":b.active?"#126078":"#102237";border.color:b.active||b.activeFocus?root.accent:"#254765"}
        ToolTip.visible: hovered&&hint.length>0;ToolTip.text:hint
    }
    component SmallLabel:Label {color:root.muted;font.pixelSize:13;elide:Text.ElideRight}
    component Readout:Label {color:root.ink;font.pixelSize:16;font.weight:Font.DemiBold;elide:Text.ElideRight}
    component Card:Rectangle {color:root.panel;radius:12;border.color:root.line}
    component Rail:Slider {
        id: r
        implicitHeight:28
        background:Rectangle{
            id:railTrack
            x:r.leftPadding;y:r.topPadding+r.availableHeight/2-height/2;width:Math.max(0,r.availableWidth);height:5;radius:3;color:"#254765"
            Rectangle{objectName:"railFill";width:railTrack.width*Math.max(0,Math.min(1,r.visualPosition));height:railTrack.height;radius:3;color:root.accent}
        }
        handle:Rectangle{x:r.leftPadding+r.visualPosition*(r.availableWidth-width);y:r.topPadding+r.availableHeight/2-height/2;width:15;height:15;radius:8;color:root.accent;border.color:"#a9eafa"}
    }
    component DropChoice:ComboBox {
        id:c
        implicitHeight:35;font.pixelSize:13
        contentItem:Text{text:c.displayText;font:c.font;color:root.ink;verticalAlignment:Text.AlignVCenter;leftPadding:10;rightPadding:20;elide:Text.ElideRight}
        indicator:Text{x:c.width-20;anchors.verticalCenter:parent.verticalCenter;text:"⌄";color:root.accent}
        background:Rectangle{color:"#06101d";radius:7;border.color:root.line}
        delegate:ItemDelegate{width:c.width;text:modelData;font.pixelSize:13;palette.text:root.ink;background:Rectangle{color:parent.highlighted?"#126078":"#0a1526"}}
        popup.background:Rectangle{color:"#0a1526";border.color:root.line;radius:6}
    }
    component EqBand:ColumnLayout {
        id: band
        property string frequency:""
        property real gain:0.
        signal adjusted(real value)
        spacing:5
        SmallLabel{text:eqslider.value.toFixed(1);Layout.alignment:Qt.AlignHCenter;font.pixelSize:11}
        Slider{
            id: eqslider;objectName:"eqSlider-"+band.frequency;orientation:Qt.Vertical;from:-12;to:12;stepSize:0.5;snapMode:Slider.SnapAlways;live:true
            Layout.alignment:Qt.AlignHCenter;Layout.fillHeight:true;Layout.preferredWidth:25
            Binding{target:eqslider;property:"value";value:band.gain;when:!eqslider.pressed;restoreMode:Binding.RestoreNone}
            onMoved:band.adjusted(value)
            background:Rectangle{
                x:eqslider.leftPadding+eqslider.availableWidth/2-width/2;y:eqslider.topPadding;width:5;height:eqslider.availableHeight;radius:3;color:"#06101d"
                Rectangle{y:parent.height/2;height:1;width:parent.width;color:root.muted}
                Rectangle{y:Math.min(parent.height/2,eqslider.visualPosition*parent.height);height:Math.abs(eqslider.visualPosition-.5)*parent.height;width:parent.width;color:root.accent;radius:3}
            }
            handle:Rectangle{x:eqslider.leftPadding+eqslider.availableWidth/2-width/2;y:eqslider.topPadding+eqslider.visualPosition*(eqslider.availableHeight-height);width:18;height:11;radius:3;color:root.accent;border.color:"#a9eafa"}
        }
        SmallLabel{text:band.frequency;Layout.alignment:Qt.AlignHCenter;font.pixelSize:11}
    }
    component Spectrum:Canvas {
        id: spec
        property var values:player.spectrum
        property var peaks:player.spectrumPeaks
        onValuesChanged:requestPaint()
        onPeaksChanged:requestPaint()
        onWidthChanged:requestPaint()
        onHeightChanged:requestPaint()
        Connections{target:root;function onAccentChanged(){spec.requestPaint()}function onSecondaryChanged(){spec.requestPaint()}}
        function auroraColor(v) {
            v=Math.max(0,Math.min(1,v))
            var stops=[0,.34,.67,1]
            var colors=[[0,234,255],[38,116,255],[178,76,255],[255,48,78]]
            var k=v<stops[1]?0:v<stops[2]?1:2
            var t=(v-stops[k])/(stops[k+1]-stops[k])
            var a=colors[k],b=colors[k+1]
            return Qt.rgba((a[0]+(b[0]-a[0])*t)/255,(a[1]+(b[1]-a[1])*t)/255,(a[2]+(b[2]-a[2])*t)/255,1)
        }
        onPaint:{
            var c=getContext("2d");c.reset();var w=width,h=height
            if(w<=0||h<=0)return
            c.fillStyle="#070f1c";c.fillRect(0,0,w,h)
            var n=values.length||64,step=w/n,rows=16,rh=h/rows
            var bw=Math.max(1,step-1),bh=Math.max(.75,rh-.7)
            for(var i=0;i<n;i++){
                var a=Math.max(0,Math.min(1,values[i]||0))
                for(var row=0;row<rows;row++){
                    var v=(row+.5)/rows
                    c.fillStyle=a>=v?auroraColor(v):(row%2?"#192638":"#122235")
                    c.fillRect(i*step+.5,h-(row+1)*rh,bw,bh)
                }
                var peak=Math.min(1,Math.max(a,peaks[i]||0))
                if(peak>.015){
                    var y=Math.max(0,Math.min(h-1,h-peak*h))
                    c.fillStyle=auroraColor(peak)
                    c.fillRect(i*step+.5,y,bw,Math.max(1,Math.min(2,bh)))
                }
            }
        }
    }
    ColumnLayout {
        anchors.fill:parent;anchors.margins:12;anchors.topMargin:7;spacing:mini?6:10
        Rectangle {
            Layout.fillWidth:true;Layout.minimumHeight:34;Layout.maximumHeight:34;radius:8;border.color:root.line
            gradient: Gradient { orientation:Gradient.Horizontal
                GradientStop{position:0;color:"#091421"}
                GradientStop{position:.42;color:"#133755"}
                GradientStop{position:.68;color:"#125061"}
                GradientStop{position:1;color:"#26254d"}
            }
            RowLayout {
            anchors.fill:parent;anchors.margins:2;spacing:7
            Rectangle{Layout.preferredWidth:29;Layout.preferredHeight:29;radius:8;color:"#126078";border.color:root.accent
                Text{anchors.centerIn:parent;text:"N";color:root.accent;font.bold:true;font.pixelSize:18}}
            Label{text:"Nova Player";color:root.ink;font.pixelSize:19;font.weight:Font.DemiBold}
            Label{text:"AURORA / 1.2.7";color:"#5ddfff";font.pixelSize:11;font.weight:Font.DemiBold}
            Item{Layout.fillWidth:true;Layout.fillHeight:true;DragHandler{target:null;onActiveChanged:if(active)root.startSystemMove()}}
            DeckButton{text:root.mini?"Expand":"Mini";hint:"Compact always-on-top deck";implicitHeight:28;onClicked:root.toggleMini()}
            DeckButton{text:"−";hint:"Minimize";implicitWidth:31;implicitHeight:28;onClicked:root.showMinimized()}
            DeckButton{text:"×";hint:"Close";implicitWidth:31;implicitHeight:28;onClicked:root.close()}
            }
        }
        Card {
            Layout.fillWidth:true;Layout.preferredHeight:mini?93:128
            RowLayout{anchors.fill:parent;anchors.margins:12;spacing:15
                Rectangle{Layout.preferredHeight:mini?70:100;Layout.preferredWidth:mini?70:100;radius:9;color:"#050b16";border.color:root.line;clip:true
                    Image{anchors.fill:parent;source:player.state.art||"";fillMode:Image.PreserveAspectCrop;asynchronous:true}
                    Label{anchors.centerIn:parent;visible:!player.state.art;text:"♫";font.pixelSize:38;color:"#38546a"}
                }
                ColumnLayout{Layout.fillWidth:true;Layout.fillHeight:true;spacing:4
                    Readout{Layout.fillWidth:true;text:player.state.title; font.pixelSize:mini?18:21}
                    SmallLabel{Layout.fillWidth:true;text:[player.state.artist,player.state.album].filter(function(v){return v.length>0}).join(" · ")}
                    Item{Layout.fillHeight:true}
                    RowLayout {Layout.fillWidth:true
                        Label{text:seek.pressed?root.timeLabel(seek.value):player.state.elapsed;color:root.accent;font.pixelSize:mini?26:35;font.weight:Font.Light}
                        SmallLabel{text:"/ "+player.state.total;font.pixelSize:14}
                        Item{Layout.fillWidth:true}
                        SmallLabel{text:player.state.playing?"PLAYING":player.state.paused?"PAUSED":"READY";color:player.state.playing?root.accent:root.muted;font.bold:true;font.pixelSize:11}
                    }
                }
            }
        }
        Rectangle{Layout.fillWidth:true;Layout.preferredHeight:mini?39:62;radius:8;color:"#070f1c";clip:true;border.color:root.line
            Spectrum{anchors.fill:parent;anchors.margins:5}
        }
        Rail{id:seek;objectName:"seekSlider";Layout.fillWidth:true;from:0;to:Math.max(1,player.state.duration);enabled:player.state.duration>0&&(player.state.playing||player.state.paused)
            property bool scrubbing:false
            property string dragPath:""
            // Audio clock updates must not overwrite the user's drag.
            Binding{target:seek;property:"value";value:player.state.position;when:!seek.pressed&&!seek.scrubbing;restoreMode:Binding.RestoreNone}
            onPressedChanged:{
                if(pressed){scrubbing=true;dragPath=player.state.path}
                else{
                    // Keep the binding suspended until the release is committed.
                    if(scrubbing&&enabled&&dragPath===player.state.path)player.seek(value)
                    scrubbing=false
                }
            }
            onMoved:if(!pressed&&!scrubbing&&enabled)player.seek(value) // keyboard and other non-drag input
            ToolTip.visible:pressed;ToolTip.text:root.timeLabel(value)
        }
        RowLayout{Layout.fillWidth:true;spacing:7
            DeckButton{text:"⏮";hint:"Previous";font.pixelSize:19;implicitWidth:44;enabled:player.queue.length>0;onClicked:player.previous()}
            DeckButton{text:player.state.playing?"Ⅱ":"▶";hint:player.state.playing?"Pause":"Play";primary:true;implicitWidth:66;font.pixelSize:19;enabled:player.queue.length>0;onClicked:player.togglePlay()}
            DeckButton{text:"■";hint:"Stop";implicitWidth:44;enabled:player.state.index>=0;onClicked:player.stop()}
            DeckButton{text:"⏭";hint:"Next";font.pixelSize:19;implicitWidth:44;enabled:player.queue.length>0;onClicked:player.next()}
            Item{Layout.fillWidth:true}
            SmallLabel{text:"VOL";font.pixelSize:11}
            Rail{id:volume;Layout.preferredWidth:100;from:0;to:100;value:player.state.volume;onMoved:player.setVolume(Math.round(value))}
            SmallLabel{Layout.preferredWidth:30;text:Math.round(player.state.volume)+"%";horizontalAlignment:Text.AlignRight;font.pixelSize:11}
        }
        RowLayout{Layout.fillWidth:true;spacing:7
            DeckButton{text:"Shuffle";active:player.state.shuffle;hint:"Toggle shuffle";onClicked:player.toggleShuffle();implicitHeight:31}
            DeckButton{text:"Repeat: "+player.state.repeat;active:player.state.repeat!=="Off";onClicked:player.cycleRepeat();implicitHeight:31}
            DeckButton{objectName:"eqPanelButton";text:"EQ";active:!root.mini&&root.page===1;hint:"Show or hide equalizer controls";implicitHeight:31;onClicked:root.togglePanel(1)}
            DeckButton{objectName:"playlistPanelButton";text:"Playlist";active:!root.mini&&root.page===0;hint:"Show or hide playlist";implicitHeight:31;onClicked:root.togglePanel(0)}
            Item{Layout.fillWidth:true}
            DeckButton{text:"+ Files";implicitHeight:31;onClicked:player.addFiles()}
            DeckButton{text:"+ Folder";implicitHeight:31;onClicked:player.addFolder()}
        }
        Card{
            objectName:"panelCard"
            visible:!root.mini&&root.page!==2;Layout.fillWidth:true;Layout.fillHeight:true;Layout.minimumHeight:260
            ColumnLayout{anchors.fill:parent;anchors.margins:12;spacing:9
                StackLayout{
                    Layout.fillWidth:true;Layout.fillHeight:true;currentIndex:Math.min(1,root.page)
                    ColumnLayout{spacing:7
                        RowLayout{Layout.fillWidth:true
                            TextField{id:search;Layout.fillWidth:true;placeholderText:"Search playlist";font.pixelSize:14;color:root.ink;placeholderTextColor:"#6d849c";selectByMouse:true;implicitHeight:35;leftPadding:10
                                background:Rectangle{color:"#06101d";radius:7;border.color:search.activeFocus?root.accent:root.line}}
                            DeckButton{text:"Import";hint:"Read an M3U playlist";implicitHeight:35;onClicked:player.addPlaylist()}
                            DeckButton{text:"Save list";hint:"Save M3U8 playlist";implicitHeight:35;enabled:player.queue.length>0;onClicked:player.savePlaylist()}
                        }
                        Rectangle{Layout.fillWidth:true;Layout.fillHeight:true;radius:8;color:"#06101d";border.color:root.line;clip:true
                            Rectangle{
                                id:columnHeader;anchors.left:parent.left;anchors.right:parent.right;anchors.top:parent.top;anchors.margins:4;height:32;radius:5;color:"#102237"
                                RowLayout{anchors.fill:parent;anchors.leftMargin:9;anchors.rightMargin:12;spacing:9
                                    SmallLabel{text:"#";Layout.preferredWidth:26;font.pixelSize:12}
                                    DeckButton{objectName:"sortTitle";Layout.fillWidth:true;Layout.minimumWidth:80;implicitHeight:28;text:"Song Title"+(player.state.sortKey==="title"?(player.state.sortDescending?"  ↓":"  ↑"):"");active:player.state.sortKey==="title";hint:"Sort by song title";onClicked:player.sortQueue("title",root.selected)}
                                    DeckButton{objectName:"sortAlbum";Layout.preferredWidth:160;Layout.minimumWidth:160;Layout.maximumWidth:160;implicitHeight:28;text:"Album"+(player.state.sortKey==="album"?(player.state.sortDescending?"  ↓":"  ↑"):"");active:player.state.sortKey==="album";hint:"Sort by album";onClicked:player.sortQueue("album",root.selected)}
                                    SmallLabel{text:"Time";Layout.preferredWidth:42;horizontalAlignment:Text.AlignRight;font.pixelSize:12}
                                }
                            }
                            ListView{
                                id: list;objectName:"playlistView";anchors.left:parent.left;anchors.right:parent.right;anchors.top:columnHeader.bottom;anchors.bottom:parent.bottom;anchors.margins:4;clip:true;spacing:2
                                model:player.queue.map(function(e,i){return {item:e,number:i}}).filter(function(row){var query=search.text.toLowerCase();return (row.item.title+" "+row.item.artist+" "+row.item.album).toLowerCase().includes(query)})
                                delegate:Rectangle{
                                    id:playlistRow
                                    objectName:"playlistTrackRow"
                                    required property var modelData
                                    readonly property string trackPath:modelData.item.path
                                    readonly property bool playingRow:player.state.playing&&player.state.path===trackPath
                                    readonly property bool selectedRow:root.selectedPath===trackPath
                                    readonly property color metadataColor:playingRow||selectedRow?"#ffffff":root.muted
                                    width:list.width;height:44;radius:5
                                    color:selectedRow?"#126078":modelData.number%2?"#0c1a2b":"#081221"
                                    Rectangle{
                                        anchors.fill:parent;radius:parent.radius;visible:playlistRow.playingRow
                                        gradient:Gradient{orientation:Gradient.Horizontal
                                            GradientStop{position:0;color:root.mixColor("#086078","#087e99",root.playingPulse)}
                                            GradientStop{position:.5;color:root.mixColor("#124e91","#126ab0",root.playingPulse)}
                                            GradientStop{position:1;color:root.mixColor("#173b83","#2359b4",root.playingPulse)}
                                        }
                                    }
                                    RowLayout{anchors.fill:parent;anchors.leftMargin:9;anchors.rightMargin:12;spacing:9
                                        Label{text:playlistRow.playingRow?"▶":String(modelData.number+1);color:playlistRow.metadataColor;font.pixelSize:12;Layout.preferredWidth:26}
                                        Label{text:modelData.item.title;Layout.fillWidth:true;Layout.minimumWidth:80;color:playlistRow.playingRow||playlistRow.selectedRow?"#ffffff":root.ink;font.pixelSize:14;elide:Text.ElideRight}
                                        SmallLabel{text:modelData.item.album||"—";color:playlistRow.metadataColor;Layout.preferredWidth:160;Layout.minimumWidth:160;Layout.maximumWidth:160;font.pixelSize:13}
                                        SmallLabel{text:modelData.item.time;color:playlistRow.metadataColor;Layout.preferredWidth:42;horizontalAlignment:Text.AlignRight;font.pixelSize:12}
                                    }
                                    MouseArea{anchors.fill:parent;onClicked:root.selectedPath=modelData.item.path;onDoubleClicked:{root.selectedPath=modelData.item.path;player.playIndex(modelData.number)}}
                                }
                                // Three tracks per mouse-wheel detent. Keep touchpad/drag scrolling native.
                                WheelHandler {
                                    target: null
                                    acceptedDevices: PointerDevice.Mouse
                                    onWheel: function(event) {
                                        if (event.angleDelta.y === 0 && event.pixelDelta.y === 0)
                                            return
                                        var distance = event.pixelDelta.y !== 0 ? event.pixelDelta.y
                                            : event.angleDelta.y / 120 * 3 * (44 + list.spacing)
                                        list.cancelFlick()
                                        var top = list.originY
                                        var bottom = top + Math.max(0, list.contentHeight - list.height)
                                        list.contentY = Math.max(top, Math.min(bottom, list.contentY - distance))
                                        event.accepted = true
                                    }
                                }
                                ScrollBar.vertical:ScrollBar{}
                            }
                            Column{anchors.centerIn:parent;spacing:7;visible:list.count===0
                                Label{anchors.horizontalCenter:parent.horizontalCenter;text:player.queue.length?"No matching tracks":"Drop songs or a music folder";color:root.muted;font.pixelSize:15}
                                DeckButton{anchors.horizontalCenter:parent.horizontalCenter;visible:!player.queue.length;text:"Browse files";primary:true;onClicked:player.addFiles()}
                            }
                        }
                        RowLayout{Layout.fillWidth:true;spacing:6
                            DeckButton{text:"Play";hint:"Play selected track";enabled:root.selected>=0&&root.selected<player.queue.length;implicitHeight:30;onClicked:player.playIndex(root.selected)}
                            DeckButton{text:"↑";hint:"Move selected up";enabled:root.selected>0&&root.selected<player.queue.length;implicitWidth:32;implicitHeight:30;onClicked:{player.move(root.selected,-1)}}
                            DeckButton{text:"↓";hint:"Move selected down";enabled:root.selected>=0&&root.selected<player.queue.length-1;implicitWidth:32;implicitHeight:30;onClicked:{player.move(root.selected,1)}}
                            DeckButton{text:"Remove";hint:"Remove from playlist only";enabled:root.selected>=0&&root.selected<player.queue.length;implicitHeight:30;onClicked:{player.remove(root.selected);root.selectedPath=""}}
                            DeckButton{text:"Clear";hint:"Clear playlist only; never delete files";enabled:player.queue.length>0;implicitHeight:30;onClicked:clearPrompt.open()}
                            Item{Layout.fillWidth:true}
                            SmallLabel{text:player.queue.length+" tracks";font.pixelSize:12}
                        }
                    }
                    ColumnLayout{spacing:9
                        RowLayout{Layout.fillWidth:true
                            DeckButton{text:player.equalizer.enabled?"Bypass processing":"Enable processing";active:player.equalizer.enabled;hint:"Toggle the audio equalizer without closing its controls";onClicked:player.enableEQ(!player.equalizer.enabled)}
                            Item{Layout.fillWidth:true}
                            DropChoice{id:presetChoice;model:["Flat","Bass","Vocal","Rock","Treble","Custom"];currentIndex:Math.max(0,model.indexOf(player.equalizer.preset));Layout.preferredWidth:112;onActivated:if(currentText!=="Custom")player.preset(currentText)}
                        }
                        RowLayout{Layout.fillWidth:true;Layout.fillHeight:true;spacing:5
                            EqBand{Layout.preferredWidth:37;Layout.fillHeight:true;frequency:"PRE";gain:player.equalizer.preamp;onAdjusted:function(v){player.setPreamp(v)}}
                            Rectangle{Layout.fillHeight:true;Layout.preferredWidth:1;color:root.line}
                            Repeater{model:10
                                delegate:EqBand{required property int index;Layout.fillWidth:true;Layout.fillHeight:true;frequency:player.equalizer.bands[index];gain:player.equalizer.gains[index];onAdjusted:function(v){player.setBand(index,v)}}
                            }
                        }
                        SmallLabel{Layout.fillWidth:true;text:player.equalizer.enabled?"EQ active · 10 bands · gain ±12 dB":"EQ bypassed · Adjust any slider to enable processing";font.pixelSize:12}
                    }
                }
            }
        }
        RowLayout{visible:!mini;Layout.fillWidth:true;spacing:7
            DeckButton{text:"Open location";enabled:!!player.state.path;implicitHeight:29;onClicked:player.openLocation()}
            DeckButton{text:"Lyrics";hint:"Show embedded lyrics for current track";enabled:!!player.state.path;implicitHeight:29;onClicked:lyricsDialog.open()}
            DeckButton{text:"Edit in Aurora";enabled:player.state.path.toLowerCase().endsWith(".mp3");implicitHeight:29;onClicked:player.openAurora()}
            DropChoice{model:["Aurora","Ember","Ice"];currentIndex:model.indexOf(player.state.theme);Layout.preferredWidth:94;onActivated:player.setTheme(currentText)}
            SmallLabel{text:player.state.status;Layout.fillWidth:true;horizontalAlignment:Text.AlignRight;font.pixelSize:12;ToolTip.visible:statusHover.hovered;ToolTip.text:text;HoverHandler{id:statusHover}}
        }
    }
    Dialog {
        id:lyricsDialog;objectName:"lyricsDialog";modal:false;anchors.centerIn:parent
        width:Math.min(root.width-30,540);height:Math.min(root.height-40,620)
        title:"Lyrics — "+player.state.title
        property string songPath:player.state.path
        function loadLyrics(){lyricText.text=player.lyricsFor(songPath)||"No embedded lyrics for this track."}
        onOpened:loadLyrics()
        onSongPathChanged:if(visible)loadLyrics()
        standardButtons:Dialog.Close
        background:Rectangle{color:root.panel;radius:12;border.color:root.line}
        contentItem:ScrollView{clip:true
            TextArea{id:lyricText;objectName:"lyricsText";readOnly:true;selectByMouse:true;wrapMode:TextEdit.Wrap;color:root.ink;font.pixelSize:17;background:Rectangle{color:"#06101d";radius:8}}
        }
    }
    Dialog {
        id:clearPrompt;modal:true;anchors.centerIn:parent;width:340;title:"Clear playlist?"
        standardButtons:Dialog.Yes|Dialog.No
        background:Rectangle{color:root.panel;radius:12;border.color:root.line}
        contentItem:Label{text:"Remove all entries from this playlist? Your music files will not be deleted.";color:root.ink;font.pixelSize:15;wrapMode:Text.WordWrap;padding:12}
        onAccepted:{player.clearQueue();root.selectedPath=""}
    }
    DropArea{
        id:dropZone;anchors.fill:parent
        onDropped:function(event){if(event.hasUrls){player.addUrls(event.urls);event.acceptProposedAction()}}
        Rectangle{anchors.fill:parent;anchors.margins:3;visible:dropZone.containsDrag;color:"transparent";border.color:root.accent;border.width:3;radius:12}
    }
    MouseArea{visible:!root.mini&&root.page===0;anchors.left:parent.left;anchors.right:parent.right;anchors.bottom:parent.bottom;height:8;cursorShape:Qt.SizeVerCursor;onPressed:root.startSystemResize(Qt.BottomEdge)}
}
