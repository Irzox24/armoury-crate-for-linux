"""Simulated Linux sensors and NVIDIA process results. No system writes or live queries."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

import panel
import telemetry


class TelemetryTest(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def sensor(self, name, value):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(str(value))
        return path

    def test_strix_name_and_local_alias_do_not_change_model(self):
        self.sensor("sys_vendor", "ASUSTeK COMPUTER INC.")
        self.sensor("product_family", "ROG Strix")
        self.sensor("product_name", "ROG Strix G531GD_G531GD")
        self.sensor("board_name", "G531GD")
        self.assertEqual(telemetry.laptop_identity(self.root).label, "ROG Strix G (G531GD)")
        prefs = Mock()
        prefs.value.return_value = " ROG  Strix G15 "
        laptop = telemetry.laptop_identity(self.root, prefs)
        prefs.value.assert_called_once_with("displayName/G531GD", "")
        self.assertEqual(laptop.name, "ROG Strix G15")
        self.assertEqual(laptop.label, "ROG Strix G15 (G531GD)")
        self.assertEqual(laptop.model, "G531GD")

    def test_specific_product_or_family_is_preserved(self):
        self.sensor("product_family", "ROG Strix")
        self.sensor("product_name", "ROG Strix G15 G513RC_G513RC")
        self.assertEqual(telemetry.laptop_identity(self.root).label, "ROG Strix G15 (G513RC)")
        self.sensor("product_name", "ROG Strix G713QR_G713QR")
        self.sensor("product_family", "ROG Strix G17")
        self.sensor("board_name", "G713QR")
        prefs = Mock()
        prefs.value.side_effect = {"displayName/G531GD": "ROG Strix G15"}.get
        self.assertEqual(telemetry.laptop_identity(self.root, prefs).label, "ROG Strix G17 (G713QR)")

    def test_missing_or_generic_dmi_never_invents_a_strix(self):
        self.assertEqual(telemetry.laptop_identity(self.root).label, "Laptop")
        self.sensor("product_name", "System Product Name")
        self.sensor("board_name", "To Be Filled By O.E.M.")
        self.sensor("product_family", "Default string")
        self.assertEqual(telemetry.laptop_identity(self.root).label, "Laptop")
        self.sensor("board_name", "ABC123")
        self.assertEqual(telemetry.laptop_identity(self.root).label, "ABC123")

    def test_cpu_brand_string_comes_from_the_first_named_processor(self):
        info = self.sensor("cpuinfo", "processor : 0\nmodel : 142\n")
        self.assertEqual(telemetry.cpu_model(info), "CPU --")
        info.write_text("model name\t:   AMD Ryzen  7  6800H\nmodel name : Other\n")
        self.assertEqual(telemetry.cpu_model(info), "AMD Ryzen 7 6800H")
        info.unlink()
        self.assertEqual(telemetry.cpu_model(info), "CPU --")

    def test_cpu_load_uses_counter_deltas_excluding_iowait(self):
        load, sample = telemetry.cpu_usage("cpu 10 0 0 80 10 0 0 0", None)
        self.assertIsNone(load)
        self.assertEqual(telemetry.cpu_usage("cpu 30 0 10 140 20 0 0 0", sample)[0], 30)
        self.assertIsNone(telemetry.cpu_usage("cpu 1 0 0 3", sample)[0])
        self.assertEqual(telemetry.cpu_usage("", sample), (None, None))

    def test_memory_uses_available_and_root_free_space(self):
        stats = "MemTotal:  16777216 kB\nMemFree:  123456 kB\nMemAvailable:  4194304 kB\n"
        self.assertEqual(telemetry.memory_gib(stats), (16, 4))
        self.assertIsNone(telemetry.memory_gib("MemTotal: 0 kB"))
        w = Mock(dram_clock=None, configured_rate="--", details={"RAM": Mock()})
        with patch("panel.read", return_value=stats), patch("panel.shutil.disk_usage") as usage:
            usage.return_value.free = 12 * 2**30
            panel.Panel.sample_memory(w)
            self.assertEqual((w.mem_free, w.disk_free), ("4.0 GiB", "12.0 GiB"))
            w.tile.assert_called_with("RAM", 75, "16.0 GiB", "12.0 GiB terpakai")
            usage.side_effect = OSError
            panel.Panel.sample_memory(w)
            self.assertEqual(w.disk_free, "--")
            self.assertIsNone(w.disk_usage)

    def test_dram_clock_preferred_over_configured_speed_and_never_rated_speed(self):
        dmi = self.sensor(
            "dmi",
            "E:MEMORY_DEVICE_0_CONFIGURED_SPEED_MTS=2667\n"
            "E:MEMORY_DEVICE_2_SPEED_MTS=3200\n"
            "E:MEMORY_DEVICE_2_CONFIGURED_SPEED_MTS=2667\n",
        )
        configured = telemetry.configured_ram_rate(dmi)
        self.assertEqual(configured, "2667 MT/s (BIOS)")
        self.sensor("devfreq/gpu/name", "gpu")
        self.sensor("devfreq/gpu/cur_freq", 405000000)
        self.sensor("devfreq/ram/name", "ddr")
        clock = telemetry.dram_clock(self.root / "devfreq")
        self.assertEqual(telemetry.ram_rate(clock, configured), configured)
        self.sensor("devfreq/ram/cur_freq", 1333000000)
        self.assertEqual(telemetry.ram_rate(clock, configured), "1333 MHz")
        dmi.write_text("E:MEMORY_DEVICE_2_SPEED_MTS=3200\n")
        self.assertEqual(telemetry.configured_ram_rate(dmi), "--")

    def test_voltage_uses_only_explicitly_identified_core_rails(self):
        self.sensor("in0_input", 11753)
        self.sensor("in1_label", "CPU VID")
        self.sensor("in1_input", 1030)
        channels = {"asus": self.root}
        self.assertEqual(telemetry.voltage_inputs(channels), (None, None))
        self.sensor("in2_label", "CPU Vcore")
        self.sensor("in2_input", 953)
        self.sensor("in3_label", "GPU Core Voltage")
        self.sensor("in3_input", 990)
        cpu, gpu = telemetry.voltage_inputs(channels)
        self.assertEqual(telemetry.voltage(cpu), "0.953 V")
        self.assertEqual(telemetry.voltage(gpu), "0.990 V")
        cpu.unlink()
        self.assertEqual(telemetry.voltage(cpu), "--")

    def test_fan_peaks_persist_while_live_rpm_changes(self):
        w = Mock(
            hw={"asus": self.root}, cpu_rail=None, last_cpu=None, details={"CPU": Mock()}, fan_peaks={}
        )
        values = {"fan1_input": "6500", "fan2_input": "0"}
        with patch("panel.read", side_effect=lambda path: values.get(Path(path).name, "")):
            panel.Panel.sample_cpu_and_fans(w)
            self.assertEqual((w.fan_cpu_peak, w.fan_gpu_peak), ("6500 RPM", "0 RPM"))
            values.update(fan1_input="5000", fan2_input="7000")
            panel.Panel.sample_cpu_and_fans(w)
            self.assertEqual((w.fan_cpu_peak, w.fan_gpu_peak), ("6500 RPM", "7000 RPM"))
            w.tile.assert_called_with("CPU", None, "—", "Kipas CPU   5000 RPM")

    def test_no_display_adapter_or_driver_does_not_invent_specs(self):
        self.assertIsNone(telemetry.display_device(self.root))
        self.assertEqual(telemetry.pci_gpu_name(None), "")
        self.assertEqual(telemetry.gpu_caption("", None), "GPU -- · VRAM --")
        self.assertEqual(telemetry.gpu_caption("Intel Arc", 8128), "Intel Arc · VRAM 8128 MiB")

    def test_amd_uses_only_reported_vram_when_active_and_never_starts_nvidia_smi(self):
        self.sensor("0000:00:02.0/class", "0x030000")
        self.sensor("0000:00:02.0/vendor", "0x8086")
        self.sensor("0000:03:00.0/class", "0x030200")
        self.sensor("0000:03:00.0/vendor", "0x1002")
        self.sensor("0000:03:00.0/mem_info_vis_vram_total", 256 * 2**20)
        self.sensor("0000:03:00.0/mem_info_gtt_total", 16 * 2**30)
        runtime = self.sensor("0000:03:00.0/power/runtime_status", "suspended")
        self.sensor("udev/+pci:0000:03:00.0", "E:ID_MODEL_FROM_DATABASE=Navi 23 [Radeon RX 6600M]")
        gpu = telemetry.display_device(self.root)
        self.assertEqual(telemetry.pci_gpu_name(gpu, self.root / "udev"), "AMD Radeon RX 6600M")
        self.assertIsNone(telemetry.drm_vram_mib(gpu))
        self.sensor("0000:03:00.0/mem_info_vram_total", 8 * 2**30)
        w = Mock(gpu_device=gpu, uses_nvidia=False, vram_mib=None)
        w.gpu.state.return_value = panel.QProcess.ProcessState.NotRunning
        panel.Panel.query_gpu(w)
        self.assertIsNone(w.vram_mib)
        runtime.write_text("active")
        panel.Panel.query_gpu(w)
        self.assertEqual(w.vram_mib, 8192)
        w.gpu.start.assert_not_called()

    def test_partial_nvidia_readings(self):
        sample = telemetry.parse_gpu("0, 51, [N/A], 4096, 151, 1911, 405, [N/A], NVIDIA Test\n")
        self.assertEqual(
            sample, telemetry.GpuSample(0, 51, "—", (151, 1911, 405), "--", "NVIDIA Test", 4096)
        )
        sample = telemetry.parse_gpu("[N/A], N/A, 450, 4096, 1500, N/A, 3504, 34.21, [N/A]")
        self.assertEqual(
            sample,
            telemetry.GpuSample(None, None, "450 / 4096 MiB", (1500, None, 3504), "34.2 W", "", 4096),
        )
        row = '0, 55, 123, [N/A], 500, 2100, 400, [N/A], "GPU, mobile"'
        sample = telemetry.parse_gpu(row)
        self.assertEqual((sample.name, sample.total_mib), ("GPU, mobile", None))
        self.assertIsNone(telemetry.parse_gpu(row + "\n" + row))
        self.assertIsNone(telemetry.parse_gpu("GPU not found"))

    def test_suspend_skips_query_and_discards_result_if_gpu_sleeps_mid_query(self):
        self.sensor("0000:00:00.1/vendor", "0x10de")
        self.sensor("0000:00:00.1/class", "0x040300")
        self.sensor("0000:00:02.0/vendor", "0x8086")
        self.sensor("0000:00:02.0/class", "0x030000")
        self.sensor("0000:02:00.0/vendor", "0x10de")
        self.sensor("0000:02:00.0/class", "0x030200")
        self.sensor("0000:02:00.0/hwmon/hwmon2/in0_label", "Vcore")
        self.sensor("0000:02:00.0/hwmon/hwmon2/in0_input", 812)
        state = self.sensor("0000:02:00.0/power_state", "D3cold")
        runtime = self.sensor("0000:02:00.0/power/runtime_status", "suspended")
        gpu = telemetry.display_device(self.root)
        self.assertEqual(gpu.name, "0000:02:00.0")
        w = Mock(gpu_device=gpu, uses_nvidia=True, gpu_fan=4000, gpu_rail=None, details={"GPU": Mock()})
        w.tile_names = {"GPU": Mock()}
        w.gpu_values = panel.Panel.gpu_values.__get__(w)
        w.gpu.state.return_value = panel.QProcess.ProcessState.NotRunning
        panel.Panel.query_gpu(w)
        runtime.write_text("active")
        panel.Panel.query_gpu(w)
        w.gpu.start.assert_not_called()
        state.write_text("D0")
        panel.Panel.query_gpu(w)
        self.assertIn(gpu.name, w.gpu.start.call_args.args[1])
        self.assertIn("--query-gpu=" + telemetry.GPU_FIELDS, w.gpu.start.call_args.args[1])
        w.gpu.readAllStandardOutput.return_value = b"17,52,700,6144,810,1911,405,14.2,NVIDIA RTX 3060"
        panel.Panel.gpu_done(w, 0, panel.QProcess.ExitStatus.NormalExit)
        self.assertEqual(w.gpu_power, "14.2 W")
        self.assertEqual(w.gpu_voltage, "0.812 V")
        w.tile_names["GPU"].setText.assert_called_once_with("NVIDIA RTX 3060")
        self.assertEqual((w.gpu_name, w.vram_mib), ("NVIDIA RTX 3060", 6144))
        w.gpu.readAllStandardOutput.return_value = b"10,51,900,[N/A],810,1911,405,12.2,[N/A]"
        panel.Panel.gpu_done(w, 0, panel.QProcess.ExitStatus.NormalExit)
        self.assertEqual((w.gpu_name, w.vram_mib), ("NVIDIA RTX 3060", 6144))
        panel.Panel.query_gpu(w)
        runtime.write_text("suspending")
        w.gpu.readAllStandardOutput.return_value = b"0,0,0,1024,0,0,0,0,Wrong GPU"
        panel.Panel.gpu_done(w, 0, panel.QProcess.ExitStatus.NormalExit)
        self.assertEqual((w.gpu_name, w.vram_mib), ("NVIDIA RTX 3060", 6144))
        self.assertEqual(w.clocks, (None, None, None))
        self.assertEqual((w.gpu_power, w.gpu_voltage), ("--", "--"))
        w.tile.assert_called_with("GPU", None, "Nonaktif", "Kipas GPU   4000 RPM")
