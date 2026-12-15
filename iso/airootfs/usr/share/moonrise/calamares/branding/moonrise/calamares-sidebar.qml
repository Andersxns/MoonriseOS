/* Moonrise installer sidebar: moon-sky banner, logo, and the list of steps
   with a marker per step (done, current, still to come). */
import io.calamares.ui 1.0
import io.calamares.core 1.0

import QtQuick 2.15
import QtQuick.Layouts 1.3

Rectangle {
    id: sideBar
    anchors.fill: parent
    implicitWidth: 230
    color: "#111630"
    clip: true

    readonly property color accent: "#2bb3c0"

    Image {
        anchors.fill: parent
        source: Qt.resolvedUrl("sidebar.jpg")
        fillMode: Image.PreserveAspectCrop
        verticalAlignment: Image.AlignTop
        asynchronous: true
    }
    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0.0; color: "#40111630" }
            GradientStop { position: 0.45; color: "#99111630" }
            GradientStop { position: 1.0; color: "#e6111630" }
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 18
        spacing: 6

        RowLayout {
            Layout.topMargin: 10
            Layout.bottomMargin: 22
            spacing: 10
            Image {
                source: "file:/" + Branding.imagePath(Branding.ProductLogo)
                sourceSize.width: 44
                Layout.preferredWidth: 44
                fillMode: Image.PreserveAspectFit
            }
            Text {
                text: "Moonrise"
                color: "white"
                font.pixelSize: 22
                font.weight: Font.DemiBold
            }
        }

        Repeater {
            model: ViewManager
            Rectangle {
                readonly property bool current: index === ViewManager.currentStepIndex
                readonly property bool done: index < ViewManager.currentStepIndex
                Layout.fillWidth: true
                height: 40
                radius: 10
                color: current ? "#33ffffff" : "transparent"
                border.width: current ? 1 : 0
                border.color: "#40ffffff"

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 12
                    anchors.rightMargin: 12
                    spacing: 12

                    Rectangle {
                        width: 22; height: 22; radius: 11
                        color: done ? sideBar.accent : (current ? "white" : "transparent")
                        border.width: done || current ? 0 : 1.5
                        border.color: "#80ffffff"
                        Text {
                            anchors.centerIn: parent
                            text: done ? "✓" : (index + 1)
                            color: done ? "white" : (current ? "#111630" : "#ccffffff")
                            font.pixelSize: 12
                            font.weight: Font.Bold
                        }
                    }
                    Text {
                        Layout.fillWidth: true
                        text: display
                        elide: Text.ElideRight
                        color: current ? "white" : (done ? "#e6ffffff" : "#b3ffffff")
                        font.pixelSize: 15
                        font.weight: current ? Font.DemiBold : Font.Normal
                    }
                }
            }
        }

        Item { Layout.fillHeight: true }

        Text {
            Layout.fillWidth: true
            text: Branding.string(Branding.Version)
            color: "#80ffffff"
            font.pixelSize: 11
            horizontalAlignment: Text.AlignHCenter
        }
    }
}
