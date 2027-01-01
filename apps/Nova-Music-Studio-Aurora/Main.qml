import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

ApplicationWindow {
    id: root
    width: 1260; height: 900
    minimumWidth: compact ? 500 : 1000
    minimumHeight: compact ? 290 : 730
    visible: true
    title: "Nova Music Studio — Aurora Edition"
    color: "#07101e"
    flags: Qt.Window | Qt.FramelessWindowHint | (compact ? Qt.WindowStaysOnTopHint : 0)
    property bool compact: false
    property int page: 0
    property color ink: "#eaf4ff"
    property color muted: "#91a8bf"
    property color cyan: "#00eaff"
    property color mint: "#51e9f8"
    property color violet: "#b24cff"
    property color panel: "#0a1526"
    property color line: "#254765"
    property var edits: ({})
    property string loadedPath: ""
    property real trimLow: 0
    property real trimHigh: 1
    property var fields: ["Title","Artist","Album","Album artist","Genre","Year","Track","Disc","Composer","Comments"]
    property bool busy: studio.state.recording || studio.state.saving
    property bool pending: studio.state.pending
    property bool allowClose:false
    property string artworkSource: pending ? studio.draft.art : studio.track.art
    function showDetails(){if(compact)changeMode();details.open()}
    function stopCapture(){studio.stop();if(pending)showDetails()}
    property int previousWidth: 1260
    property int previousHeight: 900
    function changeMode() {
        if (!compact) {
            previousWidth=width; previousHeight=height
            compact=true; width=510; height=310
        } else {
            compact=false; width=previousWidth; height=previousHeight
        }
    }
    function startRecording() {
        if (source.currentIndex >= 0)
            studio.start(source.currentValue,titleField.text,artistField.text,quality.currentText,folderField.text,listen.checked,trimStart.checked,trimEnd.checked,Number(startPad.currentText),Number(endPad.currentText))
    }
    function resetDraft() {
        if (loadedPath !== studio.track.path) {
            loadedPath=studio.track.path
            edits=Object.assign({},studio.track.tags)
            trimLow=0; trimHigh=1
        }
    }
    Connections { target: studio; function onFileChanged(){ root.resetDraft() } }
    Component.onCompleted: resetDraft()
    onClosing: function(close) {
        if (!allowClose && (busy || pending)) { close.accepted=false; if(!studio.state.saving)closePrompt.open() }
    }
    Dialog {
        id: closePrompt
        modal: true; width: 360; anchors.centerIn: parent; title: root.pending?"Unsaved recording":"Finish recording?"
        standardButtons: Dialog.Ok | Dialog.Cancel
        contentItem: Label { text: pending?"Close without saving? The recovery audio is kept at:\n"+studio.state.recoveryPath+"\nUnsaved metadata and artwork will be lost.":"Stop recording and review before saving."; wrapMode:Text.WrapAnywhere; color: root.ink; font.pixelSize: 16; padding: 16 }
        background: Rectangle {color: root.panel; radius: 12; border.color:root.line}
        onAccepted: { if(root.pending){root.allowClose=true;root.close()}else root.stopCapture() }
    }

    Dialog {
        id: details
        objectName:"recordingDetails"
        modal:true;anchors.centerIn:parent
        width:Math.min(root.width-48,920);height:Math.min(root.height-42,715)
        padding:20
        title:root.pending?"Save your recording":"Recording details"
        background:Rectangle{color:root.panel;radius:16;border.color:root.line}
        header:RowLayout{
            spacing:10
            Heading{Layout.fillWidth:true;Layout.leftMargin:20;Layout.topMargin:16;text:details.title}
            Action{Layout.rightMargin:14;Layout.topMargin:10;text:"×";implicitWidth:36;implicitHeight:34;onClicked:details.close()}
        }
        contentItem:ColumnLayout{
            spacing:13
            RowLayout {Layout.fillWidth:true;spacing:15
                ColumnLayout{Layout.fillWidth:true;spacing:4
                    Caption{text:"Final filename (.mp3)"}
                    Field{objectName:"draftFilename";Layout.fillWidth:true;text:studio.draft.filename;placeholderText:"Enter filename";onTextEdited:studio.setFilename(text);enabled:!studio.state.saving}
                }
                ColumnLayout{Layout.preferredWidth:290;spacing:4
                    Caption{text:"Final MP3 folder"}
                    RowLayout{Layout.fillWidth:true
                        Caption{Layout.fillWidth:true;elide:Text.ElideMiddle;text:studio.state.folder}
                        Action{objectName:"detailsFolderBrowse";text:"Browse";implicitWidth:78;enabled:!studio.state.saving;onClicked:studio.chooseFolder()}
                    }
                }
            }
            Rectangle{Layout.fillWidth:true;height:1;color:root.line}
            RowLayout{Layout.fillWidth:true;Layout.fillHeight:true;spacing:18
                ScrollView{id:metadataScroll;Layout.fillWidth:true;Layout.fillHeight:true;clip:true;contentWidth:availableWidth
                    GridLayout{width:metadataScroll.availableWidth;columns:2;columnSpacing:12;rowSpacing:8
                        Repeater{model:root.fields
                            delegate:ColumnLayout{required property string modelData;Layout.fillWidth:true;Layout.preferredWidth:200;spacing:3
                                Caption{text:modelData}
                                Field{Layout.fillWidth:true;text:studio.draft.tags[modelData]||"";placeholderText:modelData==="Title"?"Defaults to filename":"Optional";onTextEdited:studio.setDraftTag(modelData,text);enabled:!studio.state.saving}
                            }
                        }
                        Caption{Layout.columnSpan:2;text:"Lyrics (embedded in MP3)"}
                        ScrollView{Layout.columnSpan:2;Layout.fillWidth:true;Layout.preferredHeight:170;clip:true
                            TextArea{objectName:"draftLyrics";text:studio.draft.lyrics||"";placeholderText:"Type or paste lyrics here";color:root.ink;placeholderTextColor:root.muted;wrapMode:TextEdit.Wrap;selectByMouse:true;font.pixelSize:15;enabled:!studio.state.saving
                                onTextChanged:if(activeFocus&&text!==studio.draft.lyrics)studio.setDraftLyrics(text)
                                background:Rectangle{color:"#06101d";radius:6;border.color:root.line}
                            }
                        }
                    }
                }
                ColumnLayout{Layout.preferredWidth:225;Layout.fillHeight:true;spacing:9
                    Rectangle{Layout.fillWidth:true;Layout.preferredHeight:193;radius:10;color:"#050b16";border.color:root.line;clip:true
                        Image{anchors.fill:parent;anchors.margins:8;source:studio.draft.art||"";fillMode:Image.PreserveAspectFit;asynchronous:true}
                        Caption{anchors.centerIn:parent;visible:!studio.draft.art;text:"No cover selected"}
                    }
                    Caption{Layout.fillWidth:true;wrapMode:Text.WordWrap;text:studio.draft.artNote}
                    Choice{id:recordArtSize;Layout.fillWidth:true;model:["512","1024","Original"]}
                    Action{Layout.fillWidth:true;text:"Choose cover artwork";enabled:!studio.state.saving;onClicked:studio.pickCaptureArt(recordArtSize.currentText)}
                    Action{Layout.fillWidth:true;text:"Clear cover";enabled:!!studio.draft.art&&!studio.state.saving;onClicked:studio.clearCaptureArt()}
                    Item{Layout.fillHeight:true}
                }
            }
            Caption{Layout.fillWidth:true;wrapMode:Text.WordWrap;text:root.pending?"The audio is staged. Saving creates one finished MP3; existing files are never overwritten.":"You can change these details before, during or after recording. Nothing is published until you save."}
            Label{Layout.fillWidth:true;color:root.muted;wrapMode:Text.WordWrap;text:studio.state.status;visible:root.pending}
            RowLayout{Layout.fillWidth:true
                Action{text:root.pending?"Review / trim audio":"Done";onClicked:{details.close();if(root.pending)root.page=1}}
                Item{Layout.fillWidth:true}
                Action{text:"Save MP3";visible:root.pending;filled:true;accent:root.mint;enabled:root.pending&&!studio.state.saving&&studio.draft.filename.trim().length>0;onClicked:{if(studio.saveRecording(root.trimLow,root.trimHigh)){details.close();root.page=0}}}
            }
        }
    }

    component Action: Button {
        id: button
        property color accent: root.cyan
        property bool filled: false
        implicitHeight: 44
        implicitWidth: Math.max(100, label.implicitWidth+30)
        font.pixelSize: 15; font.weight: Font.DemiBold
        contentItem: Text {
            id: label; text: button.text; color: !button.enabled ? "#627187" : button.filled ? "#07121b" : button.accent
            horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
            font: button.font; elide: Text.ElideRight
        }
        background: Rectangle {
            radius: 9
            color: !button.enabled ? "#122134" : button.filled ? (button.down ? Qt.darker(button.accent,1.15) : button.accent) : button.hovered ? "#18344b" : "#102237"
            border.color: button.enabled ? (button.activeFocus ? root.mint : button.filled ? button.accent : "#254765") : "#263342"
        }
    }
    component Caption: Label { color: root.muted; font.pixelSize: 14; font.weight: Font.Medium }
    component Heading: Label { color: root.ink; font.pixelSize: 21; font.weight: Font.DemiBold }
    component Field: TextField {
        font.pixelSize: 16; color: root.ink; placeholderTextColor: "#687f99"
        selectByMouse: true; implicitHeight: 45; leftPadding: 12; rightPadding: 12
        background: Rectangle { radius: 8; color: "#06101d"; border.color: parent.activeFocus ? root.cyan : root.line }
    }
    component Choice: ComboBox {
        id: combo
        implicitHeight: 43; font.pixelSize: 15
        palette.text: root.ink; palette.buttonText:root.ink; palette.base:"#102237"; palette.highlight:"#126078"; palette.highlightedText:root.ink
        contentItem: Text { text: combo.displayText; color: combo.enabled?root.ink:root.muted; font:combo.font; leftPadding:12; rightPadding:27; verticalAlignment:Text.AlignVCenter; elide:Text.ElideRight }
        indicator: Text { x: combo.width-27; anchors.verticalCenter:parent.verticalCenter; text:"⌄"; color:root.cyan; font.pixelSize:20 }
        background: Rectangle {color:"#06101d"; radius:8; border.color:combo.activeFocus?root.cyan:root.line}
        delegate: ItemDelegate {width:combo.width; text: combo.textRole ? modelData[combo.textRole] : modelData; font.pixelSize:15; palette.text:root.ink; highlighted:combo.highlightedIndex===index; background:Rectangle{color:parent.highlighted?"#126078":"#102237"} }
        popup.background: Rectangle{color:"#102237"; border.color:root.line;radius:7}
    }
    component Check: CheckBox {
        id: check
        font.pixelSize: 15; spacing: 10; implicitHeight:34
        contentItem: Text { text:check.text; font:check.font; color:check.enabled?root.ink:root.muted; leftPadding:check.indicator.width+check.spacing; verticalAlignment:Text.AlignVCenter }
        indicator: Rectangle { width:21;height:21;radius:5; x:0;anchors.verticalCenter:parent.verticalCenter;color:check.checked?root.mint:"#06101d";border.color:check.checked?root.mint:root.line
            Text {anchors.centerIn:parent;text:check.checked?"✓":""; color:"#07101e";font.bold:true;font.pixelSize:17}
        }
    }
    component Surface: Rectangle { color:root.panel; radius:14; border.color:root.line; border.width:1 }
    component Meter: RowLayout {
        id: meterRow
        property string channel: "L"
        property real level: 0
        property real hold: 0
        property string db: "—"
        spacing:10
        Label {text:meterRow.channel;color:root.muted;font.pixelSize:14;font.bold:true;Layout.preferredWidth:15}
        Canvas {
            id: meterCanvas
            Layout.fillWidth:true;Layout.preferredHeight:root.compact?11:17
            function zone(v){return v>=58/60?"#ff304e":v>=54/60?"#b24cff":v>=48/60?"#2674ff":"#00eaff"}
            Connections{target:meterRow;function onLevelChanged(){meterCanvas.requestPaint()}function onHoldChanged(){meterCanvas.requestPaint()}}
            onWidthChanged:requestPaint()
            onHeightChanged:requestPaint()
            onPaint:{
                var c=getContext("2d");c.reset();var n=48;var step=width/n
                for(var j=0;j<n;j++){
                    var v=(j+.5)/n;c.fillStyle=v<=meterRow.level?zone(v):"#192638";c.globalAlpha=1
                    c.fillRect(j*step,2,Math.max(1,step-1.4),height-4)
                }
                c.globalAlpha=1
                if(meterRow.hold>0){c.fillStyle=zone(meterRow.hold);c.fillRect(Math.max(0,Math.min(width-2,meterRow.hold*width-1)),0,2,height)}
            }
        }
        Label{text:meterRow.db;color:root.muted;font.pixelSize:12;Layout.preferredWidth:84;horizontalAlignment:Text.AlignRight}
    }
    component Wave: Canvas {
        id: wave
        property var values: []
        property bool stereo: false
        property real lower: 0
        property real upper: 1
        property real playhead: -1
        onValuesChanged:requestPaint()
        onLowerChanged:requestPaint()
        onUpperChanged:requestPaint()
        onPlayheadChanged:requestPaint()
        onWidthChanged:requestPaint()
        onHeightChanged:requestPaint()
        onPaint: {
            var ctx=getContext("2d");ctx.reset()
            var w=width,h=height;ctx.fillStyle="#070f1c";ctx.fillRect(0,0,w,h)
            ctx.strokeStyle="#122235";ctx.lineWidth=1
            for(var i=1;i<8;i++){var x=w*i/8;ctx.beginPath();ctx.moveTo(x,0);ctx.lineTo(x,h);ctx.stroke()}
            var mid=stereo?h/4:h/2
            for(var c=0;c<(stereo?2:1);c++){
                var center=mid+c*h/2;ctx.strokeStyle="#254765";ctx.beginPath();ctx.moveTo(0,center);ctx.lineTo(w,center);ctx.stroke()
                var grad=ctx.createLinearGradient(0,0,w,0);grad.addColorStop(0,"#b24cff");grad.addColorStop(.48,"#2674ff");grad.addColorStop(1,"#00eaff");ctx.strokeStyle=grad
                var n=stereo?360:Math.max(values.length,1), step=w/n
                ctx.lineWidth=Math.max(1,step*.63);ctx.lineCap="round"
                for(var j=0;j<values.length;j++){
                    var val=stereo?values[j][c]:values[j]
                    var amp=Math.min(1,Math.max(0,val));var extent=Math.max(.5,amp*(stereo?h*.21:h*.44))
                    var xx=(stereo?n-values.length+j:j)*step+step/2
                    ctx.beginPath();ctx.moveTo(xx,center-extent);ctx.lineTo(xx,center+extent);ctx.stroke()
                }
            }
            if(!stereo){
                ctx.fillStyle="rgba(4,8,15,0.72)";ctx.fillRect(0,0,w*lower,h);ctx.fillRect(w*upper,0,w*(1-upper),h)
                ctx.strokeStyle="#51e9f8";ctx.lineWidth=2
                for(var boundary of [lower,upper]){ctx.beginPath();ctx.moveTo(boundary*w,0);ctx.lineTo(boundary*w,h);ctx.stroke()}
                if(playhead>=0){ctx.strokeStyle="#eaf4ff";ctx.beginPath();ctx.moveTo(playhead*w,0);ctx.lineTo(playhead*w,h);ctx.stroke()}
            }
        }
    }
    ColumnLayout {
        anchors.fill:parent; anchors.margins:compact?12:20; anchors.topMargin:compact?8:8; spacing:compact?9:14
        RowLayout {
            objectName:"auroraTitleBar"
            Layout.fillWidth:true; Layout.minimumHeight:compact?35:42; Layout.preferredHeight:compact?35:42; Layout.maximumHeight:compact?35:42; spacing:12
            Rectangle {
                width:36;height:36;radius:11;color:"#102237";border.color:"#254765"
                Canvas {anchors.fill:parent;anchors.margins:7;onPaint:{var c=getContext("2d");c.clearRect(0,0,width,height);c.strokeStyle="#51e9f8";c.lineWidth=2.4;c.lineCap="round";c.beginPath();c.moveTo(1,height*.75);c.lineTo(width*.3,height*.25);c.lineTo(width*.48,height*.64);c.lineTo(width*.7,height*.12);c.lineTo(width-1,height*.75);c.stroke()}}
            }
            ColumnLayout {spacing:0
                Label{text:compact?"Nova · Aurora":"Nova Music Studio";color:root.ink;font.pixelSize:compact?19:24;font.weight:Font.DemiBold}
                Label{visible:!compact;text:"AURORA EDITION · 1.2.2";color:root.mint;font.pixelSize:11;font.letterSpacing:2}
            }
            Item { Layout.fillWidth:true;Layout.fillHeight:true
                DragHandler { target:null; onActiveChanged: if(active)root.startSystemMove() }
                TapHandler { onDoubleTapped: if(!compact){if(root.visibility===Window.Maximized)root.showNormal();else root.showMaximized()} }
            }
            Rectangle {width:10;height:10;radius:5;color:studio.state.recording?"#ff758e":studio.state.saving? "#f4bb77":root.mint}
            Label{text:studio.state.recording?"RECORDING":studio.state.saving?"SAVING":root.pending?"UNSAVED":"READY";color:studio.state.recording?"#ff99a9":root.mint;font.pixelSize:12;font.bold:true}
            Action {text:compact?"Expand":"Compact";implicitWidth:compact?82:105;implicitHeight:34;onClicked:root.changeMode()}
            Action {objectName:"auroraMinimize";text:"–";implicitWidth:35;implicitHeight:34;onClicked:root.showMinimized()}
            Action {objectName:"auroraMaximize";visible:!compact;text:"□";implicitWidth:35;implicitHeight:34;onClicked:root.visibility===Window.Maximized?root.showNormal():root.showMaximized()}
            Action {objectName:"auroraClose";text:"×";accent:"#ff9aa8";implicitWidth:35;implicitHeight:34;onClicked:root.close()}
        }
        RowLayout {
            visible:!compact; Layout.fillWidth:true; Layout.minimumHeight:44; Layout.preferredHeight:44; Layout.maximumHeight:44; spacing:8
            Repeater { model:["Capture","Edit","Artwork","Collection"]
                delegate: Action {required property int index;required property string modelData;text:modelData;filled:root.page===index;accent:root.page===index?root.mint:root.muted;implicitWidth:115;onClicked:root.page=index}
            }
            Item {Layout.fillWidth:true}
            Action {text:"Open MP3";enabled:!root.busy&&!root.pending;onClicked:{studio.openFiles();if(studio.track.path)root.page=1}}
        }
        // Main workspace; kept instantiated in compact mode so controls retain their values.
        StackLayout {
            visible:!compact; Layout.fillWidth:true; Layout.fillHeight:true; currentIndex:root.page
            RowLayout {
                spacing:16
                Surface {
                    Layout.fillWidth:true; Layout.fillHeight:true
                    ColumnLayout {
                        anchors.fill:parent; anchors.margins:24; spacing:14
                        RowLayout {Layout.fillWidth:true;Heading{text:"Live capture"} Item{Layout.fillWidth:true} Caption{text:"MP3  /  44.1 kHz  /  Stereo"}}
                        Label {Layout.fillWidth:true;text:studio.state.clock;color:root.ink;font.pixelSize:60;font.weight:Font.Light;horizontalAlignment:Text.AlignHCenter}
                        Rectangle {Layout.fillWidth:true;Layout.fillHeight:true;Layout.minimumHeight:160;radius:10;color:"#070f1c";clip:true
                            Wave {anchors.fill:parent;anchors.margins:8;stereo:true;values:studio.visual.history}
                            Label {anchors.centerIn:parent;visible:studio.visual.history.length===0;text:"Audio waveform appears when recording";color:root.muted;font.pixelSize:16}
                            Caption {anchors.left:parent.left;anchors.leftMargin:12;anchors.top:parent.top;anchors.topMargin:8;text:"L"}
                            Caption {anchors.left:parent.left;anchors.leftMargin:12;y:parent.height/2+8;text:"R"}
                        }
                        Meter{Layout.fillWidth:true;channel:"L";level:studio.visual.left;hold:studio.visual.leftHold;db:studio.visual.leftDb}
                        Meter{Layout.fillWidth:true;channel:"R";level:studio.visual.right;hold:studio.visual.rightHold;db:studio.visual.rightDb}
                        RowLayout {Layout.fillWidth:true;spacing:12
                            Action {Layout.fillWidth:true;implicitHeight:54;text:"●   Record";filled:true;accent:"#ff8298";enabled:!root.busy&&!root.pending&&source.count>0;onClicked:root.startRecording()}
                            Action {Layout.fillWidth:true;implicitHeight:54;text:root.pending?"Save recording":"■   Stop & review";filled:studio.state.recording||root.pending;accent:root.mint;enabled:studio.state.recording||root.pending&&!root.busy;onClicked:root.pending?root.showDetails():root.stopCapture()}
                        }
                        RowLayout{Layout.fillWidth:true
                            Action{text:"Open last recording";enabled:studio.state.lastFile!==""&&!root.busy&&!root.pending;onClicked:{studio.openLast();root.page=1}}
                            Item{Layout.fillWidth:true}
                            Action{text:"Output folder";onClicked:studio.openFolder(folderField.text)}
                        }
                    }
                }
                Surface {
                    Layout.preferredWidth:400; Layout.fillHeight:true
                    ScrollView {
                        id:captureScroll;anchors.fill:parent;anchors.margins:18;clip:true;contentWidth:availableWidth
                        ScrollBar.vertical.policy: ScrollBar.AsNeeded
                        ColumnLayout {
                            width:captureScroll.availableWidth;spacing:7
                            Heading{text:"Capture settings"}
                            Caption{text:"Playback source"}
                            RowLayout{Layout.fillWidth:true
                                Choice{id:source;objectName:"captureSource";Layout.fillWidth:true;model:studio.sources;textRole:"label";valueRole:"key"
                                    currentIndex: {
                                        var rows=studio.sources
                                        var key=studio.selectedSource
                                        for (var i=0;i<rows.length;i++) {
                                            if(rows[i].key===key) return i
                                        }
                                        return -1
                                    }
                                    onActivated: studio.selectSource(currentValue)
                                    enabled:!root.busy&&!root.pending}
                                Action{text:"↻";implicitWidth:42;enabled:!root.busy&&!root.pending;onClicked:studio.refresh()}
                            }
                            Caption{Layout.fillWidth:true;text:"Choose a browser to follow playback automatically, or a currently playing application. Other tabs in the selected browser may be recorded.";wrapMode:Text.WordWrap}
                            Check{id:listen;text:"Listen through my speakers";checked:true;enabled:!root.busy&&!root.pending}
                            Rectangle{Layout.fillWidth:true;height:1;color:root.line}
                            RowLayout{Layout.fillWidth:true;spacing:8
                                ColumnLayout{Layout.fillWidth:true;Layout.preferredWidth:210;spacing:4
                                    Caption{text:"Filename (.mp3)"}
                                    Field{id:titleField;objectName:"captureTitle";Layout.fillWidth:true;placeholderText:"Untitled recording";text:studio.draft.filename;onTextEdited:studio.setFilename(text);enabled:!studio.state.saving}
                                }
                                ColumnLayout{Layout.fillWidth:true;Layout.preferredWidth:130;spacing:4
                                    Caption{text:"Artist"}
                                    Field{id:artistField;Layout.fillWidth:true;placeholderText:"Optional";text:studio.draft.tags.Artist||"";onTextEdited:studio.setDraftTag("Artist",text);enabled:!studio.state.saving}
                                }
                            }
                            RowLayout{Layout.fillWidth:true;spacing:8
                                ColumnLayout{Layout.preferredWidth:90;spacing:4
                                    Caption{text:"kbps"}
                                    Choice{id:quality;Layout.fillWidth:true;model:["320","256","192","128"];enabled:!root.busy}
                                }
                                ColumnLayout{Layout.fillWidth:true;spacing:4
                                    Caption{text:"Save recordings to"}
                                    RowLayout{Layout.fillWidth:true
                                        Field{id:folderField;objectName:"captureFolder";Layout.fillWidth:true;text:studio.state.folder;enabled:!studio.state.saving;onEditingFinished:{studio.setOutputFolder(text);text=Qt.binding(function(){return studio.state.folder})}}
                                        Action{objectName:"captureFolderBrowse";text:"Browse";implicitWidth:78;enabled:!studio.state.saving;onClicked:studio.chooseFolder()}
                                    }
                                }
                            }
                            Action{Layout.fillWidth:true;text:root.pending?"Review filename, tags & cover":"Recording details & artwork";accent:root.mint;enabled:!studio.state.saving;onClicked:root.showDetails()}
                            Rectangle{Layout.fillWidth:true;height:1;color:root.line}
                            Heading{text:"Automatic edge trim";font.pixelSize:17}
                            RowLayout{Layout.fillWidth:true
                                Check{id:trimStart;text:"Beginning";checked:true;enabled:!root.busy&&!root.pending;Layout.fillWidth:true}
                                Choice{id:startPad;model:["0","0.25","0.5","1","2"];currentIndex:2;Layout.preferredWidth:84;enabled:trimStart.checked&&!root.busy}
                                Caption{text:"s kept"}
                            }
                            RowLayout{Layout.fillWidth:true
                                Check{id:trimEnd;text:"Ending";checked:true;enabled:!root.busy&&!root.pending;Layout.fillWidth:true}
                                Choice{id:endPad;model:["0","0.25","0.5","1","2"];currentIndex:3;Layout.preferredWidth:84;enabled:trimEnd.checked&&!root.busy}
                                Caption{text:"s kept"}
                            }
                            Caption{Layout.fillWidth:true;wrapMode:Text.WordWrap;text:"Internal pauses are preserved. No re-encoding."}
                        }
                    }
                }
            }
            // Edit
            ColumnLayout {
                spacing:14
                Surface {
                    Layout.fillWidth:true;Layout.preferredHeight:245
                    ColumnLayout {
                        anchors.fill:parent;anchors.margins:20;spacing:11
                        RowLayout{Layout.fillWidth:true
                            Heading{Layout.fillWidth:true;elide:Text.ElideRight;text:studio.track.name||"Audio preview"}
                            Caption{text:studio.track.duration?studio.track.duration.toFixed(1)+" s":""}
                            Action{text:studio.playing?"Pause":"Play";enabled:!!studio.track.path&&!root.busy;onClicked:studio.togglePlay()}
                        }
                        Rectangle{Layout.fillWidth:true;Layout.fillHeight:true;color:"#070f1c";radius:9;clip:true
                            Wave{id:editWave;anchors.fill:parent;values:studio.track.wave;lower:root.trimLow;upper:root.trimHigh;playhead:studio.track.duration?studio.position/studio.track.duration:-1}
                            TapHandler{onTapped:function(eventPoint){if(studio.track.duration)studio.seek(eventPoint.position.x/parent.width*studio.track.duration)}}
                            Caption{anchors.centerIn:parent;visible:!studio.track.path;text:"Open an MP3 to preview its waveform"}
                        }
                        RangeSlider{id:range;objectName:"trimRange";Layout.fillWidth:true;from:0;to:1;first.value:root.trimLow;second.value:root.trimHigh;enabled:!!studio.track.path
                            first.onMoved:root.trimLow=first.value
                            second.onMoved:root.trimHigh=second.value
                            palette.highlight:root.mint;palette.mid:root.line
                        }
                        RowLayout{Layout.fillWidth:true
                            Caption{text:"From "+(root.trimLow*studio.track.duration).toFixed(2)+" s"}
                            Item{Layout.fillWidth:true}
                            Caption{text:"To "+(root.trimHigh*studio.track.duration).toFixed(2)+" s"}
                            Action{text:"Reset trim";enabled:!!studio.track.path;implicitHeight:30;onClicked:{root.trimLow=0;root.trimHigh=1;range.first.value=0;range.second.value=1}}
                        }
                    }
                }
                Surface {
                    Layout.fillWidth:true;Layout.fillHeight:true
                    ColumnLayout {
                        anchors.fill:parent;anchors.margins:20;spacing:10
                        RowLayout{Layout.fillWidth:true
                            Heading{text:"Metadata"}
                            Item{Layout.fillWidth:true}
                            Caption{text:root.pending?"Unsaved recording — all details will be saved together.":"Edits are applied only to a new exported copy."}
                        }
                        ScrollView {Layout.fillWidth:true;Layout.fillHeight:true;clip:true;contentWidth:availableWidth
                            GridLayout{width:Math.max(500,root.width-82);columns:3;columnSpacing:18;rowSpacing:8
                                Repeater{model:root.fields
                                    delegate:ColumnLayout{required property string modelData;Layout.fillWidth:true;spacing:3
                                        Caption{text:modelData}
                                        Field{Layout.fillWidth:true;enabled:!!studio.track.path&&!root.busy;text:(root.pending?studio.draft.tags[modelData]:root.edits[modelData])||"";onTextEdited:{if(root.pending)studio.setDraftTag(modelData,text);else root.edits[modelData]=text}}
                                    }
                                }
                            }
                        }
                        RowLayout{Layout.fillWidth:true
                            Caption{text:"Trim range, tags and staged artwork are exported together."}
                            Item{Layout.fillWidth:true}
                            Action{text:root.pending?"Save recording":"Export new MP3";filled:true;accent:root.mint;enabled:!!studio.track.path&&!root.busy;onClicked:{if(root.pending)root.showDetails();else studio.export(root.edits,root.trimLow,root.trimHigh)}}
                        }
                    }
                }
            }
            // Artwork
            RowLayout{
                spacing:16
                Surface{Layout.fillWidth:true;Layout.fillHeight:true
                    ColumnLayout{anchors.fill:parent;anchors.margins:24;spacing:12
                        Heading{text:"Cover artwork"}
                        Rectangle{Layout.alignment:Qt.AlignHCenter;Layout.fillHeight:true;Layout.preferredWidth:Math.min(parent.width, height);Layout.maximumWidth:510;color:"#070f1c";radius:14;border.color:root.line;clip:true
                            Image{anchors.fill:parent;anchors.margins:10;source:root.artworkSource||"";fillMode:Image.PreserveAspectFit;asynchronous:true}
                            Column{anchors.centerIn:parent;spacing:12;visible:!root.artworkSource
                                Label{anchors.horizontalCenter:parent.horizontalCenter;text:"♫";font.pixelSize:76;color:"#31485d"}
                                Caption{text:"No cover artwork"}
                            }
                        }
                        Caption{Layout.alignment:Qt.AlignHCenter;text:(root.pending?studio.draft.artNote:studio.track.artNote)||"Open a song to manage its cover"}
                    }
                }
                Surface{Layout.preferredWidth:350;Layout.fillHeight:true
                    ColumnLayout{anchors.fill:parent;anchors.margins:24;spacing:15
                        Heading{text:"Artwork tools"}
                        Caption{Layout.fillWidth:true;text:studio.track.name||"No song selected";wrapMode:Text.WrapAnywhere}
                        Caption{text:"Output size"}
                        Choice{id:artSize;Layout.fillWidth:true;model:["512","1024","Original"]}
                        Action{Layout.fillWidth:true;text:"Choose / replace artwork";enabled:!!studio.track.path&&!root.busy;onClicked:studio.pickArt(artSize.currentText)}
                        Action{Layout.fillWidth:true;text:"Remove artwork";enabled:!!studio.track.path&&!root.busy;onClicked:studio.removeArt()}
                        Action{Layout.fillWidth:true;text:"Extract embedded artwork";enabled:!!studio.track.path&&!root.busy&&!root.pending;onClicked:studio.extractArt()}
                        Item{Layout.fillHeight:true}
                        Caption{Layout.fillWidth:true;wrapMode:Text.WordWrap;text:"Artwork changes are staged until you export. Existing MP3 files are never overwritten."}
                        Action{Layout.fillWidth:true;text:root.pending?"Save recording":"Export new MP3";filled:true;accent:root.mint;enabled:!!studio.track.path&&!root.busy;onClicked:{if(root.pending)root.showDetails();else studio.export(root.edits,root.trimLow,root.trimHigh)}}
                    }
                }
            }
            // Collection
            Surface{
                ColumnLayout{anchors.fill:parent;anchors.margins:22;spacing:14
                    RowLayout{Layout.fillWidth:true
                        Heading{text:"Collection"}
                        Item{Layout.fillWidth:true}
                        Action{text:"Open folder";enabled:!root.busy&&!root.pending;onClicked:studio.openCollection()}
                        Action{text:"Open MP3s";enabled:!root.busy&&!root.pending;onClicked:studio.openFiles()}
                    }
                    Field{id:search;Layout.fillWidth:true;placeholderText:"Filter loaded MP3 files"}
                    ListView{id:collection;Layout.fillWidth:true;Layout.fillHeight:true;clip:true;spacing:5
                        model:studio.track.files.filter(function(f){return f.name.toLowerCase().indexOf(search.text.toLowerCase())>=0})
                        delegate:Rectangle{required property var modelData;width:collection.width;height:58;radius:8;color:studio.track.path===modelData.path?"#126078":"#0a1526"
                            RowLayout{anchors.fill:parent;anchors.margins:10
                                Label{text:"♫";color:root.mint;font.pixelSize:23}
                                ColumnLayout{Layout.fillWidth:true;spacing:3
                                    Label{Layout.fillWidth:true;text:modelData.name;color:root.ink;font.pixelSize:16;elide:Text.ElideRight}
                                    Caption{Layout.fillWidth:true;text:modelData.path;elide:Text.ElideMiddle;font.pixelSize:12}
                                }
                                Action{text:"Edit";enabled:!root.busy&&!root.pending;implicitHeight:36;onClicked:{studio.load(modelData.path);root.page=1}}
                            }
                        }
                        Caption{anchors.centerIn:parent;visible:collection.count===0;text:"Choose a folder or MP3 files to browse."}
                        ScrollBar.vertical:ScrollBar{}
                    }
                    Caption{text:collection.count+" files shown · browsing is read-only"}
                }
            }
        }
        // Compact recording deck
        Surface {
            visible:compact; Layout.fillWidth:true;Layout.fillHeight:true
            ColumnLayout{anchors.fill:parent;anchors.margins:12;spacing:7
                RowLayout{Layout.fillWidth:true
                    Label{text:studio.state.clock;color:root.ink;font.pixelSize:32;font.weight:Font.Light}
                    Item{Layout.fillWidth:true}
                    Caption{Layout.maximumWidth:230;elide:Text.ElideRight;text:titleField.text||"Untitled recording"}
                }
                Wave{Layout.fillWidth:true;Layout.fillHeight:true;Layout.minimumHeight:48;stereo:true;values:studio.visual.history}
                Meter{Layout.fillWidth:true;channel:"L";level:studio.visual.left;hold:studio.visual.leftHold;db:studio.visual.leftDb}
                Meter{Layout.fillWidth:true;channel:"R";level:studio.visual.right;hold:studio.visual.rightHold;db:studio.visual.rightDb}
                RowLayout{Layout.fillWidth:true
                    Action{Layout.fillWidth:true;text:"● Record";filled:true;accent:"#ff8298";enabled:!root.busy&&!root.pending&&source.count>0;onClicked:root.startRecording()}
                    Action{Layout.fillWidth:true;text:root.pending?"Save recording":"■ Stop & review";accent:root.mint;filled:studio.state.recording||root.pending;enabled:studio.state.recording||root.pending&&!root.busy;onClicked:root.pending?root.showDetails():root.stopCapture()}
                }
            }
        }
        Rectangle {Layout.fillWidth:true;height:1;color:root.line}
        Label{Layout.fillWidth:true;color:root.muted;font.pixelSize:compact?12:14;elide:Text.ElideMiddle;text:studio.state.status; ToolTip.visible: statusHover.hovered; ToolTip.text: text; HoverHandler{id:statusHover}}
    }
    MouseArea { anchors.right:parent.right;anchors.bottom:parent.bottom;width:13;height:13;cursorShape:Qt.SizeFDiagCursor;onPressed:root.startSystemResize(Qt.RightEdge|Qt.BottomEdge) }
}
