/* Pine OS installer: last page ("finishedq" module).
 * One clear message and one button that restarts the computer, centered on the page.
 * The content glides in when the page opens (unless animations are turned off).
 * Uses only QtQuick (the live system has no QtQuick.Controls).
 * Hungarian or English, like the slideshow (show.qml). */
import QtQuick

Item {
    id: finished
    width: parent ? parent.width : 800
    height: parent ? parent.height : 600

    readonly property string lang: (Qt.uiLanguage && Qt.uiLanguage.length > 0) ? Qt.uiLanguage : Qt.locale().name
    readonly property bool hu: lang.indexOf("hu") === 0
    readonly property var t: hu ? {
        title: "Kész!",
        body: "A Pine OS települt a számítógépre.",
        hint: "Vedd ki az USB-t, majd kattints az Újraindítás gombra.",
        button: "Újraindítás"
    } : {
        title: "All done!",
        body: "Pine OS is now installed on this computer.",
        hint: "Remove the USB stick, then click Restart.",
        button: "Restart"
    }
    property bool animate: true
    property bool shown: false

    Rectangle { anchors.fill: parent; color: "#0b1215" }

    Column {
        id: content
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.verticalCenter: parent.verticalCenter
        anchors.verticalCenterOffset: finished.shown ? 0 : 30
        opacity: finished.shown ? 1 : 0
        spacing: 18
        Behavior on opacity { NumberAnimation { duration: finished.animate ? 700 : 0; easing.type: Easing.OutCubic } }
        Behavior on anchors.verticalCenterOffset { NumberAnimation { duration: finished.animate ? 800 : 0; easing.type: Easing.OutCubic } }

        Image {
            source: "logo.png"
            width: 120; height: 120
            fillMode: Image.PreserveAspectFit
            smooth: true; mipmap: true
            anchors.horizontalCenter: parent.horizontalCenter
            scale: finished.shown ? 1.0 : 0.8
            Behavior on scale { NumberAnimation { duration: finished.animate ? 900 : 0; easing.type: Easing.OutBack } }
        }
        Text {
            text: finished.t.title
            color: "#F2F4F3"
            font.family: "Inter"; font.pixelSize: 40; font.weight: Font.Bold
            anchors.horizontalCenter: parent.horizontalCenter
        }
        Text {
            text: finished.t.body
            color: "#F2F4F3"
            font.family: "Inter"; font.pixelSize: 20
            anchors.horizontalCenter: parent.horizontalCenter
        }
        Text {
            text: finished.t.hint
            color: "#8A9A93"
            font.family: "Inter"; font.pixelSize: 16
            anchors.horizontalCenter: parent.horizontalCenter
        }
        Item { width: 1; height: 12 }
        Rectangle {
            id: restart
            width: Math.max(220, label.implicitWidth + 64); height: 52
            radius: 10
            color: mouse.pressed ? "#2a9d63" : (mouse.containsMouse ? "#4cdd96" : "#3DD68C")
            anchors.horizontalCenter: parent.horizontalCenter
            scale: mouse.pressed ? 0.97 : 1.0
            Behavior on color { ColorAnimation { duration: finished.animate ? 150 : 0 } }
            Behavior on scale { NumberAnimation { duration: finished.animate ? 100 : 0 } }
            Text {
                id: label
                anchors.centerIn: parent
                text: finished.t.button
                color: "#06090C"
                font.family: "Inter"; font.pixelSize: 18; font.weight: Font.DemiBold
            }
            MouseArea {
                id: mouse
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: config.doRestart(true)
            }
        }
    }

    function readAnimationSetting() {
        var req = new XMLHttpRequest();
        req.onreadystatechange = function() {
            if (req.readyState === XMLHttpRequest.DONE && req.responseText.trim() === "0")
                finished.animate = false;
        };
        req.open("GET", "file:///run/pine-animations");
        req.send();
    }

    Component.onCompleted: { readAnimationSetting(); if (visible) shown = true; }
    onVisibleChanged: if (visible) shown = true

    function onActivate() { shown = true; }
    function onLeave() { }
}
