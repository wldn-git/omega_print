import collections
import unittest
from unittest.mock import patch
import tkinter as tk

from main import OmegaBatchApp


class TestVer71NG3xMismatchResync(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = tk.Tk()
        cls.root.withdraw()
        with patch.object(OmegaBatchApp, "start_api_server"), \
             patch.object(OmegaBatchApp, "auto_connect_hardware_on_startup"), \
             patch.object(OmegaBatchApp, "check_interrupted_session_on_startup"), \
             patch.object(OmegaBatchApp, "_start_ink_polling_thread"), \
             patch.object(OmegaBatchApp, "_start_hardware_watchdog_thread"):
            cls.app = OmegaBatchApp(cls.root)
        cls.app._warmup_remaining = 0
        cls.app.cancel_warmup_lock()

    @classmethod
    def tearDownClass(cls):
        try:
            cls.root.destroy()
        except Exception:
            pass

    def setUp(self):
        self.app.reset_print_screen()
        self.app.current_user = {"username": "admin", "role": "ADMIN", "full_name": "Admin"}
        self.app.is_simulation.set(False)
        self.app.printer_connected = True
        self.app.is_listening1 = True
        self.app.is_listening2 = True
        self.app.interlock_alarm_active = False
        self.app.last_stop_btn_state = False

    def _seed_8_items(self):
        keys = []
        self.app.table_items_data.clear()
        self.app.raw_master_batch_data = []
        for i in range(1, 9):
            iid = f"batch_{i}"
            keys.append(iid)
            self.app.table_items_data[iid] = {
                "no": i, "sku": "NK6172", "qr": f"QR_{i:03d}", "mat": f"MAT_{i:02d}",
                "po": "", "batch": "7100", "remark": "", "tanggal_generate": "03-12-2026",
                "status": "MENUNGGU", "status_key": "status_waiting", "status_args": {}, "r1": "", "r2": ""
            }
            self.app.raw_master_batch_data.append({
                "SKU": "NK6172", "Coupon": f"QR_{i:03d}", "Material": f"MAT_{i:02d}", "PO": "", "Batch": "7100"
            })
        self.app.selected_batch = "7100"
        self.app.batch_item_keys = list(keys)
        self.app._live_print_items = list(keys)
        self.app.expected_total_judgments = 8
        self.app.total_valid_print_data = 8
        self.app.total_load_data = 8
        self.app.current_judgments = 0
        self.app.count_ok = 0
        self.app.count_ng = 0
        self.app.is_printing = True
        self.app.batch_completed = False
        self.app.pause_requested = False
        self.app.set_system_status("RUNNING")
        return keys

    def test_01_mismatch_detection_rules(self):
        """Verifikasi aturan deteksi MISMATCH vs non-mismatch (ERROR/No Read/Timeout/Manual FAIL)"""
        self.assertTrue(self.app._is_scan_value_mismatch("QR_LAIN_99", "QR_001"))
        self.assertFalse(self.app._is_scan_value_mismatch("QR_001", "QR_001"))
        for non_qr in ("ERROR", "-ERROR-", "NOREAD", "NO-READ", "FAIL", "NG", "(No Read)", "(Timeout / No Read)", "(Terlewat / No Read)", "", "-"):
            self.assertFalse(self.app._is_scan_value_mismatch(non_qr, "QR_001"), f"'{non_qr}' tidak boleh dianggap MISMATCH")

    def test_02_3x_fail_with_mismatch_executes_exact_printer_resync_and_resume(self):
        """
        Verifikasi 3x FAIL dengan minimal 1x MISMATCH:
        - Memunculkan popup Desinkronisasi (askyesno), BUKAN skip -1
        - Saat Ya: mengirim STOP (5s) -> RESET|2 (1s) -> CLR (1s) -> MFD 3 buffer terdepan (1s) -> START (10s)
        - waiting_queue & kartu SEDANG DIPROSES sinkron dengan 3 buffer terdepan (batch_4, batch_5, batch_6)
        - Setelah RESUME: motor jalan (RUNNING) tanpa double-START ke printer
        """
        self._seed_8_items()
        # Simulasikan 5 item sudah pernah masuk waiting_queue (spool_idx = 5)
        self.app.waiting_queue = collections.deque(["batch_1", "batch_2", "batch_3", "batch_4", "batch_5"])
        self.app._spool_idx = 5

        events = []
        orig_send = self.app.send_and_read
        orig_sleep = self.app._resync_sleep
        self.app.send_and_read = lambda cmd: (events.append(("CMD", cmd)), "OK")[1]
        self.app._resync_sleep = lambda sec: events.append(("SLEEP", float(sec)))

        try:
            with patch("main.messagebox.askyesno", return_value=True) as mock_ask, \
                 patch("main.messagebox.showwarning") as mock_warn, \
                 patch.object(self.app, "schedule_box_rejection"), \
                 patch.object(self.app, "trigger_ng_capture_update"), \
                 patch.object(self.app, "manual_resync_queue") as mock_skip1, \
                 patch.object(self.app, "resync_printer_buffer_sequence", wraps=lambda run_async=True: OmegaBatchApp.resync_printer_buffer_sequence(self.app, run_async=False)) as mock_resync:

                # FAIL #1: No Read (bukan mismatch)
                self.app.simulate_judge(False, side1_val="ERROR", side2_val="ERROR")
                self.assertFalse(self.app.consecutive_ng_has_mismatch)

                # FAIL #2: MISMATCH di sisi A!
                self.app.simulate_judge(False, side1_val="QR_SALAH_999", side2_val="ERROR")
                self.assertTrue(self.app.consecutive_ng_has_mismatch)

                # FAIL #3: Timeout -> mencapai 3x FAIL dengan 1x MISMATCH!
                self.app.simulate_judge(False, side1_val="(Timeout / No Read)", side2_val="(Timeout / No Read)")

                # Pump root.after(100, _show_dialog)
                import time
                t_end = time.time() + 1.0
                while not mock_resync.called and time.time() < t_end:
                    self.root.update()
                    time.sleep(0.02)
                self.root.update()

                # Verifikasi popup yang muncul adalah askyesno Desinkronisasi (bukan showwarning & bukan skip -1)
                mock_ask.assert_called_once()
                mock_warn.assert_not_called()
                mock_skip1.assert_not_called()
                self.assertIn("SINKRONISASI", mock_ask.call_args[0][1])
                mock_resync.assert_called_once()

            # Verifikasi urutan EXACT command & jeda waktu (Opsi 2 - konsisten dengan PAUSE/RESUME):
            # STOP -> 5s -> RESET|2 -> 1s -> CLR -> 1s -> MFD #4, #5, #6 -> 1s (belum START!)
            cmds = [val for typ, val in events if typ == "CMD"]
            self.assertEqual(cmds, [
                "STOP",
                "RESET|2",
                "CLR",
                "MFD|SKU01:NK6172|QRC02:QR_004|MAT03:MAT_04",
                "MFD|SKU01:NK6172|QRC02:QR_005|MAT03:MAT_05",
                "MFD|SKU01:NK6172|QRC02:QR_006|MAT03:MAT_06",
            ])

            expected_events = [
                ("CMD", "STOP"), ("SLEEP", 5.0),
                ("CMD", "RESET|2"), ("SLEEP", 1.0),
                ("CMD", "CLR"), ("SLEEP", 1.0),
                ("CMD", "MFD|SKU01:NK6172|QRC02:QR_004|MAT03:MAT_04"),
                ("CMD", "MFD|SKU01:NK6172|QRC02:QR_005|MAT03:MAT_05"),
                ("CMD", "MFD|SKU01:NK6172|QRC02:QR_006|MAT03:MAT_06"),
                ("SLEEP", 1.0),
            ]
            self.assertEqual(events, expected_events)

            # Verifikasi antrean App sinkron 100% dengan 3 buffer terdepan di printer!
            self.assertEqual(list(self.app.waiting_queue), ["batch_4", "batch_5", "batch_6"])
            self.assertEqual(self.app._spool_idx, 6)
            self.assertEqual(self.app.lbl_active_coupon_code.cget("text"), "QR_004")
            self.assertEqual(self.app.printer_cstatus_offset, 3)

            # Setelah sinkronisasi, sistem tetap PAUSED (printer posisi STOP) menunggu klik RESUME
            self.root.update()
            self.assertTrue(self.app.pause_requested)
            self.assertEqual(self.app.active_sys_status, "PAUSED")

            # Operator klik RESUME -> baru mengirim START ke printer & motor konveyor running (RUNNING)!
            events.clear()
            self.app.toggle_pause_batch()
            self.assertFalse(self.app.pause_requested)
            self.assertEqual(self.app.active_sys_status, "RUNNING")
            self.assertEqual([val for typ, val in events if typ == "CMD"], ["START"])
        finally:
            self.app.send_and_read = orig_send
            self.app._resync_sleep = orig_sleep

    def test_03_3x_fail_without_mismatch_warns_ink_head_no_resync_no_skip(self):
        """Verifikasi 3x FAIL tanpa MISMATCH memunculkan peringatan tinta/head miring saja tanpa sinkronisasi atau skip"""
        self._seed_8_items()
        self.app.waiting_queue = collections.deque(["batch_1", "batch_2", "batch_3", "batch_4", "batch_5"])
        self.app._spool_idx = 5

        with patch("main.messagebox.showwarning") as mock_warn, \
             patch("main.messagebox.askyesno") as mock_ask, \
             patch.object(self.app, "schedule_box_rejection"), \
             patch.object(self.app, "trigger_ng_capture_update"), \
             patch.object(self.app, "resync_printer_buffer_sequence") as mock_resync, \
             patch.object(self.app, "manual_resync_queue") as mock_skip1:

            self.app.simulate_judge(False, side1_val="ERROR", side2_val="ERROR")
            self.app.simulate_judge(False, side1_val="(No Read)", side2_val="(No Read)")
            self.app.simulate_judge(False, side1_val="(Timeout / No Read)", side2_val="ERROR")

            import time
            t_end = time.time() + 1.0
            while not mock_warn.called and time.time() < t_end:
                self.root.update()
                time.sleep(0.02)
            self.root.update()

            mock_warn.assert_called_once()
            mock_ask.assert_not_called()
            mock_resync.assert_not_called()
            mock_skip1.assert_not_called()

            warn_msg = mock_warn.call_args[0][1].lower()
            self.assertIn("tinta", warn_msg)
            self.assertIn("head", warn_msg)

            # Antrean sisa (batch_4, batch_5) utuh tidak di-skip
            self.assertEqual(list(self.app.waiting_queue), ["batch_4", "batch_5"])
            self.assertTrue(self.app.pause_requested)

    def test_04_pass_resets_previous_mismatch_flag(self):
        """Verifikasi 1x PASS mereset flag mismatch sehingga 3x FAIL berikutnya tanpa mismatch tidak salah dianggap mismatch"""
        self._seed_8_items()
        self.app.waiting_queue = collections.deque(["batch_1", "batch_2", "batch_3", "batch_4", "batch_5", "batch_6"])

        with patch.object(self.app, "schedule_box_rejection"), \
             patch.object(self.app, "trigger_ng_capture_update"), \
             patch.object(self.app, "_warn_cascade_ng") as mock_cascade:

            # Box 1: FAIL dengan MISMATCH
            self.app.simulate_judge(False, side1_val="QR_OTHER", side2_val="QR_OTHER")
            self.assertTrue(self.app.consecutive_ng_has_mismatch)

            # Box 2: PASS -> reset counter & mismatch flag!
            self.app.simulate_judge(True, side1_val="QR_002", side2_val="QR_002")
            self.assertEqual(self.app.consecutive_ng_count, 0)
            self.assertFalse(self.app.consecutive_ng_has_mismatch)

            # Box 3, 4, 5: 3x FAIL tanpa MISMATCH
            self.app.simulate_judge(False, side1_val="ERROR", side2_val="ERROR")
            self.app.simulate_judge(False, side1_val="ERROR", side2_val="ERROR")
            self.app.simulate_judge(False, side1_val="ERROR", side2_val="ERROR")

            mock_cascade.assert_called_once_with(has_mismatch=False)

    def test_05_resync_near_end_of_batch_sends_only_remaining_buffers(self):
        """Verifikasi jika sisa batch tinggal 2 kupon, sinkronisasi hanya mengirim 2 MFD (tidak lebih dari total batch)"""
        self._seed_8_items()
        self.app.current_judgments = 6
        self.app.waiting_queue = collections.deque(["batch_7", "batch_8"])
        self.app._spool_idx = 8

        cmds = []
        orig_send = self.app.send_and_read
        orig_sleep = self.app._resync_sleep
        self.app.send_and_read = lambda cmd: (cmds.append(cmd), "OK")[1]
        self.app._resync_sleep = lambda sec: None
        try:
            self.app.resync_printer_buffer_sequence(run_async=False)
            mfd_cmds = [c for c in cmds if c.startswith("MFD|")]
            self.assertEqual(mfd_cmds, [
                "MFD|SKU01:NK6172|QRC02:QR_007|MAT03:MAT_07",
                "MFD|SKU01:NK6172|QRC02:QR_008|MAT03:MAT_08",
            ])
            self.assertEqual(list(self.app.waiting_queue), ["batch_7", "batch_8"])
        finally:
            self.app.send_and_read = orig_send
            self.app._resync_sleep = orig_sleep

    def test_06_simulation_panel_has_split_fail_noread_and_mismatch_buttons(self):
        """Verifikasi tombol simulasi memiliki 2 tombol FAIL: FAIL (NO READ) dan FAIL (MISMATCH)"""
        self._seed_8_items()
        self.app.waiting_queue = collections.deque(["batch_1", "batch_2", "batch_3"])

        self.assertEqual(self.app.btn_judge_ng.cget("text"), "FAILED (NO READ)")
        self.assertEqual(self.app.btn_judge_ng_mismatch.cget("text"), "FAILED (MISMATCH)")

        with patch.object(self.app, "schedule_box_rejection"), \
             patch.object(self.app, "trigger_ng_capture_update"):
            # Klik FAIL (NO READ) -> consecutive_ng_has_mismatch tetap False
            self.app.btn_judge_ng.invoke()
            self.assertEqual(self.app.consecutive_ng_count, 1)
            self.assertFalse(self.app.consecutive_ng_has_mismatch)

            # Klik FAIL (MISMATCH) -> consecutive_ng_has_mismatch menjadi True
            self.app.btn_judge_ng_mismatch.invoke()
            self.assertEqual(self.app.consecutive_ng_count, 2)
            self.assertTrue(self.app.consecutive_ng_has_mismatch)

    def test_07_resync_rewinds_spool_idx_so_no_coupons_are_skipped(self):
        """
        Regresi bug ver7.1 (Mode Simulasi max_queue=50):
        Saat waiting_queue berisi >3 item (mis. #11..#21, _spool_idx=21) lalu sinkronisasi memangkas
        ke 3 buffer terdepan (#11, #12, #13), pointer _spool_idx WAJIB mundur ke 13 (tepat sebelum #14)
        sehingga #14..#21 tidak ter-skip dan tidak menjadi UNUSED.
        """
        keys = []
        self.app.table_items_data.clear()
        self.app.raw_master_batch_data = []
        for i in range(1, 24):
            iid = f"batch_{i}"
            keys.append(iid)
            self.app.table_items_data[iid] = {
                "no": i, "sku": "NK6172", "qr": f"QR_{i:03d}", "mat": f"MAT_{i:02d}",
                "po": "", "batch": "12344321", "remark": "", "tanggal_generate": "03-12-2026",
                "status": "MENUNGGU", "status_key": "status_waiting", "status_args": {}, "r1": "", "r2": ""
            }
            self.app.raw_master_batch_data.append({
                "SKU": "NK6172", "Coupon": f"QR_{i:03d}", "Material": f"MAT_{i:02d}", "PO": "", "Batch": "12344321"
            })
        self.app.selected_batch = "12344321"
        self.app.batch_item_keys = list(keys)
        self.app._live_print_items = list(keys)
        self.app.expected_total_judgments = 23
        self.app.total_valid_print_data = 23
        self.app.current_judgments = 10
        self.app.is_printing = True
        self.app.waiting_queue = collections.deque(keys[10:21])  # #11..#21 (11 item)
        self.app._spool_idx = 21

        orig_send = self.app.send_and_read
        orig_sleep = self.app._resync_sleep
        self.app.send_and_read = lambda cmd: "OK"
        self.app._resync_sleep = lambda sec: None
        try:
            self.app.resync_printer_buffer_sequence(run_async=False)
            self.assertEqual(list(self.app.waiting_queue), ["batch_11", "batch_12", "batch_13"])
            # Pointer spooler HARUS mundur ke 13 (index 'batch_14'), bukan tetap 21!
            self.assertEqual(self.app._spool_idx, 13)
            self.assertEqual(self.app._live_print_items[self.app._spool_idx], "batch_14")
        finally:
            self.app.send_and_read = orig_send
            self.app._resync_sleep = orig_sleep


if __name__ == "__main__":
    unittest.main()
