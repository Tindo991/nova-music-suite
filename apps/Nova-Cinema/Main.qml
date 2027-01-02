import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import QtMultimedia

ApplicationWindow {
    id: root
    visible: true
    width: 520; height: 370
    flags: Qt.Window | Qt.WindowStaysOnTopHint
    minimumWidth: mini ? 490 : 740; minimumHeight: mini ? 300 : 480
    title: "Nova Cinema"
    color: "#07101e"
    property bool mini: true
    property bool queueOpen: true
    property int normalW: 1120
    property int normalH: 700
    property int selected: -1
    property bool full: visibility===Window.FullScreen
    property bool controlsVisible: true
    function fitNative(w,h){
        if(full||visibility===Window.Maximized||w<=0||h<=0)return
        // Use the compact controls without forcing a playlist beside the picture.
        var aw=Screen.desktopAvailableWidth, ah=Screen.desktopAvailableHeight
        var extraW=mini?18:(queueOpen?292:30)
        var extraH=mini?106:216
        var scale=Math.min(1,(aw-extraW-24)/w,(ah-extraH-60)/h)
        if(scale<=0)return
        width=Math.max(minimumWidth,Math.floor(w*scale)+extraW)
        height=Math.max(minimumHeight,Math.floor(h*scale)+extraH)
        x=Math.max(0,Math.round((aw-width)/2))
        y=Math.max(0,Math.round((ah-height)/2))
    }
    Connections{target:cinema;function onNativeSize(w,h){root.fitNative(w,h)}}
    function revealControls(){controlsVisible=true;if(full)hideControls.restart()}
    onFullChanged:{controlsVisible=true;if(full)hideControls.restart();else hideControls.stop()}
    Timer{id:hideControls;interval:3000;repeat:false;onTriggered:if(root.full){if(settings.opened||seek.pressed)restart();else root.controlsVisible=false}}
    property color accent: cinema.state.theme==="Ember"?"#ffb278":cinema.state.theme==="Ice"?"#91c6ff":"#00eaff"
    property color secondary: cinema.state.theme==="Ember"?"#fa8194":cinema.state.theme==="Ice"?"#caa7ff":"#b24cff"
    property color panel: "#0a1526"
    property color border: "#254765"
    property color ink: "#eaf1f8"
    property color muted: "#91a5bb"
    property var rates:[.25,.5,.75,1,1.25,1.5,2,2.5,3]
    function showFull(){
        if(full)showNormal()
        else{
            if(mini)toggleMini()
            showFullScreen()
        }
    }
    function toggleMini(){
        if(full)showNormal()
        if(!mini){normalW=width;normalH=height;mini=true;flags=Qt.Window|Qt.WindowStaysOnTopHint; width=520;height=370}
        else{mini=false;flags=Qt.Window;width=normalW;height=normalH}
    }
    Shortcut{sequence:"Ctrl+O";onActivated:cinema.openFiles()}
    Shortcut{sequence:"Ctrl+F";onActivated:root.showFull()}
    Shortcut{sequence:"F";onActivated:root.showFull()}
    Shortcut{sequence:"Escape";onActivated:if(root.full)root.showNormal()}
    Shortcut{sequence:"Space";onActivated:cinema.toggle()}
    Shortcut{sequence:"Left";onActivated:cinema.jump(-10000)}
    Shortcut{sequence:"Right";onActivated:cinema.jump(10000)}
    Shortcut{sequence:"M";onActivated:cinema.mute()}
    component DeckButton: Button {
        id:b
        property bool primary:false
        property bool active:false
        property string hint:""
        implicitHeight:35;implicitWidth:Math.max(42,label.implicitWidth+20)
        font.pixelSize:14;font.weight:Font.DemiBold
        contentItem:Text{id:label;text:b.text;font:b.font;color:!b.enabled?"#54697d":b.primary?"#07101e":b.active?root.accent:root.ink;horizontalAlignment:Text.AlignHCenter;verticalAlignment:Text.AlignVCenter;elide:Text.ElideRight}
        background:Rectangle{radius:7;color:!b.enabled?"#122134":b.primary?root.accent:b.down?"#126078":b.hovered?"#18344b":b.active?"#126078":"#102237";border.color:b.active||b.activeFocus?root.accent:root.border}
        ToolTip.visible:hovered&&hint.length>0;ToolTip.text:hint
    }
    component SmallLabel:Label {color:root.muted;font.pixelSize:13;elide:Text.ElideRight}
    component Choice:ComboBox{
        id:c;implicitHeight:35;font.pixelSize:13
        contentItem:Text{text:c.displayText;font:c.font;color:root.ink;verticalAlignment:Text.AlignVCenter;leftPadding:10;rightPadding:23;elide:Text.ElideRight}
        indicator:Text{x:c.width-20;anchors.verticalCenter:parent.verticalCenter;text:"⌄";font.pixelSize:16;color:root.accent}
        background:Rectangle{color:"#06101d";radius:7;border.color:root.border}
        delegate:ItemDelegate{width:c.width;text:modelData;font.pixelSize:13;palette.text:root.ink;background:Rectangle{color:parent.highlighted?"#126078":"#0a1526"}}
        popup.background:Rectangle{color:"#0a1526";border.color:root.border;radius:6}
    }
    component Rail:Slider {
        id:r;implicitHeight:28
        background:Rectangle{x:r.leftPadding;y:r.topPadding+r.availableHeight/2-height/2;width:r.availableWidth;height:5;radius:3;color:"#254765"
            Rectangle{width:r.visualPosition*parent.width;height:parent.height;radius:3;color:root.accent}}
        handle:Rectangle{x:r.leftPadding+r.visualPosition*(r.availableWidth-width);y:r.topPadding+r.availableHeight/2-height/2;width:15;height:15;radius:8;color:root.accent;border.color:"#a9eafa"}
    }
    ColumnLayout{
        anchors.fill:parent;anchors.margins:root.full&&!root.controlsVisible?0:root.mini?8:14;spacing:root.mini?6:12
        RowLayout{
            Layout.fillWidth:true;Layout.preferredHeight:36;visible:!root.mini&&(!root.full||root.controlsVisible)
            Rectangle{Layout.preferredHeight:34;Layout.preferredWidth:34;radius:9;color:"#126078";border.color:root.accent
                Text{anchors.centerIn:parent;text:"▶";font.pixelSize:18;color:root.accent}}
            ColumnLayout{spacing:0;Layout.fillWidth:true
                Label{text:"Nova Cinema";color:root.ink;font.pixelSize:20;font.weight:Font.DemiBold}
                SmallLabel{text:cinema.state.title;Layout.fillWidth:true;font.pixelSize:13}}
            DeckButton{text:"Open";primary:true;hint:"Open media (Ctrl+O)";onClicked:cinema.openFiles()}
            DeckButton{text:"Folder";hint:"Add a folder of videos";onClicked:cinema.addFolder()}
            DeckButton{text:"Playlist";active:root.queueOpen&&!root.full;onClicked:root.queueOpen=!root.queueOpen;visible:!root.full}
            DeckButton{text:"Mini";hint:"Compact always-on-top player";onClicked:root.toggleMini()}
            Choice{model:["Aurora","Ember","Ice"];Layout.preferredWidth:105;currentIndex:model.indexOf(cinema.state.theme);onActivated:cinema.theme(currentText)}
        }
        RowLayout{
            Layout.fillWidth:true;Layout.fillHeight:true;spacing:12
            Rectangle{
                id:screen
                Layout.fillWidth:true;Layout.fillHeight:true
                radius:root.full&&!root.controlsVisible?0:10;color:"#050b16";border.color:root.border;clip:true
                VideoOutput{
                    id:video;objectName:"videoOutput";anchors.fill:parent;anchors.margins:1;fillMode:VideoOutput.PreserveAspectFit
                    Component.onCompleted:cinema.attachVideo(videoSink)
                }
                Image{
                    objectName:"albumArtwork";property bool ready: status===Image.Ready;anchors.fill:parent;anchors.margins:1
                    source:cinema.artwork;visible:cinema.artwork.length>0;fillMode:Image.PreserveAspectFit
                }
                Column{
                    anchors.centerIn:parent;visible:cinema.state.index<0;spacing:13
                    Rectangle{anchors.horizontalCenter:parent.horizontalCenter;width:80;height:80;radius:22;color:"#102237";border.color:"#254765"
                        Text{anchors.centerIn:parent;text:"▶";font.pixelSize:37;color:root.accent}}
                    Label{anchors.horizontalCenter:parent.horizontalCenter;text:"Open a video";font.pixelSize:22;color:root.ink;font.weight:Font.DemiBold}
                    SmallLabel{anchors.horizontalCenter:parent.horizontalCenter;text:"or drop files here"}
                    DeckButton{anchors.horizontalCenter:parent.horizontalCenter;text:"Choose video";primary:true;onClicked:cinema.openFiles()}
                }
                Text{
                    id:subtitle;objectName:"subtitleText";visible:cinema.caption.length>0
                    anchors.horizontalCenter:parent.horizontalCenter;anchors.bottom:parent.bottom;anchors.bottomMargin:24
                    width:parent.width-36;text:cinema.caption;color:"white";style:Text.Outline;styleColor:"#e0000000"
                    font.pixelSize:Math.max(16,Math.min(32,screen.height*.046));font.weight:Font.DemiBold;wrapMode:Text.Wrap;horizontalAlignment:Text.AlignHCenter
                }
                MouseArea{anchors.fill:parent;enabled:cinema.state.index>=0;hoverEnabled:true;acceptedButtons:Qt.LeftButton;propagateComposedEvents:true;onPositionChanged:if(root.full)root.revealControls();onDoubleClicked:root.showFull();onClicked:mouse=>{if(root.full)root.revealControls();mouse.accepted=false}}
                DropArea{anchors.fill:parent;onDropped:drop=>{if(drop.hasUrls)cinema.addUrls(drop.urls)}}

            }
            Rectangle{
                Layout.preferredWidth:250;Layout.fillHeight:true;radius:10;visible:root.queueOpen&&!root.mini&&!root.full;color:root.panel;border.color:root.border
                ColumnLayout{
                    anchors.fill:parent;anchors.margins:10;spacing:8
                    RowLayout{Layout.fillWidth:true
                        Label{text:"Playlist";font.pixelSize:17;font.weight:Font.DemiBold;color:root.ink;Layout.fillWidth:true}
                        SmallLabel{text:cinema.queue.length+" files"}
                    }
                    Rectangle{Layout.fillWidth:true;height:1;color:root.border}
                    ListView{
                        id:playlist;objectName:"playlist";Layout.fillWidth:true;Layout.fillHeight:true;clip:true;spacing:4;model:cinema.queue;currentIndex:root.selected
                        ScrollBar.vertical:ScrollBar{}
                        delegate:Rectangle{
                            required property int index
                            required property var modelData
                            width:playlist.width-8;height:51;radius:6
                            color:index===cinema.state.index?"#126078":index===root.selected?"#102237":"#0a1526";border.color:index===cinema.state.index?root.accent:index===root.selected?"#536d83":"#254765"
                            RowLayout{anchors.fill:parent;anchors.margins:8;spacing:8
                                Label{text:index===cinema.state.index?"▶":modelData.format;Layout.preferredWidth:39;color:index===cinema.state.index?root.accent:root.secondary;font.pixelSize:11;font.weight:Font.Bold;elide:Text.ElideRight}
                                Label{text:modelData.title;Layout.fillWidth:true;color:root.ink;font.pixelSize:13;maximumLineCount:2;wrapMode:Text.Wrap;elide:Text.ElideRight}
                            }
                            MouseArea{anchors.fill:parent;onClicked:root.selected=index;onDoubleClicked:cinema.playIndex(index)}
                        }
                        Label{anchors.centerIn:parent;visible:cinema.queue.length===0;text:"No videos yet";color:root.muted;font.pixelSize:14}
                    }
                    RowLayout{Layout.fillWidth:true;spacing:5
                        DeckButton{text:"Play";Layout.fillWidth:true;enabled:root.selected>=0&&root.selected<cinema.queue.length;onClicked:cinema.playIndex(root.selected)}
                        DeckButton{text:"Remove";enabled:root.selected>=0&&root.selected<cinema.queue.length;onClicked:{cinema.remove(root.selected);root.selected=-1}}
                        DeckButton{text:"Clear";enabled:cinema.queue.length>0;onClicked:{cinema.clear();root.selected=-1}}
                    }
                }
            }
        }
        Rectangle{
            Layout.fillWidth:true;Layout.preferredHeight:root.mini?82:126;visible:!root.full||root.controlsVisible;radius:10;color:root.panel;border.color:root.border
            ColumnLayout{anchors.fill:parent;anchors.margins:root.mini?6:10;spacing:root.mini?1:5
                RowLayout{Layout.fillWidth:true;spacing:10
                    Label{text:cinema.elapsed;font.pixelSize:14;font.weight:Font.DemiBold;color:root.accent}
                    Rail{id:seek;objectName:"seekSlider";Layout.fillWidth:true;from:0;to:Math.max(1,cinema.state.duration);value:cinema.position;enabled:cinema.state.seekable;onPressedChanged:if(!pressed&&enabled)cinema.seek(Math.round(value))}
                    Label{text:cinema.total;font.pixelSize:14;color:root.muted}
                }
                RowLayout{Layout.fillWidth:true;spacing:root.mini?4:7
                    DeckButton{text:"⏮";hint:"Previous video";onClicked:cinema.previous()}
                    DeckButton{text:cinema.state.playing?"Ⅱ":"▶";primary:true;implicitWidth:64;hint:"Play / pause (Space)";onClicked:cinema.toggle()}
                    DeckButton{text:"■";hint:"Stop";onClicked:cinema.stop()}
                    DeckButton{text:"⏭";hint:"Next video";onClicked:cinema.next()}
                    DeckButton{text:"−10s";hint:"Back ten seconds";visible:!root.mini;onClicked:cinema.jump(-10000)}
                    DeckButton{text:"+10s";hint:"Forward ten seconds";visible:!root.mini;onClicked:cinema.jump(10000)}
                    Item{Layout.fillWidth:true}
                    DeckButton{objectName:"expandButton";text:"Expand";visible:root.mini&&!root.full;onClicked:root.toggleMini()}
                    DeckButton{text:cinema.state.muted?"Muted":"Vol";hint:"Mute / unmute (M)";onClicked:cinema.mute()}
                    Rail{id:volume;Layout.preferredWidth:root.mini?70:115;from:0;to:100;value:cinema.state.volume;onMoved:cinema.volume(Math.round(value))}
                    SmallLabel{text:cinema.state.volume+"%";visible:!root.mini;Layout.preferredWidth:35}
                    DeckButton{text:root.full?"Exit full":"Full";hint:"Fullscreen (F)";onClicked:root.showFull()}
                }
                RowLayout{Layout.fillWidth:true;visible:!root.mini;spacing:6
                    Choice{id:audioChoice;Layout.preferredWidth:130;model:cinema.audioOptions;currentIndex:cinema.audioIndex;enabled:model.length>1;onActivated:cinema.audioTrack(currentIndex)}
                    Choice{id:subChoice;Layout.preferredWidth:156;model:cinema.subtitleOptions;currentIndex:cinema.subtitleIndex;onActivated:cinema.subtitleTrack(currentIndex)}
                    DeckButton{text:"Load SRT";hint:"Load external SRT or VTT subtitles";onClicked:cinema.openSubtitle()}
                    Choice{Layout.preferredWidth:76;model:root.rates.map(v=>v+"×");currentIndex:root.rates.indexOf(cinema.state.rate);onActivated:cinema.rate(root.rates[currentIndex])}
                    Choice{Layout.preferredWidth:80;model:["Fit","Crop","Stretch"];onActivated:video.fillMode=currentIndex===1?VideoOutput.PreserveAspectCrop:currentIndex===2?VideoOutput.Stretch:VideoOutput.PreserveAspectFit}
                    DeckButton{text:"Options";hint:"Subtitle timing and playback preferences";onClicked:settings.open()}
                    Item{Layout.fillWidth:true}
                    SmallLabel{text:cinema.state.status.startsWith("Playback:")||cinema.state.status.startsWith("Unsupported")?cinema.state.status:cinema.state.detail||cinema.state.status;Layout.maximumWidth:150;ToolTip.visible:hover.containsMouse;ToolTip.text:cinema.state.status;MouseArea{id:hover;anchors.fill:parent;hoverEnabled:true;acceptedButtons:Qt.NoButton}}
                }
            }
        }
    }
    Popup{
        id:settings;parent:Overlay.overlay;anchors.centerIn:parent;width:390;modal:true;focus:true;padding:18
        background:Rectangle{color:root.panel;border.color:root.border;radius:12}
        ColumnLayout{width:settings.availableWidth;spacing:14
            RowLayout{Layout.fillWidth:true;Label{text:"Playback options";font.pixelSize:19;font.bold:true;color:root.ink;Layout.fillWidth:true} DeckButton{text:"Close";onClicked:settings.close()}}
            CheckBox{text:"Remember playback position";checked:cinema.state.remember;palette.text:root.ink;onToggled:cinema.remember(checked)}
            SmallLabel{text:"External subtitle timing";font.pixelSize:15}
            RowLayout{Layout.fillWidth:true
                DeckButton{text:"−250 ms";enabled:cinema.state.externalActive;onClicked:cinema.subtitleDelay(cinema.state.subtitleDelay-250)}
                Label{text:(cinema.state.subtitleDelay>0?"+":"")+cinema.state.subtitleDelay+" ms";color:root.ink;Layout.fillWidth:true;horizontalAlignment:Text.AlignHCenter;font.pixelSize:15}
                DeckButton{text:"+250 ms";enabled:cinema.state.externalActive;onClicked:cinema.subtitleDelay(cinema.state.subtitleDelay+250)}
                DeckButton{text:"Reset";enabled:cinema.state.externalActive;onClicked:cinema.subtitleDelay(0)}
            }
            SmallLabel{text:cinema.state.externalActive?"Positive values delay captions.":"Load an external subtitle file to adjust timing.";Layout.fillWidth:true;wrapMode:Text.WordWrap;elide:Text.ElideNone}
        }
    }
}
