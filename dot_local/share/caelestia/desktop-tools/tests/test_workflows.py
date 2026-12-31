import argparse
import importlib.util
import io
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[1] / 'desktop_workflows.py'
SPEC = importlib.util.spec_from_file_location('desktop_workflows', SOURCE)
workflow = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = workflow
SPEC.loader.exec_module(workflow)


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.state = patch.object(workflow, 'STATE', self.root / 'state')
        self.config = patch.object(workflow, 'CONFIG', self.root / 'config.json')
        self.state.start()
        self.config.start()

    def tearDown(self):
        self.state.stop()
        self.config.stop()
        self.temp.cleanup()

    def test_terminal_is_reused_without_another_process(self):
        window = {'class': workflow.APP_ID, 'workspace': {'name': workflow.WORKSPACE}}
        with patch.object(workflow, 'clients', return_value=[window]), \
                patch.object(workflow, 'dispatch') as dispatch, \
                patch.object(workflow.subprocess, 'Popen') as launch:
            workflow.dropdown()
        launch.assert_not_called()
        dispatch.assert_called_once_with('hl.dsp.workspace.toggle_special("dropdown")')

    def test_terminal_is_spawned_once_then_shown_after_mapping(self):
        window = {'class': workflow.APP_ID, 'workspace': {'name': workflow.WORKSPACE}}
        with patch.object(workflow, 'clients', side_effect=[[], [window]]), \
                patch.object(workflow, 'dispatch') as dispatch, \
                patch.object(workflow.subprocess, 'Popen') as launch:
            workflow.dropdown()
        self.assertEqual(launch.call_count, 1)
        self.assertIn('--class=desktop-dropdown', launch.call_args.args[0])
        self.assertEqual(launch.call_args.args[0][0], 'kitty')
        dispatch.assert_called_once()

    def test_unavailable_compositor_does_not_spawn_a_terminal(self):
        with patch.object(workflow, 'clients', side_effect=RuntimeError('offline')), \
                patch.object(workflow.subprocess, 'Popen') as launch:
            with self.assertRaises(RuntimeError):
                workflow.dropdown()
        launch.assert_not_called()

    def test_manually_moved_terminal_returns_to_its_workspace(self):
        window = {'class': workflow.APP_ID, 'address': '0xabc', 'workspace': {'name': '1'}}
        with patch.object(workflow, 'clients', return_value=[window]), \
                patch.object(workflow, 'dispatch') as dispatch:
            workflow.dropdown()
        self.assertEqual(dispatch.call_count, 2)
        self.assertIn('address:0xabc', dispatch.call_args_list[0].args[0])

    def test_invalid_window_address_is_rejected(self):
        window = {'class': workflow.APP_ID, 'address': '0x1"; os.execute("bad")', 'workspace': {}}
        with patch.object(workflow, 'clients', return_value=[window]), \
                patch.object(workflow, 'dispatch') as dispatch:
            with self.assertRaises(ValueError):
                workflow.dropdown()
        dispatch.assert_not_called()

    def test_duplicate_invocation_cannot_take_the_same_lock(self):
        lock = self.root / 'tool.lock'
        with workflow.single_instance(lock) as first:
            with workflow.single_instance(lock) as second:
                self.assertTrue(first)
                self.assertFalse(second)

    def test_focus_uses_native_dnd_commands(self):
        with patch.object(workflow, 'run', return_value=subprocess.CompletedProcess([], 0, 'true\n', '')) as run:
            workflow.focus('on')
            run.assert_called_with(['caelestia', 'shell', 'notifs', 'enableDnd'], text=True)
            with patch('sys.stdout', new_callable=io.StringIO) as out:
                workflow.focus('status')
                self.assertEqual(out.getvalue(), 'true\n')

    def test_cancelled_screen_selection_never_captures(self):
        with patch.object(workflow.subprocess, 'run', return_value=subprocess.CompletedProcess([], 1, '', '')), \
                patch.object(workflow, 'run') as capture:
            self.assertIsNone(workflow.capture_region())
        capture.assert_not_called()

    def test_failed_screen_selector_is_reported(self):
        with patch.object(workflow.subprocess, 'run', return_value=subprocess.CompletedProcess([], 2, '', 'display unavailable')):
            with self.assertRaises(RuntimeError):
                workflow.capture_region()

    def test_capture_supports_negative_monitor_coordinates(self):
        with patch.object(workflow.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, '-1920,20 640x480\n', '')), \
                patch.object(workflow, 'run', return_value=subprocess.CompletedProcess([], 0, b'png', b'')) as capture:
            self.assertEqual(workflow.capture_region(), b'png')
        capture.assert_called_once_with(['grim', '-g', '-1920,20 640x480', '-'])

    def test_missing_language_data_produces_a_useful_error(self):
        with patch.object(workflow, 'available_languages', return_value=['eng']):
            with self.assertRaisesRegex(ValueError, 'not installed: mon'):
                workflow.ocr_settings('eng+mon')

    def test_blank_ocr_preserves_clipboard(self):
        args = argparse.Namespace(list_languages=False, check=False, language=None, image=None, stdout=False)
        with patch.object(workflow, 'ocr_settings', return_value=('eng', 6)), \
                patch.object(workflow, 'capture_region', return_value=b'png'), \
                patch.object(workflow, 'recognize', return_value=''), \
                patch.object(workflow, 'run') as copy, patch.object(workflow, 'notify'):
            workflow.ocr(args)
        copy.assert_not_called()

    def test_unicode_ocr_is_copied_without_shell_evaluation(self):
        args = argparse.Namespace(list_languages=False, check=False, language=None, image=None, stdout=False)
        text = 'Сайн уу\n$(touch not-a-command)'
        with patch.object(workflow, 'ocr_settings', return_value=('eng', 6)), \
                patch.object(workflow, 'capture_region', return_value=b'png'), \
                patch.object(workflow, 'recognize', return_value=text), \
                patch.object(workflow, 'run') as copy, patch.object(workflow, 'notify'):
            workflow.ocr(args)
        copy.assert_called_once_with(['wl-copy', '--type', 'text/plain;charset=utf-8'], input=text.encode())


if __name__ == '__main__':
    unittest.main(verbosity=2)
