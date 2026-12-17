import shutil
import tempfile
import threading
import time
import unittest
from unittest.mock import MagicMock, patch
import tkinter as tk

import i18n
from data_manager import DataManager
from main import OmegaBatchApp
from modbus_io import ModbusController


class TestVer91ModbusInterlockAndDisconnect(unittest.TestCase):
    """
    Unit test suite untuk ver9.1 — Penyetaraan Interlock & Deteksi Disconnect PLC / Modbus I/O:
    1. Indikator sidebar Modbus I/O berubah MERAH (#ef4444) saat offline dan HIJAU (#10b981) saat online/simulasi.
    2. Popup alarm hardware disconnect mendukung device_type='modbus' (info target, tombol unclipped, auto-dismiss).
    3. Mode Modbus TCP Server (Opsi B) mendeteksi aktivitas polling PLC real-time (anti 'palsu hijau' saat PLC diam/putus).
    4. io_monitor_loop mode Client: 3x gagal saat RUNNING -> auto-PAUSE + modbus_alarm_active + popup alarm; pulih -> auto-dismiss & release interlock.
    5. io_monitor_loop mode Client: 3x gagal saat standby (setelah pernah terhubung) -> dot merah + popup alarm; stop manual tidak memicu popup.
    6. Pre-flight interlock di run_batch_print() & toggle_pause_batch() (RESUME) memblokir jika Modbus offline (non-simulasi, non-bypass).
    7. Kunci i18n dev_name_modbus (ID & EN) lengkap & pure ASCII.
    """

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp(prefix="omega_v91_")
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
        self.app.modbus = MagicMock(spec=ModbusController)
        self.app.is_io_running = False

    def tearDown(self):
        self.app.is_io_running = False
        if hasattr(self.app, "_active_alarm_dialogs"):
            for _, w in list(self.app._active_alarm_dialogs.items()):
                try:
                    w.destroy()
                except Exception:
                    pass
            self.app._active_alarm_dialogs.clear()
        try:
            self.root.destroy()
        except Exception:
            pass
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def _pump(self, seconds=0.15):
        end = time.time() + seconds
        while time.time() < end:
            try:
                self.root.update()
            except Exception:
                break
            time.sleep(0.02)

    def test_01_sidebar_modbus_dot_red_when_offline_green_when_online_or_sim(self):
        self.app.is_simulation.set(False)
        self.app.modbus_connected = False
        self.app.update_hardware_indicators()
        self._pump(0.05)
        col_off = self.app.canvas_hw_m.itemcget(self.app.dot_hw_modbus, "fill")
        self.assertEqual(col_off.lower(), "#ef4444", "Dot Modbus harus MERAH saat offline (non-simulasi)")

        self.app.modbus_connected = True
        self.app.update_hardware_indicators()
        self._pump(0.05)
        col_on = self.app.canvas_hw_m.itemcget(self.app.dot_hw_modbus, "fill")
        self.assertEqual(col_on.lower(), "#10b981", "Dot Modbus harus HIJAU saat online")

        self.app.modbus_connected = False
        self.app.is_simulation.set(True)
        self.app.update_hardware_indicators()
        self._pump(0.05)
        col_sim = self.app.canvas_hw_m.itemcget(self.app.dot_hw_modbus, "fill")
        self.assertEqual(col_sim.lower(), "#10b981", "Dot Modbus harus HIJAU saat Mode Simulasi aktif")

    def test_02_hardware_alarm_popup_modbus_creation_and_auto_dismiss(self):
        self.app.modbus_mode.set("TCP")
        self.app.modbus_role.set("Client (Master)")
        self.app.modbus_ip.set("192.168.100.111")
        self.app.modbus_port.set("502")

        self.root.deiconify()
        self.root.update()
        try:
            self.app.show_hardware_alarm_popup("modbus")
            self._pump(0.1)
            self.assertIn("modbus", self.app._active_alarm_dialogs)
            win = self.app._active_alarm_dialogs["modbus"]
            self.assertTrue(win.winfo_exists())
            self.assertGreaterEqual(win.btn_retry.winfo_height(), 24)
            self.assertGreaterEqual(win.btn_close.winfo_height(), 24)

            # Pastikan teks target Modbus muncul di dalam popup
            texts = []
            def _collect(w):
                if isinstance(w, tk.Label):
                    texts.append(str(w.cget("text")))
                for ch in w.winfo_children():
                    _collect(ch)
            _collect(win)
            self.assertTrue(any("192.168.100.111:502" in t for t in texts), f"Target Modbus tidak ditemukan di label: {texts}")

            # Auto-dismiss saat pulih
            self.app._dismiss_alarm_popup("modbus")
            self._pump(0.08)
            self.assertNotIn("modbus", self.app._active_alarm_dialogs)
        finally:
            self.root.withdraw()

    def test_03_modbus_server_option_b_tracks_real_plc_client_activity(self):
        mb = ModbusController()
        test_port = 15519
        ok, msg = mb.start_tcp_server(host="127.0.0.1", port=test_port)
        self.assertTrue(ok, msg)
        try:
            # Belum ada PLC polling -> WAJIB False (anti palsu hijau!)
            self.assertFalse(mb.is_plc_client_active(timeout_sec=2.0))

            # PLC melakukan pembacaan coils via Modbus TCP
            from pyModbusTCP.client import ModbusClient
            c = ModbusClient("127.0.0.1", test_port, auto_open=True, auto_close=True)
            res = c.read_coils(0, 6)
            self.assertIsNotNone(res)

            # Sekarang PLC tercatat aktif!
            self.assertTrue(mb.is_plc_client_active(timeout_sec=2.0))
            self.assertEqual(mb.get_last_plc_client_ip(), "127.0.0.1")

            # Simulasikan PLC berhenti polling melewati timeout -> kembali False!
            mb._last_plc_activity_ts = time.time() - 10.0
            self.assertFalse(mb.is_plc_client_active(timeout_sec=5.0))
        finally:
            mb.stop_tcp_server()
            self.assertFalse(mb.is_plc_client_active(timeout_sec=5.0))

    def test_04_io_monitor_loop_disconnect_during_running_pauses_popups_and_recovers(self):
        self.app.is_simulation.set(False)
        self.app.panel_bypass_mode = False
        self.app.is_printing = True
        self.app.pause_requested = False
        self.app.modbus_connected = True
        self.app._modbus_ever_connected = True
        self.app._manual_disconnect_modbus = False
        self.app.printer_connected = True
        self.app.is_listening1 = True
        self.app.is_listening2 = True

        # 4x gagal lalu 3x sukses (pulih)
        call_seq = {"n": 0}
        def _fake_read_tcp(*args, **kwargs):
            call_seq["n"] += 1
            if call_seq["n"] <= 4:
                return False, [], [], "Connection refused"
            return True, [False, False, False, False, False, False], [False] * 7, ""

        self.app.modbus.read_io_tcp.side_effect = _fake_read_tcp
        self.app.modbus.write_coil_tcp.return_value = (True, "OK")
        self.app.is_io_running = True

        cfg = {
            "mode": "TCP", "role": "Client (Master)", "slave": 1,
            "ip": "192.168.100.111", "port": "502", "is_simulation": False,
        }

        popup_calls = []
        dismiss_calls = []
        with patch.object(self.app, "show_hardware_alarm_popup", side_effect=lambda d: popup_calls.append(d)), \
             patch.object(self.app, "_dismiss_alarm_popup", side_effect=lambda d: dismiss_calls.append(d)):
            t = threading.Thread(target=self.app.io_monitor_loop, args=(cfg,), daemon=True)
            t.start()

            # Tunggu sampai 4x gagal selesai & masuk kondisi disconnect alarm
            deadline = time.time() + 5.0
            while time.time() < deadline and call_seq["n"] < 4:
                self._pump(0.05)

            # Tunggu hingga recovery (call >= 6) & modbus_connected pulih
            deadline = time.time() + 5.0
            while time.time() < deadline and (call_seq["n"] < 6 or not self.app.modbus_connected):
                self._pump(0.05)
            self.app.is_io_running = False
            t.join(timeout=2.0)
            self._pump(0.25)

        self.assertIn("modbus", popup_calls, "Disconnect Modbus saat RUNNING harus memanggil show_hardware_alarm_popup('modbus')")
        self.assertIn("modbus", dismiss_calls, "Saat Modbus pulih harus memanggil _dismiss_alarm_popup('modbus')")
        self.assertTrue(self.app.pause_requested, "Disconnect saat RUNNING harus auto-PAUSE")
        self.assertTrue(self.app.modbus_connected, "Setelah pulih modbus_connected harus True")
        self.assertFalse(self.app.modbus_alarm_active, "Setelah pulih modbus_alarm_active harus False")
        self.assertFalse(self.app.interlock_alarm_active, "Setelah pulih (DI 3=0) interlock_alarm_active harus dilepas agar tidak nyangkut")

    def test_05_preflight_interlock_blocks_start_and_resume_when_modbus_offline(self):
        # Siapkan 1 data siap cetak di treeview
        self.app.is_simulation.set(False)
        self.app.panel_bypass_mode = False
        self.app.printer_connected = True
        self.app.is_listening1 = True
        self.app.is_listening2 = True
        self.app.modbus_connected = False
        self.app.modbus_alarm_active = False
        self.app.interlock_alarm_active = False
        self.app.last_stop_btn_state = False

        item_id = self.app.tree.insert("", "end", values=("1", "NK212", "QR001", "MAT1", "Siap Cetak"))
        self.app.batch_item_keys = [item_id]

        # A. run_batch_print: jika user pilih 'No' & Admin menolak otorisasi -> batch TIDAK mulai!
        with patch("main.messagebox.askyesno", return_value=False) as mock_ask, \
             patch.object(self.app, "require_admin_authorization", return_value=False) as mock_auth, \
             patch.object(self.app, "_worker_batch_print") as mock_worker:
            self.app.run_batch_print()
            self.assertTrue(mock_ask.called)
            self.assertTrue(mock_auth.called)
            self.assertFalse(mock_worker.called, "Batch tidak boleh mulai saat Modbus offline & Admin tidak otorisasi")

        # B. toggle_pause_batch (RESUME): jika Modbus offline -> harus diblokir & tetap PAUSE!
        self.app.is_printing = True
        self.app.pause_requested = True
        with patch.object(self.app, "require_admin_authorization", return_value=True) as mock_auth2, \
             patch("main.messagebox.showwarning") as mock_warn:
            self.app.toggle_pause_batch()
            self.assertTrue(mock_auth2.called)
            self.assertTrue(mock_warn.called)
            self.assertTrue(self.app.pause_requested, "RESUME wajib diblokir selama PLC / Modbus offline")

        # C. Setelah Modbus kembali online -> RESUME berhasil!
        self.app.modbus_connected = True
        with patch.object(self.app, "send_and_read"):
            self.app.toggle_pause_batch()
        self.assertFalse(self.app.pause_requested, "RESUME harus berhasil setelah Modbus online")

    def test_06_i18n_dev_name_modbus_bilingual_and_pure_ascii(self):
        orig_lang = i18n.get_lang()
        try:
            for lang in ("id", "en"):
                i18n.i18n.set_lang(lang)
                val = i18n.tr("dev_name_modbus", target="192.168.100.111:502")
                self.assertIn("Modbus", val)
                self.assertIn("192.168.100.111:502", val)
                for ch in val:
                    self.assertLessEqual(ord(ch), 0x007F)
        finally:
            i18n.i18n.set_lang(orig_lang)


if __name__ == "__main__":
    unittest.main(verbosity=2)
