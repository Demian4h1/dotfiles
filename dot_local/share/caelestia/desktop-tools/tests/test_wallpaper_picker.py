import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import Mock, patch
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import desktop_palette as palette
import desktop_wallpaper_picker as picker


class WallpaperPickerTests(unittest.TestCase):
    def setUp(self):
        self.temp = __import__('tempfile').TemporaryDirectory()
        self.home = Path(self.temp.name)
        self.config = self.home / 'picker-config'
        self.config.mkdir()
        (self.config / 'shell.qml').write_text('// test\n')

    def tearDown(self):
        self.temp.cleanup()

    def make_image(self, relative, color, size=(64, 36)):
        path = self.home / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        Image.new('RGB', size, color).save(path)
        return path

    def test_carousel_card_is_slanted_with_cache_and_invalidation(self):
        image = self.make_image('Pictures/a.png', (32, 128, 200))
        card = picker.carousel_card(image, home=self.home)
        self.assertIsNotNone(card)
        self.assertEqual(card.parent, self.home / picker.CACHE_DIR_NAME)
        with Image.open(card) as rendered:
            self.assertEqual(rendered.size, (picker.CANVAS_WIDTH, picker.CANVAS_HEIGHT))
            self.assertEqual(rendered.mode, 'RGBA')
            rgba = rendered.convert('RGBA')
            self.assertEqual(rgba.getpixel((0, 0))[3], 0)
            self.assertEqual(rgba.getpixel((picker.CANVAS_WIDTH - 1, picker.CANVAS_HEIGHT - 1))[3], 0)
            center = rgba.getpixel((picker.CANVAS_WIDTH // 2, picker.CANVAS_HEIGHT // 2))
            self.assertEqual(center[3], 255)
            for actual, expected in zip(center[:3], (32, 128, 200)):
                self.assertLessEqual(abs(actual - expected), 3)
            # Top edge is shifted right: the bottom-left corner column is outside
            # the card at the top but solid at the bottom; the top-right corner
            # column is solid at the top and outside at the bottom.
            top_y = picker.CARD_PAD_TOP + 30
            bottom_y = picker.CARD_PAD_TOP + picker.CARD_HEIGHT - 10
            shear = round(picker.CARD_HEIGHT * picker.SHEAR_RATIO)
            self.assertLess(rgba.getpixel((picker.CARD_PAD_X + 10, top_y))[3], 10)
            self.assertGreater(rgba.getpixel((picker.CARD_PAD_X + 10, bottom_y))[3], 250)
            right_top = picker.CARD_PAD_X + shear + picker.CARD_WIDTH - 10
            right_bottom = picker.CARD_PAD_X + shear + picker.CARD_WIDTH - 10
            self.assertGreater(rgba.getpixel((right_top, top_y))[3], 250)
            self.assertLess(rgba.getpixel((right_bottom, bottom_y))[3], 10)
        self.assertEqual(picker.carousel_card(image, home=self.home), card)
        stat = image.stat()
        Image.new('RGB', (64, 36), (200, 60, 40)).save(image)
        os.utime(image, ns=(stat.st_atime_ns, stat.st_mtime_ns + 1_000_000_000))
        self.assertEqual(picker.carousel_card(image, home=self.home), card)
        with Image.open(card) as rendered:
            center = rendered.convert('RGB').getpixel((picker.CANVAS_WIDTH // 2, picker.CANVAS_HEIGHT // 2))
            self.assertLessEqual(abs(center[0] - 200), 3)
            self.assertLessEqual(abs(center[1] - 60), 3)

    def test_carousel_card_failures_are_nonfatal(self):
        broken = self.make_image('broken.png', 'white')
        broken.write_text('not an image')
        self.assertIsNone(picker.carousel_card(broken, home=self.home))
        self.assertIsNone(picker.carousel_card(self.home / 'missing.png', home=self.home))
        self.assertIsNone(picker.blurred_background(broken, home=self.home))

    def test_blurred_background_is_cached_and_sized(self):
        image = self.make_image('Pictures/bg.png', (100, 150, 200), (320, 180))
        background = picker.blurred_background(image, home=self.home)
        self.assertIsNotNone(background)
        self.assertTrue(background.is_file())
        self.assertEqual(background.parent, self.home / picker.CACHE_DIR_NAME)
        with Image.open(background) as rendered:
            self.assertEqual(rendered.size, picker.BACKGROUND_SIZE)
        self.assertEqual(picker.blurred_background(image, home=self.home), background)

    def test_prepare_gallery_excludes_hidden_and_writes_manifest(self):
        best = self.home / 'Pictures/Wallpapers/Best'
        first = self.make_image('Pictures/Wallpapers/Best/a.png', (200, 40, 40))
        second = self.make_image('Pictures/Wallpapers/Best/b.png', (40, 200, 40))
        self.make_image('Pictures/Wallpapers/Outside/c.png', (40, 40, 200))
        self.make_image('Pictures/Wallpapers/Best/.hidden.png', (10, 10, 10))
        (best / 'notes.txt').write_text('skip me')
        state = self.home / '.local/state/caelestia/wallpaper'
        state.mkdir(parents=True)
        (state / 'path.txt').write_text(str(second) + '\n')
        data = picker.prepare_gallery(home=self.home)
        manifest = self.home / picker.DATA_FILE_NAME
        self.assertTrue(manifest.is_file())
        self.assertEqual(json.loads(manifest.read_text()), data)
        self.assertEqual([entry['path'] for entry in data['images']],
                         [str(first.resolve()), str(second.resolve())])
        self.assertEqual([entry['name'] for entry in data['images']], ['A', 'B'])
        self.assertEqual(data['current'], 1)
        self.assertEqual(data['currentPath'], str(second.resolve()))
        self.assertTrue(Path(data['background']).is_file())
        for entry in data['images']:
            self.assertTrue(Path(entry['card']).is_file())

    def test_prepare_gallery_requires_images(self):
        with self.assertRaisesRegex(ValueError, 'Add wallpaper images'):
            picker.prepare_gallery(home=self.home)
        with self.assertRaisesRegex(ValueError, 'Add wallpaper images'):
            palette.pick_wallpaper(home=self.home)

    def test_process_matching_only_accepts_quickshell_picker_config(self):
        with patch.object(picker, 'CONFIG_DIR', self.config):
            self.assertTrue(picker.launcher_args(['/usr/bin/qs', '-p', str(self.config)]))
            self.assertTrue(picker.launcher_args(['qs', '--path', str(self.config)]))
            self.assertTrue(picker.launcher_args(['quickshell', '--path=' + str(self.config)]))
            self.assertFalse(picker.launcher_args(['/usr/bin/qs', '-c', 'caelestia', '-n', '-d']))
            self.assertFalse(picker.launcher_args(['qs', '-p', '/tmp/other']))
            self.assertFalse(picker.launcher_args(['/usr/bin/python3', 'qs', '-p', str(self.config)]))
            self.assertFalse(picker.launcher_args(['sherlock']))
            self.assertFalse(picker.launcher_args([]))
        self.assertFalse(picker.is_picker_process(0))

    def test_pid_file_requires_matching_live_process(self):
        pid_file = self.home / 'picker.pid'
        self.assertIsNone(picker.running_pid(pid_file))
        pid_file.write_text('12345\n')
        with patch.object(picker, 'is_picker_process', return_value=True) as check:
            self.assertEqual(picker.running_pid(pid_file), 12345)
        check.assert_called_once_with(12345)
        with patch.object(picker, 'is_picker_process', return_value=False):
            self.assertIsNone(picker.running_pid(pid_file))
        pid_file.write_text('garbage')
        self.assertIsNone(picker.running_pid(pid_file))

    def test_close_terminates_only_verified_process_and_cleans_pid(self):
        pid_file = self.home / 'picker.pid'
        pid_file.write_text('4321\n')
        with patch.object(picker, 'is_picker_process', side_effect=[True, True, False, False]), \
                patch.object(picker.os, 'kill') as kill:
            self.assertTrue(picker.close(pid_file))
        kill.assert_called_once_with(4321, picker.signal.SIGTERM)
        self.assertFalse(pid_file.exists())
        with patch.object(picker.os, 'kill') as kill:
            self.assertFalse(picker.close(pid_file))
        kill.assert_not_called()

    def test_launch_requires_quickshell_and_config(self):
        with patch.object(picker.shutil, 'which', return_value=None):
            with self.assertRaisesRegex(RuntimeError, 'not installed'):
                picker.launch(home=self.home)
        with patch.object(picker.shutil, 'which', return_value='/usr/bin/qs'), \
                patch.object(picker, 'SHELL_QML', self.home / 'missing.qml'), \
                patch.object(picker, 'CONFIG_DIR', self.config):
            with self.assertRaisesRegex(RuntimeError, 'missing'):
                picker.launch(home=self.home)

    def test_launch_writes_pid_log_and_spawns_quickshell(self):
        pid_file = self.home / 'run/picker.pid'
        log_file = self.home / 'run/picker.log'
        fake = Mock()
        fake.pid = 2468
        with patch.object(picker.shutil, 'which', return_value='/usr/bin/qs'), \
                patch.object(picker, 'CONFIG_DIR', self.config), \
                patch.object(picker, 'SHELL_QML', self.config / 'shell.qml'), \
                patch.object(picker.subprocess, 'Popen', return_value=fake) as popen:
            pid = picker.launch(home=self.home, pid_file=pid_file, log_file=log_file)
        self.assertEqual(pid, 2468)
        self.assertEqual(popen.call_args.args[0], ['qs', '-p', str(self.config)])
        kwargs = popen.call_args.kwargs
        self.assertTrue(kwargs['start_new_session'])
        self.assertEqual(kwargs['stdin'], subprocess.DEVNULL)
        self.assertEqual(pid_file.read_text(), '2468\n')
        self.assertTrue(log_file.exists())

    def test_open_picker_toggles_and_prepares_gallery_only_when_opening(self):
        images = [Path('/tmp/a.png'), Path('/tmp/b.png')]
        with patch.object(picker, 'running_pid', return_value=None), \
                patch.object(picker, 'prepare_gallery') as prepare, \
                patch.object(picker, 'launch', return_value=77) as launch:
            self.assertEqual(picker.open_picker(images=images, home=self.home), 77)
        prepare.assert_called_once_with(images=images, home=self.home)
        launch.assert_called_once_with(home=self.home)
        with patch.object(picker, 'running_pid', return_value=321), \
                patch.object(picker, 'prepare_gallery') as prepare, \
                patch.object(picker, 'launch') as launch, \
                patch.object(picker, 'close') as close:
            self.assertEqual(picker.open_picker(images=images, home=self.home), 0)
        close.assert_called_once_with()
        prepare.assert_not_called()
        launch.assert_not_called()

    def test_qml_picker_assets_and_integration_exist(self):
        qml = Path.home() / '.config/caelestia/wallpaper-picker/shell.qml'
        self.assertTrue(qml.is_file())
        source = qml.read_text()
        for marker in ('WlrLayershell.namespace: "wallpaper-picker"',
                       'WlrKeyboardFocus.Exclusive', 'Qt.Key_Left', 'Qt.Key_Right',
                       'Qt.Key_Return', 'Qt.Key_Escape', '--from-wallpaper',
                       'carousel.json', 'IpcHandler', 'wallpaperPicker',
                       'Repeater', 'Behavior on x'):
            self.assertIn(marker, source)
        self.assertNotIn('LauncherPanel', source)
        palette_source = (Path.home() / '.local/share/caelestia/desktop-tools/desktop_palette.py').read_text()
        picker_block = palette_source[palette_source.index('def pick_wallpaper'):]
        self.assertIn('from desktop_wallpaper_picker import open_picker', picker_block)
        self.assertIn('open_picker(images=images, home=home)', picker_block[:600])
        bindings = (Path.home() / '.config/caelestia/desktop-tools/wallpaper-bindings.lua').read_text()
        self.assertIn('desktop-wallpaper --pick-wallpaper', bindings)
        menu = (Path.home() / '.local/bin/desktop-menu').read_text()
        self.assertIn('--pick-wallpaper', menu)
        quick = (Path.home() / '.local/share/caelestia/desktop-tools/desktop_quick.py').read_text()
        self.assertIn('--pick-wallpaper', quick)
        wrapper = Path.home() / '.local/bin/desktop-wallpaper'
        self.assertTrue(os.access(wrapper, os.X_OK))


if __name__ == '__main__':
    unittest.main()
