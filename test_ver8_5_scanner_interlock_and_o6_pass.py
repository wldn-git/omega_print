import shutil
import tempfile
import unittest
from unittest.mock import patch, MagicMock
import tkinter as tk

from data_manager import DataManager
import i18n
from main import OmegaBatchApp


class TestVer85ScannerInterlockAndO6Pass(unittest.TestCase):
    """
    Unit test suite untuk ver8.5:
    1. Interlock Scanner: Saat PAUSED, READY, STOPPED, ALARM (E-Stop / 3x FAILED), RESYNC, atau RECONNECT,
       data scanner tetap memperbarui monitor Tab Koneksi namun TIDAK masuk ke waiting_queue / judgement QC.
    2. Masuk PAUSE langsung membersihkan pending dual-scan & mencegah timer timeout memicu FAIL.
    3. Sinyal PASS di Modbus Coil O6 (address=6 / 00007) langsung aktif saat QC PASS menggunakan durasi
       pass_pulse_var (default 800 ms) TANPA terpengaruh pusher_delay maupun pusher_pulse.
    4. Konfigurasi pass_pulse tersimpan & termuat aman di data/config.json dan memicu dirty badge.
    5. Tombol Uji PASS Signal (DO 6), LED O6 (7 DO LEDs), dan kunci i18n v8.5 bebas ikon/emoji.
    """

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp(prefix="omega_v85_")
        self.dm = DataManager(base_dir=self.temp_dir)
        self.root = tk.Tk()
        self.root.withdraw()
        with patch("main.LoginDialog"), \
             patch.object(OmegaBatchApp, "start_api_server", return_value=None), \
             patch.object(OmegaBatchApp, "auto_connect_hardware_on_startup", return_value=None), \
             patch.object(OmegaBatchApp, "check_interrupted_session_on_startup", return_value=None), \
             patch.object(OmegaBatchApp, "_start_ink_polling_thread", return_value=None), \
             patch.object(OmegaBatchApp, "_start_hardware_watchdog_thread", return_value=None):
            self.app = OmegaBatchApp(self.root)
        self.app.data_manager = self.dm
        self.app.is_simulation.set(True)

    def tearDown(self):
        try:
            self.root.destroy()
        except Exception:
            pass
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def _seed_queue(self, count=3):
        self.app.is_printing = True
        self.app.pause_requested = False
        self.app.stop_requested = False
        self.app.batch_completed = False
        self.app.is_resyncing_printer = False
        self.app.cascade_warning_active = False
        self.app.interlock_alarm_active = False
        self.app._printer_reconnect_active = False
        self.app.is_listening1 = True
        self.app.is_listening2 = True
        self.app.expected_total_judgments = count
        self.app.current_judgments = 0
        self.app.waiting_queue.clear()
        self.app.table_items_data.clear()
        self.app.current_box_scans = {"side1": None, "side2": None}
        for i in range(1, count + 1):
            k = f"v85_{i}"
            self.app.table_items_data[k] = {
                "no": i, "sku": "NK212", "qr": f"QR85_00{i}", "mat": "MAT_01",
                "status": "WAIT", "r1": "-", "r2": "-"
            }
            self.app.waiting_queue.append(k)

    def test_01_scanner_interlock_blocks_qc_when_not_running(self):
        """Scan yang masuk saat PAUSED/READY/STOPPED/ALARM/RESYNC/RECONNECT tidak boleh menggeser waiting_queue."""
        self._seed_queue(3)

        blocked_states = [
            ("PAUSED", {"pause_requested": True}),
            ("READY", {"is_printing": False}),
            ("STOPPED", {"stop_requested": True}),
            ("ALARM_ESTOP", {"interlock_alarm_active": True}),
            ("ALARM_3X", {"cascade_warning_active": True}),
            ("RESYNC", {"is_resyncing_printer": True}),
            ("RECONNECT", {"_printer_reconnect_active": True}),
        ]

        with patch.object(self.app, "simulate_judge") as mock_judge:
            for name, overrides in blocked_states:
                self._seed_queue(3)
                for attr, val in overrides.items():
                    setattr(self.app, attr, val)

                self.app.process_scanned_data(1, f"BUMP_{name}_1")
                self.app.process_scanned_data(2, f"BUMP_{name}_2")

                # Monitor Tab Koneksi tetap ter-update untuk tes teknisi
                self.assertEqual(self.app.last_scan_result1.get(), f"BUMP_{name}_1")
                self.assertEqual(self.app.last_scan_result2.get(), f"BUMP_{name}_2")
                # Antrean QC & sequence 100% utuh, simulate_judge tidak pernah dipanggil
                self.assertEqual(list(self.app.waiting_queue), ["v85_1", "v85_2", "v85_3"], f"Sequence bergeser pada status {name}")
                self.assertEqual(self.app.current_box_scans, {"side1": None, "side2": None})
                mock_judge.assert_not_called()

    def test_02_pause_clears_pending_dual_scan_and_blocks_timeout_then_resume_works(self):
        """Klik PAUSE membersihkan setengah-bacaan & memblokir dual-scan timeout; setelah RESUME bacaan PASS berjalan normal."""
        self._seed_queue(3)
        with patch.object(self.app, "trigger_pass_signal") as mock_pass, \
             patch.object(self.app, "schedule_box_rejection") as mock_fail, \
             patch.object(self.app, "save_current_checkpoint"):
            # Sisi 1 sempat masuk saat RUNNING
            self.app.process_scanned_data(1, "QR85_001")
            self.assertEqual(self.app.current_box_scans["side1"], "QR85_001")

            # Operator klik PAUSE -> buffer langsung dibersihkan
            self.app.toggle_pause_batch()
            self.assertTrue(self.app.pause_requested)
            self.assertEqual(self.app.current_box_scans, {"side1": None, "side2": None})

            # Jika callback timeout sempat terpanggil saat PAUSED -> diabaikan, tidak jadi FAIL!
            self.app._on_dual_scan_timeout()
            self.assertEqual(list(self.app.waiting_queue), ["v85_1", "v85_2", "v85_3"])
            mock_fail.assert_not_called()

            # Operator klik RESUME -> bacaan dual-scan kardus #1 PASS normal
            self.app.toggle_pause_batch()
            self.assertFalse(self.app.pause_requested)
            self.app.process_scanned_data(1, "QR85_001")
            self.app.process_scanned_data(2, "QR85_001")

            self.assertEqual(list(self.app.waiting_queue), ["v85_2", "v85_3"])
            self.assertEqual(self.app.count_ok, 1)
            mock_pass.assert_called_once_with(1)
            mock_fail.assert_not_called()

    def test_03_pass_judgement_fires_o6_immediately_without_pusher_delay(self):
        """QC PASS menembak Modbus O6 (Coil 6) seketika sesuai pass_pulse_var (800 ms) tanpa menunggu pusher_delay."""
        self._seed_queue(3)
        self.app.modbus_mode.set("TCP")
        self.app.modbus_role.set("Server (Opsi B: PLC TCPMDR/W)")
        self.app.pusher_delay_var.set("5000")  # Delay besar 5 detik khusus pusher O0
        self.app.pusher_pulse_var.set("2000")  # Pulse pusher O0 = 2000 ms
        self.app.pass_pulse_var.set("800")     # Pulse PASS O6 = 800 ms
        self.app.modbus.server_pulse_do = MagicMock()

        with patch.object(self.app, "schedule_box_rejection") as mock_rej, \
             patch.object(self.app, "save_current_checkpoint"):
            self.app.simulate_judge(True, side1_val="QR85_001", side2_val="QR85_001")

        # O6 langsung ditembak tanpa menunggu 5000 ms pusher_delay, durasi tepat 0.8s!
        self.app.modbus.server_pulse_do.assert_called_once()
        kwargs = self.app.modbus.server_pulse_do.call_args.kwargs
        self.assertEqual(kwargs.get("address"), 6)
        self.assertAlmostEqual(kwargs.get("duration"), 0.8, places=3)
        mock_rej.assert_not_called()
        if hasattr(self.app, "do_leds") and len(self.app.do_leds) >= 7:
            self.assertEqual(self.app.do_leds[6].cget("bg"), "#16a34a")

    def test_04_pass_pulse_default_800_persists_in_config_and_triggers_dirty_badge(self):
        """Default pass_pulse=800 ms, ubah nilai memicu dirty badge, simpan ke config.json & termuat kembali dengan benar."""
        self.assertEqual(self.app.pass_pulse_var.get(), "800")
        self.app._config_dirty = False
        self.app._update_config_save_badge()

        self.app.pass_pulse_var.set("650")
        self.assertTrue(self.app._config_dirty)
        self.assertEqual(self.app.lbl_cfg_save_state.cget("fg"), "#b45309")

        with patch("main.messagebox.showinfo"):
            ok = self.app.save_hardware_config(show_msg=True)
        self.assertTrue(ok)
        self.assertFalse(self.app._config_dirty)
        self.assertEqual(self.dm.load_config().get("pass_pulse"), "650")

        # Simulasikan restart -> ubah ke default lalu load_hardware_config
        self.app.pass_pulse_var.set("800")
        self.app.load_hardware_config()
        self.assertEqual(self.app.pass_pulse_var.get(), "650")
        self.assertFalse(self.app._config_dirty)

    def test_05_manual_test_pass_button_o6_led_and_i18n_keys(self):
        """Verifikasi tombol Uji PASS Signal (DO 6), 7 DO LEDs (O0..O6), dan kunci i18n v8.5 bebas ikon."""
        self.assertTrue(hasattr(self.app, "btn_test_pass"))
        self.assertTrue(hasattr(self.app, "lbl_pass_pulse"))
        self.assertEqual(len(self.app.do_leds), 7)

        self.app.modbus_mode.set("TCP")
        self.app.modbus_role.set("Server (Opsi B: PLC TCPMDR/W)")
        self.app.pass_pulse_var.set("800")
        self.app.modbus.is_tcp_server_running = MagicMock(return_value=True)
        self.app.modbus.server_pulse_do = MagicMock()

        with patch("main.messagebox.showinfo") as mock_info:
            self.app.manual_test_pass_signal()
            mock_info.assert_called_once()
        self.app.modbus.server_pulse_do.assert_called_once_with(address=6, duration=0.8)

        for lang in ("id", "en"):
            for k in ("btn_test_pass", "lbl_pass_pulse", "do6_title", "do6_desc"):
                self.assertIn(k, i18n.TRANSLATIONS[lang])
                val = i18n.TRANSLATIONS[lang][k]
                bad = [c for c in val if ord(c) > 0x2000 and c not in "\u2014\u2013\u2022\u2018\u2019\u201c\u201d\u2026"]
                self.assertEqual(bad, [], f"Karakter ikon ditemukan pada {lang}.{k}: {bad}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
