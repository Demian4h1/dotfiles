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
