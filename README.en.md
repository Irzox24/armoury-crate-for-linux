# Armoury Crate for Linux

[Bahasa Indonesia](README.md) · **English**

A community control panel for the **ROG Strix G531GD** on Linux. Monitor sensors, switch power profiles, and control the keyboard and six light bar zones. This independent beta has an Indonesian interface and is unaffiliated with ASUS.

[Download beta](https://github.com/Irzox24/armoury-crate-for-linux/releases/tag/v20.16.0-beta.1) · [Installation](#install-on-a-g531gd) · [Contribute](docs/CONTRIBUTING.en.md) · [Issues](https://github.com/Irzox24/armoury-crate-for-linux/issues)

![G531GD dashboard showing system sensors and power profiles](docs/beranda.png)

**Available menus vary by ROG model.** This beta targets the G531GD. Unavailable controls are grayed out. [Request support for another model](https://github.com/Irzox24/armoury-crate-for-linux/issues/new?template=model-support.md).

<details>
<summary>Hardware support</summary>

This beta uses the G531GD hardware layout. Two laptops with similar Armoury Crate menus can have different lighting controllers, fan controls, sensors, and power profiles. The BIOS, Linux kernel, and `asusd` version also affect which features work.

| Hardware | Current support |
| --- | --- |
| ROG Strix G531GD, Core i5-9300H, GTX 1050, BIOS 309 | Tested on Kali Linux Rolling with KDE Plasma on Wayland and `asusd` 6.3.2 |
| Other G531GD configurations | Run the compatibility check first. Available features depend on the hardware detected. |
| Other ROG models | Untested. The installer stops before writing files on unsupported boards. |

Home reads the laptop name from the BIOS. To customize the name on Home only, quit the app and add `G531GD=My laptop` under `[displayName]` in `~/.config/ROG-G531GD/Control.ini`. Remove that line to restore automatic naming.

Grayed-out controls indicate unavailable or unfinished features. Examples include Aura Wallpaper, the macro recorder, display settings, and Aura AI. A sensor reading of `--` means the data is unavailable.

</details>

<details>
<summary>What you can try</summary>

The Indonesian labels below match the controls in the app.

- **Beranda (Home)** detects CPU and GPU names and total VRAM from Linux. It also shows frequencies, load, temperatures, memory, storage, and fan speeds where available.
- **Mode Pengoperasian (Operating Mode)** offers Linux, Senyap (Silent), Performa (Performance), and Turbo. Turbo requires AC power. On the tested laptop, Manual switches both fans together between automatic and full speed. Separate CPU and GPU fan curves are unavailable.
- **Pencahayaan & Aura Sync (Lighting & Aura Sync)** controls one keyboard zone and six light bar segments. Select an effect to apply it immediately or choose **Gelap (Mati)** to turn the lights off.
- **Aura Creator** lets you select lighting zones, arrange effects on a timeline, and save profiles. Click **Smpn & terapkan** to save and apply. Press **Alt+Left** to return to Aura Effects.
- **Profiles and system tray** support per-app scenarios, KDE shortcuts, and restoring the last applied Creator profile at login. Lighting before login depends on the firmware.

| Aura effects | Aura Creator |
| --- | --- |
| ![Aura effect picker and profile controls](docs/aura-sync.png) | ![Lighting zones, layers, and timeline in the Creator editor](docs/aura-creator.png) |

</details>

## Install on a G531GD

Open a terminal in your regular KDE session. The beta requires system Python, PyQt6 with SVG support, D-Bus, PyGObject, a systemd user session, and **asusd 6.3.2** from [asusctl](https://gitlab.com/asus-linux/asusctl). It uses the ASUS N-KEY `0b05:1866` Aura controller. The installer leaves your drivers, firmware, and installed version of `asusd` unchanged.

1. Check your board name and service status. The expected results are `G531GD` and `active`.

   ```sh
   cat /sys/class/dmi/id/board_name
   systemctl is-active asusd
   ```

2. On Kali Linux, install the required desktop packages. Set up `asusd` separately if needed.

   ```sh
   sudo apt install python3 python3-pyqt6 python3-dbus python3-gi libqt6svg6 desktop-file-utils
   ```

3. For the published beta, extract the [release archive](https://github.com/Irzox24/armoury-crate-for-linux/releases/tag/v20.16.0-beta.1) and open the folder containing `install.sh`. For the development version with automatic CPU, GPU, and VRAM detection on Home, clone `main`.

   ```sh
   git clone --branch main https://github.com/Irzox24/armoury-crate-for-linux.git
   cd armoury-crate-for-linux
   ```

4. Run the read-only compatibility check. If it fails, review the message before proceeding. A message containing **belum didukung** means the model is unsupported.

   ```sh
   sh install.sh --check
   ```

5. Once the check passes, save any edits, end any active Manual session, and close the old panel. Run the installer as your regular user **without sudo**.

   ```sh
   sh install.sh
   ```

6. Open **ROG G531GD Control** from the KDE application menu. To open the editor directly, right-click the launcher and choose **Buka Aura Creator**.

The installer places the app in `~/.local/share/rog-g531gd`, adds a KDE launcher and a login entry, and enables the `rog-g531gd-lightbar.service` user service. The service may synchronize lighting when it starts. Settings live in `~/.config/ROG-G531GD`.

### Optional features

| Feature | Requirements |
| --- | --- |
| Music and Immersion | `pulseaudio-utils` and PulseAudio or PipeWire-Pulse output |
| Adaptive Color | GStreamer, PipeWire, and the KDE screen-sharing portal |
| Manual fan control | `pkexec`, active `intel_pstate`, and compatible ASUS fan controls |
| NVIDIA telemetry | `nvidia-smi` |

<details>
<summary>Shortcuts, updates, and removal</summary>

To enable the fan and ROG logo keys after installation, run these commands. Check KDE for shortcut conflicts first. KDE continues to manage volume and microphone controls.

```sh
python3 -B "$HOME/.local/share/rog-g531gd/hotkeys.py" status
python3 -B "$HOME/.local/share/rog-g531gd/hotkeys.py" install
```

To update, close the app and run the installer from the new release. To uninstall, close the panel and use the source folder for the installed version. Skip the first command if you never installed the shortcuts.

```sh
python3 -B "$HOME/.local/share/rog-g531gd/hotkeys.py" remove
sh install.sh --uninstall
```

Removal preserves profiles, settings, and locally modified files. The [detailed feature guide](docs/GUIDE.md) is currently available in Indonesian.

</details>

## Contributing and licensing

Start with the [English contribution guide](docs/CONTRIBUTING.en.md) for hardware reports, development setup, tests, and pull requests. Use the `main` branch for development.

The original project code is licensed under [GPL-3.0-only](LICENSE). Third-party artwork, trademarks, and fonts have separate terms. See [third-party notices](docs/NOTICE.md) in Indonesian and the [Selawik font license](src/assets/text/LICENSE.txt).
