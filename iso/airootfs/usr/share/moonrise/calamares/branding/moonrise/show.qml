/* Moonrise install slideshow: full-bleed wallpaper banners with a short,
   true message each. Advances every 8 seconds while the install runs. */
import QtQuick 2.15
import calamares.slideshow 1.0

Presentation {
    id: presentation

    Timer {
        interval: 8000
        running: presentation.activatedInCalamares
        repeat: true
        onTriggered: presentation.goToNextSlide()
    }

    component Banner: Slide {
        id: banner
        property string image
        property string heading
        property string body

        // The images are 2:1 with rounded corners baked in (alpha), because
        // Qt Quick cannot clip an Image to a rounded shape on its own.
        Image {
            id: art
            anchors.centerIn: parent
            width: Math.min(parent.width - 24, (parent.height - 24) * 2)
            height: width / 2
            source: Qt.resolvedUrl(banner.image)
            fillMode: Image.PreserveAspectFit
            asynchronous: true

            Column {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.bottom: parent.bottom
                anchors.margins: 36
                spacing: 10
                Text {
                    width: parent.width
                    text: banner.heading
                    color: "white"
                    font.pixelSize: 30
                    font.weight: Font.DemiBold
                    wrapMode: Text.WordWrap
                }
                Text {
                    width: parent.width * 0.85
                    text: banner.body
                    color: "#e6ffffff"
                    font.pixelSize: 16
                    lineHeight: 1.2
                    wrapMode: Text.WordWrap
                }
            }
        }
    }

    Banner {
        image: "slide-1.webp"
        heading: "Setting up Moonrise"
        body: "This usually takes a few minutes. You can keep using this computer while it works."
    }
    Banner {
        image: "slide-2.webp"
        heading: "Updates you can undo"
        body: "Moonrise takes a snapshot before every update. If something goes wrong, start an earlier snapshot from the boot menu and restore it."
    }
    Banner {
        image: "slide-3.webp"
        heading: "A second kernel, just in case"
        body: "If the newest kernel gives you trouble, the long-term support kernel is one line down in the boot menu."
    }
    Banner {
        image: "slide-4.webp"
        heading: "Make it yours"
        body: "Moonrise comes with four wallpapers. Change yours any time in Settings, Appearance."
    }

    function onActivate() { presentation.currentSlide = 0; }
    function onLeave() { }
}
