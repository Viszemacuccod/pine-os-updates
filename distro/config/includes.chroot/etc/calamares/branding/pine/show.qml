/* Pine OS installer slideshow (shown while Pine OS is copied to the disk).
 * Hungarian slides (hu/slideN.png) when the installer runs in Hungarian, English
 * slides (slideN.png) otherwise. Pictures are made from branding/installer-art.html
 * (without position dots: they are drawn here, so they can be clicked).
 *
 * Slides slide in from the right every 9 seconds; the active dot fills up until the next one.
 * Turning by hand: the arrows (shown while the mouse is over the slide), the dots, the
 * Left / Right keys, or dragging sideways. After turning by hand the automatic change waits
 * 15 seconds, so there is time to read.
 * Animations follow Settings > Personalization > Animation effects
 * (pine-install writes the choice to /run/pine-animations: 1 or 0). */
import QtQuick

Item {
    id: show
    anchors.fill: parent
    focus: true

    readonly property string lang: (Qt.uiLanguage && Qt.uiLanguage.length > 0) ? Qt.uiLanguage : Qt.locale().name
    readonly property bool hu: lang.indexOf("hu") === 0
    readonly property string dir: hu ? "hu/" : ""
    readonly property int count: 4
    readonly property int interval: 9000          // automatic change
    readonly property int pauseAfterHand: 15000   // after turning by hand
    readonly property int slideTime: 700
    property int current: 0
    property bool animate: true
    property real elapsed: 0                      // ms the current slide has been shown
    property real pausedUntil: 0
    property bool sliding: false
    property real dragStart: -1
    property bool dragMoved: false

    Rectangle { anchors.fill: parent; color: "#0b1215" }

    // ---------------------------------------------------------------- slides (pictures are 2:1)
    Item {
        id: frame
        anchors.centerIn: parent
        width: Math.min(parent.width - 48, (parent.height - 48) * 2)
        height: width / 2
        clip: true
        readonly property real k: width / 1200     // picture pixels -> screen

        Repeater {
            id: slides
            model: show.count
            Image {
                required property int index
                width: frame.width
                height: frame.height
                x: index === 0 ? 0 : frame.width
                visible: index === 0
                fillMode: Image.PreserveAspectFit
                smooth: true
                mipmap: true
                source: show.dir + "slide" + (index + 1) + ".png"
            }
        }

        ParallelAnimation {
            id: slideAnim
            NumberAnimation { id: animIn; property: "x"; to: 0; duration: show.slideTime; easing.type: Easing.InOutCubic }
            NumberAnimation { id: animOut; property: "x"; duration: show.slideTime; easing.type: Easing.InOutCubic }
            onFinished: { animOut.target.visible = false; show.sliding = false }
        }

        // dragging sideways (and a click gives the slideshow the keyboard focus)
        MouseArea {
            anchors.fill: parent
            cursorShape: pressed ? Qt.ClosedHandCursor : Qt.OpenHandCursor
            hoverEnabled: true
            onPressed: (m) => { show.forceActiveFocus(); show.dragStart = m.x; show.dragMoved = false }
            onPositionChanged: (m) => {
                if (show.dragStart < 0 || show.sliding) return
                var dx = m.x - show.dragStart
                if (Math.abs(dx) > 6) show.dragMoved = true
                slides.itemAt(show.current).x = dx * 0.35
            }
            onReleased: (m) => {
                var dx = m.x - show.dragStart
                show.dragStart = -1
                if (!show.sliding) slides.itemAt(show.current).x = 0
                if (show.dragMoved && Math.abs(dx) > 60 * frame.k)
                    show.byHand(dx < 0 ? 1 : -1)     // drag left: the next slide comes from the right
            }
            onCanceled: { show.dragStart = -1; if (!show.sliding) slides.itemAt(show.current).x = 0 }
        }

        HoverHandler { id: hover }

        // arrows, shown while the mouse is over the slide
        Repeater {
            model: [-1, 1]
            Rectangle {
                required property int modelData
                width: 42; height: 42; radius: 21
                anchors.verticalCenter: parent.verticalCenter
                x: modelData < 0 ? 14 : frame.width - width - 14
                color: arrowMouse.containsMouse ? "#403ccf7d" : "#8c06090c"
                border.color: "#1fffffff"
                opacity: hover.hovered || show.activeFocus ? 1 : 0
                Behavior on opacity { NumberAnimation { duration: 200 } }
                Canvas {
                    anchors.centerIn: parent
                    width: 18; height: 18
                    property int side: parent.modelData
                    onPaint: {
                        var c = getContext("2d")
                        c.reset()
                        c.strokeStyle = "#f2f4f3"; c.lineWidth = 2.2; c.lineCap = "round"; c.lineJoin = "round"
                        c.beginPath()
                        if (side < 0) { c.moveTo(11.5, 3.5); c.lineTo(6, 9); c.lineTo(11.5, 14.5) }
                        else { c.moveTo(6.5, 3.5); c.lineTo(12, 9); c.lineTo(6.5, 14.5) }
                        c.stroke()
                    }
                }
                MouseArea {
                    id: arrowMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: show.byHand(parent.modelData)
                }
            }
        }

        // position dots; the active one fills up until the next change
        Row {
            x: 72 * frame.k
            y: frame.height - 44 * frame.k - 10
            spacing: 8
            Repeater {
                model: show.count
                Rectangle {
                    required property int index
                    readonly property bool on: index === show.current
                    width: on ? 36 : 10; height: 10; radius: 5
                    color: on ? "#473ccf7d" : (dotMouse.containsMouse ? "#b38a9a93" : "#668a9a93")
                    clip: true
                    Behavior on width { NumberAnimation { duration: show.animate ? 350 : 0; easing.type: Easing.InOutCubic } }
                    Rectangle {
                        visible: parent.on
                        height: parent.height; radius: 5
                        width: parent.width * Math.min(1, show.elapsed / show.interval)
                        color: "#3ccf7d"
                    }
                    MouseArea {
                        id: dotMouse
                        anchors.fill: parent
                        anchors.margins: -6
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: if (index !== show.current) show.byHand(0, index)
                    }
                }
            }
        }

        // "Paused" while the automatic change waits after turning by hand
        Rectangle {
            anchors.right: parent.right; anchors.bottom: parent.bottom
            anchors.rightMargin: 16; anchors.bottomMargin: 18
            width: pausedText.width + 18; height: pausedText.height + 6; radius: height / 2
            color: "#8c06090c"
            opacity: Date.now() < show.pausedUntil && ticker.tick >= 0 ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: 200 } }
            Text {
                id: pausedText
                anchors.centerIn: parent
                text: show.hu ? "Szünetel" : "Paused"
                color: "#8a9a93"; font.family: "Inter"; font.pixelSize: 12
            }
        }
    }

    // ---------------------------------------------------------------- turning
    // step: +1 next, -1 previous (or 0 with a target). The next slide comes in from the right.
    function goTo(to, step) {
        if (to === current || sliding) return
        var from = slides.itemAt(current), into = slides.itemAt(to)
        if (!animate) {
            from.visible = false; into.x = 0; into.visible = true
            current = to; elapsed = 0
            return
        }
        sliding = true
        into.x = step * frame.width
        into.visible = true
        animIn.target = into
        animOut.target = from
        animOut.to = -step * frame.width
        current = to; elapsed = 0
        slideAnim.start()
    }
    function next() { goTo((current + 1) % count, 1) }
    function prev() { goTo((current - 1 + count) % count, -1) }
    function byHand(step, target) {
        if (target !== undefined) goTo(target, target > current ? 1 : -1)
        else if (step > 0) next()
        else prev()
        pausedUntil = Date.now() + pauseAfterHand
    }

    Keys.onLeftPressed: byHand(-1)
    Keys.onRightPressed: byHand(1)

    Timer {
        id: ticker
        property int tick: 0
        interval: 50
        repeat: true
        onTriggered: {
            tick++                                     // re-checks the "Paused" label
            if (Date.now() < show.pausedUntil || show.dragStart >= 0 || show.sliding) return
            show.elapsed += interval
            if (show.elapsed >= show.interval) show.next()
        }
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
    function onActivate() { elapsed = 0; pausedUntil = 0; ticker.start(); show.forceActiveFocus() }
    function onLeave() { ticker.stop() }
}
