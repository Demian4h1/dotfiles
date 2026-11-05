import configparser
import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import desktop_theme as theme
import desktop_bar as bar
import desktop_workspaces as workspaces


class FakeFeed:
    error = None
    def __init__(self, *args): pass
    def start(self): pass
    def stop(self): pass


class FakeChild:
    pid = 999999
    def __init__(self, callback=None, failed=False):
        self.callback = callback
        self.done = failed
    def poll(self): return 1 if self.done else None
    def terminate(self): self.done = True
    def kill(self): self.done = True
    def wait(self, **kwargs):
        if self.callback:
            self.callback()
        self.done = True
        return 0


class DesktopThemeBarTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name)
        self.shells = [self.home / 'active/shell.json', self.home / 'preset/shell.json']
        self.original = {'bar': {'persistent': True, 'entries': [{'id': 'power', 'enabled': True}]},
                         'border': {'thickness': 4, 'rounding': 14, 'smoothing': 12},
                         'lock': {'enableFprint': True}, 'launcher': {'maxShown': 5}}
        for path in self.shells:
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps(self.original))
        self.config = self.home / 'waybar.json'
        self.config.write_text('{"name":"clean-desktop"}')
        self.preference = self.home / 'bar.json'
        self.preference.write_text('{"enabled":true,"restoreCaelestiaBar":true}')
        self.overrides = patch.multiple(bar, STATE=self.home / 'state', SHELL_FILES=self.shells, FALLBACK=self.home / 'fallback.json', CONFIG=self.config, PREFERENCE=self.preference)
        self.overrides.start()

    def tearDown(self):
        self.overrides.stop()
        self.temp.cleanup()

    def test_handoff_and_restore_preserve_other_settings_and_later_edits(self):
        saved = bar.snapshot_view()
        bar.change_view(saved, hide=True)
        for path in self.shells:
            data = json.loads(path.read_text())
            self.assertEqual(data['bar']['excludedScreens'], ['^.*$'])
            self.assertTrue(data['bar']['entries'][0]['enabled'])
            data['launcher']['maxShown'] = 7
            path.write_text(json.dumps(data))
        bar.change_view(saved, hide=False)
        for path in self.shells:
            data = json.loads(path.read_text())
            self.assertEqual(data['bar'], self.original['bar'])
            self.assertEqual(data['border'], self.original['border'])
            self.assertEqual(data['launcher']['maxShown'], 7)
            self.assertEqual(data['lock'], self.original['lock'])

    def test_handoff_rejects_unexpected_paths_before_writing(self):
        saved = bar.snapshot_view()
        saved.append({**saved[0], 'path': str(self.home / 'unexpected.json')})
        before = [p.read_bytes() for p in self.shells]
        with self.assertRaises(ValueError): bar.change_view(saved, hide=True)
        self.assertEqual(before, [p.read_bytes() for p in self.shells])

    def test_hidden_git_snapshot_recovers_without_runtime_cache(self):
        saved = bar.snapshot_view()
        bar.FALLBACK.write_text(json.dumps([{key: value for key, value in item.items() if key != 'path'} for item in saved]))
        bar.change_view(saved, hide=True)
        self.assertFalse((bar.STATE / 'view-before.json').exists())
        bar.recover_view()
        self.assertEqual(json.loads(self.shells[0].read_text()), self.original)

    def test_layer_readiness_requires_the_matching_waybar_process(self):
        self.assertFalse(bar.layer_visible({'levels': [{'namespace': 'waybar', 'pid': 8}]}, 7))
        self.assertFalse(bar.layer_visible({'namespace': 'caelestia-drawers', 'pid': 7}, 7))
        self.assertTrue(bar.layer_visible({'monitor': {'levels': [[{'namespace': 'waybar', 'pid': 7}]]}}, 7))

    def test_layer_readiness_uses_the_configured_name_as_namespace(self):
        namespaces = bar.layer_names({'name': 'clean-desktop'})
        self.assertEqual(namespaces, {'clean-desktop'})
        self.assertTrue(bar.layer_visible({'eDP-1': {'levels': {'2': [{'namespace': 'clean-desktop', 'pid': 7}]}}}, 7, namespaces))
        self.assertFalse(bar.layer_visible({'namespace': 'clean-desktop', 'pid': 8}, 7, namespaces))
        self.assertFalse(bar.layer_visible({'namespace': 'waybar', 'pid': 7}, 7, namespaces))

    def test_layer_names_cover_default_and_multiple_bar_configs(self):
        self.assertEqual(bar.layer_names({}), {'waybar'})
        self.assertEqual(bar.layer_names([{'name': 'clean-desktop'}, {}]), {'clean-desktop', 'waybar'})

    def test_unavailable_ipc_never_launches_or_hides_the_bar(self):
        with patch.object(bar, 'hypr_json', side_effect=RuntimeError('offline')), \
                patch.object(bar.subprocess, 'Popen') as launch:
            with self.assertRaises(RuntimeError): bar.start()
        launch.assert_not_called()
        self.assertFalse(bar.STATE.exists())
        self.assertEqual(json.loads(self.shells[0].read_text()), self.original)

    def run_service(self, child):
        with patch.object(bar, 'hypr_json', side_effect=lambda endpoint: [] if endpoint == 'monitors' else {'namespace': 'clean-desktop', 'pid': child.pid}), \
                patch.object(bar, 'WorkspaceFeed', FakeFeed), \
                patch.object(bar.subprocess, 'Popen', return_value=child), \
                patch.object(bar.signal, 'signal'), \
                patch.object(bar, 'process_record', side_effect=lambda pid: {'pid': pid, 'start': 'fixture'}):
            bar.run()

    def test_failed_waybar_start_retains_caelestia(self):
        self.run_service(FakeChild(failed=True))
        self.assertEqual(json.loads(self.shells[0].read_text()), self.original)
        self.assertEqual(bar.read_json(bar.STATE / 'status.json')['phase'], 'error')

    def test_successful_layer_handoff_restores_caelestia_after_exit(self):
        def while_running():
            self.assertEqual(json.loads(self.shells[0].read_text())['bar']['excludedScreens'], ['^.*$'])
        self.run_service(FakeChild(callback=while_running))
        self.assertEqual(json.loads(self.shells[0].read_text()), self.original)
        self.assertFalse((bar.STATE / 'view-before.json').exists())
        self.assertFalse((bar.STATE / 'supervisor.json').exists())

    def assert_caelestia_hidden(self):
        for path in self.shells:
            data = json.loads(path.read_text())
            self.assertEqual(data['bar']['excludedScreens'], ['^.*$'])
            self.assertEqual(data['border'], {'thickness': 0, 'rounding': 0, 'smoothing': 0})
        self.assertFalse((bar.STATE / 'view-before.json').exists())

    def test_permanent_mode_keeps_caelestia_hidden_after_exit(self):
        self.preference.write_text('{"enabled":true,"restoreCaelestiaBar":false}')
        self.run_service(FakeChild())
        self.assert_caelestia_hidden()

    def test_permanent_mode_keeps_caelestia_hidden_after_failed_start(self):
        self.preference.write_text('{"enabled":true,"restoreCaelestiaBar":false}')
        self.run_service(FakeChild(failed=True))
        self.assert_caelestia_hidden()

    def test_process_ownership_rejects_pid_reuse_and_unrelated_commands(self):
        args = Path('/proc/self/cmdline').read_bytes().decode().split('\0')
        record = bar.process_record(os.getpid())
        self.assertTrue(bar.owned_process(record, args[0]))
        self.assertFalse(bar.owned_process({**record, 'start': 'not-this-process'}, args[0]))
        self.assertFalse(bar.owned_process(record, '/some/unrelated/config'))

    def test_unverifiable_live_process_does_not_restore_files_or_receive_signals(self):
        bar.STATE.mkdir()
        bar.write_json(bar.STATE / 'supervisor.json', {'pid': 999999, 'start': 'fixture'})
        bar.write_json(bar.STATE / 'waybar.json', {'pid': 999998, 'start': 'fixture'})
        before = [p.read_bytes() for p in self.shells]
        with patch.object(bar, 'owned_process', return_value=False), \
                patch.object(bar, 'hypr_json', side_effect=RuntimeError('offline')), patch.object(bar.os, 'kill') as kill:
            with self.assertRaisesRegex(RuntimeError, 'cannot be verified'): bar.stop()
        kill.assert_not_called()
        self.assertEqual(before, [p.read_bytes() for p in self.shells])

    def test_failed_stop_does_not_disable_future_startup(self):
        preference = self.home / 'preference.json'
        preference.write_text('{"enabled":true}')
        with patch.object(bar, 'PREFERENCE', preference), patch.object(sys, 'argv', ['desktop-bar', 'disable']), \
                patch.object(bar, 'stop', side_effect=RuntimeError('not stopped')):
            self.assertEqual(bar.main(), 1)
        self.assertTrue(json.loads(preference.read_text())['enabled'])

    def test_file_write_failure_rolls_back_existing_and_new_files(self):
        a, b, new = [self.home / name for name in ['a', 'b', 'new']]
        a.write_text('old a'); b.write_text('old b')
        original = theme.atomic_write
        def fail_b(path, text, mode=None):
            if path == b: raise OSError('simulated write failure')
            original(path, text, mode)
        with patch.object(theme, 'atomic_write', side_effect=fail_b):
            with self.assertRaises(OSError): theme.write_files({a: 'new a', new: 'created', b: 'new b'})
        self.assertEqual(a.read_text(), 'old a')
        self.assertEqual(b.read_text(), 'old b')
        self.assertFalse(new.exists())

    def test_theme_render_preserves_preferences_and_never_targets_wallpapers(self):
        config = self.home / '.config'
        (config / 'foot').mkdir(parents=True)
        (config / 'foot/foot.ini').write_text('shell=fish\nfont=Custom Font:size=11\n[colors-dark]\nalpha=1.0\n')
        (config / 'caelestia').mkdir()
        (config / 'caelestia/hypr-vars.lua').write_text('return {activeWindowBorderColour="rgba(abcdef99)",inactiveWindowBorderColour="rgba(abcdef33)",windowRounding=10,browser="zen-browser"}')
        files = theme.render(theme.profiles()[1], home=self.home)
        self.assertFalse(any('wallpaper' in str(path).lower() or path.name == 'user.js' for path in files))
        self.assertIn('font=Custom Font:size=11', files[config / 'foot/foot.ini'])
        self.assertIn('browser="zen-browser"', files[config / 'caelestia/hypr-vars.lua'])
        self.assertIn('windowRounding=10', files[config / 'caelestia/hypr-vars.lua'])
        self.assertFalse((self.home / '.local').exists(), 'Render must not apply files')

    def test_palette_data_cannot_inject_lua_keys(self):
        root = self.home / 'themes'
        (root / 'profiles').mkdir(parents=True)
        profile = copy.deepcopy(theme.profiles()[0])
        profile['scheme']['colours']['bad;os.execute()'] = '123456'
        (root / 'profiles/bad.json').write_text(json.dumps(profile))
        with self.assertRaisesRegex(ValueError, 'Invalid palette role'): theme.profiles(root)

    def wallpaper_fixture(self):
        image = self.home / 'Pictures/new.png'
        image.parent.mkdir(parents=True)
        Image.new('RGB', (32, 18), '#151c2a').save(image)
        return image

    def test_wallpaper_switch_keeps_authored_palette_and_updates_native_state(self):
        image = self.wallpaper_fixture()
        scheme = self.home / '.local/state/caelestia/scheme.json'
        profile = next(p for p in theme.profiles() if p['id'] == 'cyberpunk')
        theme.apply_files({scheme: json.dumps(profile['scheme'])}, image, home=self.home)
        state = scheme.parent / 'wallpaper'
        self.assertEqual(json.loads(scheme.read_text()), profile['scheme'])
        self.assertEqual((state / 'current').readlink(), image)
        self.assertEqual((state / 'path.txt').read_text(), str(image))
        self.assertTrue((state / 'thumbnail.jpg').is_symlink())
        with Image.open(state / 'thumbnail.jpg') as thumbnail:
            thumbnail.verify()

    def test_failed_wallpaper_install_restores_palette_and_previous_links(self):
        image = self.wallpaper_fixture()
        state = self.home / '.local/state/caelestia/wallpaper'
        state.mkdir(parents=True)
        (state / 'current').symlink_to('previous.jpg')
        (state / 'thumbnail.jpg').symlink_to('previous-thumb.jpg')
        (state / 'path.txt').write_text('previous.jpg')
        scheme = state.parent / 'scheme.json'
        scheme.write_text('old palette')
        new = state.parent / 'new.txt'
        before = {p: theme.snapshot_file(p) for p in [scheme, new, *state.iterdir()]}
        original = theme.atomic_write
        def fail_path(path, text, mode=None):
            if path == state / 'path.txt': raise OSError('simulated wallpaper failure')
            original(path, text, mode)
        with patch.object(theme, 'atomic_write', side_effect=fail_path):
            with self.assertRaises(OSError):
                theme.apply_files({scheme: 'new palette', new: 'new'}, image, home=self.home)
        self.assertEqual(before, {p: theme.snapshot_file(p) for p in before})

    def test_invalid_image_fails_before_any_palette_write(self):
        image = self.home / 'broken.png'
        image.write_text('not an image')
        scheme = self.home / 'scheme.json'
        scheme.write_text('previous')
        with self.assertRaises(OSError):
            theme.apply_files({scheme: 'new'}, image, home=self.home)
        self.assertEqual(scheme.read_text(), 'previous')
        self.assertFalse((self.home / '.local/state/caelestia/wallpaper').exists())

    def test_wallpaper_paths_support_home_override_and_missing_file_errors(self):
        image = self.wallpaper_fixture()
        profile = {'wallpaper': '~/Pictures/new.png'}
        self.assertEqual(theme.wallpaper_for(profile, home=self.home), image)
        self.assertEqual(theme.wallpaper_for({'wallpaper': '~/missing.png'}, home=self.home, override=image), image)
        with self.assertRaisesRegex(ValueError, 'missing or unsupported'):
            theme.wallpaper_for({'wallpaper': '~/missing.png'}, home=self.home)

    def test_keep_wallpaper_cli_applies_only_colors(self):
        with patch.object(sys, 'argv', ['desktop-theme', '--set', 'cyberpunk', '--keep-wallpaper', '--no-reload']), \
                patch.object(theme, 'apply') as apply:
            self.assertEqual(theme.main(), 0)
        self.assertEqual(apply.call_args.args[0]['id'], 'cyberpunk')
        self.assertFalse(apply.call_args.kwargs['change_wallpaper'])

    def test_wallpaper_picker_changes_only_image_and_finds_nested_images(self):
        import desktop_tools
        root = self.home / 'Pictures/Wallpapers'
        selected = root / 'HyDE/nord/forest.PNG'
        selected.parent.mkdir(parents=True)
        Image.new('RGB', (32, 18), 'green').save(selected)
        (root / 'collection.json').write_text('{}')
        hidden = root / '.hidden'
        hidden.mkdir()
        Image.new('RGB', (32, 18), 'red').save(hidden / 'secret.png')
        scheme = self.home / '.local/state/caelestia/scheme.json'
        scheme.parent.mkdir(parents=True)
        scheme.write_text('keep existing colors')
        with patch.object(desktop_tools, 'choose', return_value=0) as choose:
            theme.pick_wallpaper(home=self.home)
        self.assertEqual(choose.call_args.args[0], ['HyDE/nord/forest.PNG'])
        self.assertEqual(scheme.read_text(), 'keep existing colors')
        state = scheme.parent / 'wallpaper'
        self.assertEqual((state / 'current').resolve(), selected)
        self.assertEqual((state / 'path.txt').read_text(), str(selected))
        self.assertTrue((state / 'thumbnail.jpg').is_file())

    def test_cancelled_wallpaper_picker_leaves_state_untouched(self):
        import desktop_tools
        root = self.home / 'Pictures/Wallpapers'
        root.mkdir(parents=True)
        Image.new('RGB', (32, 18), 'blue').save(root / 'test.jpg')
        with patch.object(desktop_tools, 'choose', return_value=None), \
                patch.object(theme, 'apply_files') as apply:
            theme.pick_wallpaper(home=self.home)
        apply.assert_not_called()
        self.assertFalse((self.home / '.local/state/caelestia').exists())

    def test_wallpaper_profiles_stay_distinct_and_ashen_keeps_current_wallpaper(self):
        profiles = theme.profiles()
        self.assertEqual(len(profiles), 8)
        images = [theme.wallpaper_for(p) for p in profiles if p.get('wallpaper')]
        self.assertEqual(len(images), 7)
        self.assertEqual(len(set(images)), 7)
        self.assertIn('cyberpunk', [p['id'] for p in profiles])
        self.assertIsNone(theme.wallpaper_for(next(p for p in profiles if p['id'] == 'ashen')))

    def test_cancelled_theme_picker_does_not_apply(self):
        import desktop_tools
        with patch.object(sys, 'argv', ['desktop-theme']), patch.object(desktop_tools, 'choose', return_value=None), \
                patch.object(theme, 'apply') as apply:
            self.assertEqual(theme.main(), 0)
        apply.assert_not_called()

    def test_workspace_numbers_follow_the_focused_monitor(self):
        rows = workspaces.workspace_rows([{'activeWorkspace': {'id': 2}}, {'focused': True, 'activeWorkspace': {'id': 7}}],
                                         [{'id': 2, 'windows': 3}, {'id': 7, 'windows': 1}])
        self.assertEqual(rows[7]['class'], 'active')
        self.assertEqual(rows[2]['class'], 'occupied')
        self.assertEqual(rows[8]['class'], 'empty')

    def test_numbered_workspace_names_work_when_ipc_omits_ids(self):
        rows = workspaces.workspace_rows([{'focused': True, 'activeWorkspace': {'name': '6'}}],
                                         [{'name': '6', 'windows': 4}, {'name': '7', 'windows': 1}])
        self.assertEqual(rows[6]['class'], 'active')
        self.assertEqual(rows[7]['class'], 'occupied')

    def test_incomplete_workspace_records_do_not_stop_the_bar_feed(self):
        def query(endpoint):
            if endpoint == 'monitors':
                return [None, {'focused': True, 'activeWorkspace': {'id': 6}}]
            return [None, {'windows': 2}, {'name': 'special:dropdown', 'windows': 1},
                    {'id': 7, 'windows': 1}, {'id': 8, 'windows': None}]
        feed = workspaces.WorkspaceFeed(query, lambda: self.fail('The bar should stay running'),
                                        cache=self.home / 'partial-workspaces')
        feed.publish()
        self.assertEqual(len(list(feed.cache.iterdir())), 9)
        self.assertEqual(json.loads((feed.cache / '6.jsonl').read_text())['class'], 'active')
        self.assertEqual(json.loads((feed.cache / '7.jsonl').read_text())['class'], 'occupied')
        self.assertEqual(json.loads((feed.cache / '8.jsonl').read_text())['class'], 'empty')

    def test_real_workspace_ids_take_precedence_over_numeric_names(self):
        rows = workspaces.workspace_rows([{'focused': True, 'activeWorkspace': {'id': 12, 'name': '2'}}],
                                         [{'id': 12, 'name': '2', 'windows': 1}])
        self.assertEqual(rows[2]['class'], 'empty')

    def test_workspace_click_uses_lua_and_rejects_out_of_range_numbers(self):
        with patch.object(workspaces.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, 'ok\n', '')) as run:
            workspaces.switch(3)
            command = run.call_args.args[0]
            self.assertEqual(command[:2], ['hyprctl', 'dispatch'])
            self.assertEqual(command[2], 'hl.dsp.focus({ workspace = 3 })')
            with self.assertRaises(ValueError): workspaces.switch(0)
            self.assertEqual(run.call_count, 1)

    def test_workspace_cache_updates_only_changed_buttons_and_remains_bounded(self):
        active = [1]
        def query(endpoint):
            return [{'focused': True, 'activeWorkspace': {'id': active[0]}}] if endpoint == 'monitors' else []
        feed = workspaces.WorkspaceFeed(query, lambda: None, cache=self.home / 'workspaces')
        feed.publish()
        before = {p: p.read_bytes() for p in feed.cache.iterdir()}
        feed.publish()
        self.assertEqual(before, {p: p.read_bytes() for p in feed.cache.iterdir()})
        active[0] = 3
        path = feed.cache / '3.jsonl'
        path.write_bytes(b'x' * (1024 * 1024))
        feed.publish()
        self.assertEqual(len(path.read_text().splitlines()), 1)
        self.assertEqual(json.loads(path.read_text())['class'], 'active')


if __name__ == '__main__':
    unittest.main(verbosity=2)
