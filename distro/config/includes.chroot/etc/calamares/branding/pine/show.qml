/* Pine OS installer slideshow (shown while Pine OS is copied to the disk).
 * Hungarian slides (hu/slideN.png) when the installer runs in Hungarian,
 * English slides (slideN.png) otherwise. Pictures are made from
 * branding/installer-art.html (?slide=N, &lang=hu). */
import QtQuick 2.0;
import calamares.slideshow 1.0;

Presentation
{
    id: presentation

    readonly property string lang: (Qt.uiLanguage && Qt.uiLanguage.length > 0) ? Qt.uiLanguage : Qt.locale().name
    readonly property string dir: lang.indexOf("hu") === 0 ? "hu/" : ""

    Timer {
        interval: 12000
        running: presentation.activatedInCalamares
        repeat: true
        onTriggered: presentation.goToNextSlide()
    }

    Slide { Image { anchors.fill: parent; fillMode: Image.PreserveAspectFit; smooth: true; source: presentation.dir + "slide1.png" } }
    Slide { Image { anchors.fill: parent; fillMode: Image.PreserveAspectFit; smooth: true; source: presentation.dir + "slide2.png" } }
    Slide { Image { anchors.fill: parent; fillMode: Image.PreserveAspectFit; smooth: true; source: presentation.dir + "slide3.png" } }
    Slide { Image { anchors.fill: parent; fillMode: Image.PreserveAspectFit; smooth: true; source: presentation.dir + "slide4.png" } }

    function onActivate() { presentation.currentSlide = 0; }
    function onLeave() { }
}
