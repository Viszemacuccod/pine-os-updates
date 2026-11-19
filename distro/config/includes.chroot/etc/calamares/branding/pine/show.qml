/* Pine OS installer slideshow (shown while Pine OS is copied to the disk).
 * Hungarian slides (hu/slideN.png) when the installer runs in Hungarian, English
 * slides (slideN.png) otherwise. Pictures are made from branding/installer-art.html.
 * Slides cross-fade with a slight zoom (each picture has its own position dots).
 * Animations follow Settings > Personalization > Animation effects
 * (pine-install writes the choice to /run/pine-animations: 1 or 0). */
import QtQuick

Item {
    id: show
    anchors.fill: parent

    readonly property string lang: (Qt.uiLanguage && Qt.uiLanguage.length > 0) ? Qt.uiLanguage : Qt.locale().name
    readonly property string dir: lang.indexOf("hu") === 0 ? "hu/" : ""
    readonly property int count: 4
    property int current: 0
    property bool animate: true

    Rectangle { anchors.fill: parent; color: "#0b1215" }

    Repeater {
        model: show.count
        Image {
            required property int index
            anchors.centerIn: parent
            width: Math.min(parent.width - 48, (parent.height - 48) * 16 / 9)
            height: width * 9 / 16
            fillMode: Image.PreserveAspectFit
            smooth: true
            mipmap: true
            source: show.dir + "slide" + (index + 1) + ".png"
            opacity: index === show.current ? 1 : 0
            scale: index === show.current ? 1.0 : 1.04
            Behavior on opacity { NumberAnimation { duration: show.animate ? 900 : 0; easing.type: Easing.InOutQuad } }
            Behavior on scale { NumberAnimation { duration: show.animate ? 1400 : 0; easing.type: Easing.OutCubic } }
        }
    }

    Timer {
        id: timer
        interval: 9000
        repeat: true
        onTriggered: show.current = (show.current + 1) % show.count
    }

    function readAnimationSetting() {
        var req = new XMLHttpRequest();
        req.onreadystatechange = function() {
            if (req.readyState === XMLHttpRequest.DONE && req.responseText.trim() === "0")
                show.animate = false;
        };
        req.open("GET", "file:///run/pine-animations");
        req.send();
    }

    Component.onCompleted: readAnimationSetting()

    // Calamares (slideshow API 2) calls these when copying starts and ends
    function onActivate() { show.current = 0; timer.start(); }
    function onLeave() { timer.stop(); }
}
