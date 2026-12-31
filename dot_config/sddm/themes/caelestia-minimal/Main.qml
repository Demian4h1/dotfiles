import QtQuick
import QtQuick.Layouts
import SddmComponents 2.0
import "components"

Rectangle {
    id: root

    // Palette
    readonly property color ink: "#f7e9ec"
    readonly property color muted: "#c4aab1"
    readonly property color pink: "#ff5c7a"
    readonly property color pinkSoft: "#ff8fa3"
    readonly property color cream: "#ffd9c7"
    readonly property color teal: "#9bd0cc"
    readonly property color wine: "#0b0709"

    // Scale with the greeter screen so the layout stays balanced at other resolutions.
    readonly property real s: width > 0 && height > 0 ? Math.max(0.72, Math.min(1.5, Math.min(width / 1920, height / 1080))) : 1

    property date now: new Date()
    property bool busy: false
    property bool success: false
    property bool showPassword: false
    property string errorText: ""
    property int sessionIndex: -1
    property string sessionLabel: ""
    property var sessionLabels: ({})

    readonly property int sessionCount: sessionModel ? sessionModel.count : 0

    readonly property var powerActions: [
        {
            icon: "assets/icons/sleep.svg",
            action: "suspend",
            available: sddm.canSuspend
        },
        {
            icon: "assets/icons/reboot.svg",
            action: "reboot",
            available: sddm.canReboot
        },
        {
            icon: "assets/icons/power.svg",
            action: "poweroff",
            available: sddm.canPowerOff
        }
    ]

    color: root.wine

    FontLoader {
        id: fontLoader

        source: "assets/fonts/GoogleSansFlex.ttf"
    }

    TextConstants {
        id: textConstants
    }

    function tryLogin() {
        if (root.busy)
            return;

        const user = usernameInput.text.trim();
        if (user.length === 0) {
            root.errorText = textConstants.promptUser;
            shake.restart();
            usernameInput.forceActiveFocus();
            return;
        }

        if (passwordInput.text.length === 0) {
            root.errorText = textConstants.emptyPassword;
            shake.restart();
            passwordInput.forceActiveFocus();
            return;
        }

        if (root.sessionCount < 1 || root.sessionIndex < 0) {
            root.errorText = qsTr("No desktop session available");
            return;
        }

        root.errorText = "";
        root.success = false;
        root.busy = true;
        root.showPassword = false;
        sddm.login(user, passwordInput.text, root.sessionIndex);
    }

    function registerSession(i, label) {
        root.sessionLabels[i] = label;

        if (root.sessionIndex < 0) {
            const last = sessionModel.lastIndex;
            root.sessionIndex = last >= 0 && last < sessionModel.count ? last : 0;
        }

        if (i === root.sessionIndex)
            root.sessionLabel = label;
    }

    function cycleSession() {
        if (root.sessionCount < 1)
            return;

        let next = root.sessionIndex + 1;
        if (next >= root.sessionCount)
            next = 0;

        root.sessionIndex = next;
        root.sessionLabel = root.sessionLabels[next] || "";
    }

    function clearError() {
        if (root.errorText.length > 0)
            root.errorText = "";
    }

    Connections {
        target: sddm

        function onLoginSucceeded() {
            root.success = true;
            passwordInput.text = "";
            root.showPassword = false;
            root.errorText = "";
        }

        function onLoginFailed() {
            passwordInput.text = "";
            root.showPassword = false;
            root.busy = false;
            root.errorText = textConstants.loginFailed;
            passwordInput.forceActiveFocus();
            shake.restart();
        }

        function onInformationMessage(message) {
            root.busy = false;
            root.errorText = message;
            passwordInput.forceActiveFocus();
        }
    }

    Component.onCompleted: {
        const lastUser = userModel && userModel.lastUser ? userModel.lastUser : "";
        usernameInput.text = lastUser.length > 0 ? lastUser : "m1000";

        if (sessionModel && sessionModel.count > 0) {
            const idx = sessionModel.lastIndex;
            root.sessionIndex = idx >= 0 && idx < sessionModel.count ? idx : 0;
        }

        passwordInput.forceActiveFocus();
    }

    // Each delegate exposes the session model's role data to the label and cycler above.
    Repeater {
        model: sessionModel

        delegate: Item {
            required property int index
            required property string name
            visible: false
            width: 0
            height: 0

            Component.onCompleted: root.registerSession(index, name)
        }
    }

    Timer {
        interval: 1000
        running: true
        repeat: true

        onTriggered: root.now = new Date()
    }

    // Background
    Image {
        anchors.fill: parent
        source: typeof config !== "undefined" && config.background ? config.background : "assets/background.jpg"
        fillMode: Image.PreserveAspectCrop
        smooth: true
        asynchronous: false
    }

    Rectangle {
        anchors.fill: parent
        color: "#330b0709"
    }

    Rectangle {
        anchors.fill: parent

        gradient: Gradient {
            orientation: Gradient.Horizontal

            GradientStop {
                position: 0.0
                color: "#990b0709"
            }
            GradientStop {
                position: 0.55
                color: "#4d0b0709"
            }
            GradientStop {
                position: 1.0
                color: "#0d0b0709"
            }
        }
    }

    Rectangle {
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        height: parent.height * 0.32

        gradient: Gradient {
            GradientStop {
                position: 0.0
                color: "#990b0709"
            }
            GradientStop {
                position: 1.0
                color: "#000b0709"
            }
        }
    }

    Rectangle {
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        height: parent.height * 0.38

        gradient: Gradient {
            GradientStop {
                position: 0.0
                color: "#000b0709"
            }
            GradientStop {
                position: 1.0
                color: "#a60b0709"
            }
        }
    }

    // Clicking the wallpaper returns focus to the password field.
    MouseArea {
        anchors.fill: parent
        onClicked: passwordInput.forceActiveFocus()
    }

    // Clock and date, top-left.
    Item {
        id: clockArea

        visible: root.width >= 1000 && root.height >= 650
        anchors.left: parent.left
        anchors.top: parent.top
        anchors.leftMargin: 64 * root.s
        anchors.topMargin: 56 * root.s

        width: clockColumn.width
        height: clockColumn.height

        Column {
            id: clockColumn

            spacing: 0

            RowLayout {
                spacing: 8 * root.s

                Text {
                    id: clockText

                    Layout.alignment: Qt.AlignBottom

                    text: Qt.formatDateTime(root.now, "hh:mm")
                    color: root.ink

                    font.family: fontLoader.name
                    font.pixelSize: Math.round(74 * root.s)
                    font.weight: Font.Light
                    font.letterSpacing: -1 * root.s
                }

            }

            Item {
                width: 1
                height: 4 * root.s
            }

            RowLayout {
                spacing: 10 * root.s

                Text {
                    Layout.alignment: Qt.AlignVCenter

                    text: Qt.formatDateTime(root.now, "dddd, d MMMM").toUpperCase()
                    color: root.muted

                    font.family: fontLoader.name
                    font.pixelSize: Math.round(11 * root.s)
                    font.weight: Font.Medium
                    font.letterSpacing: 2.4 * root.s
                }

            }
        }
    }

    // Power actions, bottom-right.
    Row {
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.rightMargin: 52 * root.s
        anchors.bottomMargin: 48 * root.s
        spacing: 4 * root.s

        Repeater {
            id: powerRepeater
            model: root.powerActions

            delegate: FlatIconButton {
                required property int index
                required property var modelData
                objectName: modelData.action + "Button"
                visible: modelData.available !== false
                enabled: !root.busy
                KeyNavigation.tab: index + 1 < powerRepeater.count ? powerRepeater.itemAt(index + 1) : usernameInput
                KeyNavigation.backtab: index > 0 ? powerRepeater.itemAt(index - 1) : sessionControl
                accessibleName: modelData.action === "suspend" ? textConstants.suspend
                    : modelData.action === "reboot" ? textConstants.reboot : textConstants.shutdown

                buttonSize: 42 * root.s
                iconSize: 19 * root.s
                source: Qt.resolvedUrl(modelData.icon)
                backgroundColour: "transparent"
                hoverColour: "#24ff5c7a"
                pressColour: "#33ff5c7a"
                iconOpacity: 0.6
                iconHoverOpacity: 1

                onClicked: {
                    if (modelData.action === "suspend")
                        sddm.suspend();
                    else if (modelData.action === "reboot")
                        sddm.reboot();
                    else
                        sddm.powerOff();
                }
            }
        }
    }

    // Login card
    Item {
        id: cardWrap

        objectName: "loginCard"
        anchors.centerIn: parent
        width: card.width
        height: card.height
        opacity: 0
        scale: 0.97

        Rectangle {
            id: card

            width: Math.round(408 * root.s)
            height: contentColumn.implicitHeight + 56 * root.s
            radius: 30 * root.s
            border.width: 1
            border.color: "#38ff5c7a"
            antialiasing: true

            gradient: Gradient {
                GradientStop {
                    position: 0.0
                    color: "#e6140c10"
                }
                GradientStop {
                    position: 1.0
                    color: "#f20b0709"
                }
            }

            transform: Translate {
                id: cardTranslate
            }

            Column {
                id: contentColumn

                anchors.top: parent.top
                anchors.topMargin: 30 * root.s
                anchors.horizontalCenter: parent.horizontalCenter
                width: parent.width - 64 * root.s
                spacing: 0

                // Avatar
                Item {
                    width: contentColumn.width
                    height: 98 * root.s

                    Rectangle {
                        anchors.centerIn: parent
                        width: 96 * root.s
                        height: 96 * root.s
                        radius: width / 2
                        color: "transparent"
                        border.width: 1.5 * root.s
                        border.color: "#a6ff5c7a"
                    }

                    Image {
                        id: avatarImage

                        anchors.centerIn: parent
                        width: 84 * root.s
                        height: 84 * root.s
                        source: "assets/avatar.png"
                        fillMode: Image.PreserveAspectFit
                        smooth: true
                        mipmap: true
                    }

                    Image {
                        anchors.centerIn: parent
                        width: 34 * root.s
                        height: 34 * root.s
                        source: "assets/icons/user.svg"
                        fillMode: Image.PreserveAspectFit
                        visible: avatarImage.status !== Image.Ready
                        opacity: 0.7
                    }
                }

                // Gradient accent
                Item {
                    width: contentColumn.width
                    height: 2 * root.s

                    Rectangle {
                        anchors.centerIn: parent
                        width: 46 * root.s
                        height: 2 * root.s
                        radius: 1 * root.s

                        gradient: Gradient {
                            orientation: Gradient.Horizontal

                            GradientStop {
                                position: 0.0
                                color: root.pink
                            }
                            GradientStop {
                                position: 0.48
                                color: root.cream
                            }
                            GradientStop {
                                position: 1.0
                                color: root.teal
                            }
                        }
                    }
                }

                Item {
                    width: 1
                    height: 16 * root.s
                }

                Text {
                    width: contentColumn.width

                    text: "WELCOME BACK"
                    color: root.pinkSoft
                    horizontalAlignment: Text.AlignHCenter

                    font.family: fontLoader.name
                    font.pixelSize: Math.round(9.5 * root.s)
                    font.weight: Font.DemiBold
                    font.letterSpacing: 2.5 * root.s
                }

                Item {
                    width: 1
                    height: 5 * root.s
                }

                TextInput {
                    id: usernameInput
                    objectName: "usernameInput"

                    width: contentColumn.width
                    horizontalAlignment: TextInput.AlignHCenter

                    readOnly: root.busy
                    activeFocusOnPress: !readOnly
                    selectByMouse: !readOnly
                    cursorVisible: activeFocus && !readOnly

                    color: root.ink
                    selectionColor: root.pink
                    selectedTextColor: root.wine

                    font.family: fontLoader.name
                    font.pixelSize: Math.round(24 * root.s)
                    font.weight: Font.Medium
                    Accessible.name: textConstants.userName
                    activeFocusOnTab: true

                    onAccepted: passwordInput.forceActiveFocus()
                    onTextChanged: root.clearError()

                    KeyNavigation.tab: passwordInput
                    KeyNavigation.backtab: powerRepeater.itemAt(powerRepeater.count - 1)
                }

                Item {
                    width: 1
                    height: 22 * root.s
                }

                // Password field
                Rectangle {
                    id: passwordBox

                    width: contentColumn.width
                    height: 54 * root.s
                    radius: 16 * root.s
                    color: "#24191d"
                    border.width: passwordInput.activeFocus ? 1.5 * root.s : 1 * root.s
                    border.color: passwordInput.activeFocus ? root.pink : "#33ff5c7a"
                    antialiasing: true

                    Behavior on border.color {
                        ColorAnimation {
                            duration: 140
                        }
                    }

                    Image {
                        id: lockIcon

                        anchors.left: parent.left
                        anchors.leftMargin: 16 * root.s
                        anchors.verticalCenter: parent.verticalCenter
                        width: 15 * root.s
                        height: 15 * root.s
                        source: "assets/icons/lock.svg"
                        fillMode: Image.PreserveAspectFit
                        smooth: true
                        opacity: passwordInput.activeFocus ? 0.9 : 0.5

                        Behavior on opacity {
                            NumberAnimation {
                                duration: 120
                            }
                        }
                    }

                    TextInput {
                        id: passwordInput
                        objectName: "passwordInput"

                        anchors.left: lockIcon.right
                        anchors.leftMargin: 10 * root.s
                        anchors.right: eyeButton.left
                        anchors.rightMargin: 4 * root.s
                        anchors.verticalCenter: parent.verticalCenter
                        height: parent.height

                        verticalAlignment: TextInput.AlignVCenter
                        echoMode: root.showPassword ? TextInput.Normal : TextInput.Password
                        passwordCharacter: "•"
                        readOnly: root.busy
                        activeFocusOnPress: true
                        cursorVisible: activeFocus && !readOnly
                        selectByMouse: true
                        activeFocusOnTab: true
                        inputMethodHints: Qt.ImhSensitiveData | Qt.ImhNoPredictiveText | Qt.ImhNoAutoUppercase
                        Accessible.name: textConstants.password

                        color: root.ink
                        selectionColor: root.pink
                        selectedTextColor: root.wine

                        font.family: fontLoader.name
                        font.pixelSize: Math.round(15 * root.s)

                        onAccepted: root.tryLogin()
                        onTextChanged: root.clearError()

                        KeyNavigation.tab: eyeButton
                        KeyNavigation.backtab: usernameInput

                        Keys.onEscapePressed: event => {
                            text = "";
                            root.clearError();
                            event.accepted = true;
                        }
                    }

                    Text {
                        anchors.left: lockIcon.right
                        anchors.leftMargin: 10 * root.s
                        anchors.right: eyeButton.left
                        anchors.rightMargin: 4 * root.s
                        anchors.verticalCenter: parent.verticalCenter

                        text: textConstants.password
                        color: root.muted
                        opacity: 0.55
                        visible: passwordInput.text.length === 0

                        font.family: fontLoader.name
                        font.pixelSize: Math.round(15 * root.s)
                    }

                    FlatIconButton {
                        id: eyeButton
                        objectName: "showPasswordButton"

                        anchors.right: arrowButton.left
                        anchors.rightMargin: 2 * root.s
                        anchors.verticalCenter: parent.verticalCenter

                        buttonSize: 28 * root.s
                        iconSize: 15 * root.s
                        source: root.showPassword ? Qt.resolvedUrl("assets/icons/eye-off.svg") : Qt.resolvedUrl("assets/icons/eye.svg")
                        accessibleName: root.showPassword ? textConstants.hidePasswordPrompt : textConstants.showPasswordPrompt
                        enabled: !root.busy
                        KeyNavigation.tab: arrowButton
                        KeyNavigation.backtab: passwordInput
                        backgroundColour: "transparent"
                        hoverColour: "#12ffffff"
                        iconOpacity: 0.45
                        iconHoverOpacity: 0.95

                        onClicked: {
                            root.showPassword = !root.showPassword;
                            passwordInput.forceActiveFocus();
                        }
                    }

                    FlatIconButton {
                        id: arrowButton
                        objectName: "loginButton"

                        anchors.right: parent.right
                        anchors.rightMargin: 8 * root.s
                        anchors.verticalCenter: parent.verticalCenter

                        visible: !root.busy
                        buttonSize: 38 * root.s
                        iconSize: 17 * root.s
                        source: Qt.resolvedUrl("assets/icons/arrow-right.svg")
                        accessibleName: textConstants.login
                        enabled: !root.busy
                        KeyNavigation.tab: sessionControl
                        KeyNavigation.backtab: eyeButton
                        backgroundColour: root.pink
                        hoverColour: root.pinkSoft
                        pressColour: "#e84f6c"
                        iconOpacity: 1
                        iconHoverOpacity: 1

                        onClicked: root.tryLogin()
                    }

                    Rectangle {
                        anchors.fill: arrowButton
                        anchors.margins: 0
                        radius: width / 2
                        color: root.pink
                        visible: root.busy

                        Row {
                            anchors.centerIn: parent
                            spacing: 3 * root.s

                            Repeater {
                                model: 3

                                delegate: Rectangle {
                                    required property int index
                                    width: 4 * root.s
                                    height: 4 * root.s
                                    radius: 2 * root.s
                                    color: root.wine
                                    opacity: 0.25

                                    SequentialAnimation on opacity {
                                        running: root.busy
                                        loops: Animation.Infinite

                                        PauseAnimation {
                                            duration: index * 120
                                        }
                                        NumberAnimation {
                                            to: 1
                                            duration: 180
                                        }
                                        NumberAnimation {
                                            to: 0.25
                                            duration: 420
                                        }
                                        PauseAnimation {
                                            duration: (2 - index) * 120
                                        }
                                    }
                                }
                            }
                        }
                    }
                }

                // Error message reserves space so the card does not jump.
                Item {
                    width: contentColumn.width
                    height: 24 * root.s

                    Text {
                        anchors.centerIn: parent
                        width: parent.width

                        text: root.errorText.length > 0 ? root.errorText
                            : root.success ? textConstants.loginSucceeded
                            : keyboard.capsLock ? textConstants.capslockWarning : ""
                        color: root.pinkSoft
                        horizontalAlignment: Text.AlignHCenter
                        elide: Text.ElideRight
                        opacity: text.length > 0 ? 1 : 0

                        font.family: fontLoader.name
                        font.pixelSize: Math.round(10.5 * root.s)

                        Behavior on opacity {
                            NumberAnimation {
                                duration: 120
                            }
                        }
                    }
                }

                Item {
                    width: 1
                    height: 10 * root.s
                }

                Rectangle {
                    width: contentColumn.width
                    height: 1
                    color: "#1fffffff"
                }

                Item {
                    width: 1
                    height: 12 * root.s
                }

                // Session
                Item {
                    id: sessionControl
                    objectName: "sessionControl"
                    width: contentColumn.width
                    height: 28 * root.s
                    enabled: !root.busy && root.sessionCount > 0
                    activeFocusOnTab: root.sessionCount > 1
                    Accessible.role: Accessible.Button
                    Accessible.name: textConstants.session + ": " + root.sessionLabel
                    Accessible.onPressAction: root.cycleSession()
                    KeyNavigation.tab: powerRepeater.itemAt(0)
                    KeyNavigation.backtab: arrowButton
                    Keys.onSpacePressed: root.cycleSession()
                    Keys.onReturnPressed: root.cycleSession()
                    Keys.onRightPressed: root.cycleSession()

                    Rectangle {
                        anchors.fill: parent
                        radius: 9 * root.s
                        color: (sessionMouse.containsMouse || sessionControl.activeFocus) && root.sessionCount > 1 ? "#14ff5c7a" : "transparent"
                        border.width: sessionControl.activeFocus ? 1 : 0
                        border.color: root.pink

                        Behavior on color {
                            ColorAnimation {
                                duration: 120
                            }
                        }
                    }

                    RowLayout {
                        anchors.centerIn: parent
                        spacing: 8 * root.s

                        Text {
                            Layout.alignment: Qt.AlignVCenter

                            text: "SESSION"
                            color: root.muted
                            opacity: 0.5

                            font.family: fontLoader.name
                            font.pixelSize: Math.round(8.5 * root.s)
                            font.weight: Font.DemiBold
                            font.letterSpacing: 2 * root.s
                        }

                        Text {
                            Layout.alignment: Qt.AlignVCenter

                            text: root.sessionLabel.length > 0 ? root.sessionLabel : qsTr("No session")
                            color: root.ink
                            opacity: 0.8

                            font.family: fontLoader.name
                            font.pixelSize: Math.round(11 * root.s)
                        }

                        Image {
                            Layout.alignment: Qt.AlignVCenter

                            width: 11 * root.s
                            height: 11 * root.s
                            source: "assets/icons/chevron-down.svg"
                            fillMode: Image.PreserveAspectFit
                            smooth: true
                            opacity: 0.4
                            visible: root.sessionCount > 1
                        }
                    }

                    MouseArea {
                        id: sessionMouse

                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: root.sessionCount > 1 ? Qt.PointingHandCursor : Qt.ArrowCursor

                        onClicked: root.cycleSession()
                    }
                }
            }
        }
    }

    // Entrance animation
    ParallelAnimation {
        running: true

        NumberAnimation {
            target: cardWrap
            property: "opacity"
            from: 0
            to: 1
            duration: 420
            easing.type: Easing.OutCubic
        }

        NumberAnimation {
            target: cardWrap
            property: "scale"
            from: 0.97
            to: 1
            duration: 420
            easing.type: Easing.OutCubic
        }
    }

    // Incorrect-password shake
    SequentialAnimation {
        id: shake

        NumberAnimation {
            target: cardTranslate
            property: "x"
            to: -8 * root.s
            duration: 50
        }
        NumberAnimation {
            target: cardTranslate
            property: "x"
            to: 8 * root.s
            duration: 70
        }
        NumberAnimation {
            target: cardTranslate
            property: "x"
            to: -5 * root.s
            duration: 60
        }
        NumberAnimation {
            target: cardTranslate
            property: "x"
            to: 5 * root.s
            duration: 60
        }
        NumberAnimation {
            target: cardTranslate
            property: "x"
            to: 0
            duration: 50
        }
    }
}
