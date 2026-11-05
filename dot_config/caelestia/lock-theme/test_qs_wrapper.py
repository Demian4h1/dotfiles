from pathlib import Path
import json
import os
import shlex
import subprocess
import tempfile
import unittest

WRAPPER = Path(__file__).resolve().parents[3] / '.local/bin/qs'


class QuickshellRoutingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.home = self.root / 'fixture-home'
        self.config = self.home / '.config/caelestia/shell-root'
        capture = self.root / 'capture.py'
        capture.write_text('#!/usr/bin/python3\nimport json,os,sys\nprint(json.dumps({"args":sys.argv[1:],"dirs":os.environ.get("XDG_CONFIG_DIRS")}))\n')
        capture.chmod(0o755)
        self.wrapper = self.root / 'qs-test'
        text = WRAPPER.read_text().replace('$HOME', '$DESKTOP_TEST_HOME')
        text = text.replace('exec /usr/bin/qs', 'exec ' + shlex.quote(str(capture)))
        self.wrapper.write_text(text)
        self.wrapper.chmod(0o755)
        self.env = {**os.environ, 'DESKTOP_TEST_HOME': str(self.home), 'XDG_CONFIG_DIRS': '/etc/xdg'}

    def tearDown(self):
        self.temp.cleanup()

    def activate(self):
        target = self.home / '.local/share/caelestia/lock-theme-shell'
        target.mkdir(parents=True)
        link = self.config / 'quickshell/caelestia'
        link.parent.mkdir(parents=True)
        link.symlink_to(target)

    def run_wrapper(self, args, env=None):
        result = subprocess.run([str(self.wrapper), *args], env=env or self.env,
                                capture_output=True, text=True, check=True)
        return json.loads(result.stdout)

    def test_unactivated_configuration_passes_through(self):
        self.assertEqual(self.run_wrapper(['-c', 'caelestia'])['dirs'], '/etc/xdg')

    def test_active_named_configuration_gets_its_own_search_directory(self):
        self.activate()
        for args in [['-c', 'caelestia'], ['--config=caelestia'], ['--config', 'caelestia']]:
            with self.subTest(args=args):
                args = args + ['ipc', 'call', 'test', 'message', 'literal $(not a command)']
                result = self.run_wrapper(args)
                self.assertEqual(result['args'], args)
                self.assertEqual(result['dirs'], str(self.config) + ':/etc/xdg')

    def test_default_other_names_and_explicit_paths_pass_through(self):
        self.activate()
        for args in [[], ['-c', 'other'], ['-p', '/some/explicit/shell']]:
            with self.subTest(args=args):
                self.assertEqual(self.run_wrapper(args)['dirs'], '/etc/xdg')

    def test_inherited_search_prefix_is_not_duplicated(self):
        self.activate()
        env = {**self.env, 'XDG_CONFIG_DIRS': str(self.config) + ':/etc/xdg'}
        self.assertEqual(self.run_wrapper(['-c', 'caelestia'], env)['dirs'], env['XDG_CONFIG_DIRS'])

    def test_installed_quickshell_selects_custom_named_config_beside_a_legacy_default(self):
        legacy = self.root / 'legacy/quickshell'
        legacy.mkdir(parents=True)
        source = 'import QtQuick\nimport Quickshell\nShellRoot { Timer { interval:20; running:true; onTriggered:Qt.quit() } }\n'
        (legacy / 'shell.qml').write_text(source)
        custom = self.root / 'custom/quickshell/caelestia'
        custom.mkdir(parents=True)
        (custom / 'shell.qml').write_text(source)
        runtime = self.root / 'runtime'
        runtime.mkdir(mode=0o700)
        env = {**os.environ, 'QT_QPA_PLATFORM': 'offscreen', 'QT_QUICK_BACKEND': 'software',
               'XDG_CONFIG_HOME': str(legacy.parent), 'XDG_CONFIG_DIRS': str(custom.parents[1]) + ':/etc/xdg',
               'XDG_RUNTIME_DIR': str(runtime)}
        env.pop('WAYLAND_DISPLAY', None)
        env.pop('DISPLAY', None)
        result = subprocess.run(['/usr/bin/qs', '-c', 'caelestia'], env=env,
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(str(custom / 'shell.qml'), result.stdout + result.stderr)


if __name__ == '__main__':
    unittest.main(verbosity=2)
