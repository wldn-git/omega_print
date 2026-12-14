import json
import shutil
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch
import tkinter as tk

import i18n
from api_manager import APIManager
from data_manager import DataManager
from main import OmegaBatchApp


class _MockPetaniV2Server:
    """Mock HTTP server meniru kontrak resmi API Klien Benderang v2 (Plant Prassad Malang)."""

    def __init__(self):
        self.expected_key = "cli_malang_test_key_001"
        self.expected_secret = "sec_malang_test_secret_999"
        self.client_active = True
        self.scope_allowed = True
        self.qr_file_items = [
            {
                "batch_code": "NK212-2612-0001",
                "material_code": "30012345",
                "tanggal_generate": "14-12-2026",
                "total_epg": 500,
                "file_url": "https://petani-nk.com/api/printer/qr-file/download/NK212-2612-0001",
                "file_expires_at": "2027-01-13 23:59:59",
            },
            {
                "batch_code": "NK7328-2612-0002",
                "material_code": "30098765",
                "tanggal_generate": "12-12-2026",
                "total_epg": 250,
                "file_url": "https://petani-nk.com/api/printer/qr-file/download/NK7328-2612-0002",
                "file_expires_at": "2027-01-11 23:59:59",
            },
        ]
        self.batches = {
            "NK212-2612-0001": {
                "success": True,
                "code": "OK",
                "message": "OK",
                "po": "",
                "batch_code": "NK212-2612-0001",
                "material_code": "30012345",
                "sku": "NK212",
                "tanggal_packing": "",
                "tanggal_generate": "14-12-2026",
                "total_alokasi": 2,
                "total_pass": 0,
                "total_failed": 0,
                "total_belum_cetak": 2,
                "items": [
                    {"coupon_code": "V2CPN0001"},
                    {"coupon_code": "V2CPN0002"},
                ],
                "request_id": "req-v2-coupon-001",
            },
            "NK7328-2612-0002": {
                "success": True,
                "code": "OK",
                "message": "OK",
                "po": "",
                "batch_code": "NK7328-2612-0002",
                "material_code": "30098765",
                "sku": "NK7328",
                "tanggal_packing": "",
                "tanggal_generate": "12-12-2026",
                "total_alokasi": 1,
                "total_pass": 0,
                "total_failed": 0,
                "total_belum_cetak": 1,
                "items": [
                    {"coupon_code": "V2CPN0003"},
                ],
                "request_id": "req-v2-coupon-002",
            },
        }
        self.received_requests = []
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

                ckey = self.headers.get("X-Client-Key", "")
                csec = self.headers.get("X-Client-Secret", "")
                legacy_key = self.headers.get("X-Printer-Key", "")
                legacy_sec = self.headers.get("X-Printer-Secret", "")
                with parent._lock:
                    parent.received_requests.append({
                        "path": self.path,
                        "X-Client-Key": ckey,
                        "X-Client-Secret": csec,
                        "X-Printer-Key": legacy_key,
                        "X-Printer-Secret": legacy_sec,
                        "body": data,
                    })

                if not ckey or not csec:
                    return self._send_json(401, {
                        "success": False,
                        "code": "AUTH_REQUIRED",
                        "message": "Header X-Client-Key dan X-Client-Secret wajib diisi.",
                        "request_id": "req-v2-401-req",
                    })
                if ckey != parent.expected_key or csec != parent.expected_secret:
                    return self._send_json(401, {
                        "success": False,
                        "code": "AUTH_INVALID",
                        "message": "Kredensial klien tidak valid.",
                        "request_id": "req-v2-401-inv",
                    })
                if not parent.client_active:
                    return self._send_json(403, {
                        "success": False,
                        "code": "CLIENT_INACTIVE",
                        "message": "Akun API Klien dinonaktifkan.",
                        "request_id": "req-v2-403-inactive",
                    })
                if not parent.scope_allowed:
                    return self._send_json(403, {
                        "success": False,
                        "code": "SCOPE_DENIED",
                        "message": "Scope printer/cetak tidak diizinkan untuk klien ini.",
                        "request_id": "req-v2-403-scope",
                    })

                if self.path == "/api/printer/qr-file":
                    filter_bc = str(data.get("batch_code", "")).strip()
                    items = [
                        it for it in parent.qr_file_items
                        if not filter_bc or it.get("batch_code") == filter_bc
                    ]
                    return self._send_json(200, {
                        "success": True,
                        "code": "OK",
                        "message": "OK",
                        "total_batch": len(items),
                        "items": items,
                        "request_id": "req-v2-qrfile-200",
                    })

                if self.path == "/api/printer/coupon":
                    bcode = str(data.get("batch_code", "")).strip()
                    if bcode in parent.batches:
                        return self._send_json(200, parent.batches[bcode])
                    return self._send_json(404, {
                        "success": False,
                        "code": "BATCH_NOT_FOUND",
                        "message": "Batch tidak ditemukan.",
                        "request_id": "req-v2-404",
                    })

                if self.path == "/api/printer/result":
                    return self._send_json(200, {
                        "success": True,
                        "code": "OK",
                        "message": "Hasil cetak tersimpan.",
                        "request_id": "req-v2-result-200",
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


class TestVer90ApiClientV2AndRecentBatches(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp(prefix="omega_v90_")
        self.dm = DataManager(base_dir=self.temp_dir)
        self.mock_srv = _MockPetaniV2Server()
        self.mock_srv.start()
        self.api = APIManager({
            "petani_base_url": self.mock_srv.base_url,
            "petani_client_key": self.mock_srv.expected_key,
            "petani_client_secret": self.mock_srv.expected_secret,
            "petani_timeout": 5,
        })

    def tearDown(self):
        self.mock_srv.stop()
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_01_v2_headers_all_endpoints_and_legacy_config_compat(self):
        # Uji semua 3 endpoint menggunakan X-Client-Key & X-Client-Secret (BUKAN X-Printer-Key)
        ok, msg, _ = self.api.test_petani_connection()
        self.assertTrue(ok, msg)
        self.assertIn("200", msg)
        self.assertIn("2", msg)

        list_res = self.api.fetch_petani_recent_batches()
        self.assertTrue(list_res["success"])
        self.assertEqual(list_res["total_batch"], 2)
        self.assertEqual(len(list_res["items"]), 2)

        cpn_res = self.api.fetch_petani_batch_coupons("NK212-2612-0001")
        self.assertTrue(cpn_res["success"])
        self.assertEqual(len(cpn_res["data"]["items"]), 2)

        snd_res = self.api.send_petani_coupon_result({
            "batch_code": "NK212-2612-0001",
            "coupon_code": "V2CPN0001",
            "status": "PASS",
            "date_create": "2026-12-14 10:00:00",
            "cam1": "V2CPN0001",
            "cam2": "V2CPN0001",
        })
        self.assertTrue(snd_res["success"])

        paths_seen = set()
        for req in self.mock_srv.received_requests:
            paths_seen.add(req["path"])
            self.assertEqual(req["X-Client-Key"], self.mock_srv.expected_key)
            self.assertEqual(req["X-Client-Secret"], self.mock_srv.expected_secret)
            self.assertEqual(req["X-Printer-Key"], "")
            self.assertEqual(req["X-Printer-Secret"], "")
        self.assertEqual(paths_seen, {"/api/printer/qr-file", "/api/printer/coupon", "/api/printer/result"})

        # Kompatibilitas mundur config.json lama (petani_printer_key / petani_printer_secret)
        legacy_api = APIManager({
            "petani_base_url": self.mock_srv.base_url,
            "petani_printer_key": self.mock_srv.expected_key,
            "petani_printer_secret": self.mock_srv.expected_secret,
            "petani_timeout": 5,
        })
        ok_leg, msg_leg, _ = legacy_api.test_petani_connection()
        self.assertTrue(ok_leg, msg_leg)

    def test_02_v2_error_codes_401_and_403_client_inactive_and_scope_denied(self):
        # 401 AUTH_INVALID
        ok_401, msg_401, _ = self.api.test_petani_connection(client_secret="salah_secret")
        self.assertFalse(ok_401)
        self.assertIn("401", msg_401)
        self.assertIn("AUTH_INVALID", msg_401)

        # 403 CLIENT_INACTIVE
        self.mock_srv.client_active = False
        try:
            ok_inact, msg_inact, _ = self.api.test_petani_connection()
            self.assertFalse(ok_inact)
            self.assertIn("403", msg_inact)
            self.assertIn("CLIENT_INACTIVE", msg_inact)

            res_list = self.api.fetch_petani_recent_batches()
            self.assertFalse(res_list["success"])
            self.assertEqual(res_list["code"], "CLIENT_INACTIVE")
        finally:
            self.mock_srv.client_active = True

        # 403 SCOPE_DENIED
        self.mock_srv.scope_allowed = False
        try:
            ok_scope, msg_scope, _ = self.api.test_petani_connection()
            self.assertFalse(ok_scope)
            self.assertIn("403", msg_scope)
            self.assertIn("SCOPE_DENIED", msg_scope)

            res_list = self.api.fetch_petani_recent_batches()
            self.assertFalse(res_list["success"])
            self.assertEqual(res_list["code"], "SCOPE_DENIED")
        finally:
            self.mock_srv.scope_allowed = True

    def test_03_fetch_recent_batches_filter_and_empty(self):
        # Filter berdasarkan batch_code
        res_filtered = self.api.fetch_petani_recent_batches(batch_code="NK7328-2612-0002")
        self.assertTrue(res_filtered["success"])
        self.assertEqual(res_filtered["total_batch"], 1)
        self.assertEqual(res_filtered["items"][0]["batch_code"], "NK7328-2612-0002")
        self.assertEqual(res_filtered["items"][0]["material_code"], "30098765")
        self.assertEqual(res_filtered["items"][0]["total_epg"], 250)

        # Daftar kosong
        orig_items = list(self.mock_srv.qr_file_items)
        self.mock_srv.qr_file_items = []
        try:
            res_empty = self.api.fetch_petani_recent_batches()
            self.assertTrue(res_empty["success"])
            self.assertEqual(res_empty["total_batch"], 0)
            self.assertEqual(res_empty["items"], [])
        finally:
            self.mock_srv.qr_file_items = orig_items

    def test_04_gui_recent_batch_picker_autoload_filter_select_fetch_and_unclipped_footer(self):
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

            root.deiconify()
            root.update()
            app.data_manager = self.dm
            app.api_manager = self.api
            app.petani_base_url.set(self.mock_srv.base_url)
            app.petani_printer_key.set(self.mock_srv.expected_key)
            app.petani_printer_secret.set(self.mock_srv.expected_secret)
            app.petani_timeout.set("5")

            with patch.object(app, "show_upload_validation_dialog", return_value=None) as mock_val_dlg:
                app.open_petani_api_batch_dialog()
                dlg = app._last_petani_api_dlg
                self.assertIsNotNone(dlg)

                # Tunggu auto-load 30 hari terakhir mengisi batch_tree
                deadline = time.time() + 5.0
                while time.time() < deadline:
                    root.update()
                    if len(dlg.batch_tree.get_children()) == 2:
                        break
                    time.sleep(0.05)

                rows = dlg.batch_tree.get_children()
                self.assertEqual(len(rows), 2, "Daftar batch 30 hari terakhir harus auto-load 2 baris")

                # Verifikasi tombol footer tidak terpotong (ver8.4 / ver9.0 anti-clipping)
                dlg.update_idletasks()
                dlg.update()
                self.assertGreaterEqual(dlg.btn_fetch.winfo_height(), 24)
                self.assertGreaterEqual(dlg.btn_cancel.winfo_height(), 24)
                self.assertLessEqual(
                    dlg.btn_fetch.winfo_rooty() + dlg.btn_fetch.winfo_height(),
                    dlg.winfo_rooty() + dlg.winfo_height() + 2,
                )

                # Live filter saat mengetik di entry
                dlg.var_batch.set("NK7328")
                root.update()
                filtered_rows = dlg.batch_tree.get_children()
                self.assertEqual(len(filtered_rows), 1)
                self.assertEqual(dlg.batch_tree.item(filtered_rows[0], "values")[0], "NK7328-2612-0002")

                # Reset filter & pilih baris pertama -> var_batch terisi otomatis
                dlg.var_batch.set("")
                root.update()
                rows = dlg.batch_tree.get_children()
                self.assertEqual(len(rows), 2)
                dlg.batch_tree.selection_set(rows[0])
                dlg.batch_tree.event_generate("<<TreeviewSelect>>")
                root.update()
                self.assertEqual(dlg.var_batch.get(), "NK212-2612-0001")

                # Klik Ambil Data Batch -> menarik kupon dan masuk master_queue.csv
                dlg.btn_fetch.invoke()
                deadline = time.time() + 5.0
                while time.time() < deadline:
                    root.update()
                    if mock_val_dlg.called:
                        break
                    time.sleep(0.05)

                self.assertTrue(mock_val_dlg.called, "Fetch batch harus memanggil validasi upload")
                df_q = self.dm.get_master_queue(batch="NK212-2612-0001")
                self.assertEqual(len(df_q), 2)
                self.assertEqual(set(df_q["Coupon"].tolist()), {"V2CPN0001", "V2CPN0002"})
        finally:
            try:
                root.withdraw()
                root.destroy()
            except Exception:
                pass

    def test_05_i18n_v90_keys_bilingual_and_pure_ascii(self):
        v90_keys = [
            "conn_petani_api_group",
            "dlg_petani_api_sub",
            "lbl_petani_key",
            "lbl_petani_secret",
            "lbl_petani_recent_batches",
            "btn_petani_refresh_batches",
            "col_petani_batch",
            "col_petani_material",
            "col_petani_tgl_gen",
            "col_petani_total_epg",
            "msg_petani_loading_batches",
            "msg_petani_batches_loaded",
            "msg_petani_batches_empty",
        ]
        orig_lang = i18n.get_lang()
        try:
            for lang in ("id", "en"):
                i18n.i18n.set_lang(lang)
                for key in v90_keys:
                    val = i18n.tr(key, count=5)
                    self.assertNotEqual(val, key, f"Key {key} hilang untuk bahasa {lang}")
                    for ch in val:
                        self.assertLessEqual(
                            ord(ch), 0x007F,
                            f"Karakter non-ASCII terdeteksi di i18n[{lang}][{key}]: {repr(ch)}"
                        )
                self.assertIn("X-Client-Key", i18n.tr("lbl_petani_key"))
                self.assertIn("X-Client-Secret", i18n.tr("lbl_petani_secret"))
        finally:
            i18n.i18n.set_lang(orig_lang)


if __name__ == "__main__":
    unittest.main(verbosity=2)
