//@ pragma DefaultEnv QS_NO_RELOAD_POPUP=1

import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Wayland

ShellRoot {
    id: root

    property var images: []
    property int selectedIndex: 0
    property string backgroundPath: ""
    property string currentPath: ""
    property bool dataReady: false
    property bool applying: false
    property real reveal: 0
    property var colors: ({
        surface: "#0b0c0c",
        surfaceRaised: "#232321",
        onSurface: "#ebe9e4",
        muted: "#a39e96",
        outline: "#363636",
        accent: "#df6124",
        accentContainer: "#3a2117",
        onAccent: "#0b0c0c"
    })

    readonly property string homeDir: Quickshell.env("HOME") || ""
    readonly property string selectedName: images.length > 0 && images[selectedIndex]
                                                  ? String(images[selectedIndex].name || "") : ""
    readonly property real cardAspect: 1053 / 565

    function normalizeHex(value, fallback) {
        const hex = String(value || "").replace("#", "");
        return /^[0-9a-fA-F]{6}$/.test(hex) ? "#" + hex.toLowerCase() : fallback;
    }

    function tone(value, alpha) {
        const hex = String(value || "#0b0c0c").replace("#", "");
        if (hex.length !== 6)
            return Qt.rgba(0.04, 0.04, 0.04, alpha);
        return Qt.rgba(parseInt(hex.slice(0, 2), 16) / 255,
                        parseInt(hex.slice(2, 4), 16) / 255,
                        parseInt(hex.slice(4, 6), 16) / 255, alpha);
    }

    function fileUrl(path) {
        if (!path)
            return "";
        if (String(path).startsWith("file://"))
            return String(path);
        return "file://" + String(path).split("/").map(encodeURIComponent).join("/");
    }

    function pad2(value) {
        const number = Math.max(0, Number(value) || 0);
        return (number < 10 ? "0" : "") + number;
    }

    function loadGallery(text) {
        try {
            const data = JSON.parse(text);
            const list = Array.isArray(data.images) ? data.images : [];
            root.images = list;
            root.backgroundPath = data.background ? String(data.background) : "";
            root.currentPath = data.currentPath ? String(data.currentPath) : "";
            const index = Number(data.current);
            root.selectedIndex = Number.isInteger(index)
                                 ? Math.max(0, Math.min(list.length - 1, index)) : 0;
            root.dataReady = true;
            revealAnim.restart();
            scene.forceActiveFocus();
        } catch (error) {
            console.warn("wallpaper-picker: could not parse gallery:", error);
            root.dataReady = true;
            revealAnim.restart();
        }
    }

    function loadScheme(text) {
        try {
            const data = JSON.parse(text);
            const c = data && data.colours ? data.colours : null;
            if (!c)
                return;
            root.colors = {
                surface: root.normalizeHex(c.surfaceContainerLowest || c.surface, "#0b0c0c"),
                surfaceRaised: root.normalizeHex(c.surfaceContainerHigh, "#232321"),
                onSurface: root.normalizeHex(c.onSurface, "#ebe9e4"),
                muted: root.normalizeHex(c.onSurfaceVariant, "#a39e96"),
                outline: root.normalizeHex(c.outlineVariant, "#363636"),
                accent: root.normalizeHex(c.primary, "#df6124"),
                accentContainer: root.normalizeHex(c.primaryContainer, "#3a2117"),
                onAccent: root.normalizeHex(c.onPrimary, "#0b0c0c")
            };
        } catch (error) {
            console.warn("wallpaper-picker: could not parse scheme:", error);
        }
    }

    function offsetFor(index) {
        const count = root.images.length;
        if (count <= 1)
            return 0;
        let diff = index - root.selectedIndex;
        if (count > 2) {
            if (diff > count / 2)
                diff -= count;
            else if (diff < -count / 2)
                diff += count;
        }
        return diff;
    }

    function slotFor(offset) {
        return Math.max(-3, Math.min(3, offset));
    }

    function slotX(slot) {
        if (slot === 0)
            return 0;
        const direction = slot < 0 ? -1 : 1;
        const magnitude = Math.abs(slot);
        const multiplier = magnitude === 1 ? 0.47 : (magnitude === 2 ? 0.92 : 1.32);
        return direction * scene.cardWidth * multiplier;
    }

    function slotScale(slot) {
        const magnitude = Math.abs(slot);
        return magnitude === 0 ? 1 : (magnitude === 1 ? 0.62 : (magnitude === 2 ? 0.53 : 0.46));
    }

    function slotOpacity(slot) {
        const magnitude = Math.abs(slot);
        return magnitude === 0 ? 1 : (magnitude === 1 ? 0.9 : (magnitude === 2 ? 0.68 : 0));
    }

    function selectIndex(index) {
        if (root.images.length === 0)
            return;
        const count = root.images.length;
        root.selectedIndex = ((index % count) + count) % count;
    }

    function step(delta) {
        if (root.images.length <= 1)
            return;
        root.selectIndex(root.selectedIndex + delta);
    }

    function handleWheel(wheel) {
        const delta = wheel.angleDelta.y !== 0 ? wheel.angleDelta.y : wheel.angleDelta.x;
        if (delta > 0)
            root.step(-1);
        else if (delta < 0)
            root.step(1);
        wheel.accepted = true;
    }

    function applySelected() {
        if (root.applying || root.images.length === 0)
            return;
        const item = root.images[root.selectedIndex];
        if (!item || !item.path)
            return;
        root.applying = true;
        if (String(item.path) !== root.currentPath)
            Quickshell.execDetached([root.homeDir + "/.local/bin/desktop-wallpaper",
                                     "--from-wallpaper", String(item.path)]);
        quitTimer.restart();
    }

    function close() {
        if (root.applying)
            return;
        quitTimer.restart();
    }

    FileView {
        id: themeFile

        path: root.homeDir + "/.local/state/caelestia/scheme.json"
        preload: true
        watchChanges: true
        onFileChanged: reload()
        onLoaded: root.loadScheme(text())
    }

    FileView {
        id: galleryFile

        path: root.homeDir + "/.cache/caelestia/wallpapers/carousel.json"
        preload: true
        onLoaded: root.loadGallery(text())
        onLoadFailed: {
            root.dataReady = true;
            revealAnim.restart();
        }
    }

    NumberAnimation {
        id: revealAnim
        target: root
        property: "reveal"
        from: 0
        to: 1
        duration: 220
        easing.type: Easing.OutCubic
    }

    Timer {
        id: quitTimer
        interval: 55
        onTriggered: Qt.quit()
    }

    Timer {
        id: focusTimer
        interval: 40
        running: true
        onTriggered: scene.forceActiveFocus()
    }

    IpcHandler {
        target: "wallpaperPicker"

        function next(): void { root.step(1); }
        function prev(): void { root.step(-1); }
        function apply(): void { root.applySelected(); }
        function closePicker(): void { root.close(); }
        function state(): string {
            return JSON.stringify({
                index: root.selectedIndex,
                count: root.images.length,
                max: Math.max(0, root.images.length - 1),
                path: root.images.length > 0 && root.images[root.selectedIndex]
                      ? String(root.images[root.selectedIndex].path) : ""
            });
        }
    }

    PanelWindow {
        id: window

        screen: Quickshell.screens.length > 0 ? Quickshell.screens[0] : null
        anchors.top: true
        anchors.bottom: true
        anchors.left: true
        anchors.right: true
        color: "transparent"
        WlrLayershell.namespace: "wallpaper-picker"
        WlrLayershell.layer: WlrLayer.Overlay
        WlrLayershell.keyboardFocus: WlrKeyboardFocus.Exclusive
        WlrLayershell.exclusionMode: ExclusionMode.Ignore

        Item {
            id: scene

            anchors.fill: parent
            focus: true

            readonly property real centerX: width / 2
            readonly property real centerY: height * 0.515
            readonly property real cardWidth: Math.min(width * 0.455, height * 0.81)

            Component.onCompleted: {
                forceActiveFocus();
                focusTimer.restart();
            }

            Keys.onPressed: event => {
                if (event.key === Qt.Key_Escape || event.key === Qt.Key_Q) {
                    root.close();
                    event.accepted = true;
                } else if (event.key === Qt.Key_Left || event.key === Qt.Key_Up
                           || event.key === Qt.Key_A || event.key === Qt.Key_H) {
                    root.step(-1);
                    event.accepted = true;
                } else if (event.key === Qt.Key_Right || event.key === Qt.Key_Down
                           || event.key === Qt.Key_D || event.key === Qt.Key_L) {
                    root.step(1);
                    event.accepted = true;
                } else if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter
                           || event.key === Qt.Key_Space) {
                    root.applySelected();
                    event.accepted = true;
                } else if (event.key === Qt.Key_Home) {
                    root.selectIndex(0);
                    event.accepted = true;
                } else if (event.key === Qt.Key_End) {
                    root.selectIndex(root.images.length - 1);
                    event.accepted = true;
                }
            }

            Rectangle {
                anchors.fill: parent
                color: root.colors.surface
            }

            Image {
                anchors.fill: parent
                source: root.backgroundPath ? root.fileUrl(root.backgroundPath) : ""
                fillMode: Image.PreserveAspectCrop
                asynchronous: true
                smooth: true
                opacity: root.reveal
            }

            // Cinematic vignette over the blurred active wallpaper.
            Rectangle {
                anchors.fill: parent
                opacity: root.reveal
                gradient: Gradient {
                    GradientStop { position: 0.0; color: Qt.rgba(0.0, 0.0, 0.0, 0.44) }
                    GradientStop { position: 0.30; color: Qt.rgba(0.0, 0.0, 0.0, 0.07) }
                    GradientStop { position: 0.68; color: Qt.rgba(0.0, 0.0, 0.0, 0.09) }
                    GradientStop { position: 1.0; color: Qt.rgba(0.0, 0.0, 0.0, 0.60) }
                }
            }

            MouseArea {
                anchors.fill: parent
                onClicked: root.close()
                onWheel: wheel => root.handleWheel(wheel)
            }

            Item {
                id: stage

                anchors.fill: parent
                opacity: root.reveal
                scale: 0.985 + 0.015 * root.reveal
                transformOrigin: Item.Center

                Repeater {
                    model: root.images

                    delegate: Item {
                        id: card

                        property int cardIndex: index
                        property var itemData: modelData
                        readonly property int offset: root.offsetFor(cardIndex)
                        readonly property int slot: root.slotFor(offset)
                        readonly property bool isSelected: offset === 0
                        readonly property bool shown: Math.abs(offset) <= 2

                        width: scene.cardWidth
                        height: width / root.cardAspect
                        x: scene.centerX + root.slotX(slot) - width / 2
                        y: scene.centerY - height / 2
                        z: isSelected ? 10 : (Math.abs(offset) === 1 ? 6 : 3)
                        scale: root.slotScale(slot) * (mouse.containsMouse && !isSelected ? 1.035 : 1)
                        opacity: root.slotOpacity(slot)
                        visible: opacity > 0.01

                        Behavior on x { NumberAnimation { duration: 300; easing.type: Easing.OutCubic } }
                        Behavior on scale { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
                        Behavior on opacity { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }

                        Image {
                            anchors.fill: parent
                            source: card.itemData && card.itemData.card
                                    ? root.fileUrl(card.itemData.card)
                                    : root.fileUrl(card.itemData ? card.itemData.path : "")
                            fillMode: Image.PreserveAspectFit
                            asynchronous: true
                            smooth: true
                        }

                        MouseArea {
                            id: mouse

                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: {
                                if (card.isSelected)
                                    root.applySelected();
                                else
                                    root.selectIndex(card.cardIndex);
                            }
                            onWheel: wheel => root.handleWheel(wheel)
                        }
                    }
                }
            }

            Rectangle {
                id: infoPill

                visible: root.dataReady && root.images.length > 0
                anchors.horizontalCenter: parent.horizontalCenter
                anchors.bottom: parent.bottom
                anchors.bottomMargin: 34
                width: Math.max(380, infoColumn.implicitWidth + 52)
                height: infoColumn.implicitHeight + 24
                radius: 14
                color: root.tone(root.colors.surface, 0.74)
                border.width: 1
                border.color: root.tone(root.colors.onSurface, 0.1)
                opacity: root.reveal

                Column {
                    id: infoColumn

                    anchors.centerIn: parent
                    spacing: 7

                    Text {
                        width: 480
                        horizontalAlignment: Text.AlignHCenter
                        text: root.selectedName
                        color: root.colors.onSurface
                        font.family: "Inter"
                        font.pixelSize: 17
                        font.weight: Font.DemiBold
                        elide: Text.ElideRight
                    }

                    Row {
                        anchors.horizontalCenter: parent.horizontalCenter
                        spacing: 11

                        Text {
                            text: root.pad2(root.selectedIndex + 1) + " / " + root.pad2(root.images.length)
                            color: root.colors.accent
                            font.family: "JetBrainsMono Nerd Font"
                            font.pixelSize: 10
                            font.weight: Font.DemiBold
                            font.letterSpacing: 0.9
                        }

                        Text {
                            text: "·"
                            color: root.tone(root.colors.muted, 0.65)
                            font.family: "Inter"
                            font.pixelSize: 11
                        }

                        Text {
                            text: "← →  Browse"
                            color: root.colors.muted
                            font.family: "JetBrainsMono Nerd Font"
                            font.pixelSize: 10
                            font.letterSpacing: 0.4
                        }

                        Text {
                            text: "↵  Apply"
                            color: root.colors.muted
                            font.family: "JetBrainsMono Nerd Font"
                            font.pixelSize: 10
                            font.letterSpacing: 0.4
                        }

                        Text {
                            text: "Esc  Close"
                            color: root.colors.muted
                            font.family: "JetBrainsMono Nerd Font"
                            font.pixelSize: 10
                            font.letterSpacing: 0.4
                        }
                    }
                }
            }

            Column {
                visible: root.dataReady && root.images.length === 0
                anchors.centerIn: parent
                spacing: 12

                Rectangle {
                    anchors.horizontalCenter: parent.horizontalCenter
                    width: 64
                    height: 64
                    radius: 16
                    color: root.tone(root.colors.surfaceRaised, 0.75)
                    border.width: 1
                    border.color: root.tone(root.colors.outline, 0.9)

                    Text {
                        anchors.centerIn: parent
                        text: "wallpaper"
                        color: root.colors.muted
                        font.family: "Material Symbols Rounded"
                        font.pixelSize: 30
                    }
                }

                Text {
                    anchors.horizontalCenter: parent.horizontalCenter
                    text: "NO WALLPAPERS FOUND"
                    color: root.colors.onSurface
                    font.family: "Inter"
                    font.pixelSize: 16
                    font.weight: Font.DemiBold
                    font.letterSpacing: 1.4
                }

                Text {
                    anchors.horizontalCenter: parent.horizontalCenter
                    text: "Add images to ~/Pictures/Wallpapers/Best · Esc closes"
                    color: root.colors.muted
                    font.family: "JetBrainsMono Nerd Font"
                    font.pixelSize: 10
                }
            }
        }
    }
}
