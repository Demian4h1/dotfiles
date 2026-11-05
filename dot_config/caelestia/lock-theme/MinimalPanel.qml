pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts

Item {
    id: root

    required property string timeText
    required property string dateText
    property string fontFamily: "Noto Sans"
    property color accent: "#9bd0cc"
    property color foreground: "#e6e8eb"
    property color muted: "#a5adb6"
    property real uiScale: 1
    property real fieldWidth: 320 * uiScale
    property Component inputComponent
    property Component messageComponent

    implicitWidth: 360 * uiScale
    implicitHeight: layout.implicitHeight

    ColumnLayout {
        id: layout

        width: parent.width
        spacing: 16 * root.uiScale

        Text {
            objectName: "minimalLockClock"
            Layout.fillWidth: true
            horizontalAlignment: Text.AlignHCenter
            text: root.timeText
            color: root.accent
            font.family: root.fontFamily
            font.pixelSize: 76 * root.uiScale
            font.weight: Font.Light
            font.letterSpacing: -2 * root.uiScale
            fontSizeMode: Text.HorizontalFit
            minimumPixelSize: 36 * root.uiScale
        }

        Text {
            Layout.alignment: Qt.AlignHCenter
            Layout.topMargin: -10 * root.uiScale
            text: root.dateText
            color: root.muted
            font.family: root.fontFamily
            font.pixelSize: 15 * root.uiScale
        }

        Item { implicitHeight: 14 * root.uiScale }

        Loader {
            id: input

            objectName: "minimalLockPasswordSlot"
            focus: true
            Layout.alignment: Qt.AlignHCenter
            Layout.preferredWidth: Math.min(root.fieldWidth, root.width)
            Layout.preferredHeight: (item as Item)?.implicitHeight ?? 44 * root.uiScale
            sourceComponent: root.inputComponent
        }

        Loader {
            objectName: "minimalLockMessageSlot"
            Layout.fillWidth: true
            Layout.preferredHeight: Math.max((item as Item)?.implicitHeight ?? 0, 44 * root.uiScale)
            sourceComponent: root.messageComponent
        }
    }
}
