import QtQuick

Item {
    id: root

    property url source
    property string accessibleName
    property real buttonSize: 40
    property real iconSize: 20
    property color backgroundColour: "transparent"
    property color hoverColour: "#1fff5c7a"
    property color pressColour: "#33ff5c7a"
    property real iconOpacity: 0.7
    property real iconHoverOpacity: 1
    property bool hoverEnabled: true

    signal clicked

    width: buttonSize
    height: buttonSize
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: accessibleName
    Accessible.onPressAction: root.clicked()
    Keys.onSpacePressed: root.clicked()
    Keys.onReturnPressed: root.clicked()

    Rectangle {
        anchors.fill: parent
        radius: width / 2
        border.width: root.activeFocus ? 1 : 0
        border.color: "#ff8fa3"
        color: mouse.pressed ? root.pressColour : (mouse.containsMouse ? root.hoverColour : root.backgroundColour)

        Behavior on color {
            ColorAnimation {
                duration: 120
            }
        }
    }

    Image {
        anchors.centerIn: parent
        width: root.iconSize
        height: root.iconSize
        source: root.source
        fillMode: Image.PreserveAspectFit
        smooth: true
        opacity: mouse.containsMouse ? root.iconHoverOpacity : root.iconOpacity

        Behavior on opacity {
            NumberAnimation {
                duration: 100
            }
        }
    }

    MouseArea {
        id: mouse

        anchors.fill: parent
        hoverEnabled: root.hoverEnabled
        cursorShape: Qt.PointingHandCursor
        onClicked: root.clicked()
    }
}
