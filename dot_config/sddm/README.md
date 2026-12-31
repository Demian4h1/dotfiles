# Caelestia Minimal login screen

A softly blurred version of your existing wallpaper, a centered dark login card,
your avatar, and subtle pink accents. The Caelestia lock screen is unchanged.

![Preview](themes/caelestia-minimal/preview.png)

Install and select the theme:

```sh
sudo python3 /home/m1000/.config/sddm/install-theme.py
```

The installer copies the theme into `/usr/share/sddm/themes/caelestia-minimal`,
selects it in `/etc/sddm.conf.d/90-caelestia-minimal.conf`, and makes a backup.
It handles an existing override in `/etc/sddm.conf` and preserves other settings.
It prints an exact command to restore the previous theme.
It does not restart SDDM or end your current desktop session.
The new screen appears at your next login or reboot.

To preview interactively, run this in a terminal on your desktop:

```sh
sddm-greeter-qt6 --test-mode --theme /home/m1000/.config/sddm/themes/caelestia-minimal
```

Close the preview with your window manager's close shortcut. Test mode does not
perform real authentication or power actions.

The username is editable. Enter signs in; Escape clears the password. Tab reaches
the password visibility toggle, sign-in button, session selector, and power buttons.
Space or Enter cycles the selected session. Caps Lock shows a warning.

Validation:

```sh
bash /home/m1000/.config/sddm/validation/run-checks.sh
python3 /home/m1000/.config/sddm/validation/check-native.py
python3 /home/m1000/.config/sddm/validation/check-installer.py
```

The Qt checks render at 640×480, 800×600, 1280×720, 1536×864, 1920×1080,
and 3840×2160, and exercise authentication feedback, keyboard navigation,
password visibility, session selection, and power controls through a mock proxy.
The native check loads the actual SDDM Qt 6 greeter offscreen. In the restricted
agent environment, GPU devices and the daemon socket are unavailable, so this
native preview has no Wayland session entries or power capabilities. Model and
interaction tests use the laptop's Hyprland session names. Real PAM authentication
and the boot greeter still require a login on the laptop.

Theme API reference: https://github.com/sddm/sddm/wiki/Theming
