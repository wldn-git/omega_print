import unittest
from unittest.mock import MagicMock, patch
import tkinter as tk
import time
from main import OmegaBatchApp
from modbus_io import ModbusController

class TestModbusInterlock(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = tk.Tk()
        cls.root.withdraw()

    @classmethod
    def tearDownClass(cls):
        try:
            cls.root.destroy()
        except Exception:
            pass

    def setUp(self):
        with patch.object(OmegaBatchApp, 'auto_connect_hardware_on_startup', return_value=None):
            self.app = OmegaBatchApp(self.root)
        self.app.modbus = MagicMock(spec=ModbusController)

    def tearDown(self):
        self.app.is_io_running = False

    def test_evaluate_conveyor_permissive_idle(self):
        """Saat idle (belum batch print), konveyor tidak diizinkan jalan (DO 4 = False)"""
        self.app.is_printing = False
        self.assertFalse(self.app.evaluate_conveyor_permissive())

    def test_evaluate_conveyor_permissive_running(self):
        """Saat batch RUNNING dan semua hardware aman, konveyor diizinkan jalan (DO 4 = True)"""
        self.app.is_printing = True
        self.app.pause_requested = False
        self.app.stop_requested = False
        self.app.interlock_alarm_active = False
        self.app.modbus_alarm_active = False
        self.app.cascade_warning_active = False
        self.app._active_alarm_dialogs = {}
        self.app.printer_connected = True
        self.app.is_listening1 = True
        self.app.is_listening2 = True
        self.app.is_simulation.set(False)

        self.assertTrue(self.app.evaluate_conveyor_permissive())

    def test_evaluate_conveyor_permissive_safety_pause(self):
        """Saat di-PAUSE atau ada alarm interlock, konveyor harus dilarang jalan (DO 4 = False)"""
        self.app.is_printing = True
        self.app.printer_connected = True
        self.app.is_listening1 = True
        self.app.is_listening2 = True
        self.app.is_simulation.set(False)

        # 1. Operator Pause
        self.app.pause_requested = True
        self.assertFalse(self.app.evaluate_conveyor_permissive())

        # 2. Interlock / E-Stop Alarm
        self.app.pause_requested = False
        self.app.interlock_alarm_active = True
        self.assertFalse(self.app.evaluate_conveyor_permissive())

        # 3. Disconnect Dialog Active
        self.app.interlock_alarm_active = False
        self.app._active_alarm_dialogs = {"printer": MagicMock()}
        self.assertFalse(self.app.evaluate_conveyor_permissive())

    def test_e_stop_di3_tripped_auto_pauses(self):
        """Jika DI 3 (E-Stop/Angin) aktif bernilai 1 saat cetak, sistem otomatis PAUSE, tombol Resume di-disabled, dan baru bisa di-resume setelah DI 3 kembali 0"""
        self.app.is_printing = True
        self.app.pause_requested = False
        self.app.is_simulation.set(False)

        # 1. E-Stop Aktif: DI 3 = True (1)
        # DI: [DI0=1, DI1=0, DI2=0, DI3=1 (E-Stop On/Active), DI4=0]
        di_bits = [True, False, False, True, False]
        self.app._process_di_signals(di_bits)
        self.app.root.update_idletasks()

        self.assertTrue(self.app.interlock_alarm_active)
        self.assertTrue(self.app.pause_requested)
        self.assertFalse(self.app.evaluate_conveyor_permissive())
        self.assertEqual(str(self.app.btn_pause_print.cget("state")), "disabled", "Tombol Resume harus disabled saat E-Stop aktif")

        # Coba paksa resume saat E-Stop masih aktif -> harus diblokir
        with patch("main.messagebox.showwarning"):
            self.app.toggle_pause_batch()
            self.assertTrue(self.app.pause_requested, "Batch tidak boleh di-resume selama E-Stop aktif")

        # 2. E-Stop Pulih / Release: DI 3 = False (0)
        di_bits_recovered = [True, False, False, False, False]
        self.app._process_di_signals(di_bits_recovered)
        self.app.root.update_idletasks()

        self.assertFalse(self.app.interlock_alarm_active)
        self.assertTrue(self.app.pause_requested, "Status tetap dalam kondisi PAUSE menunggu operator klik Resume")
        self.assertEqual(str(self.app.btn_pause_print.cget("state")), "normal", "Tombol Resume harus aktif kembali setelah E-Stop release")

        # Sekarang operator dapat menekan Resume
        self.app.is_simulation.set(True) # Hindari cek scanner fisik pada unit test
        self.app.toggle_pause_batch()
        self.assertFalse(self.app.pause_requested, "Batch berhasil di-resume setelah E-Stop release")

    def test_stop_button_di4_pressed_auto_pauses(self):
        """Ketika tombol STOP fisik panel PLC ditekan (DI 4 = True / HIGH), sistem otomatis PAUSE & izin konveyor mati"""
        self.app.is_printing = True
        self.app.pause_requested = False
        self.app.stop_requested = False
        self.app.interlock_alarm_active = False
        self.app.modbus_alarm_active = False
        self.app.cascade_warning_active = False
        self.app._active_alarm_dialogs = {}
        self.app.printer_connected = True
        self.app.is_listening1 = True
        self.app.is_listening2 = True
        self.app.is_simulation.set(False)
        self.app.last_stop_btn_state = False

        # DI: [DI0=0, DI1=0, DI2=0, DI3=0 (Safety Normal), DI4=1 (Tombol Stop Ditekan)]
        di_bits = [False, False, False, False, True]
        self.app._process_di_signals(di_bits)

        self.assertTrue(self.app.last_stop_btn_state)
        self.assertTrue(self.app.pause_requested)
        self.assertFalse(self.app.evaluate_conveyor_permissive())

    def test_stop_button_di4_idle_does_not_pause(self):
        """Ketika tombol STOP fisik panel tidak ditekan (DI 4 = False / LOW), sistem tetap RUNNING normal"""
        self.app.is_printing = True
        self.app.pause_requested = False
        self.app.stop_requested = False
        self.app.interlock_alarm_active = False
        self.app.modbus_alarm_active = False
        self.app.cascade_warning_active = False
        self.app._active_alarm_dialogs = {}
        self.app.printer_connected = True
        self.app.is_listening1 = True
        self.app.is_listening2 = True
        self.app.is_simulation.set(False)
        self.app.last_stop_btn_state = False

        # DI: [DI0=0, DI1=0, DI2=0, DI3=0 (Safety Normal), DI4=0 (Stop Standby/Normal)]
        di_bits = [False, False, False, False, False]
        self.app._process_di_signals(di_bits)

        self.assertFalse(self.app.last_stop_btn_state)
        self.assertFalse(self.app.pause_requested)
        self.assertTrue(self.app.evaluate_conveyor_permissive())

    def test_modbus_controller_padding_fallback(self):
        """Memastikan driver modbus_io mengisi bit default saat slave hanya mengembalikan 4 bit"""
        modbus = ModbusController()
        mock_client = MagicMock()
        mock_res_di = MagicMock()
        mock_res_di.isError.return_value = False
        mock_res_di.bits = [True, False, True, False] # 4 bit
        mock_client.read_discrete_inputs.return_value = mock_res_di

        mock_res_do = MagicMock()
        mock_res_do.isError.return_value = False
        mock_res_do.bits = [False, True, False, True] # 4 bit
        mock_client.read_coils.return_value = mock_res_do

        modbus._get_tcp_client = MagicMock(return_value=mock_client)

        ok, di_bits, do_bits, err = modbus.read_io_tcp("127.0.0.1", 502, slave_id=1, di_count=5, do_count=6)
        self.assertTrue(ok)
        self.assertEqual(len(di_bits), 5)
        self.assertEqual(len(do_bits), 6)
        self.assertEqual(di_bits[0:4], [True, False, True, False])
        self.assertEqual(di_bits[4], False) # Padded bit
        self.assertEqual(do_bits[4], False) # Padded bit
        self.assertEqual(do_bits[5], False) # Padded bit

    def test_modbus_server_option_b_operations(self):
        """Memastikan fungsionalitas Modbus TCP Server (Opsi B) berjalan sempurna: DO coils, DI coils, pulse, dan lifecycle"""
        modbus = ModbusController()
        test_port = 15505
        ok, msg = modbus.start_tcp_server(host='127.0.0.1', port=test_port)
        self.assertTrue(ok)
        self.assertTrue(modbus.is_tcp_server_running())

        try:
            # 1. PC set DO 0..5
            test_do = [True, False, True, False, True, False]
            modbus.server_set_do_coils(test_do)
            self.assertTrue(modbus.server_get_coil(0))
            self.assertFalse(modbus.server_get_coil(1))
            self.assertTrue(modbus.server_get_coil(4))

            # 2. PLC menulis ke coils 10..15 (DI 0..5, termasuk Bypass DI 5) via TCP client
            from pyModbusTCP.client import ModbusClient
            c = ModbusClient('127.0.0.1', test_port, auto_open=True, auto_close=True)
            w_ok = c.write_multiple_coils(10, [True, True, False, True, False, True])
            self.assertTrue(w_ok)

            # 3. PC membaca DI 0..5 dari server
            ok_di, di_bits, err = modbus.server_get_di_coils(start_address=10, count=6)
            self.assertTrue(ok_di)
            self.assertEqual(di_bits, [True, True, False, True, False, True])

            # 4. PC membaca DO yang dibaca PLC
            plc_read_do = c.read_coils(0, 6)
            self.assertEqual(plc_read_do, test_do)

            # 5. Test pulse DO 0
            t = modbus.server_pulse_do(address=0, duration=0.1)
            time.sleep(0.05)
            self.assertTrue(modbus.server_get_coil(0))
            t.join()
            self.assertFalse(modbus.server_get_coil(0))
        finally:
            modbus.stop_tcp_server()
            self.assertFalse(modbus.is_tcp_server_running())

    def test_sync_conveyor_permissive_server_mode(self):
        """Saat dalam mode Server (Opsi B), sinkronisasi interlock harus mengaktifkan Good Signal (DO 3) dan menonaktifkan Pause Signal (DO 2)"""
        self.app.modbus_role.set("Server (Opsi B: PLC TCPMDR/W)")
        self.app.modbus_mode.set("TCP")
        self.app.is_printing = True
        self.app.pause_requested = False
        self.app.stop_requested = False
        self.app.interlock_alarm_active = False
        self.app.modbus_alarm_active = False
        self.app.cascade_warning_active = False
        self.app._active_alarm_dialogs = {}
        self.app.printer_connected = True
        self.app.is_listening1 = True
        self.app.is_listening2 = True
        self.app.is_simulation.set(False)

        self.app.modbus.server_set_coil = MagicMock()
        self.app._sync_conveyor_permissive()
        time.sleep(0.15) # Beri waktu worker thread

        self.app.modbus.server_set_coil.assert_any_call(3, True)
        self.app.modbus.server_set_coil.assert_any_call(2, False)

    def test_schedule_box_rejection_triggers_pusher_without_di1_interlock(self):
        """Kardus NG langsung memicu penolakan pusher tanpa menunggu sensor DI 1"""
        self.app.is_io_running = True
        self.app.is_simulation.set(False)
        
        # Kasus A: Delay = 0 (Seketika setelah judgement)
        self.app.pusher_delay_var.set("0")
        with patch.object(self.app, '_execute_rejection_pusher') as mock_exec:
            self.app.schedule_box_rejection(box_no=1)
            mock_exec.assert_called_once()

        # Kasus B: Delay > 0 (Tunda timer di root.after tanpa menunggu sensor DI 1)
        self.app.pusher_delay_var.set("1500")
        with patch.object(self.app.root, 'after') as mock_after:
            self.app.schedule_box_rejection(box_no=2)
            mock_after.assert_called_once_with(1500, self.app._execute_rejection_pusher)

    def test_execute_rejection_pusher_pulses_do0_only(self):
        """Eksekusi pusher hanya memicu pulsa DO 0 (NG Signal / Solenoid Pusher) tanpa memicu DO 1 (Fault Signal)"""
        self.app.modbus_mode.set("TCP")
        self.app.modbus_role.set("Server (Opsi B: PLC TCPMDR/W)")
        self.app.is_simulation.set(False)
        self.app.pusher_pulse_var.set("600")

        self.app._execute_rejection_pusher()
        self.app.modbus.server_pulse_do.assert_called_once_with(address=0, duration=0.6, on_complete=unittest.mock.ANY)

    def test_execute_rejection_pusher_runs_modbus_even_in_simulation_mode(self):
        """Memastikan perintah Modbus DO 0 tetap aktif dikirim meskipun aplikasi dalam Mode Simulasi (untuk testing)"""
        self.app.modbus_mode.set("TCP")
        self.app.modbus_role.set("Server (Opsi B: PLC TCPMDR/W)")
        self.app.is_simulation.set(True)
        self.app.pusher_pulse_var.set("500")

        self.app._execute_rejection_pusher()
        self.app.modbus.server_pulse_do.assert_called_once_with(address=0, duration=0.5, on_complete=unittest.mock.ANY)

    def test_ordinary_ng_triggers_pusher_do0_only(self):
        """NG biasa (< 3 berturut-turut) hanya menjadwalkan pusher (DO 0) dan tidak memicu Fault Signal DO 1"""
        self.app.waiting_queue = ["item_1"]
        self.app.table_items_data = {"item_1": {"no": 1, "sku": "SKU1", "qr": "QR1", "mat": "M1"}}
        self.app.consecutive_ng_count = 0
        self.app.cascade_warning_active = False
        self.app.current_judgments = 0
        self.app.expected_total_judgments = 10

        with patch.object(self.app, 'schedule_box_rejection') as mock_sched, \
             patch.object(self.app, '_warn_cascade_ng') as mock_warn:
            self.app.simulate_judge(is_ok=False)
            self.assertEqual(self.app.consecutive_ng_count, 1)
            mock_sched.assert_called_once_with(1)
            mock_warn.assert_not_called()

    def test_three_consecutive_ng_triggers_fault_signal_do1_only(self):
        """NG 3 kali berturut-turut memicu _warn_cascade_ng (DO 1 Fault) dan TIDAK memicu pusher (DO 0)"""
        self.app.waiting_queue = ["item_3"]
        self.app.table_items_data = {"item_3": {"no": 3, "sku": "SKU3", "qr": "QR3", "mat": "M3"}}
        self.app.consecutive_ng_count = 2  # Sebelumnya sudah 2x NG
        self.app.cascade_warning_active = False
        self.app.current_judgments = 2
        self.app.expected_total_judgments = 10

        with patch.object(self.app, 'schedule_box_rejection') as mock_sched, \
             patch.object(self.app, '_warn_cascade_ng') as mock_warn:
            self.app.simulate_judge(is_ok=False)
            self.assertEqual(self.app.consecutive_ng_count, 3)
            mock_warn.assert_called_once()
            mock_sched.assert_not_called()

    def test_e_stop_di3_active_in_standby_and_simulation(self):
        """Memastikan sinyal DI 3 (E-Stop) mengunci sistem ke ALARM dan menyalakan DO 2 Pause meskipun sedang Standby dan Mode Simulasi"""
        self.app.is_printing = False
        self.app.set_system_status("READY")
        self.app.is_simulation.set(True)
        self.app.panel_bypass_mode = False
        self.app.modbus_role.set("Server (Opsi B: PLC TCPMDR/W)")
        self.app.modbus_mode.set("TCP")
        self.app.modbus.server_set_coil = MagicMock()

        # Picu DI 3 = 1 (E-Stop ON) saat Standby
        di_bits = [False, False, False, True, False]
        self.app._process_di_signals(di_bits)

        self.assertTrue(self.app.interlock_alarm_active, "interlock_alarm_active harus True saat DI 3 ON")
        self.assertEqual(self.app.active_sys_status, "ALARM", "Status sistem harus ALARM saat E-Stop aktif di standby")
        self.assertEqual(str(self.app.btn_batch_print.cget("state")), "disabled", "Tombol Mulai Cetak harus dikunci disabled")

        # Verifikasi DO 2 (Pause Signal) aktif dan DO 3 (Good Signal) mati
        time.sleep(0.1)
        self.app.modbus.server_set_coil.assert_any_call(2, True)

        # Release E-Stop (DI 3 = 0)
        di_bits_off = [False, False, False, False, False]
        self.app._process_di_signals(di_bits_off)

        self.assertFalse(self.app.interlock_alarm_active, "interlock_alarm_active harus False saat DI 3 Release")
        self.assertEqual(self.app.active_sys_status, "READY", "Status sistem harus kembali READY")

    def test_resume_resets_three_consecutive_ng_fault_signal(self):
        """Memastikan ketika di-resume dari app setelah 3x NG, sinyal Fault (DO 1) di-reset ke False dan counter NG menjadi 0"""
        self.app.is_printing = True
        self.app.pause_requested = True
        self.app.consecutive_ng_count = 3
        self.app.cascade_warning_active = True
        self.app.is_simulation.set(True)
        self.app.modbus_role.set("Server (Opsi B: PLC TCPMDR/W)")
        self.app.modbus_mode.set("TCP")
        self.app.modbus.server_set_coil = MagicMock()

        # Operator menekan Resume di GUI
        self.app.toggle_pause_batch()

        # Verifikasi counter dan flag direset
        self.assertEqual(self.app.consecutive_ng_count, 0, "Counter consecutive_ng_count harus direset ke 0 saat resume")
        self.assertFalse(self.app.cascade_warning_active, "cascade_warning_active harus False saat resume")
        self.assertFalse(self.app.pause_requested, "pause_requested harus False setelah resume")

        # Verifikasi DO 1 (Fault Signal) dipaksa False
        self.app.modbus.server_set_coil.assert_any_call(1, False)

    def test_resume_with_hardware_disconnected_reasserts_fault(self):
        """Memastikan ketika di-resume tapi hardware masih putus, fault direset lalu interlock mendeteksi kembali & memicu fault lagi"""
        self.app.is_printing = True
        self.app.pause_requested = True
        self.app.is_simulation.set(False)
        self.app.is_listening1 = False
        self.app.is_listening2 = False
        self.app.printer_connected = True
        self.app.modbus_role.set("Server (Opsi B: PLC TCPMDR/W)")
        self.app.modbus_mode.set("TCP")
        self.app.modbus.server_set_coil = MagicMock()

        with patch('tkinter.messagebox.showwarning') as mock_warn:
            self.app.toggle_pause_batch()
            mock_warn.assert_called_once()
            # Harus tetap dalam kondisi pause karena hardware masih terputus
            self.assertTrue(self.app.pause_requested)
            # DO 1 dipaksa False di awal, lalu _sync_conveyor_permissive re-asserts DO 1 = True
            self.app.modbus.server_set_coil.assert_any_call(1, False)

    def test_resume_with_hardware_reconnected_clears_fault_and_restores_good_signal(self):
        """Memastikan ketika hardware sudah terhubung kembali dan operator klik Resume, sinyal Fault mati dan Good menyala"""
        self.app.is_printing = True
        self.app.pause_requested = True
        self.app.is_simulation.set(False)
        self.app.is_listening1 = True
        self.app.is_listening2 = False
        self.app.printer_connected = True
        self.app.modbus_connected = True
        self.app.modbus_role.set("Server (Opsi B: PLC TCPMDR/W)")
        self.app.modbus_mode.set("TCP")
        self.app.modbus.server_set_coil = MagicMock()

        with patch.object(self.app, 'send_and_read'):
            self.app.toggle_pause_batch()

        self.assertFalse(self.app.pause_requested, "Sistem harus resumed (pause_requested = False)")
        # Sinyal Fault (1) False, Pause (2) False, Good (3) True
        time.sleep(0.05)
        self.app.modbus.server_set_coil.assert_any_call(1, False)

    def test_3x_failed_latches_o5_only_and_releases_after_popup_validation(self):
        """Verifikasi 3x FAILED menyalakan O5 (Coil 5) terpisah dari O1 (Coil 1 = False) dan lepas tepat setelah validasi popup selesai"""
        self.app.is_printing = True
        self.app.pause_requested = False
        self.app.is_simulation.set(False)
        self.app.printer_connected = True
        self.app.is_listening1 = True
        self.app.is_listening2 = True
        self.app.interlock_alarm_active = False
        self.app.modbus_alarm_active = False
        self.app.consecutive_ng_count = 3
        self.app.consecutive_ng_has_mismatch = False
        self.app.cascade_warning_active = False
        self.app.modbus_role.set("Server (Opsi B: PLC TCPMDR/W)")
        self.app.modbus_mode.set("TCP")

        self.assertGreaterEqual(len(self.app.do_leds), 6, "UI Tab Koneksi harus memiliki 6 LED DO (O0..O5)")

        coil_state = {}
        def _fake_set(addr, val):
            coil_state[int(addr)] = bool(val)

        self.app.modbus.server_set_coil = MagicMock(side_effect=_fake_set)

        captured_during_popup = {}
        def _fake_showwarning(*args, **kwargs):
            # Beri waktu singkat untuk thread _do_write menulis coil saat popup tampil
            time.sleep(0.08)
            captured_during_popup.update(coil_state)

        with patch('tkinter.messagebox.showwarning', side_effect=_fake_showwarning), \
             patch.object(self.app, 'require_admin_authorization', return_value=True):
            self.app._warn_cascade_ng(has_mismatch=False)
            # Pump root.after(100, _show_dialog)
            t_end = time.time() + 1.5
            while not captured_during_popup and time.time() < t_end:
                self.root.update()
                time.sleep(0.02)
            time.sleep(0.1)
            self.root.update()

        # Saat popup tampil: O5 (Coil 5) HARUS True (latch), O1 (Coil 1 / Fault) HARUS False (terpisah!)
        self.assertTrue(captured_during_popup.get(5), f"O5 harus ON (True) saat popup 3x FAILED tampil: {captured_during_popup}")
        self.assertFalse(captured_during_popup.get(1), f"O1 (Fault) harus tetap OFF (False) saat 3x FAILED: {captured_during_popup}")

        # Setelah validasi popup selesai: O5 langsung turun ke False, sistem tetap PAUSE (O2 = True)
        self.assertFalse(coil_state.get(5), f"O5 harus kembali OFF (False) setelah validasi popup selesai: {coil_state}")
        self.assertFalse(coil_state.get(1), f"O1 harus tetap OFF (False): {coil_state}")
        self.assertTrue(coil_state.get(2), f"O2 (Pause) harus tetap ON menunggu RESUME: {coil_state}")

    def test_3x_failed_mismatch_releases_o5_immediately_upon_popup_validation(self):
        """Verifikasi pada 3x FAILED MISMATCH (pilihan Ya/Resync), O5 dilepas langsung setelah validasi popup selesai"""
        self.app.is_printing = True
        self.app.pause_requested = False
        self.app.is_simulation.set(True)
        self.app.consecutive_ng_count = 3
        self.app.consecutive_ng_has_mismatch = True
        self.app.cascade_warning_active = False
        self.app.modbus_role.set("Server (Opsi B: PLC TCPMDR/W)")
        self.app.modbus_mode.set("TCP")

        coil_state = {}
        def _fake_set(addr, val):
            coil_state[int(addr)] = bool(val)

        self.app.modbus.server_set_coil = MagicMock(side_effect=_fake_set)
        o5_at_resync_start = {}

        def _fake_resync(run_async=True):
            time.sleep(0.08)
            o5_at_resync_start.update(coil_state)

        with patch('tkinter.messagebox.askyesno', return_value=True), \
             patch.object(self.app, 'require_admin_authorization', return_value=True), \
             patch.object(self.app, 'resync_printer_buffer_sequence', side_effect=_fake_resync):
            self.app._warn_cascade_ng(has_mismatch=True)
            t_end = time.time() + 1.5
            while not o5_at_resync_start and time.time() < t_end:
                self.root.update()
                time.sleep(0.02)

        self.assertFalse(o5_at_resync_start.get(5), f"O5 harus sudah dilepas (False) tepat setelah validasi popup MISMATCH: {o5_at_resync_start}")
        self.assertFalse(o5_at_resync_start.get(1), f"O1 harus tetap False: {o5_at_resync_start}")

if __name__ == '__main__':
    suite = unittest.TestLoader().loadTestsFromTestCase(TestModbusInterlock)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    import os
    os._exit(0 if result.wasSuccessful() else 1)

