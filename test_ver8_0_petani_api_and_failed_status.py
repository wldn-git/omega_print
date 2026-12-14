import os
import re
import json
import time
import shutil
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch
import tkinter as tk
import pandas as pd

import i18n
from api_manager import APIManager
from data_manager import DataManager
from analytics_server import AnalyticsServer
from main import OmegaBatchApp


class _MockPetaniServer:
    """Mock HTTP server meniru kontrak Petani NK - API Printer Benderang."""

    def __init__(self):
        self.expected_key = "prn_test_key_123"
        self.expected_secret = "sec_test_secret_456"
        self.printer_active = True
        self.batches = {
            "NK212-2611-0001": {
                "success": True,
                "code": "OK",
                "message": "OK",
                "po": "",
                "batch_code": "NK212-2611-0001",
                "material_code": "30012345",
                "sku": "NK212",
                "tanggal_packing": "",
                "tanggal_generate": "01-12-2026",
                "total_alokasi": 5,
                "total_pass": 1,
                "total_failed": 1,
                "total_belum_cetak": 3,
                "items": [
                    {"coupon_code": "BDR0000001"},
                    {"coupon_code": "BDR0000002"},
                    {"coupon_code": "BDR0000003"},
                ],
                "request_id": "req-coupon-001",
            }
        }
        self.received_results = []
        self.received_headers = []
        self.duplicate_coupons = set()
        self.fail_once_coupons = set()
        self.always_fail_coupons = set()
        self._lock = threading.Lock()
        self.server = None
        self.thread = None

    def start(self):
        parent = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format, *args):
                pass

            def _send_json(self, code, payload):
                raw = json.dumps(payload).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                body = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
                try:
                    data = json.loads(body)
                except Exception:
                    data = {}

                pkey = self.headers.get("X-Client-Key", "")
                psec = self.headers.get("X-Client-Secret", "")
                with parent._lock:
                    parent.received_headers.append({
                        "path": self.path,
                        "X-Client-Key": pkey,
                        "X-Client-Secret": psec,
                    })

                if not pkey or not psec:
                    return self._send_json(401, {
                        "success": False, "code": "AUTH_REQUIRED",
                        "message": "Header X-Client-Key dan X-Client-Secret wajib diisi.",
                        "request_id": "req-401-req"
                    })
                if pkey != parent.expected_key or psec != parent.expected_secret:
                    return self._send_json(401, {
                        "success": False, "code": "AUTH_INVALID",
                        "message": "Kredensial klien tidak valid.",
                        "request_id": "req-401-inv"
                    })
                if not parent.printer_active:
                    return self._send_json(403, {
                        "success": False, "code": "CLIENT_INACTIVE",
                        "message": "Klien nonaktif.",
                        "request_id": "req-403"
                    })

                if self.path == "/api/printer/qr-file":
                    filter_bc = str(data.get("batch_code", "")).strip()
                    items = []
                    for bc, bobj in parent.batches.items():
                        if filter_bc and bc != filter_bc:
                            continue
                        items.append({
                            "batch_code": bc,
                            "material_code": bobj.get("material_code", ""),
                            "tanggal_generate": bobj.get("tanggal_generate", ""),
                            "total_epg": bobj.get("total_alokasi", len(bobj.get("items", []))),
                            "file_url": f"http://127.0.0.1/api/printer/qr-file/download/{bc}",
                            "file_expires_at": "2026-12-31 23:59:59",
                        })
                    return self._send_json(200, {
                        "success": True,
                        "code": "OK",
                        "message": "OK",
                        "total_batch": len(items),
                        "items": items,
                        "request_id": "req-qr-file-001",
                    })

                if self.path == "/api/printer/coupon":
                    bcode = str(data.get("batch_code", "")).strip()
                    if bcode == "EMPTY-BATCH":
                        return self._send_json(409, {
                            "success": False, "code": "BATCH_NOTHING_TO_PRINT",
                            "message": "Semua kupon sudah selesai dicetak.",
                            "request_id": "req-409-empty"
                        })
                    if bcode in parent.batches:
                        return self._send_json(200, parent.batches[bcode])
                    return self._send_json(404, {
                        "success": False, "code": "BATCH_NOT_FOUND",
                        "message": "Batch tidak ditemukan.",
                        "request_id": "req-404"
                    })

                if self.path == "/api/printer/result":
                    cpn = str(data.get("coupon_code", "")).strip()
                    with parent._lock:
                        if cpn in parent.fail_once_coupons:
                            parent.fail_once_coupons.remove(cpn)
                            return self._send_json(500, {
                                "success": False, "code": "SERVER_ERROR",
                                "message": "Transient error", "request_id": "req-500"
                            })
                        if cpn in parent.always_fail_coupons:
                            return self._send_json(409, {
                                "success": False, "code": "STATUS_FINAL",
                                "message": "Status kupon sudah final", "request_id": "req-409-final"
                            })
                        parent.received_results.append(data)
                        if cpn in parent.duplicate_coupons:
                            return self._send_json(200, {
                                "success": True, "code": "DUPLICATE",
                                "message": "Hasil sudah tercatat sebelumnya.",
                                "request_id": "req-dup"
                            })
                    return self._send_json(200, {
                        "success": True, "code": "OK",
                        "message": "Hasil cetak tersimpan.",
                        "request_id": "req-ok"
                    })

                return self._send_json(404, {"success": False, "code": "NOT_FOUND", "message": "Unknown"})

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.server.server_address[1]
        self.base_url = f"http://127.0.0.1:{self.port}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def stop(self):
        if self.server:
            self.server.shutdown()
            self.server.server_close()


