# Contributing to Armoury Crate for Linux

[Bahasa Indonesia](../CONTRIBUTING.md) · **English** · [English README](../README.en.md)

The ROG Strix G531GD is the first supported model. You can help by documenting another laptop, improving the English documentation, testing the interface, or submitting code. Reports and pull requests in English are welcome.

## Report a model or a missing menu

You can [open a model support report](https://github.com/Irzox24/armoury-crate-for-linux/issues/new?template=model-support.md) without installing the app. A useful report identifies the hardware and describes what the corresponding Armoury Crate control does on that exact laptop.

These commands read basic system information. If a file or service is missing, mention that in the report.

```sh
cat /sys/class/dmi/id/board_name
cat /sys/class/dmi/id/bios_version
uname -r
systemctl is-active asusd
cat /sys/firmware/acpi/platform_profile_choices
```

Include the distribution, desktop, `asusd` version if known, CPU, GPU, and number of independently controllable lighting zones. For power or fan issues, describe the behavior on battery and AC power separately.

Before posting, remove usernames, email addresses, serial numbers, UUIDs, personal paths, and account details from screenshots or logs. Please leave out full configuration files and Windows application archives.

## Set up a development branch

[Fork the repository](https://github.com/Irzox24/armoury-crate-for-linux/fork), then replace `YOUR-USERNAME` below with your GitHub username. Start from `main` so you have the latest changes.

```sh
git clone https://github.com/YOUR-USERNAME/armoury-crate-for-linux.git
cd armoury-crate-for-linux
git remote add upstream https://github.com/Irzox24/armoury-crate-for-linux.git
git switch -c document-model-support
```

Documentation changes need no hardware setup. For application work, review the [runtime dependencies](../README.en.md#install-on-a-g531gd). Keep your changes focused on one model, feature, or bug.

## Adding a laptop model

1. **Start with read-only detection.** Inspect `src/telemetry.py` and `src/monitor20.py`. Display `--` when a sensor has no reading.
2. **Map power profiles.** Check `src/operating.py` for AC requirements and available profiles. Verify the battery and adapter paths on your laptop. The G531GD uses `BAT0` and `AC0`.
3. **Identify the lighting controller.** Review `src/aura.py`, `src/live_aura.py`, and `src/lighting20.py`. The G531GD uses controller 1866, one keyboard zone, and six light bar segments. Do not send its lighting packets to unverified hardware.
4. **Keep fan controls model-specific.** The privileged helper in `src/manual_worker.py` checks for a particular ASUS fan interface. Preserve these checks. Never assume another model uses the same PWM values.
5. **Expose only verified controls.** Use the disabled controls and explanations in `src/ui20.py` and `src/pages20.py` for unavailable features. Add tests for unsupported hardware. Update `packaging/installer.py` only after verifying the new hardware and its capabilities.

## Testing

Run Ruff 0.17.8 from the repository root. Ruff is a development tool and can run in a separate virtual environment.

```sh
ruff check .
ruff format --check .
```

Run the installer tests from the repository root. They use a temporary home directory and simulate service changes.

```sh
python3 -B -m unittest -v tests.test_installer
```

Some integration tests require a G531GD, `asusd`, and a KDE session. On a compatible test system, run the full suite with system Python.

```sh
QT_QPA_PLATFORM=offscreen python3 -B -m unittest discover -v
```

Offscreen mode hides the windows. It does **not** isolate hardware access. Mock all hardware writes in automated tests. For UI changes, check 850 × 480 and 1920 × 1080.

## Submit a pull request

Push your branch to your fork and open a pull request against `Irzox24/armoury-crate-for-linux` on `main`. Link any related issue. Include what changed, how to reproduce the original problem, and the tests you ran.

For hardware changes, list the exact model, what you verified on the laptop, what you simulated, and which features remain disabled. Include results on both AC and battery when relevant. A clear description of untested behavior helps other owners verify it.
