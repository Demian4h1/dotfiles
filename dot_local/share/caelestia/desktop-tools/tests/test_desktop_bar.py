import configparser
from contextlib import redirect_stderr, redirect_stdout
import copy
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import desktop_palette as palette
import desktop_tools as tools
import desktop_clipboard as clipboard
import desktop_quick as quick
import desktop_launcher as launcher
import desktop_wallpaper_picker as wallpaper_picker
import desktop_bar as bar
import desktop_workspaces as workspaces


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


class DesktopPaletteBarTests(unittest.TestCase):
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
        original = palette.atomic_write
        def fail_b(path, text, mode=None):
            if path == b: raise OSError('simulated write failure')
            original(path, text, mode)
        with patch.object(palette, 'atomic_write', side_effect=fail_b):
            with self.assertRaises(OSError): palette.write_files({a: 'new a', new: 'created', b: 'new b'})
        self.assertEqual(a.read_text(), 'old a')
        self.assertEqual(b.read_text(), 'old b')
        self.assertFalse(new.exists())

    def test_palette_render_preserves_preferences_and_never_targets_wallpapers(self):
        config = self.home / '.config'
        (config / 'kitty').mkdir(parents=True)
        kitty_conf = config / 'kitty/kitty.conf'
        kitty_conf.write_text('font_family CaskaydiaCove Nerd Font Mono\nfont_size 12\nshell fish\n')
        (config / 'caelestia').mkdir()
        (config / 'caelestia/hypr-vars.lua').write_text('return {activeWindowBorderColour="rgba(abcdef99)",inactiveWindowBorderColour="rgba(abcdef33)",windowRounding=10,browser="zen-browser"}')
        profile = {'id': 'ember', 'label': 'Ember', 'scheme': palette.ember_scheme()}
        files = palette.render(profile, home=self.home)
        self.assertFalse(any(path.name == 'user.js' or '.local/state/caelestia/wallpaper' in str(path)
                             or 'Pictures' in str(path) for path in files))
        self.assertNotIn(kitty_conf, files)
        self.assertIn('font_family CaskaydiaCove Nerd Font Mono', kitty_conf.read_text())
        self.assertIn(config / 'kitty/theme.conf', files)
        self.assertIn('browser="zen-browser"', files[config / 'caelestia/hypr-vars.lua'])
        self.assertIn('windowRounding=10', files[config / 'caelestia/hypr-vars.lua'])
        self.assertIn('activeWindowBorderColour="rgba(df6124e6)"', files[config / 'caelestia/hypr-vars.lua'])
        self.assertIn('inactiveWindowBorderColour="rgba(36363633)"', files[config / 'caelestia/hypr-vars.lua'])
        self.assertFalse((self.home / '.local').exists(), 'Render must not apply files')

    def test_palette_render_generates_terminal_and_modal_templates(self):
        config = self.home / '.config'
        (config / 'kitty').mkdir(parents=True)
        (config / 'kitty/kitty.conf').write_text('font_family CaskaydiaCove Nerd Font Mono\n')
        (config / 'caelestia').mkdir(exist_ok=True)
        (config / 'caelestia/hypr-vars.lua').write_text(
            'return {activeWindowBorderColour="rgba(00000000)",inactiveWindowBorderColour="rgba(00000000)"}')
        profile = {'id': 'ember', 'label': 'Ember', 'scheme': palette.ember_scheme()}
        colors = profile['scheme']['colours']
        files = palette.render(profile, home=self.home)
        generated = ['caelestia/desktop-tools/wallpaper.rasi',
                     'caelestia/desktop-tools/clipboard.rasi',
                     'caelestia/desktop-tools/actions.rasi',
                     'btop/themes/caelestia.theme', 'starship.toml',
                     'bat/themes/caelestia.tmTheme', 'bat/config',
                     'fish/conf.d/caelestia-colors.fish', 'kitty/theme.conf',
                     'caelestia/schemes/ember/dark/dark.txt']
        for relative in generated:
            path = config / relative
            self.assertIn(path, files)
            self.assertNotIn('{{', files[path])
        scheme_text = files[config / 'caelestia/schemes/ember/dark/dark.txt']
        for name in palette.CAELESTIA_SCHEME_COLOURS:
            self.assertIn(f'{name} {colors[name]}\n', scheme_text)
        self.assertIn('#' + colors['primary'], files[config / 'caelestia/desktop-tools/wallpaper.rasi'])
        self.assertIn('--theme="caelestia"', files[config / 'bat/config'])
        # The v2.9e Waybar owns clean-colors.css and Sherlock uses its shipped
        # default theme, so palette rendering must not overwrite either.
        self.assertNotIn(config / 'waybar/clean-colors.css', files)
        self.assertNotIn(config / 'caelestia/desktop-tools/launcher.json', files)
        self.assertIn('theme[main_bg]=#' + colors['surface'], files[config / 'btop/themes/caelestia.theme'])
        self.assertIn('38;2;', files[config / 'fish/conf.d/caelestia-colors.fish'])
        self.assertIn('](#' + colors['primary'] + ')', files[config / 'starship.toml'].lower())
        # Cohesive radii: 8px windows, 5px inner controls; Fuzzel border too.
        self.assertIn('border-radius: 8px;', files[config / 'caelestia/desktop-tools/wallpaper.rasi'])
        self.assertIn('border-radius: 5px;', files[config / 'caelestia/desktop-tools/wallpaper.rasi'])
        self.assertIn('radius=8', files[config / 'fuzzel/fuzzel.ini'])
        self.assertEqual(palette.template('{{ $red|fg }}|{{ $red|bg }}|{{ $red|bold }}|{{ $red }}',
                                        {'red': '0a0b0c'}),
                         '38;2;10;11;12|48;2;10;11;12|1;38;2;10;11;12|#0a0b0c')
        with self.assertRaisesRegex(ValueError, 'Unresolved'):
            palette.template('{{ $missing }}', {})

    def test_apply_rebuilds_bat_theme_cache(self):
        image = self.wallpaper_fixture()
        profile = palette.wallpaper_profile(image, home=self.home)
        with patch.object(palette, 'STATE', self.home / 'state'), \
                patch.object(palette, 'render', return_value={}) as render, \
                patch.object(palette, 'apply_files') as apply_files, \
                patch.object(palette, 'rebuild_bat_cache') as rebuild, \
                redirect_stdout(io.StringIO()):
            palette.apply(profile, reload=False)
        render.assert_called_once_with(profile, wallpaper=image.resolve())
        apply_files.assert_called_once_with({}, image.resolve())
        rebuild.assert_called_once_with()

    def test_apply_reloads_bar_kitty_and_hyprland_when_requested(self):
        image = self.wallpaper_fixture()
        profile = palette.wallpaper_profile(image, home=self.home)
        with patch.object(palette, 'STATE', self.home / 'state'), \
                patch.object(palette, 'render', return_value={}), \
                patch.object(palette, 'apply_files'), \
                patch.object(palette, 'rebuild_bat_cache'), \
                patch.object(palette, 'reload_kitty') as reload_kitty, \
                patch.object(palette.subprocess, 'run',
                             return_value=subprocess.CompletedProcess([], 0, '', '')) as run, \
                patch('desktop_bar.reload_style') as reload_style, \
                redirect_stdout(io.StringIO()):
            palette.apply(profile, reload=True)
        reload_style.assert_called_once_with()
        reload_kitty.assert_called_once_with()
        run.assert_called_once_with(['hyprctl', 'reload'], capture_output=True, text=True, timeout=5)

    def test_reload_kitty_signals_running_kitty(self):
        with patch.object(palette.subprocess, 'run',
                          return_value=subprocess.CompletedProcess([], 0, '', '')) as run:
            palette.reload_kitty()
        run.assert_called_once_with(['pkill', '-SIGUSR1', '-x', 'kitty'], capture_output=True, timeout=5)
        with patch.object(palette.subprocess, 'run', side_effect=OSError('no pkill')):
            palette.reload_kitty()

    def test_kitty_theme_uses_fixed_ember_colours(self):
        colors = palette.EMBER_COLOURS
        theme = palette.kitty_theme(colors)
        self.assertIn('Generated from the Ember palette', theme)
        self.assertIn('background              #' + colors['surface'], theme)
        self.assertIn('foreground              #' + colors['onSurface'], theme)
        self.assertIn('cursor                  #' + colors['primary'], theme)
        self.assertIn('url_color               #' + colors['primary'], theme)
        self.assertIn('color1                  #' + colors['term1'], theme)
        self.assertIn('color4                  #' + colors['term4'], theme)
        self.assertIn('color15                 #' + colors['term15'], theme)
        self.assertFalse(any(line.strip().startswith('background_opacity') for line in theme.splitlines()))

    def test_render_always_uses_fixed_ember_kitty_theme(self):
        image = self.wallpaper_fixture()
        profile = palette.wallpaper_profile(image, home=self.home)
        config = self.home / '.config'
        (config / 'kitty').mkdir(parents=True)
        (config / 'kitty/kitty.conf').write_text('font_family JetBrainsMono Nerd Font\n')
        (config / 'caelestia').mkdir(parents=True)
        (config / 'caelestia/hypr-vars.lua').write_text(
            'return {activeWindowBorderColour="rgba(00000000)",inactiveWindowBorderColour="rgba(00000000)"}')
        files = palette.render(profile, home=self.home, wallpaper=image)
        self.assertNotIn(self.home / '.cache/wal/colors-kitty.conf', files)
        self.assertNotIn(self.home / '.cache/wal/colors.json', files)
        self.assertIn(config / 'kitty/theme.conf', files)
        self.assertEqual(files[config / 'kitty/theme.conf'],
                         palette.kitty_theme(palette.EMBER_COLOURS))
        self.assertFalse(hasattr(palette, 'extract_pywal_colours'))

    def test_rebuild_bat_cache_runs_and_reports_failures(self):
        with patch.object(palette.shutil, 'which', return_value='/usr/bin/bat'), \
                patch.object(palette.subprocess, 'run',
                             return_value=subprocess.CompletedProcess([], 0, '', '')) as run:
            palette.rebuild_bat_cache()
        run.assert_called_once_with(['bat', 'cache', '--build'], capture_output=True, text=True, timeout=60)
        with patch.object(palette.shutil, 'which', return_value=None), \
                patch.object(palette.subprocess, 'run') as run:
            palette.rebuild_bat_cache()
        run.assert_not_called()
        error = io.StringIO()
        with patch.object(palette.shutil, 'which', return_value='/usr/bin/bat'), \
                patch.object(palette.subprocess, 'run',
                             return_value=subprocess.CompletedProcess([], 1, '', 'bad cache')), \
                redirect_stderr(error):
            palette.rebuild_bat_cache()
        self.assertIn('Bat theme cache was not rebuilt: bad cache', error.getvalue())

    def test_ember_palette_is_fixed_complete_and_readable(self):
        scheme = palette.ember_scheme()
        self.assertEqual(scheme['name'], 'ember')
        self.assertEqual(scheme['colours']['surface'], '0b0c0c')
        self.assertEqual(scheme['colours']['onSurface'], 'ebe9e4')
        self.assertEqual(scheme['colours']['surfaceContainerLow'], '141413')
        self.assertEqual(scheme['colours']['surfaceContainer'], '1d1c1a')
        self.assertEqual(scheme['colours']['onSurfaceVariant'], 'a39e96')
        self.assertEqual(scheme['colours']['primary'], 'df6124')
        self.assertEqual(scheme['colours']['primaryContainer'], '3a2117')
        self.assertEqual(scheme['colours']['outlineVariant'], '363636')
        self.assertEqual(scheme['colours']['error'], 'e46876')
        self.assertEqual(set(scheme['colours']), set(palette.EMBER_COLOURS))
        for name, value in scheme['colours'].items():
            self.assertRegex(value, r'^[0-9a-f]{6}$', name)
        self.assertEqual(len(palette.CAELESTIA_SCHEME_COLOURS), 95)
        for name in palette.CAELESTIA_SCHEME_COLOURS:
            self.assertIn(name, scheme['colours'])

        def luminance(value):
            channels = [int(value[index:index + 2], 16) / 255 for index in (0, 2, 4)]
            channels = [channel / 12.92 if channel <= 0.04045
                        else ((channel + 0.055) / 1.055) ** 2.4 for channel in channels]
            return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]

        def contrast(first, second):
            high, low = sorted((luminance(first), luminance(second)), reverse=True)
            return (high + 0.05) / (low + 0.05)

        colours = scheme['colours']
        self.assertGreaterEqual(contrast(colours['onSurface'], colours['surface']), 7)
        self.assertGreaterEqual(contrast(colours['onSurfaceVariant'], colours['surface']), 4.5)
        self.assertGreaterEqual(contrast(colours['primary'], colours['surface']), 4.5)
        self.assertGreaterEqual(contrast(colours['error'], colours['surface']), 4.5)
        mutated = palette.ember_scheme()
        mutated['colours']['surface'] = '000000'
        self.assertEqual(palette.ember_scheme()['colours']['surface'], '0b0c0c')

    def wallpaper_fixture(self):
        image = self.home / 'Pictures/new.png'
        image.parent.mkdir(parents=True)
        Image.new('RGB', (32, 18), '#151c2a').save(image)
        return image

    def test_wallpaper_switch_keeps_ember_palette_and_updates_native_state(self):
        image = self.wallpaper_fixture()
        scheme_path = self.home / '.local/state/caelestia/scheme.json'
        scheme = palette.ember_scheme()
        palette.apply_files({scheme_path: json.dumps(scheme)}, image, home=self.home)
        state = scheme_path.parent / 'wallpaper'
        self.assertEqual(json.loads(scheme_path.read_text()), scheme)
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
        before = {p: palette.snapshot_file(p) for p in [scheme, new, *state.iterdir()]}
        original = palette.atomic_write
        def fail_path(path, text, mode=None):
            if path == state / 'path.txt': raise OSError('simulated wallpaper failure')
            original(path, text, mode)
        with patch.object(palette, 'atomic_write', side_effect=fail_path):
            with self.assertRaises(OSError):
                palette.apply_files({scheme: 'new palette', new: 'new'}, image, home=self.home)
        self.assertEqual(before, {p: palette.snapshot_file(p) for p in before})

    def test_invalid_image_fails_before_any_palette_write(self):
        image = self.home / 'broken.png'
        image.write_text('not an image')
        scheme = self.home / 'scheme.json'
        scheme.write_text('previous')
        with self.assertRaises(OSError):
            palette.apply_files({scheme: 'new'}, image, home=self.home)
        self.assertEqual(scheme.read_text(), 'previous')
        self.assertFalse((self.home / '.local/state/caelestia/wallpaper').exists())

    def test_wallpaper_paths_support_home_override_and_missing_file_errors(self):
        image = self.wallpaper_fixture()
        profile = {'wallpaper': '~/Pictures/new.png'}
        self.assertEqual(palette.wallpaper_for(profile, home=self.home), image)
        self.assertEqual(palette.wallpaper_for({'wallpaper': '~/missing.png'}, home=self.home, override=image), image)
        with self.assertRaisesRegex(ValueError, 'missing or unsupported'):
            palette.wallpaper_for({'wallpaper': '~/missing.png'}, home=self.home)

    def test_removed_theme_picker_options_are_rejected(self):
        error = io.StringIO()
        with patch.object(sys, 'argv', ['desktop-wallpaper', '--set', 'cyberpunk']), \
                patch.object(palette, 'apply') as apply, redirect_stderr(error):
            with self.assertRaises(SystemExit) as raised:
                palette.main()
        self.assertEqual(raised.exception.code, 2)
        apply.assert_not_called()
        with patch.object(sys, 'argv', ['desktop-wallpaper']), \
                patch.object(palette, 'apply') as apply, redirect_stderr(io.StringIO()):
            self.assertEqual(palette.main(), 2)
        apply.assert_not_called()

    def test_wallpaper_picker_delegates_to_quickshell_carousel(self):
        root = self.home / 'Pictures/Wallpapers'
        selected = root / 'Best/HyDE/nord/forest.PNG'
        selected.parent.mkdir(parents=True)
        Image.new('RGB', (32, 18), 'green').save(selected)
        (root / 'Outside/best.png').parent.mkdir(parents=True)
        Image.new('RGB', (32, 18), 'gray').save(root / 'Outside/best.png')
        (root / 'Best/collection.json').write_text('{}')
        hidden = root / 'Best/.hidden'
        hidden.mkdir()
        Image.new('RGB', (32, 18), 'red').save(hidden / 'secret.png')
        with patch.object(wallpaper_picker, 'open_picker') as open_picker:
            palette.pick_wallpaper(home=self.home)
        open_picker.assert_called_once_with(images=[selected.resolve()], home=self.home)
        with self.assertRaisesRegex(ValueError, 'Add wallpaper images'):
            palette.pick_wallpaper(home=self.home / 'empty')
        with patch.object(sys, 'argv', ['desktop-wallpaper', '--pick-wallpaper']), \
                patch.object(wallpaper_picker, 'open_picker') as picker, \
                patch.object(palette, 'wallpaper_images', return_value=[selected]):
            self.assertEqual(palette.main(), 0)
        picker.assert_called_once_with(images=[selected], home=palette.HOME)

    def test_wallpaper_card_caches_thumbnail_and_regenerates_when_changed(self):
        image = self.home / 'Pictures/sample.png'
        image.parent.mkdir(parents=True)
        Image.new('RGB', (64, 48), '#203040').save(image)
        card = palette.wallpaper_card(image, home=self.home)
        self.assertEqual(palette.wallpaper_card(image, home=self.home), card)
        self.assertEqual(card.parent, self.home / '.cache/caelestia/wallpapers/deck')
        accent = tuple(int(palette.EMBER_COLOURS['primary'][index:index + 2], 16)
                       for index in (0, 2, 4))
        with Image.open(card) as rendered:
            self.assertEqual(rendered.size, (480, 270))
            self.assertEqual(rendered.convert('RGB').getpixel((10, 265)), accent)
            self.assertEqual(rendered.convert('RGB').getpixel((240, 100)), (0x20, 0x30, 0x40))
        stat = image.stat()
        Image.new('RGB', (64, 48), '#405060').save(image)
        os.utime(image, ns=(stat.st_atime_ns, stat.st_mtime_ns + 1_000_000_000))
        self.assertEqual(palette.wallpaper_card(image, home=self.home), card)
        with Image.open(card) as rendered:
            self.assertEqual(rendered.convert('RGB').getpixel((240, 100)), (0x40, 0x50, 0x60))

    def test_wallpaper_card_failures_are_nonfatal(self):
        broken = self.home / 'Pictures/broken.png'
        broken.parent.mkdir(parents=True)
        broken.write_text('not an image')
        self.assertIsNone(palette.wallpaper_card(broken, home=self.home))
        self.assertIsNone(palette.wallpaper_card(self.home / 'Pictures/missing.png', home=self.home))

    def test_rofi_select_forwards_icon_options_and_handles_results(self):
        with patch.object(tools.subprocess, 'run',
                          return_value=subprocess.CompletedProcess([], 0, '2\n', '')) as run:
            index = tools.rofi_select(['a', 'b', 'c'], self.home / 'palette.rasi', 'Prompt', 'Message',
                                      icons=True, query='b')
        self.assertEqual(index, 2)
        command = run.call_args.args[0]
        self.assertIn('-show-icons', command)
        self.assertEqual(command[command.index('-icon-theme') + 1], 'Papirus-Dark')
        self.assertEqual(command[command.index('-fallback-icon-themes') + 1], 'Papirus,Adwaita,hicolor')
        self.assertEqual(command[command.index('-filter') + 1], 'b')
        self.assertEqual(run.call_args.kwargs['input'], 'a\nb\nc')
        cases = [(1, '', None), (-15, '', None), (0, 'x\n', ValueError), (0, '9\n', ValueError), (2, '', RuntimeError)]
        for code, output, error in cases:
            with self.subTest(code=code, output=output):
                completed = subprocess.CompletedProcess([], code, output, 'broken')
                with patch.object(tools.subprocess, 'run', return_value=completed):
                    if error is None:
                        self.assertIsNone(tools.rofi_select(['a'], self.home / 't', 'P', 'M'))
                    else:
                        with self.assertRaises(error):
                            tools.rofi_select(['a'], self.home / 't', 'P', 'M')

    def test_wallpaper_cycle_advances_and_wraps_through_best_images(self):
        root = self.home / 'Pictures/Wallpapers/Best'
        root.mkdir(parents=True)
        first = root / 'a.png'
        second = root / 'b.png'
        for path, color in [(first, 'red'), (second, 'green')]:
            Image.new('RGB', (32, 18), color).save(path)
        with patch.object(palette, 'get_wallpaper', return_value=str(second)), \
                patch.object(palette, 'apply') as apply:
            palette.cycle_wallpaper(home=self.home)
        profile = apply.call_args.args[0]
        self.assertEqual(profile['wallpaper'], str(first))
        self.assertEqual(profile['scheme'], palette.ember_scheme())

    def test_from_wallpaper_cli_applies_ember_palette(self):
        image = self.wallpaper_fixture()
        profile = {'id': 'wallpaper', 'label': 'Wallpaper · new'}
        with patch.object(sys, 'argv', ['desktop-wallpaper', '--from-wallpaper', str(image), '--no-reload']), \
                patch.object(palette, 'wallpaper_profile', return_value=profile) as make, \
                patch.object(palette, 'apply') as apply:
            self.assertEqual(palette.main(), 0)
        self.assertEqual(make.call_args.args[0], image)
        apply.assert_called_once_with(profile, reload=False)

    def test_theme_profiles_and_selector_assets_are_removed(self):
        home = Path.home()
        self.assertFalse((home / '.config/caelestia/themes').exists())
        self.assertFalse((home / '.local/bin/desktop-theme').exists())
        self.assertFalse((home / '.local/share/applications/caelestia-themes.desktop').exists())
        self.assertFalse(hasattr(palette, 'profiles'))
        bindings = (home / '.config/caelestia/desktop-tools/wallpaper-bindings.lua').read_text()
        self.assertNotIn('SHIFT + T', bindings)
        self.assertNotIn('desktop-theme', bindings)
        self.assertIn('desktop-wallpaper --pick-wallpaper', bindings)
        menu = (home / '.local/bin/desktop-menu').read_text()
        self.assertNotIn("'Themes'", menu)
        self.assertIn('desktop-wallpaper', menu)
        self.assertFalse((home / '.config/caelestia/launcher').exists())
        self.assertFalse((home / '.config/caelestia/desktop-tools/launcher.json').exists())
        self.assertFalse((home / '.config/caelestia/desktop-tools/templates/sherlock.css').exists())

    def test_wallpaper_cli_dispatches_pick_and_cycle(self):
        with patch.object(sys, 'argv', ['desktop-wallpaper', '--pick-wallpaper']), \
                patch.object(palette, 'pick_wallpaper') as pick:
            self.assertEqual(palette.main(), 0)
        pick.assert_called_once_with()
        with patch.object(sys, 'argv', ['desktop-wallpaper', '--cycle-wallpaper']), \
                patch.object(palette, 'cycle_wallpaper') as cycle:
            self.assertEqual(palette.main(), 0)
        cycle.assert_called_once_with()

    def test_waybar_uses_v29e_original_design(self):
        waybar = Path.home() / '.config/waybar'
        config = (waybar / 'config.jsonc').read_text()
        style = (waybar / 'style.css').read_text()
        colors = (waybar / 'clean-colors.css').read_text()
        self.assertIn('"height": 32', config)
        self.assertIn('"margin-top": 0', config)
        self.assertIn('"margin-left": 0', config)
        self.assertIn('"margin-right": 0', config)
        self.assertIn('"spacing": 0', config)
        self.assertIn('"format": "𒉭"', config)
        self.assertIn('"format-en": ""', config)
        self.assertIn('"clock#date"', config)
        for module in ('custom/system', 'pulseaudio', 'bluetooth',
                       'hyprland/language', 'battery', 'tray', 'idle_inhibitor',
                       'custom/menu', 'mpris', 'hyprland/workspaces',
                       'power-profiles-daemon', 'backlight'):
            self.assertIn('"' + module + '"', config)
        self.assertNotIn('"network"', config)
        for separator in ('custom/separator', 'custom/separator5', 'custom/separator6'):
            self.assertNotIn('"' + separator + '"', config)
        self.assertIn('"custom/separator3"', config)
        self.assertIn('"custom/separator4"', config)
        self.assertIn('"format": " {dynamic}"', config)
        self.assertIn('"format-paused": "󰝛 {dynamic}"', config)
        self.assertIn('"title-len": 20', config)
        self.assertIn('"dynamic-order": ["title", "position", "length"]', config)
        self.assertIn('"icon-size": 13', config)
        self.assertIn('"scroll-step": 5', config)
        self.assertIn('"format": "{icon} {capacity}%"', config)
        self.assertIn('"format-icons": {\n      "activated": "",\n      "deactivated": ""\n    }', config)
        self.assertIn('"format": "󰃠 {percent}%"', config)
        self.assertIn('"format-icons": {\n      "default": "",\n      "performance": "",\n      "balanced": "",\n      "power-saver": ""', config)
        self.assertIn('"dynamic-len": 36', config)
        self.assertIn('"all-outputs": true', config)
        # v2.9e original styling, not the Kanagawa Slate bar.
        self.assertIn('@import "clean-colors.css";', style)
        self.assertIn('JetBrainsMono Nerd Font', style)
        self.assertIn('font-size: 12px;', style)
        self.assertIn('font-weight: 900;', style)
        self.assertIn('#waybar > box {', style)
        self.assertIn('border-radius: 5px;', style)
        self.assertIn('box-shadow: inset 0 0 0 4px @grey, inset 0 0 0 2px #616161;', style)
        self.assertIn('#custom-launcher {', style)
        self.assertIn('Noto Sans Cuneiform', style)
        self.assertIn('#language.us {', style)
        self.assertIn('background-color: @red;', style)
        self.assertIn('#workspaces button.active {', style)
        self.assertIn('#workspaces button.active:hover {', style)
        self.assertIn('#workspaces button.empty.active {', style)
        self.assertIn('#mpris {', style)
        self.assertIn('#mpris.paused {', style)
        self.assertIn('#idle_inhibitor.activated {', style)
        self.assertIn('#power-profiles-daemon.performance {', style)
        self.assertIn('#power-profiles-daemon.power-saver {', style)
        self.assertIn('#battery.critical:not(.charging) {', style)
        self.assertNotIn('animation-name: blink;', style)
        self.assertNotIn('@bar_', style)
        self.assertNotIn('Compact Slate bar', style)
        self.assertNotIn('#7e9cd8', style)
        # Original v2.9e colors (Omarchy background/foreground from the shipped
        # screenshot plus the exact red/grey/blink-fg tokens from style.css).
        self.assertIn('@define-color background #0b0c0c;', colors)
        self.assertIn('@define-color foreground #ebe9e4;', colors)
        self.assertIn('@define-color bg @background;', colors)
        self.assertIn('@define-color fg @foreground;', colors)
        self.assertIn('@define-color red #df6124;', colors)
        self.assertIn('@define-color grey #363636;', colors)
        self.assertIn('@define-color blink-fg #2f4f4f;', colors)
        self.assertNotIn('#1f1f28', colors)
        self.assertNotIn('@bar_', colors)
        self.assertTrue((waybar / 'bob2.svg').is_file())
        self.assertTrue((waybar / 'cava.sh').is_file())

    def test_kitty_zsh_and_fastfetch_follow_pocket_dots_layout(self):
        home = Path.home()
        kitty = (home / '.config/kitty/kitty.conf').read_text()
        for token in [
            'font_family      family="JetBrainsMono Nerd Font"',
            'font_size          12',
            'shell zsh',
            'background_opacity 0.78',
            'hide_window_decorations titlebar-only',
            'window_padding_width 16',
            'cursor_trail 20',
            'include ./theme.conf',
            'fixed Ember',
            'env ZDOTDIR=' + str(home / '.config/caelestia/zsh'),
            'confirm_os_window_close -1',
            'shell_integration enabled no-cursor no-title',
        ]:
            self.assertIn(token, kitty)
        self.assertNotIn('CaskaydiaCove', kitty)
        self.assertNotIn('colors-kitty.conf', kitty)
        self.assertNotIn('wallpaper-derived pywal', kitty)
        self.assertNotIn('shell fish', kitty)
        self.assertNotIn('confirm_os_window_close 0', kitty)
        theme = (home / '.config/kitty/theme.conf').read_text()
        self.assertIn('background              #0b0c0c', theme)
        self.assertIn('foreground              #ebe9e4', theme)
        self.assertIn('cursor                  #df6124', theme)
        self.assertNotIn('#251407', theme)
        zshrc = (home / '.config/caelestia/zsh/.zshrc').read_text()
        self.assertIn('𒉭', zshrc)
        self.assertIn('fastfetch_ws_if_first', zshrc)
        self.assertIn('class == "kitty"', zshrc)
        self.assertIn('PROMPT_CHAR', zshrc)
        for token in [
            'source <(fzf --zsh)',
            'direnv hook zsh',
            "bindkey '^X^E' edit-command-line",
            "zstyle ':completion:*' matcher-list 'm:{a-zA-Z}={A-Za-z}' 'r:|[._-]=* r:|=*'",
            "zstyle ':completion:*' use-cache on",
            "zstyle ':completion:*' cache-path ",
            'ZSH_PLUGINS="${ZDOTDIR:-$HOME/.config/caelestia/zsh}/plugins"',
            '_prompt_tool_version',
            'zsh-autosuggestions/zsh-autosuggestions.zsh',
            'zsh-syntax-highlighting/zsh-syntax-highlighting.zsh',
        ]:
            self.assertIn(token, zshrc)
        self.assertLess(zshrc.index('zsh-autosuggestions/zsh-autosuggestions.zsh'),
                        zshrc.index('zsh-syntax-highlighting/zsh-syntax-highlighting.zsh'))
        plugins = home / '.config/caelestia/zsh/plugins'
        self.assertTrue((plugins / 'zsh-autosuggestions/zsh-autosuggestions.zsh').is_file())
        self.assertTrue((plugins / 'zsh-autosuggestions/LICENSE').is_file())
        self.assertTrue((plugins / 'zsh-syntax-highlighting/zsh-syntax-highlighting.zsh').is_file())
        self.assertTrue((plugins / 'zsh-syntax-highlighting/COPYING.md').is_file())
        highlighters = sorted((plugins / 'zsh-syntax-highlighting/highlighters').glob('*/*-highlighter.zsh'))
        self.assertEqual(len(highlighters), 7)
        self.assertTrue((home / '.config/caelestia/zsh/.zshenv').is_file())
        fastfetch = (home / '.config/fastfetch/config.jsonc').read_text()
        self.assertIn('"type": "kitty"', fastfetch)
        self.assertIn('"source": "~/.config/fastfetch/mascots/*.gif"', fastfetch)
        self.assertIn('"animationFrame": 0', fastfetch)
        self.assertIn('"width": 26', fastfetch)
        self.assertIn('"symbol": "circle"', fastfetch)
        self.assertIn('"key": "󰣇 OS"', fastfetch)
        self.assertIn('"key": "󰅐 Uptime"', fastfetch)
        self.assertIn('mascots', zshrc)
        self.assertIn('*.gif(N)', zshrc)
        mascots = sorted((home / '.config/fastfetch/mascots').glob('*.gif'))
        self.assertEqual(len(mascots), 22)
        for path in mascots:
            with Image.open(path) as mascot:
                self.assertEqual(mascot.size, (256, 256))
                frames = getattr(mascot, 'n_frames', 1)
                self.assertGreaterEqual(frames, 2)
                self.assertEqual(mascot.info.get('loop'), 0)
                self.assertIn('transparency', mascot.info)
                images = set()
                for index in range(frames):
                    mascot.seek(index)
                    images.add(mascot.convert('RGBA').tobytes())
                self.assertGreater(len(images), 1, path.name)
        attribution = (home / '.config/fastfetch/ATTRIBUTION.md').read_text()
        for name in ['ninja-idle.gif', 'ninja-run.gif', 'ninja-attack.gif',
                     'swordman-idle.gif', 'swordman-run.gif',
                     'swordman-attack.gif', 'anya.gif', 'naruto.gif',
                     'luffy.gif', 'goku.gif', 'gojo.gif', 'tanjiro.gif',
                     'frieren.gif', 'momo.gif', 'okarun.gif', 'denji.gif',
                     'pochita.gif', 'power.gif', 'makima.gif', 'hikaru.gif',
                     'yugami.gif', 'catulus.gif']:
            self.assertIn(name, attribution)
        for name in ['mirai-run.gif', 'wikipe-tan.gif', 'michona-idle.gif',
                     'usagi-idle.gif', 'baby-tux.gif']:
            self.assertNotIn(name, attribution)
        hypr_vars = (home / '.config/caelestia/hypr-vars.lua').read_text()
        self.assertIn('windowGapsIn = 4', hypr_vars)
        self.assertIn('windowGapsOut = 0', hypr_vars)
        self.assertIn('KITTY_WINDOW_ID', zshrc)
        self.assertIn('cols >= 66', zshrc)
        self.assertFalse((home / '.config/fastfetch/ascii/lugia.txt').exists())

    def test_opencode_uses_ember_theme_and_transparency(self):
        home = Path.home()
        cli = json.loads((home / '.config/opencode/cli.json').read_text())
        self.assertEqual(cli['theme'], {'name': 'ember', 'mode': 'dark'})
        theme = json.loads((home / '.config/opencode/themes/ember.json').read_text())
        base = theme['base']
        hue = theme['dark']['hue']
        self.assertEqual(base['background']['base'], 'transparent')
        self.assertEqual(base['background']['selection'], '$hue.orange.700')
        self.assertEqual(base['background']['raised'],
                         {'base': '$hue.gray.800', 'high': '$hue.gray.700', 'max': '$hue.gray.500'})
        self.assertEqual(base['text']['base'], '$hue.gray.100')
        self.assertEqual(base['text']['muted'], '$hue.gray.300')
        self.assertEqual(base['text']['action']['primary']['$focused'], '$hue.gray.900')
        self.assertEqual(base['background']['action']['primary']['$focused'], '$hue.orange.400')
        self.assertEqual(base['border']['base'], '#363636')
        self.assertEqual(base['@dialog']['background']['base'], '$background.raised.base')
        self.assertEqual(base['categorical'][0], 'orange')
        self.assertEqual(hue['accent'], '$hue.orange')
        self.assertEqual(hue['interactive'], '$hue.orange')
        self.assertEqual(hue['neutral'], '$hue.gray')
        self.assertEqual({k: hue['gray'][k] for k in ['100', '300', '700', '800', '900']},
                         {'100': '#ebe9e4', '300': '#a39e96', '700': '#1d1c1a',
                          '800': '#141413', '900': '#0b0c0c'})
        self.assertEqual(hue['orange']['400'], '#df6124')
        self.assertEqual(hue['red']['400'], '#e46876')
        self.assertEqual(hue['green']['400'], '#9aad6b')
        self.assertEqual(hue['yellow']['400'], '#e3b56f')
        self.assertEqual(hue['cyan']['400'], '#8fb3a8')
        self.assertEqual(hue['blue']['400'], '#8fa8c8')
        self.assertEqual(hue['purple']['400'], '#c39aa8')
        for name in ['gray', 'red', 'orange', 'yellow', 'green', 'cyan', 'blue', 'purple']:
            self.assertEqual(set(hue[name]), {'100', '200', '300', '400', '500', '600', '700', '800', '900'})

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

    def test_clipboard_parses_and_labels_history_entries(self):
        entries = clipboard.parse_entries(
            '10\t[[ binary data 1.0 MiB png 1920x1080 ]]\n'
            '11\tline one\tline two\n'
            '\nmalformed\n')
        self.assertEqual(len(entries), 2)
        self.assertEqual(entries[0].ident, '10')
        self.assertTrue(entries[0].binary)
        self.assertEqual(clipboard.label_for(entries[0]), 'Image  ·  1920×1080  ·  1.0 MiB')
        self.assertFalse(entries[1].binary)
        self.assertEqual(clipboard.label_for(entries[1]), 'Text  ·  line one line two')
        long_entry = clipboard.Entry('3\t' + 'x' * 130, '3', 'x' * 130)
        label = clipboard.label_for(long_entry)
        self.assertTrue(label.startswith('Text  ·  '))
        self.assertTrue(label.endswith('…'))
        self.assertLessEqual(len(label), 9 + 110)

    def test_clipboard_list_and_decode_errors(self):
        with patch.object(clipboard.subprocess, 'run',
                          return_value=subprocess.CompletedProcess([], 0, '1\thello\n', '')) as run:
            entries = clipboard.list_entries()
        self.assertEqual([e.raw for e in entries], ['1\thello'])
        self.assertEqual(run.call_args.args[0], ['cliphist', 'list'])
        with patch.object(clipboard.subprocess, 'run',
                          return_value=subprocess.CompletedProcess([], 1, '', 'offline')):
            with self.assertRaisesRegex(RuntimeError, 'offline'):
                clipboard.list_entries()
        with patch.object(clipboard.subprocess, 'run', side_effect=FileNotFoundError):
            with self.assertRaisesRegex(RuntimeError, 'not installed'):
                clipboard.list_entries()
        entry = clipboard.Entry('1\thello', '1', 'hello')
        with patch.object(clipboard.subprocess, 'run',
                          return_value=subprocess.CompletedProcess([], 0, b'data', b'')) as run:
            self.assertEqual(clipboard.decode_entry(entry), b'data')
        self.assertEqual(run.call_args.kwargs['input'], b'1\thello\n')

    def test_clipboard_builds_icon_rows_and_caches_image_thumbnails(self):
        buffer = io.BytesIO()
        Image.new('RGB', (40, 20), 'red').save(buffer, 'PNG')
        entries = [clipboard.Entry('1\thello', '1', 'hello'),
                   clipboard.Entry('2\t[[ binary data 12 KiB png 40x20 ]]', '2',
                                   '[[ binary data 12 KiB png 40x20 ]]')]
        cache = self.home / 'cache'
        with patch.object(clipboard, 'decode_entry', return_value=buffer.getvalue()) as decode:
            rows = clipboard.build_rows(entries, cache_dir=cache)
        self.assertEqual(rows[0], 'Text  ·  hello\x00icon\x1ftext-x-generic')
        label, marker, icon = rows[1].partition('\x00icon\x1f')
        self.assertEqual(label, 'Image  ·  40×20  ·  12 KiB')
        self.assertEqual(marker, '\x00icon\x1f')
        self.assertTrue(Path(icon).is_file())
        self.assertTrue(str(icon).startswith(str(cache)))
        with Image.open(icon) as thumb:
            self.assertEqual(thumb.size, (240, 135))
        with patch.object(clipboard, 'decode_entry', return_value=buffer.getvalue()) as decode:
            clipboard.build_rows(entries[1:], cache_dir=cache)
        decode.assert_not_called()
        with patch.object(clipboard, 'decode_entry', side_effect=RuntimeError('no image')):
            fallback = clipboard.build_rows(entries[1:], cache_dir=self.home / 'broken-cache')
        self.assertEqual(fallback[0], 'Image  ·  40×20  ·  12 KiB\x00icon\x1fimage-x-generic')

    def test_clipboard_run_copies_deletes_and_cancels(self):
        entries = [clipboard.Entry('1\thello', '1', 'hello'),
                   clipboard.Entry('2\tworld', '2', 'world')]
        with patch.object(clipboard, 'list_entries', return_value=entries), \
                patch.object(clipboard, 'rofi_select', return_value=1), \
                patch.object(clipboard, 'copy_entry') as copy:
            clipboard.run(cache_dir=self.home / 'cache')
        copy.assert_called_once_with(entries[1])
        with patch.object(clipboard, 'list_entries', return_value=entries), \
                patch.object(clipboard, 'rofi_select', return_value=0), \
                patch.object(clipboard, 'delete_entry') as delete:
            clipboard.run(delete=True, cache_dir=self.home / 'cache')
        delete.assert_called_once_with(entries[0])
        with patch.object(clipboard, 'list_entries', return_value=entries), \
                patch.object(clipboard, 'rofi_select', return_value=None), \
                patch.object(clipboard, 'copy_entry') as copy, \
                patch.object(clipboard, 'delete_entry') as delete:
            clipboard.run(cache_dir=self.home / 'cache')
        copy.assert_not_called()
        delete.assert_not_called()

    def test_clipboard_copy_and_delete_use_clipboard_tools(self):
        entry = clipboard.Entry('7\thello', '7', 'hello')
        with patch.object(clipboard, 'decode_entry', return_value=b'\x89PNG'), \
                patch.object(clipboard.subprocess, 'run',
                             return_value=subprocess.CompletedProcess([], 0)) as run:
            clipboard.copy_entry(entry)
        run.assert_called_once_with(['wl-copy'], input=b'\x89PNG', check=True, timeout=15)
        with patch.object(clipboard.subprocess, 'run',
                          return_value=subprocess.CompletedProcess([], 0)) as run:
            clipboard.delete_entry(entry)
        self.assertEqual(run.call_args.args[0], ['cliphist', 'delete'])
        self.assertEqual(run.call_args.kwargs['input'], b'7\thello\n')
        self.assertTrue(run.call_args.kwargs['check'])
        with patch.object(clipboard.subprocess, 'run',
                          side_effect=subprocess.CalledProcessError(1, 'cliphist')):
            with self.assertRaisesRegex(RuntimeError, 'Could not delete'):
                clipboard.delete_entry(entry)

    def test_clipboard_cli_lists_entries(self):
        entry = clipboard.Entry('1\thello', '1', 'hello')
        stdout = io.StringIO()
        with patch.object(sys, 'argv', ['desktop-clipboard', '--list']), \
                patch.object(clipboard, 'list_entries', return_value=[entry]), \
                redirect_stdout(stdout):
            self.assertEqual(clipboard.main(), 0)
        self.assertEqual(stdout.getvalue(), 'Text  ·  hello\n')

    def test_quick_actions_reflect_microphone_and_recording_state(self):
        expected = ['screenshot-area', 'screenshot-frozen', 'screenshot-full', 'ocr', 'color',
                    'microphone', 'record', 'clipboard', 'emoji', 'wallpaper', 'desktop-menu', 'lock']
        with patch.object(quick, 'mic_muted', return_value=False), \
                patch.object(quick, 'recording_active', return_value=False):
            actions = quick.quick_actions()
        self.assertEqual([a.ident for a in actions], expected)
        labels = {a.ident: a.label for a in actions}
        self.assertEqual(labels['microphone'], 'Mute microphone')
        self.assertEqual(labels['record'], 'Start screen recording')
        with patch.object(quick, 'mic_muted', return_value=True), \
                patch.object(quick, 'recording_active', return_value=True):
            toggled = {a.ident: a for a in quick.quick_actions()}
        self.assertEqual(toggled['microphone'].label, 'Unmute microphone')
        self.assertEqual(toggled['microphone'].icon, 'microphone-sensitivity-muted')
        self.assertEqual(toggled['record'].label, 'Stop screen recording')
        self.assertEqual(toggled['record'].icon, 'media-playback-stop')

    def test_quick_run_builds_icon_rows_and_dispatches_action(self):
        actions = [quick.Action('clipboard', 'Clipboard history', 'edit-paste'),
                   quick.Action('color', 'Pick a color', 'color-picker')]
        with patch.object(quick, 'quick_actions', return_value=actions), \
                patch.object(quick, 'rofi_select', return_value=1) as select, \
                patch.object(quick, 'run_action') as run_action:
            quick.run(query='col')
        self.assertEqual(select.call_args.args[0],
                         ['Clipboard history\x00icon\x1fedit-paste',
                          'Pick a color\x00icon\x1fcolor-picker'])
        self.assertEqual(select.call_args.args[1], quick.THEME)
        self.assertTrue(select.call_args.kwargs['icons'])
        self.assertEqual(select.call_args.kwargs['query'], 'col')
        run_action.assert_called_once_with('color')
        with patch.object(quick, 'quick_actions', return_value=actions), \
                patch.object(quick, 'rofi_select', return_value=None), \
                patch.object(quick, 'run_action') as run_action:
            quick.run()
        run_action.assert_not_called()

    def test_quick_run_action_maps_commands_and_rejects_unknown(self):
        commands = {
            'screenshot-area': ['caelestia', 'screenshot', '-c', 'region'],
            'screenshot-frozen': ['caelestia', 'screenshot', '-c', 'region'],
            'screenshot-full': ['caelestia', 'screenshot', '-c'],
            'ocr': [str(quick.HOME / '.local/bin/desktop-ocr')],
            'color': ['hyprpicker', '-a'],
            'clipboard': [str(quick.HOME / '.local/bin/desktop-clipboard')],
            'emoji': ['caelestia', 'emoji', '-p'],
            'record': ['caelestia', 'record'],
            'wallpaper': [str(quick.HOME / '.local/bin/desktop-wallpaper'), '--pick-wallpaper'],
            'desktop-menu': [str(quick.HOME / '.local/bin/desktop-menu')],
            'lock': ['hyprctl', 'dispatch', 'global', 'caelestia:lock'],
        }
        for ident, command in commands.items():
            with self.subTest(ident=ident), patch.object(quick, 'spawn') as spawn:
                quick.run_action(ident)
            spawn.assert_called_once_with(command)
        with self.assertRaisesRegex(ValueError, 'Unknown quick action'):
            quick.run_action('missing')

    def test_quick_toggle_microphone_notifies_and_reports_failure(self):
        calls = []
        def fake_run(command, **kwargs):
            calls.append(command)
            if command[:2] == ['wpctl', 'get-volume']:
                return subprocess.CompletedProcess(command, 0, 'Volume: 0.50 [MUTED]\n', '')
            return subprocess.CompletedProcess(command, 0, '', '')
        with patch.object(quick.subprocess, 'run', side_effect=fake_run), \
                patch.object(quick, 'notify') as notify:
            quick.toggle_microphone()
        self.assertEqual(calls, [['wpctl', 'set-mute', '@DEFAULT_AUDIO_SOURCE@', 'toggle'],
                                 ['wpctl', 'get-volume', '@DEFAULT_AUDIO_SOURCE@']])
        notify.assert_called_once_with('Microphone muted', icon='microphone-sensitivity-muted')
        with patch.object(quick.subprocess, 'run',
                          return_value=subprocess.CompletedProcess([], 1, '', 'no audio')), \
                self.assertRaisesRegex(RuntimeError, 'Could not toggle the microphone'):
            quick.toggle_microphone()

    def test_launcher_theme_maps_roles_and_rejects_invalid_palette(self):
        profile = {'id': 'ember', 'label': 'Ember · minimal-mountain-red-sun',
                   'description': 'Ember palette · minimal-mountain-red-sun.png',
                   'scheme': palette.ember_scheme()}
        data = json.loads(palette.launcher_theme(profile))
        colors = profile['scheme']['colours']
        self.assertEqual(data['id'], profile['id'])
        self.assertEqual(data['label'], profile['label'])
        self.assertEqual(data['short'], 'Ember')
        self.assertEqual(data['swatches'], [data['colors']['accent'], data['colors']['purple'],
                                            data['colors']['teal'], data['colors']['gold'],
                                            data['colors']['fg'], data['colors']['muted']])
        self.assertEqual(data['swatches'], ['#df6124', '#c49a66', '#8fb3a8',
                                            '#e3b56f', '#ebe9e4', '#6f6b64'])
        for value in data['colors'].values():
            self.assertRegex(value, r'^#[0-9a-f]{6}$')
        bad = copy.deepcopy(profile)
        bad['scheme']['colours']['primary'] = 'not-a-color'
        with self.assertRaisesRegex(ValueError, 'Invalid launcher palette role'):
            palette.launcher_theme(bad)

    def test_launcher_process_matching_only_accepts_sherlock(self):
        stat = Mock(st_uid=os.getuid())
        with patch.object(launcher.Path, 'stat', return_value=stat):
            with patch.object(launcher, 'process_args',
                              return_value=['/home/m1000/.local/bin/sherlock']):
                self.assertTrue(launcher.is_launcher_process(4321))
            with patch.object(launcher, 'process_args',
                              return_value=['sherlock', '--sub-menu', 'app']):
                self.assertTrue(launcher.is_launcher_process(4321))
            with patch.object(launcher, 'process_args',
                              return_value=['/usr/bin/qs', '-p', '/home/m1000/.config/caelestia/launcher']):
                self.assertFalse(launcher.is_launcher_process(4321))
            with patch.object(launcher, 'process_args', return_value=[]):
                self.assertFalse(launcher.is_launcher_process(4321))
        self.assertFalse(launcher.is_launcher_process(0))

    def test_launcher_pid_file_requires_matching_live_process(self):
        pid_file = self.home / 'launcher.pid'
        self.assertIsNone(launcher.running_pid(pid_file))
        pid_file.write_text('12345\n')
        with patch.object(launcher, 'is_launcher_process', return_value=True) as check:
            self.assertEqual(launcher.running_pid(pid_file), 12345)
        check.assert_called_once_with(12345)
        with patch.object(launcher, 'is_launcher_process', return_value=False):
            self.assertIsNone(launcher.running_pid(pid_file))
        pid_file.write_text('garbage')
        self.assertIsNone(launcher.running_pid(pid_file))

    def test_launcher_close_terminates_only_verified_process_and_cleans_pid(self):
        pid_file = self.home / 'launcher.pid'
        pid_file.write_text('4321\n')
        with patch.object(launcher, 'is_launcher_process',
                          side_effect=[True, True, False, False]), \
                patch.object(launcher.os, 'kill') as kill:
            self.assertTrue(launcher.close(pid_file))
        kill.assert_called_once_with(4321, launcher.signal.SIGTERM)
        self.assertFalse(pid_file.exists())
        with patch.object(launcher.os, 'kill') as kill:
            self.assertFalse(launcher.close(pid_file))
        kill.assert_not_called()

    def test_launcher_launch_passes_environment_and_records_pid(self):
        config = self.home / 'config.toml'
        config.write_text('[appearance]\n')
        pid_file = self.home / 'run/launcher.pid'
        log_file = self.home / 'run/launcher.log'
        fake = Mock()
        fake.pid = 2468
        with patch.object(launcher, 'CONFIG', config), \
                patch.object(launcher, 'sherlock_binary',
                             return_value='/home/m1000/.local/bin/sherlock'), \
                patch.object(launcher.subprocess, 'Popen', return_value=fake) as popen, \
                patch.dict(os.environ, {'DESKTOP_LAUNCHER_QUERY': 'stale',
                                        'DESKTOP_LAUNCHER_CATEGORY': 'stale'}):
            pid = launcher.launch(pid_file, log_file)
        self.assertEqual(pid, 2468)
        self.assertEqual(popen.call_args.args[0],
                         ['/home/m1000/.local/bin/sherlock', '--daemonize'])
        kwargs = popen.call_args.kwargs
        self.assertNotIn('DESKTOP_LAUNCHER_QUERY', kwargs['env'])
        self.assertNotIn('DESKTOP_LAUNCHER_CATEGORY', kwargs['env'])
        self.assertTrue(kwargs['start_new_session'])
        self.assertEqual(pid_file.read_text(), '2468\n')
        self.assertTrue(log_file.exists())

    def test_launcher_launch_requires_sherlock_and_config(self):
        with patch.object(launcher, 'sherlock_binary', return_value=None):
            with self.assertRaisesRegex(RuntimeError, 'not installed'):
                launcher.launch()
        with patch.object(launcher, 'sherlock_binary', return_value='/usr/bin/sherlock'), \
                patch.object(launcher, 'CONFIG', self.home / 'missing.toml'):
            with self.assertRaisesRegex(RuntimeError, 'missing'):
                launcher.launch()

    def test_launcher_toggle_uses_resident_daemon(self):
        with patch.object(launcher, 'running_pid', return_value=None), \
                patch.object(launcher, 'launch') as launch, \
                patch.object(launcher, 'send_daemon') as send:
            self.assertEqual(launcher.toggle(), 0)
        launch.assert_called_once_with()
        send.assert_called_once_with(b'{"Show":"all"}')

        with patch.object(launcher, 'running_pid', return_value=321), \
                patch.object(launcher, 'launcher_visible', return_value=True), \
                patch.object(launcher, 'launch') as launch, \
                patch.object(launcher, 'send_daemon') as send:
            self.assertEqual(launcher.toggle(), 0)
        launch.assert_not_called()
        send.assert_called_once_with(b'"Close"')

        with patch.object(launcher, 'running_pid', return_value=321), \
                patch.object(launcher, 'launcher_visible', return_value=False), \
                patch.object(launcher, 'launch') as launch, \
                patch.object(launcher, 'send_daemon') as send:
            self.assertEqual(launcher.toggle('app'), 0)
        launch.assert_not_called()
        send.assert_called_once_with(b'{"Show":"app"}')

        with patch.object(launcher, 'running_pid', return_value=321), \
                patch.object(launcher, 'launcher_visible', return_value=True), \
                patch.object(launcher, 'launch') as launch, \
                patch.object(launcher, 'send_daemon') as send, \
                patch.object(launcher.time, 'sleep'):
            self.assertEqual(launcher.toggle('app'), 0)
        launch.assert_not_called()
        self.assertEqual(send.call_args_list[0].args[0], b'"Close"')
        self.assertEqual(send.call_args_list[1].args[0], b'{"Show":"app"}')

    def test_launcher_warm_starts_hidden_daemon_when_missing(self):
        with patch.object(launcher, 'running_pid', return_value=None), \
                patch.object(launcher, 'launch') as launch:
            self.assertEqual(launcher.warm(), 0)
        launch.assert_called_once_with()
        with patch.object(launcher, 'running_pid', return_value=321), \
                patch.object(launcher, 'launch') as launch:
            self.assertEqual(launcher.warm(), 0)
        launch.assert_not_called()

    def test_launcher_cli_reports_errors_and_forwards_options(self):
        stderr = io.StringIO()
        with patch.object(sys, 'argv', ['desktop-launcher']), \
                patch.object(launcher, 'toggle', side_effect=RuntimeError('boom')), \
                redirect_stderr(stderr):
            self.assertEqual(launcher.main(), 1)
        self.assertIn('boom', stderr.getvalue())
        with patch.object(sys, 'argv', ['desktop-launcher', '--sub-menu', 'app']), \
                patch.object(launcher, 'toggle', return_value=0) as toggle:
            self.assertEqual(launcher.main(), 0)
        toggle.assert_called_once_with('app')
        with patch.object(sys, 'argv', ['desktop-launcher', '--warm']), \
                patch.object(launcher, 'warm', return_value=0) as warm:
            self.assertEqual(launcher.main(), 0)
        warm.assert_called_once_with()

    def test_sherlock_config_and_super_wiring_exist(self):
        directory = launcher.CONFIG_DIR
        for name in ('config.toml', 'fallback.json', 'main.css',
                     'sherlock_alias.json', 'sherlockignore', 'sherlock_actions.json'):
            self.assertTrue((directory / name).is_file(), name)
        config = (directory / 'config.toml').read_text()
        for marker in ('[appearance]', 'width = 760', 'height = 520',
                       'use_base_css = true', 'terminal = "kitty"',
                       'use_system_theme = false', 'daemonize = false'):
            self.assertIn(marker, config)
        style = (directory / 'main.css').read_text()
        self.assertIn('--background: #141413;', style)
        self.assertIn('--foreground: #3a2117;', style)
        self.assertIn('border: 1px solid #df6124;', style)
        self.assertIn('border-radius: 8px;', style)
        self.assertIn('font-family: "JetBrainsMono Nerd Font"', style)
        fallback = json.loads((directory / 'fallback.json').read_text())
        types = {item['type'] for item in fallback}
        for expected in ('app_launcher', 'calculation', 'clipboard-execution',
                         'command', 'web_launcher'):
            self.assertIn(expected, types)
        session = next(item for item in fallback if item.get('name') == 'Session')
        commands = session['args']['commands']
        for name in ('Lock screen', 'Screenshot · area', 'Choose wallpaper',
                     'Clipboard history', 'Log out', 'Suspend', 'Reboot', 'Power off'):
            self.assertIn(name, commands)
        calculator = next(item for item in fallback if item['type'] == 'calculation')
        self.assertEqual(calculator.get('on_return'), 'copy')
        clipboard = next(item for item in fallback if item['type'] == 'clipboard-execution')
        self.assertIn('url', clipboard['args']['capabilities'])
        keybinds = (Path.home() / '.config/hypr/hyprland/keybinds.lua').read_text()
        self.assertIn('hl.dsp.exec_cmd(home .. "/.local/bin/desktop-launcher")', keybinds)
        self.assertNotIn('rofi || " .. home .. "/.local/bin/desktop-launcher', keybinds)
        rules = (Path.home() / '.config/hypr/hyprland/rules.lua').read_text()
        self.assertIn('namespace = "sherlock"', rules)
        wrapper = Path.home() / '.local/bin/desktop-launcher'
        self.assertTrue(os.access(wrapper, os.X_OK))
        self.assertIn('desktop_launcher.py', wrapper.read_text())
        self.assertTrue(os.access(Path.home() / '.local/bin/sherlock', os.X_OK))
        source = (Path.home() / '.local/share/caelestia/desktop-tools/desktop_launcher.py').read_text()
        self.assertIn('sherlock', source.lower())
        self.assertNotIn('quickshell', source.lower())
        self.assertFalse((Path.home() / '.config/caelestia/launcher').exists())
        self.assertFalse((Path.home() / '.config/caelestia/desktop-tools/launcher.json').exists())

    def test_quick_state_detection_handles_wpctl_and_recorder(self):
        with patch.object(quick.subprocess, 'run',
                          return_value=subprocess.CompletedProcess([], 0, 'Volume: 0.50 [MUTED]\n', '')):
            self.assertTrue(quick.mic_muted())
        with patch.object(quick.subprocess, 'run',
                          return_value=subprocess.CompletedProcess([], 0, 'Volume: 0.50\n', '')):
            self.assertFalse(quick.mic_muted())
        with patch.object(quick.subprocess, 'run', side_effect=OSError):
            self.assertFalse(quick.mic_muted())
        with patch.object(quick.subprocess, 'run',
                          return_value=subprocess.CompletedProcess([], 0)):
            self.assertTrue(quick.recording_active())
        with patch.object(quick.subprocess, 'run',
                          return_value=subprocess.CompletedProcess([], 1)):
            self.assertFalse(quick.recording_active())

    def test_quick_cli_lists_actions(self):
        action = quick.Action('lock', 'Lock screen', 'system-lock-screen')
        stdout = io.StringIO()
        with patch.object(sys, 'argv', ['desktop-quick', '--list']), \
                patch.object(quick, 'quick_actions', return_value=[action]), \
                redirect_stdout(stdout):
            self.assertEqual(quick.main(), 0)
        self.assertEqual(stdout.getvalue(), 'Lock screen\n')


if __name__ == '__main__':
    unittest.main(verbosity=2)
