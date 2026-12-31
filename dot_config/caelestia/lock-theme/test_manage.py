import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('lock_theme_manage', Path(__file__).with_name('manage.py'))
theme = importlib.util.module_from_spec(spec)
spec.loader.exec_module(theme)


class LockThemeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name)
        self.files = [self.home / 'live/shell.json', self.home / 'preset/shell.json']
        for path in self.files:
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps({'bar': {'persistent': True},
                                       'lock': {'enableFprint': True, 'enableHowdy': False}}))
        self.original = [json.loads(path.read_text()) for path in self.files]
        overrides = {'HOME': self.home, 'FILES': self.files,
                     'GENERATED': self.home / 'data/generated',
                     'LINK': self.home / 'config/quickshell/caelestia',
                     'STATE': self.home / 'state'}
        self.overrides = patch.multiple(theme, **overrides)
        self.overrides.start()

    def tearDown(self):
        self.overrides.stop()
        self.temp.cleanup()

    def test_ipc_failure_writes_nothing_and_does_not_select_a_new_shell(self):
        before = [path.read_bytes() for path in self.files]
        with patch.object(theme, 'command', side_effect=RuntimeError('IPC unavailable')):
            with self.assertRaisesRegex(RuntimeError, 'IPC unavailable'):
                theme.apply()
        self.assertEqual(before, [path.read_bytes() for path in self.files])
        self.assertFalse(theme.LINK.exists())
        self.assertFalse(theme.STATE.exists())

    def test_existing_user_shell_is_preserved(self):
        theme.LINK.mkdir(parents=True)
        marker = theme.LINK / 'shell.qml'
        marker.write_text('user shell')
        with self.assertRaisesRegex(RuntimeError, 'different user Caelestia'):
            theme.apply()
        self.assertEqual(marker.read_text(), 'user shell')

    def test_locked_session_is_refused_before_writes(self):
        def response(args):
            if 'monitors' in args:
                return '[]'
            if 'list' in args:
                return '[{"pid":123}]'
            return 'true'
        with patch.object(theme, 'command', side_effect=response):
            with self.assertRaisesRegex(RuntimeError, 'Unlock the session'):
                theme.apply()
        self.assertFalse(theme.LINK.exists())
        self.assertEqual(self.original, [json.loads(path.read_text()) for path in self.files])

    def test_locking_during_prepare_prevents_stopping_the_shell(self):
        with patch.object(theme, 'command', return_value='true') as call:
            with self.assertRaisesRegex(RuntimeError, 'session locked while preparing'):
                theme.stop([(theme.SYSTEM, 123)])
        self.assertNotIn('kill', call.call_args.args[0])

    def test_prepared_authentication_and_password_controls_are_upstream(self):
        output = self.home / 'prepared'
        theme.prepare(output)
        for name in ['Lock.qml', 'Pam.qml', 'center/PasswordInput.qml', 'center/StateMessage.qml']:
            self.assertEqual((output / 'modules/lock' / name).read_bytes(),
                             (theme.SYSTEM / 'modules/lock' / name).read_bytes())
        self.assertEqual((output / 'assets/pam.d').resolve(), (theme.SYSTEM / 'assets/pam.d').resolve())
        self.assertIn('graphiteMinimalLockContent', (output / 'modules/lock/Content.qml').read_text())

    def test_prepare_overlays_wallpaper_renderer_and_shader(self):
        output = self.home / 'prepared'
        theme.prepare(output)
        renderer = output / 'components/widgets/WallpaperImpl.qml'
        self.assertEqual(renderer.read_bytes(), (theme.SOURCE / 'WallpaperImpl.qml').read_bytes())
        self.assertIn('wallfx.v15.frag.qsb', renderer.read_text())
        shader = output / 'shaders/wallfx.v15.frag.qsb'
        self.assertEqual(shader.read_bytes(), (theme.SOURCE / 'shaders/wallfx.v15.frag.qsb').read_bytes())
        # Unrelated widgets stay linked to the installed shell.
        self.assertEqual((output / 'components/widgets/CoverArt.qml').resolve(),
                         (theme.SYSTEM / 'components/widgets/CoverArt.qml').resolve())

    def test_prepare_overlays_notification_ui(self):
        output = self.home / 'prepared'
        theme.prepare(output)
        notifications = output / 'modules/notifications'
        for name in ['Content.qml', 'Wrapper.qml']:
            self.assertEqual((notifications / name).read_bytes(),
                             (theme.SOURCE / 'notifications' / name).read_bytes())
        content = (notifications / 'Content.qml').read_text()
        self.assertIn('topInset: 32', content)
        self.assertIn('topGap: 4', content)
        self.assertIn('topMargin: topInset + topGap', content)
        self.assertIn('implicitWidth: Tokens.sizes.notifs.width + 8', content)
        self.assertIn('NotifPopups', content)
        self.assertIn('NotifGroupCard', content)
        self.assertFalse((notifications / 'Notification.qml').exists())
        wrapper = (notifications / 'Wrapper.qml').read_text()
        self.assertNotIn('sidebarPanel.width', wrapper)
        self.assertIn('fullscreen: root.fullscreen', wrapper)
        for name in ['NotifGroupCard.qml', 'NotifGroupHeader.qml', 'NotifItem.qml',
                     'NotifActions.qml', 'NotifAvatar.qml']:
            self.assertEqual((output / 'components/widgets/notifs' / name).read_bytes(),
                             (theme.SOURCE / 'components/widgets/notifs' / name).read_bytes())
        card = (output / 'components/widgets/notifs/NotifGroupCard.qml').read_text()
        self.assertIn('radius: compact ? 5 : 8', card)
        self.assertIn('border.width: 1', card)
        self.assertIn('radius: 5', (output / 'components/widgets/notifs/NotifItem.qml').read_text())
        drawers = output / 'modules/drawers'
        self.assertEqual((drawers / 'ContentWindow.qml').read_bytes(),
                         (theme.SOURCE / 'drawers/ContentWindow.qml').read_bytes())
        self.assertEqual((drawers / 'PanelBlobs.qml').read_bytes(),
                         (theme.SOURCE / 'drawers/PanelBlobs.qml').read_bytes())
        window = (drawers / 'ContentWindow.qml').read_text()
        self.assertNotIn('notifsBg', window)
        self.assertNotIn('notifications.transform', window)
        self.assertNotIn('sessionBg', window)
        self.assertNotIn('session.transform', window)
        self.assertNotIn('osdBg', window)
        self.assertNotIn('osd.transform', window)
        self.assertIn('blobs.dashboard.deformMatrix', window)
        self.assertIn('blobs.launcher.deformMatrix', window)
        blobs = (drawers / 'PanelBlobs.qml').read_text()
        for removed in ['sessionBg', 'osdBg', 'notifsBg', 'alias session', 'alias osd', 'alias notifications']:
            self.assertNotIn(removed, blobs)
        for kept in ['dashBg', 'launcherBg', 'sidebarBg', 'utilsBg', 'popoutBg']:
            self.assertIn(kept, blobs)
        # Unoverridden drawer files stay linked to the installed shell.
        self.assertEqual((drawers / 'Drawers.qml').resolve(),
                         (theme.SYSTEM / 'modules/drawers/Drawers.qml').resolve())

    def test_prepare_overlays_ember_component_and_module_redesign(self):
        output = self.home / 'prepared'
        theme.prepare(output)
        for name in ['ButtonBase.qml', 'IconButton.qml', 'TextButton.qml', 'IconTextButton.qml',
                     'StyledSwitch.qml', 'StyledSlider.qml', 'StyledTextField.qml', 'SearchBar.qml',
                     'StyledScrollBar.qml', 'SplitButton.qml', 'Menu.qml']:
            self.assertEqual((output / 'components/controls' / name).read_bytes(),
                             (theme.SOURCE / 'components/controls' / name).read_bytes())
        for name in ['StateLayer.qml']:
            self.assertEqual((output / 'components' / name).read_bytes(),
                             (theme.SOURCE / 'components' / name).read_bytes())
        self.assertEqual((output / 'components/effects/Elevation.qml').read_bytes(),
                         (theme.SOURCE / 'components/effects/Elevation.qml').read_bytes())
        for name in ['NotifGroupCard.qml', 'NotifGroupHeader.qml', 'NotifItem.qml',
                     'NotifActions.qml', 'NotifAvatar.qml']:
            self.assertEqual((output / 'components/widgets/notifs' / name).read_bytes(),
                             (theme.SOURCE / 'components/widgets/notifs' / name).read_bytes())
        # Controls without local overrides stay linked to the installed shell.
        self.assertEqual((output / 'components/controls/CustomMouseArea.qml').resolve(),
                         (theme.SYSTEM / 'components/controls/CustomMouseArea.qml').resolve())
        for module, names in {
            'session': ['Content.qml'],
            'osd': ['Content.qml'],
            'sidebar': ['Content.qml', 'NotifDock.qml', 'NotifDockList.qml'],
            'utilities': ['cards/Toggles.qml', 'cards/IdleInhibit.qml', 'cards/Record.qml',
                          'toasts/ToastItem.qml', 'RecordingDeleteModal.qml'],
        }.items():
            for name in names:
                self.assertEqual((output / 'modules' / module / name).read_bytes(),
                                 (theme.SOURCE / module / name).read_bytes())
        for obsolete in ['modules/sidebar/NotifGroup.qml', 'modules/sidebar/Notif.qml',
                         'modules/sidebar/NotifActionList.qml', 'modules/notifications/Notification.qml']:
            self.assertFalse((output / obsolete).exists())
        self.assertEqual((output / 'modules/session/Wrapper.qml').resolve(),
                         (theme.SYSTEM / 'modules/session/Wrapper.qml').resolve())
        self.assertEqual((output / 'modules/sidebar/Wrapper.qml').resolve(),
                         (theme.SYSTEM / 'modules/sidebar/Wrapper.qml').resolve())
        self.assertIn('panelWidth: 292', (output / 'modules/session/Content.qml').read_text())
        self.assertIn('panelWidth: 282', (output / 'modules/osd/Content.qml').read_text())
        self.assertIn('radius: 8', (output / 'modules/sidebar/Content.qml').read_text())
        dock = (output / 'modules/sidebar/NotifDock.qml').read_text()
        self.assertIn('NOTIFICATIONS', dock)
        self.assertIn('Notifs.store.closePopups()', dock)
        self.assertIn('Notifs.list.length', dock)
        self.assertIn('surfaceContainerLow', (output / 'modules/utilities/cards/Toggles.qml').read_text())
        recorder = (output / 'modules/utilities/cards/Record.qml').read_text()
        self.assertIn('ServiceRef', recorder)
        self.assertIn('Recorder.startRecording(', recorder)
        self.assertIn('Recorder.stopRecording()', recorder)
        self.assertNotIn('Recorder.start(', recorder)
        self.assertEqual((output / 'services/Hypr.qml').resolve(),
                         (theme.SYSTEM / 'services/Hypr.qml').resolve())
        self.assertIn('power_off', (theme.SOURCE / 'utilities/toasts/ToastItem.qml').read_text())
        slider = (theme.SOURCE / 'components/controls/StyledSlider.qml').read_text()
        for token in ['snapPos', 'stepSize', 'handleHeight', 'radius: 2']:
            self.assertIn(token, slider)
        renderer = (theme.SOURCE / 'WallpaperImpl.qml').read_text()
        self.assertIn('import Caelestia.Scheme', renderer)
        lock_content = (theme.SOURCE / 'Content.qml').read_text()
        self.assertIn('import Caelestia.Scheme', lock_content)
        self.assertIn('Colours.palette.primary', lock_content)
        for qml in theme.SOURCE.rglob('*.qml'):
            self.assertNotIn('.m3', qml.read_text(), str(qml))

    def test_changed_upstream_surface_is_not_patched_silently(self):
        with self.assertRaisesRegex(ValueError, 'Installed lock surface changed'):
            theme.minimal_surface('unrecognized new upstream layout')

    def test_failed_start_rolls_back_layout_and_settings(self):
        with patch.object(theme, 'check_session', return_value=[]), \
                patch.object(theme, 'start', side_effect=RuntimeError('launch failed')), \
                patch.object(theme, 'instances', return_value=[]), patch.object(theme, 'command'):
            with self.assertRaisesRegex(RuntimeError, 'launch failed'):
                theme.apply()
        self.assertFalse(theme.LINK.exists())
        self.assertFalse((theme.STATE / 'previous-settings.json').exists())
        self.assertEqual(self.original, [json.loads(path.read_text()) for path in self.files])

    def test_reapply_and_restore_preserve_authentication_and_unrelated_edits(self):
        with patch.object(theme, 'check_session', return_value=[]), patch.object(theme, 'start'):
            theme.apply()
            self.assertTrue(theme.owned_link())
            for path in self.files:
                current = json.loads(path.read_text())
                self.assertTrue(current['lock']['enableFprint'])
                self.assertFalse(current['lock']['enableHowdy'])
                self.assertTrue(current['lock']['useWallpaper'])
                current['bar']['laterSetting'] = 'retained'
                path.write_text(json.dumps(current))
            theme.apply()
            theme.restore()
        self.assertFalse(theme.LINK.exists())
        for path in self.files:
            current = json.loads(path.read_text())
            self.assertEqual(current['lock'], self.original[0]['lock'])
            self.assertEqual(current['bar']['laterSetting'], 'retained')


if __name__ == '__main__':
    unittest.main(verbosity=2)
