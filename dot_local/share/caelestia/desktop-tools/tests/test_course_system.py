import json
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import desktop_courses as courses
import desktop_system as system


class CourseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        directory = self.root / "Сайн уу'; $(touch NOT_EXECUTED)"
        directory.mkdir()
        self.course = {'id': 'web-security', 'label': 'Веб аюулгүй байдал', 'directory': directory,
                       'notes': directory / 'notes.md', 'workspace': 6, 'browserUrl': directory.as_uri() + '/'}
        self.state = self.root / 'state'

    def tearDown(self):
        self.temp.cleanup()

    def windows(self, include_browser=True):
        roles = courses.launch_plan(self.course)
        return [{'address': f'0x{index + 1:x}', 'class': role['class'], 'pid': 100 + index,
                 'workspace': {'id': 6}}
                for index, role in enumerate(roles) if include_browser or role['role'] != 'browser']

    def save_browser(self, window):
        self.state.mkdir()
        (self.state / 'web-security.json').write_text(json.dumps({'browser': window}))

    def test_unicode_and_shell_metacharacters_survive_the_lua_and_shell_layers(self):
        command = courses.launch_plan(self.course)[0]['command']
        code = courses.exec_code(command, 6)
        script = 'hl = { dsp = { exec_cmd = function(cmd, rules) print(cmd); print(rules.workspace) end } }; ' + code
        result = subprocess.run(['lua', '-'], input=script, capture_output=True, text=True, check=True)
        shell, workspace = result.stdout.splitlines()
        self.assertEqual(shlex.split(shell), command)
        self.assertEqual(workspace, '6 silent')
        self.assertFalse((self.root / 'NOT_EXECUTED').exists())

    def test_course_roots_use_sessions_but_nested_projects_keep_normal_launches(self):
        nested = self.course['directory'] / 'lab'
        nested.mkdir()
        self.assertIs(courses.course_for(self.course['directory'], [self.course]), self.course)
        self.assertIsNone(courses.course_for(nested, [self.course]))

    def test_duplicate_workspace_numbers_are_rejected(self):
        config = self.root / 'courses.json'
        config.write_text(json.dumps({'courses': [
            {'id': 'one', 'label': 'One', 'directory': str(self.root / 'one'), 'workspace': 6},
            {'id': 'two', 'label': 'Two', 'directory': str(self.root / 'two'), 'workspace': 6},
        ]}))
        with self.assertRaisesRegex(ValueError, 'must be unique'):
            courses.load_courses(config)

    def test_existing_course_windows_are_reused_and_notes_are_preserved(self):
        windows = self.windows()
        windows[1]['workspace']['id'] = 2
        self.save_browser(windows[-1])
        self.course['notes'].write_text('Existing personal notes\n')
        with patch.object(courses, 'query_clients', return_value=windows), \
                patch.object(courses, 'dispatch') as dispatch, \
                patch.object(courses.shutil, 'which', return_value='/usr/bin/tool'):
            courses.open_course(self.course, self.state)
        actions = [call.args[0] for call in dispatch.call_args_list]
        self.assertFalse(any('exec_cmd' in action for action in actions))
        self.assertTrue(any('address:0x2' in action and 'workspace = 6' in action for action in actions))
        self.assertEqual(self.course['notes'].read_text(), 'Existing personal notes\n')

    def test_remote_browser_window_is_moved_to_the_course_and_reused(self):
        existing = self.windows(include_browser=False)
        browser = {'address': '0x4', 'pid': 103, 'class': 'zen', 'workspace': {'id': 2}}
        with patch.object(courses, 'query_clients', side_effect=[existing, existing + [browser]]), \
                patch.object(courses, 'dispatch') as dispatch, \
                patch.object(courses.shutil, 'which', return_value='/usr/bin/tool'):
            courses.open_course(self.course, self.state)
        actions = [call.args[0] for call in dispatch.call_args_list]
        self.assertEqual(sum('exec_cmd' in action for action in actions), 1)
        self.assertTrue(any('address:0x4' in action for action in actions))
        with patch.object(courses, 'query_clients', return_value=existing + [browser]), \
                patch.object(courses, 'dispatch') as dispatch, \
                patch.object(courses.shutil, 'which', return_value='/usr/bin/tool'):
            courses.open_course(self.course, self.state)
        self.assertFalse(any('exec_cmd' in call.args[0] for call in dispatch.call_args_list))

    def test_unavailable_desktop_never_launches_apps_or_creates_notes(self):
        with patch.object(courses, 'query_clients', side_effect=RuntimeError('offline')), \
                patch.object(courses, 'dispatch') as dispatch, \
                patch.object(courses.shutil, 'which', return_value='/usr/bin/tool'):
            with self.assertRaises(RuntimeError):
                courses.open_course(self.course, self.state)
        dispatch.assert_not_called()
        self.assertFalse(self.course['notes'].exists())


class SystemIndicatorTests(unittest.TestCase):
    def test_tooltip_uses_available_memory_instead_of_treating_cache_as_used(self):
        gib = 1024 * 1024
        memory = {'MemTotal': 8 * gib, 'MemAvailable': 2 * gib, 'MemFree': gib // 2,
                  'SwapTotal': 4 * gib, 'SwapFree': 3 * gib}
        result = system.indicator((100, 50), (200, 125), memory)
        self.assertIn('CPU: 25%', result['tooltip'])
        self.assertIn('RAM: 6.0 / 8.0 GiB (75%)', result['tooltip'])
        self.assertEqual(result['class'], 'normal')
        self.assertEqual(result['text'], '󰍛 75%')
        memory['MemAvailable'] = gib
        self.assertEqual(system.indicator((100, 50), (100, 50), memory)['class'], 'warning')
        memory['MemAvailable'] = 0
        self.assertEqual(system.indicator((100, 50), (100, 50), memory)['class'], 'critical')

    def test_tooltip_includes_temperature_and_disk_when_available(self):
        gib = 1024 * 1024
        memory = {'MemTotal': 8 * gib, 'MemAvailable': 4 * gib,
                  'SwapTotal': 4 * gib, 'SwapFree': 4 * gib}
        disk = {'total': 100 * 1024 ** 3, 'used': 40 * 1024 ** 3, 'free': 60 * 1024 ** 3}
        result = system.indicator((100, 50), (200, 125), memory, 62.4, disk)
        self.assertIn('CPU temp: 62°C', result['tooltip'])
        self.assertIn('Disk: 40.0 / 100.0 GiB (40%)', result['tooltip'])
        self.assertEqual(result['text'], '󰍛 50%  󰔏 62°')
        self.assertEqual(system.indicator((100, 50), (200, 125), memory, 82.0, disk)['class'], 'warning')
        self.assertEqual(system.indicator((100, 50), (200, 125), memory, 92.0, disk)['class'], 'critical')

    def test_cpu_guest_time_is_not_double_counted(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / 'stat'
            path.write_text('cpu 100 20 30 400 50 3 4 5 70 10\n')
            self.assertEqual(system.cpu_snapshot(path), (612, 450))


if __name__ == '__main__':
    unittest.main(verbosity=2)