class TestVer80PetaniApiAndFailedStatus(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp(prefix="omega_v80_")
        self.dm = DataManager(base_dir=self.temp_dir)
        self.mock_srv = _MockPetaniServer()
        self.mock_srv.start()
        self.api = APIManager({
            "petani_base_url": self.mock_srv.base_url,
            "petani_printer_key": self.mock_srv.expected_key,
            "petani_printer_secret": self.mock_srv.expected_secret,
            "petani_timeout": 5,
        })

    def tearDown(self):
        self.mock_srv.stop()
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    # ------------------------------------------------------------------
    # 1. Standardisasi FAIL -> FAILED & Migrasi Legacy
    # ------------------------------------------------------------------
    def test_01_failed_terminology_i18n_data_and_analytics(self):
        orig_lang = i18n.get_lang()
        try:
            for lang in ("id", "en"):
                i18n.i18n.set_lang(lang)
                self.assertEqual(i18n.tr("st_qc_ng"), "QC FAILED")
                self.assertEqual(i18n.tr("lbl_total_ng"), "TOTAL FAILED")
                self.assertEqual(i18n.tr("btn_filter_ng"), "FAILED")
                self.assertEqual(i18n.tr("btn_judge_ng_noread"), "FAILED (NO READ)")
                self.assertEqual(i18n.tr("btn_judge_ng_mismatch"), "FAILED (MISMATCH)")
                self.assertIn("FAILED", i18n.tr("hcol_total_ng"))
                self.assertNotEqual(i18n.tr("btn_upload_petani_api"), "btn_upload_petani_api")
        finally:
            i18n.i18n.set_lang(orig_lang)

        # Simpan history excel & cek kolom Total_FAILED dan status FAILED
        records = [
            {"No": 1, "SKU": "NK212", "QR": "C001", "Matl Code": "M1", "PO": "", "Batch": "NK212-2611-0001", "Tanggal Packing": "03-12-2026 09:00:00", "Status": "PASS", "Scanner 1": "C001", "Scanner 2": "C001"},
            {"No": 2, "SKU": "NK212", "QR": "C002", "Matl Code": "M1", "PO": "", "Batch": "NK212-2611-0001", "Tanggal Packing": "03-12-2026 09:00:05", "Status": "FAIL", "Scanner 1": "(No Read)", "Scanner 2": "(No Read)"},
            {"No": 3, "SKU": "NK212", "QR": "C003", "Matl Code": "M1", "PO": "", "Batch": "NK212-2611-0001", "Tanggal Packing": "", "Status": "UNUSED", "Scanner 1": "-", "Scanner 2": "-"},
        ]
        ok, report_path = self.dm.save_history_excel("Batch_NK212.xlsx", 3, 1, records, "2026-12-03 09:00:00", po="", batch="NK212-2611-0001", total_unused=1)
        self.assertTrue(ok)
        df_sum = pd.read_csv(self.dm.history_log_file)
        self.assertIn("Total_FAILED", df_sum.columns)
        self.assertEqual(int(df_sum.iloc[-1]["Total_FAILED"]), 1)

        df_xl = pd.read_excel(report_path, skiprows=8)
        self.assertIn("FAILED", df_xl["Status"].astype(str).tolist())
        self.assertNotIn("FAIL", df_xl["Status"].astype(str).tolist())

        # Migrasi legacy Total_NG & Total_FAIL -> Total_FAILED di analytics_server
        legacy_df = pd.DataFrame([
            {"Total_OK": 10, "Total_NG": 2, "Total_Data": 12, "Total_Print": 12},
            {"Total_PASS": 8, "Total_FAIL": 3, "Total_Data": 11, "Total_Print": 11},
        ])
        norm = AnalyticsServer._normalize_history_df(legacy_df)
        self.assertIn("Total_FAILED", norm.columns)
        self.assertEqual(int(norm.iloc[0]["Total_FAILED"]), 2)
        self.assertEqual(int(norm.iloc[1]["Total_FAILED"]), 3)
        srv = AnalyticsServer(history_log_file=self.dm.history_log_file)
        self.assertIn("TOTAL FAILED", srv.get_html_template())

    # ------------------------------------------------------------------
    # 2. APIManager: Test Koneksi, Tarik Batch, Payload, Outbound Sync
    # ------------------------------------------------------------------
    def test_02_api_manager_petani_client_contract(self):
        # Test koneksi valid (404 BATCH_NOT_FOUND -> auth valid)
        ok, msg, lat = self.api.test_petani_connection()
        self.assertTrue(ok, msg)
        self.assertGreaterEqual(lat, 0.0)

        # Auth invalid (401)
        ok_bad, msg_bad, _ = self.api.test_petani_connection(printer_secret="wrong_secret")
        self.assertFalse(ok_bad)
        self.assertIn("401", msg_bad)

        # Printer inactive (403)
        self.mock_srv.printer_active = False
        ok_inact, msg_inact, _ = self.api.test_petani_connection()
        self.assertFalse(ok_inact)
        self.assertIn("403", msg_inact)
        self.mock_srv.printer_active = True

        # Fetch batch valid
        res = self.api.fetch_petani_batch_coupons("NK212-2611-0001")
        self.assertTrue(res["success"])
        self.assertEqual(res["data"]["batch_code"], "NK212-2611-0001")
        self.assertEqual(len(res["data"]["items"]), 3)

        # Fetch batch 409 nothing to print
        res_409 = self.api.fetch_petani_batch_coupons("EMPTY-BATCH")
        self.assertFalse(res_409["success"])
        self.assertEqual(res_409["code"], "BATCH_NOTHING_TO_PRINT")
        self.assertEqual(res_409["request_id"], "req-409-empty")

        # Payload mapping: PASS, FAILED (REMOVED->FAILED + truncate 50), UNUSED (cam empty + date_create WIB)
        p_pass = APIManager.build_petani_result_payload({
            "No": 1, "SKU": "NK212", "QR": "BDR0000001", "Matl Code": "30012345",
            "Batch": "NK212-2611-0001", "Status": "PASS",
            "Scanner 1": "BDR0000001", "Scanner 2": "BDR0000001",
            "Tanggal Packing": "03-12-2026 14:05:09"
        })
        self.assertEqual(p_pass["status"], "PASS")
        self.assertEqual(p_pass["date_create"], "2026-12-03 14:05:09")
        self.assertEqual(p_pass["cam1"], "BDR0000001")

        p_fail = APIManager.build_petani_result_payload({
            "No": 2, "SKU": "NK212", "QR": "BDR0000002", "Matl Code": "30012345",
            "Batch": "NK212-2611-0001", "Status": "REMOVED",
            "Scanner 1": "X" * 80, "Scanner 2": "(No Read)",
            "Tanggal Packing": "03-12-2026 14:05:12"
        })
        self.assertEqual(p_fail["status"], "FAILED")
        self.assertEqual(len(p_fail["cam1"]), 50)

        p_unused = APIManager.build_petani_result_payload({
            "No": 3, "SKU": "NK212", "QR": "BDR0000003", "Matl Code": "30012345",
            "Batch": "NK212-2611-0001", "Status": "UNUSED",
            "Scanner 1": "-", "Scanner 2": "-", "Tanggal Packing": ""
        })
        self.assertEqual(p_unused["status"], "UNUSED")
        self.assertEqual(p_unused["cam1"], "")
        self.assertEqual(p_unused["cam2"], "")
        self.assertRegex(p_unused["date_create"], r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")

        # Outbound batch sync: OK + DUPLICATE + retry transient 500 + permanent 409 failure
        self.mock_srv.duplicate_coupons.add("BDR0000002")
        self.mock_srv.fail_once_coupons.add("BDR0000001")
        self.mock_srv.always_fail_coupons.add("BDR0000004")

        recs = [
            {"No": 1, "SKU": "NK212", "QR": "BDR0000001", "Matl Code": "30012345", "Batch": "NK212-2611-0001", "Status": "PASS", "Scanner 1": "BDR0000001", "Scanner 2": "BDR0000001", "Tanggal Packing": "03-12-2026 14:05:09"},
            {"No": 2, "SKU": "NK212", "QR": "BDR0000002", "Matl Code": "30012345", "Batch": "NK212-2611-0001", "Status": "FAILED", "Scanner 1": "(No Read)", "Scanner 2": "(No Read)", "Tanggal Packing": "03-12-2026 14:05:10"},
            {"No": 3, "SKU": "NK212", "QR": "BDR0000003", "Matl Code": "30012345", "Batch": "NK212-2611-0001", "Status": "UNUSED", "Scanner 1": "-", "Scanner 2": "-", "Tanggal Packing": ""},
            {"No": 4, "SKU": "NK212", "QR": "BDR0000004", "Matl Code": "30012345", "Batch": "NK212-2611-0001", "Status": "PASS", "Scanner 1": "BDR0000004", "Scanner 2": "BDR0000004", "Tanggal Packing": "03-12-2026 14:05:11"},
        ]
        sync_res = self.api.send_petani_batch_results(recs, batch_code="NK212-2611-0001")
        self.assertEqual(sync_res["total"], 4)
        self.assertEqual(sync_res["sent_ok"], 2)      # BDR0000001 (after retry) + BDR0000003
        self.assertEqual(sync_res["duplicate"], 1)    # BDR0000002
        self.assertEqual(sync_res["failed_count"], 1) # BDR0000004
        self.assertEqual(len(sync_res["failed_records"]), 1)
        self.assertEqual(sync_res["failed_records"][0]["QR"], "BDR0000004")

    # ------------------------------------------------------------------
    # 3. DataManager Ingest API Petani App & Alphanumeric Batch Reuse
    # ------------------------------------------------------------------
    def test_03_ingest_petani_api_and_alphanumeric_reuse(self):
        api_res = self.api.fetch_petani_batch_coupons("NK212-2611-0001")
        summary = self.dm.ingest_petani_api_batch(api_res["data"])
        self.assertEqual(summary["total_loaded"], 3)
        self.assertEqual(summary["valid_count"], 3)
        self.assertEqual(summary["invalid_count"], 0)
        self.assertEqual(summary["petani_meta"]["batch_code"], "NK212-2611-0001")

        df_q = self.dm.get_master_queue(batch="NK212-2611-0001")
        self.assertEqual(len(df_q), 3)
        self.assertTrue(all(str(x).startswith("API_PETANI:") for x in df_q["Source_File"].tolist()))

        # Ingest ulang batch yang sama -> semua tertolak duplikat antrean
        summary2 = self.dm.ingest_petani_api_batch(api_res["data"])
        self.assertEqual(summary2["valid_count"], 0)
        self.assertEqual(summary2["invalid_count"], 3)

        # Reuse UNUSED dengan kode batch alfanumerik harus didukung
        self.dm.clear_master_items(po="-", batch="NK212-2611-0001")
        reuse_res = self.dm.reuse_unused_coupons([{
            "SKU": "NK212", "Coupon": "BDR0000003", "Material": "30012345",
            "PO": "", "Batch": "NK212-2611-0001", "File": "API_PETANI:NK212-2611-0001",
            "History_Status": "UNUSED"
        }])
        self.assertEqual(reuse_res["reused_count"], 1)

    # ------------------------------------------------------------------
    # 4. End-to-End GUI: Tombol Oranye, Auto-Sync Completion, Force Stop & Crash Recovery
    # ------------------------------------------------------------------
    def test_04_gui_orange_button_and_auto_sync_all_endings(self):
        root = tk.Tk()
        root.withdraw()
        try:
            with patch("main.LoginDialog"), \
                 patch.object(OmegaBatchApp, "start_api_server", return_value=None), \
                 patch.object(OmegaBatchApp, "auto_connect_hardware_on_startup", return_value=None), \
                 patch.object(OmegaBatchApp, "check_interrupted_session_on_startup", return_value=None), \
                 patch.object(OmegaBatchApp, "_start_ink_polling_thread", return_value=None), \
                 patch.object(OmegaBatchApp, "_start_hardware_watchdog_thread", return_value=None):
                app = OmegaBatchApp(root)

            with patch.object(app, "auto_start_printer", return_value=None), \
                 patch.object(app, "start_warmup_lock", return_value=None), \
                 patch.object(app, "schedule_box_rejection", return_value=None), \
                 patch.object(app, "trigger_ng_capture_update", return_value=None):
                app.data_manager = self.dm
                app.api_manager = self.api
                app.petani_base_url.set(self.mock_srv.base_url)
                app.petani_printer_key.set(self.mock_srv.expected_key)
                app.petani_printer_secret.set(self.mock_srv.expected_secret)
                app.petani_timeout.set("5")
                app.is_simulation.set(True)

                # A. Verifikasi tombol oranye di Tab Upload & panel MES lama sudah dihapus (ver8.1)
                self.assertTrue(hasattr(app, "btn_upload_petani_api"))
                self.assertTrue(hasattr(app, "petani_api_frame"))
                self.assertFalse(hasattr(app, "api_frame"))
                self.assertFalse(hasattr(app, "api_enabled"))
                self.assertEqual(app.btn_upload_petani_api.cget("bg").lower(), "#ea580c")
                self.assertIn("FAILED", app.cb_upload_filter_status["values"])

                # B. Ingest via API Petani App & Load Batch -> terdeteksi current_batch_is_petani_api
                api_res = self.api.fetch_petani_batch_coupons("NK212-2611-0001")
                self.dm.ingest_petani_api_batch(api_res["data"])
                app.load_batch_from_master("-", "NK212-2611-0001")
                self.assertTrue(app.current_batch_is_petani_api)

                # Simulasikan 1 PASS + 1 FAILED + 1 UNUSED (Force Stop scenario)
                app.waiting_queue.extend(app.batch_item_keys[:2])
                app.simulate_judge(True, side1_val="BDR0000001", side2_val="BDR0000001")
                app.simulate_judge(False, side1_val="(No Read)", side2_val="(No Read)")
                self.assertEqual(app.history_records[1]["Status"], "FAILED")

                # Trigger generate_history_excel dengan total_unused=1 (Force Stop)
                self.mock_srv.received_results.clear()
                app.generate_history_excel(total_unused=1)

                # Pump GUI event loop hingga completion dialog & sync thread selesai
                deadline = time.time() + 6.0
                while time.time() < deadline:
                    root.update()
                    if len(self.mock_srv.received_results) >= 3:
                        time.sleep(0.1)
                        root.update()
                        break
                    time.sleep(0.05)

                self.assertEqual(len(self.mock_srv.received_results), 3)
                status_map = {r["coupon_code"]: r for r in self.mock_srv.received_results}
                self.assertEqual(status_map["BDR0000001"]["status"], "PASS")
                self.assertEqual(status_map["BDR0000002"]["status"], "FAILED")
                self.assertEqual(status_map["BDR0000003"]["status"], "UNUSED")
                self.assertEqual(status_map["BDR0000003"]["cam1"], "")
                self.assertRegex(status_map["BDR0000003"]["date_create"], r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")

                if getattr(app, "_last_completion_dlg", None) and app._last_completion_dlg.winfo_exists():
                    app._last_completion_dlg.destroy()

                # C. Auto-Stop Crash Recovery untuk batch API Petani App -> juga auto-sync!
                self.mock_srv.received_results.clear()
                self.dm.start_batch_session(
                    po="",
                    batch="NK212-2611-0001",
                    source_filename="Batch_NK212-2611-0001.xlsx",
                    total_target=2,
                    raw_coupons=[
                        {"no": 1, "sku": "NK212", "qr": "BDR0000001", "mat": "30012345", "po": "", "batch": "NK212-2611-0001"},
                        {"no": 2, "sku": "NK212", "qr": "BDR0000002", "mat": "30012345", "po": "", "batch": "NK212-2611-0001"},
                    ],
                    is_petani_api=True,
                )
                self.dm.append_session_record({
                    "No": 1, "SKU": "NK212", "QR": "BDR0000001", "Matl Code": "30012345",
                    "PO": "", "Batch": "NK212-2611-0001", "Tanggal Packing": "03-12-2026 10:00:00",
                    "Status": "PASS", "Scanner 1": "BDR0000001", "Scanner 2": "BDR0000001"
                })
                with patch.object(app, "require_admin_authorization", return_value=True):
                    app.check_interrupted_session_on_startup()
                    choice_dlg = getattr(app, "_last_checkpoint_choice_dlg", None)
                    self.assertIsNotNone(choice_dlg)
                    choice_dlg.btn_autostop.invoke()
                deadline = time.time() + 6.0
                while time.time() < deadline:
                    root.update()
                    if len(self.mock_srv.received_results) >= 2:
                        time.sleep(0.1)
                        root.update()
                        break
                    time.sleep(0.05)

                self.assertEqual(len(self.mock_srv.received_results), 2)
                rec_map = {r["coupon_code"]: r["status"] for r in self.mock_srv.received_results}
                self.assertEqual(rec_map, {"BDR0000001": "PASS", "BDR0000002": "UNUSED"})

                if getattr(app, "_last_recovery_dlg", None) and app._last_recovery_dlg.winfo_exists():
                    app._last_recovery_dlg.destroy()

                # D. Non-Petani batch (Excel manual) TIDAK memicu POST /api/printer/result
                self.mock_srv.received_results.clear()
                app.reset_print_screen()
                self.assertFalse(app.current_batch_is_petani_api)
                app.selected_batch = "999999"
                app.total_valid_print_data = 1
                app.history_records = [{
                    "No": 1, "SKU": "NK212", "QR": "MANUAL001", "Matl Code": "M1",
                    "PO": "", "Batch": "999999", "Tanggal Packing": "03-12-2026 10:10:00",
                    "Status": "PASS", "Scanner 1": "MANUAL001", "Scanner 2": "MANUAL001"
                }]
                app.generate_history_excel(total_unused=0)
                time.sleep(0.4)
                root.update()
                self.assertEqual(len(self.mock_srv.received_results), 0)
                if getattr(app, "_last_completion_dlg", None) and app._last_completion_dlg.winfo_exists():
                    app._last_completion_dlg.destroy()
        finally:
            try:
                root.destroy()
            except Exception:
                pass


if __name__ == "__main__":
    unittest.main(verbosity=2)
