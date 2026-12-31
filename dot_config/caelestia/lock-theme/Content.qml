pragma ComponentBehavior: Bound

import "center"
import QtQuick
import Caelestia.Config
import Caelestia.I18n
import Caelestia.Scheme
import qs.services

Item {
    id: root

    required property var lock
    objectName: "graphiteMinimalLockContent"
    implicitHeight: panel.implicitHeight

    MinimalPanel {
        id: panel

        anchors.centerIn: parent
        uiScale: Math.max(0.85, Math.min(1.1, (root.lock.screen?.height ?? 1080) / 1080))
        width: Math.min(implicitWidth, Math.max(240, parent.width - 48))
        height: implicitHeight
        timeText: Time.hourStr + ":" + Time.minuteStr + (Units.twelveHourClock ? " " + Time.amPmStr : "")
        dateText: Time.format("dddd, d MMMM")
        fontFamily: Tokens.font.body.medium.family
        accent: Colours.palette.primary
        foreground: Colours.palette.onSurface
        muted: Colours.palette.onSurfaceVariant

        // Reuse the installed controls, including keyboard input, biometrics,
        // error feedback, and Caps Lock / keyboard-layout warnings.
        inputComponent: Component {
            PasswordInput {
                centerScale: panel.uiScale
                centerWidth: Math.round(panel.fieldWidth / 0.8)
                lock: root.lock
            }
        }

        messageComponent: Component {
            StateMessage {
                pam: root.lock.pam
            }
        }
    }
}
