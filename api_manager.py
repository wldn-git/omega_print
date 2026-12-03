# api_manager.py
"""
Modul Integrasi API Sistem Utama (ERP / MES / Core Server) untuk Omega MX.
Mendukung komunikasi dua arah:
1. Inbound (Tarik Data): Mengambil Work Order, SKU, QR Kupon, dan Material Code dari Sistem Utama.
2. Outbound (Kirim Data): Mengirimkan hasil QC per box dan ringkasan batch produksi ke Sistem Utama.
"""

import json
import time
import datetime
import threading
import urllib.request
import urllib.error
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
import pandas as pd

class APIManager:
    def __init__(self, config=None):
        self.config = config if config else {}
        self.last_sync_status = "Idle"
        self.last_sync_time = None
        self.last_error = None
        self.is_connected = False
        self._lock = threading.Lock()

    def update_config(self, config_dict):
        with self._lock:
            self.config.update(config_dict)

    def _build_headers(self, api_key=None):
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "OmegaMX-HMI/v2.0"
        }
        key = api_key if api_key is not None else self.config.get("api_key", "")
        if key and key.strip():
            # Jika api_key berawalan Bearer, gunakan langsung, jika tidak tambahkan Bearer
            if key.startswith("Bearer "):
                headers["Authorization"] = key.strip()
            else:
                headers["Authorization"] = f"Bearer {key.strip()}"
                headers["X-API-Key"] = key.strip()
        return headers

    def test_connection(self, base_url=None, api_key=None, timeout=None):
        """
        Menguji konektivitas ke Sistem Utama (Health Check atau ping endpoint).
        Return: (success: bool, message: str, latency_ms: float)
        """
        url = (base_url or self.config.get("api_base_url", "")).strip().rstrip("/")
        if not url:
            return False, "Base URL API belum diisi.", 0.0

        t_out = float(timeout or self.config.get("api_timeout", 5))
        headers = self._build_headers(api_key)

        # Coba cek beberapa kemungkinan endpoint health check standar
        candidates = [
            f"{url}/health",
            f"{url}/ping",
            f"{url}/status",
            f"{url}"
        ]

        t0 = time.time()
        last_msg = ""
        for target in candidates:
            try:
                req = urllib.request.Request(target, headers=headers, method="GET")
                with urllib.request.urlopen(req, timeout=t_out) as resp:
                    latency = round((time.time() - t0) * 1000, 1)
                    status_code = resp.getcode()
                    if 200 <= status_code < 300:
                        self.is_connected = True
                        return True, f"Koneksi Berhasil! (HTTP {status_code}, Respon {latency} ms)", latency
            except urllib.error.HTTPError as e:
                # Jika 401/403, berarti server merespons tapi auth salah
                latency = round((time.time() - t0) * 1000, 1)
                if e.code in (401, 403):
                    return False, f"Server Terhubung tapi Otentikasi Gagal (HTTP {e.code}: {e.reason}). Periksa API Key.", latency
                elif e.code == 404:
                    # Endpoint kandidat tidak ada, coba kandidat berikutnya
                    last_msg = f"HTTP {e.code}: {e.reason}"
                    continue
                else:
                    return False, f"Server merespons error (HTTP {e.code}: {e.reason})", latency
            except urllib.error.URLError as e:
                latency = round((time.time() - t0) * 1000, 1)
                return False, f"Gagal menghubungi server ({e.reason}). Periksa IP/URL dan jaringan LAN.", latency
            except Exception as e:
                latency = round((time.time() - t0) * 1000, 1)
                return False, f"Error: {str(e)}", latency

        return False, f"Host merespons tapi endpoint health check tidak ditemukan ({last_msg}).", round((time.time() - t0) * 1000, 1)

    def fetch_active_work_orders(self, base_url=None, endpoint=None, api_key=None, timeout=None):
        """
        Mengambil daftar Work Order / Batch Produksi aktif dari Sistem Utama.
        Return: (success: bool, work_orders: list, message: str)
        """
        b_url = (base_url or self.config.get("api_base_url", "")).strip().rstrip("/")
        ep = (endpoint or self.config.get("api_endpoint_work_orders", "/work-orders/active")).strip()
        if not ep.startswith("/"):
            ep = "/" + ep
        full_url = f"{b_url}{ep}"

        t_out = float(timeout or self.config.get("api_timeout", 5))
        headers = self._build_headers(api_key)

        try:
            req = urllib.request.Request(full_url, headers=headers, method="GET")
            with urllib.request.urlopen(req, timeout=t_out) as resp:
                data_raw = resp.read().decode("utf-8")
                json_data = json.loads(data_raw)

                # Mendukung beragam wrapper format standar API
                if isinstance(json_data, dict):
                    # { "status": "success", "data": [ ... ] }
                    orders = json_data.get("data") or json_data.get("work_orders") or json_data.get("orders") or [json_data]
                elif isinstance(json_data, list):
                    orders = json_data
                else:
                    orders = []

                self.last_sync_status = "Sukses"
                self.last_sync_time = time.strftime("%Y-%m-%d %H:%M:%S")
                return True, orders, f"Berhasil menarik {len(orders)} Work Order dari Sistem Utama."
        except urllib.error.HTTPError as e:
            err = f"HTTP Error {e.code}: {e.reason}"
            self.last_error = err
            return False, [], err
        except urllib.error.URLError as e:
            err = f"URL Error: {e.reason}"
            self.last_error = err
            return False, [], err
        except Exception as e:
            err = f"Gagal mengambil Work Order: {str(e)}"
            self.last_error = err
            return False, [], err

    def parse_work_order_to_dataframe(self, work_order):
        """
        Mengonversi objek Work Order JSON menjadi pandas DataFrame yang siap
        diproses oleh modul percetakan Omega MX (mempertahankan tipe data string murni).
        
        Format item yang didukung:
        - work_order berisi list 'items' / 'details' / 'coupons'
        - atau work_order adalah list baris data itu sendiri
        """
        items = []
        hdr_sku = ""
        hdr_matl = ""
        hdr_batch = ""

        if isinstance(work_order, dict):
            hdr_sku = str(work_order.get("sku_code") or work_order.get("sku") or work_order.get("product_sku") or "SKU01").strip()
            hdr_matl = str(work_order.get("material_code") or work_order.get("matl") or work_order.get("matl_code") or "MAT01").strip()
            hdr_batch = str(work_order.get("batch_no") or work_order.get("batch") or "B001").strip()

            # Cek kemungkinan array item
            if "items" in work_order and isinstance(work_order["items"], list) and len(work_order["items"]) > 0:
                items = work_order["items"]
            elif "details" in work_order and isinstance(work_order["details"], list) and len(work_order["details"]) > 0:
                items = work_order["details"]
            elif "coupons" in work_order and isinstance(work_order["coupons"], list) and len(work_order["coupons"]) > 0:
                for idx, c in enumerate(work_order["coupons"], start=1):
                    qr_val = c.get("qr", c.get("coupon", "")) if isinstance(c, dict) else str(c)
                    items.append({
                        "No": idx,
                        "SKU": str(c.get("sku", hdr_sku) if isinstance(c, dict) else hdr_sku),
                        "QR": str(qr_val),
                        "Material Code": str(c.get("material_code", hdr_matl) if isinstance(c, dict) else hdr_matl)
                    })
            else:
                # Fallback: Work Order hanya menyertakan header target_qty (misal 10 box)
                # Mesin meng-generate serialisasi kupon QR otomatis (mendukung CouponCode_R1 & CouponCode_R2)
                try:
                    qty = int(work_order.get("target_qty") or work_order.get("qty") or 10)
                except Exception:
                    qty = 10
                for idx in range(1, qty + 1):
                    items.append({
                        "ProductSKU": hdr_sku,
                        "CouponCode_R1": f"{hdr_sku}-{hdr_batch}-R1-{idx:04d}",
                        "CouponCode_R2": f"{hdr_sku}-{hdr_batch}-R2-{idx:04d}",
                        "MaterialCode": hdr_matl
                    })
        elif isinstance(work_order, list):
            items = work_order

        if not items:
            return pd.DataFrame(), "Data item kosong pada Work Order terpilih."

        # Konversi langsung ke pandas DataFrame dengan mempertahankan nama-nama kolom asli (seperti di Excel: ProductSKU, CouponCode_R1, CouponCode_R2, MaterialCode)
        df = pd.DataFrame(items, dtype=str)
        
        # Bersihkan spasi tepi dan pastikan string murni (mencegah leading zeroes hilang)
        for col in df.columns:
            df[col] = df[col].astype(str).str.strip()

        return df, f"Berhasil memuat {len(df)} item dari Work Order."

    def send_batch_summary(self, payload, base_url=None, endpoint=None, api_key=None, timeout=None):
        """
        Mengirimkan laporan ringkasan batch produksi (Batch Report) ke Sistem Utama setelah selesai.
        Return: (success: bool, message: str)
        """
        b_url = (base_url or self.config.get("api_base_url", "")).strip().rstrip("/")
        ep = (endpoint or self.config.get("api_endpoint_submit_batch", "/production/batch-summary")).strip()
        if not ep.startswith("/"):
            ep = "/" + ep
        full_url = f"{b_url}{ep}"

        t_out = float(timeout or self.config.get("api_timeout", 8))
        headers = self._build_headers(api_key)

        try:
            body = json.dumps(payload).encode("utf-8")
            req = urllib.request.Request(full_url, data=body, headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=t_out) as resp:
                resp_text = resp.read().decode("utf-8")
                return True, f"Laporan Batch berhasil terkirim ke Sistem Utama (HTTP {resp.getcode()})."
        except urllib.error.HTTPError as e:
            return False, f"Gagal kirim batch (HTTP {e.code}: {e.reason})"
        except urllib.error.URLError as e:
            return False, f"Gagal menghubungi server Sistem Utama: {e.reason}"
        except Exception as e:
            return False, f"Error kirim batch: {str(e)}"

    def send_box_qc(self, box_data, base_url=None, endpoint=None, api_key=None, timeout=None):
        """
        Mengirimkan hasil inspeksi QC satu kardus (Real-time telemetry) ke Sistem Utama.
        Biasanya dijalankan di background thread agar tidak membebani siklus pencetakan.
        """
        b_url = (base_url or self.config.get("api_base_url", "")).strip().rstrip("/")
        ep = (endpoint or self.config.get("api_endpoint_submit_box", "/production/qc-box")).strip()
        if not ep.startswith("/"):
            ep = "/" + ep
        full_url = f"{b_url}{ep}"

        t_out = float(timeout or self.config.get("api_timeout", 3))
        headers = self._build_headers(api_key)

        try:
            body = json.dumps(box_data).encode("utf-8")
            req = urllib.request.Request(full_url, data=body, headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=t_out) as resp:
                return True, f"QC box terkirim (HTTP {resp.getcode()})"
        except Exception as e:
            return False, str(e)

    # =====================================================================
    # PETANI NK - API PRINTER BENDERANG (ver8.0)
    # =====================================================================
    def _get_petani_base_url(self, base_url=None) -> str:
        raw = base_url if base_url is not None else self.config.get("petani_base_url", "https://petani-nk.com")
        return str(raw or "").strip().rstrip("/")

    def _build_petani_headers(self, printer_key=None, printer_secret=None) -> dict:
        key = str(printer_key if printer_key is not None else self.config.get("petani_printer_key", "")).strip()
        secret = str(printer_secret if printer_secret is not None else self.config.get("petani_printer_secret", "")).strip()
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "OmegaMX-HMI/v8.0",
        }
        if key:
            headers["X-Printer-Key"] = key
        if secret:
            headers["X-Printer-Secret"] = secret
        return headers

    def _petani_post_json(self, full_url: str, payload: dict, printer_key=None, printer_secret=None, timeout=10) -> dict:
        """
        Helper POST JSON ke API Petani App yang selalu mem-parse JSON response
        baik pada HTTP 2xx maupun HTTPError 4xx/5xx agar code, message, errors, request_id terjaga.
        """
        headers = self._build_petani_headers(printer_key=printer_key, printer_secret=printer_secret)
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        t0 = time.time()
        try:
            req = urllib.request.Request(full_url, data=body, headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=float(timeout)) as resp:
                latency = round((time.time() - t0) * 1000, 1)
                raw_text = resp.read().decode("utf-8", errors="replace")
                try:
                    parsed = json.loads(raw_text) if raw_text.strip() else {}
                except Exception:
                    parsed = {}
                return {
                    "http_status": int(resp.getcode()),
                    "data": parsed if isinstance(parsed, dict) else {},
                    "raw_text": raw_text,
                    "network_error": "",
                    "latency_ms": latency,
                }
        except urllib.error.HTTPError as e:
            latency = round((time.time() - t0) * 1000, 1)
            raw_text = ""
            try:
                raw_text = e.read().decode("utf-8", errors="replace")
            except Exception:
                pass
            try:
                parsed = json.loads(raw_text) if raw_text.strip() else {}
            except Exception:
                parsed = {}
            return {
                "http_status": int(e.code),
                "data": parsed if isinstance(parsed, dict) else {},
                "raw_text": raw_text,
                "network_error": "",
                "latency_ms": latency,
            }
        except urllib.error.URLError as e:
            latency = round((time.time() - t0) * 1000, 1)
            return {
                "http_status": 0,
                "data": {},
                "raw_text": "",
                "network_error": str(e.reason),
                "latency_ms": latency,
            }
        except Exception as e:
            latency = round((time.time() - t0) * 1000, 1)
            return {
                "http_status": 0,
                "data": {},
                "raw_text": "",
                "network_error": str(e),
                "latency_ms": latency,
            }

    def test_petani_connection(self, base_url=None, printer_key=None, printer_secret=None, timeout=None):
        """
        Uji koneksi & otentikasi ke API Petani App (Printer Benderang).
        Mengirim dummy batch_code ke POST /api/printer/coupon:
        - HTTP 404 BATCH_NOT_FOUND atau HTTP 200 -> Koneksi & Auth VALID!
        - HTTP 401 -> Key/Secret salah atau kosong.
        - HTTP 403 -> Printer nonaktif.
        Return: (success: bool, message: str, latency_ms: float)
        """
        b_url = self._get_petani_base_url(base_url)
        if not b_url:
            return False, "Base URL API Petani App belum diisi.", 0.0
        key = str(printer_key if printer_key is not None else self.config.get("petani_printer_key", "")).strip()
        secret = str(printer_secret if printer_secret is not None else self.config.get("petani_printer_secret", "")).strip()
        if not key or not secret:
            return False, "X-Printer-Key dan X-Printer-Secret wajib diisi.", 0.0

        t_out = float(timeout or self.config.get("petani_timeout", 8) or 8)
        res = self._petani_post_json(
            f"{b_url}/api/printer/coupon",
            {"batch_code": "__OMEGA_PING_TEST__"},
            printer_key=key,
            printer_secret=secret,
            timeout=t_out,
        )
        latency = res["latency_ms"]
        if res["network_error"]:
            return False, f"Gagal menghubungi server Petani App ({res['network_error']}). Periksa URL/Internet.", latency

        status = res["http_status"]
        data = res["data"]
        code = str(data.get("code", "")).strip()
        msg = str(data.get("message", "")).strip()
        req_id = str(data.get("request_id", "")).strip()
        req_suffix = f" [req: {req_id}]" if req_id else ""

        if status == 200 or (status == 404 and code.upper() == "BATCH_NOT_FOUND"):
            return True, f"Koneksi & Otentikasi API Petani App Berhasil! (HTTP {status}, Respon {latency} ms)", latency
        if status == 401:
            return False, f"Otentikasi Gagal (HTTP 401 {code}): {msg or 'Periksa X-Printer-Key & X-Printer-Secret.'}{req_suffix}", latency
        if status == 403:
            return False, f"Printer Nonaktif (HTTP 403 {code}): {msg or 'Akses printer dinonaktifkan.'}{req_suffix}", latency
        return False, f"Server merespons HTTP {status} ({code or 'ERROR'}): {msg or res['raw_text'][:120]}{req_suffix}", latency

    def fetch_petani_batch_coupons(self, batch_code: str, base_url=None, printer_key=None, printer_secret=None, timeout=None) -> dict:
        """
        Inbound Endpoint 1: POST {{base_url}}/api/printer/coupon
        Menarik daftar kupon yang belum dicetak untuk batch_code tertentu.
        """
        bcode = str(batch_code or "").strip()
        if not bcode:
            return {"success": False, "http_status": 0, "code": "EMPTY_BATCH", "message": "Kode Batch wajib diisi.", "request_id": "", "data": {}, "latency_ms": 0.0}
        if len(bcode) > 64:
            return {"success": False, "http_status": 0, "code": "BATCH_TOO_LONG", "message": "Kode Batch maksimal 64 karakter.", "request_id": "", "data": {}, "latency_ms": 0.0}

        b_url = self._get_petani_base_url(base_url)
        if not b_url:
            return {"success": False, "http_status": 0, "code": "NO_BASE_URL", "message": "Base URL API Petani App belum dikonfigurasi di Tab Koneksi.", "request_id": "", "data": {}, "latency_ms": 0.0}
        key = str(printer_key if printer_key is not None else self.config.get("petani_printer_key", "")).strip()
        secret = str(printer_secret if printer_secret is not None else self.config.get("petani_printer_secret", "")).strip()
        if not key or not secret:
            return {"success": False, "http_status": 0, "code": "NO_CREDENTIALS", "message": "X-Printer-Key dan X-Printer-Secret belum dikonfigurasi di Tab Koneksi.", "request_id": "", "data": {}, "latency_ms": 0.0}

        t_out = float(timeout or self.config.get("petani_timeout", 10) or 10)
        res = self._petani_post_json(
            f"{b_url}/api/printer/coupon",
            {"batch_code": bcode},
            printer_key=key,
            printer_secret=secret,
            timeout=t_out,
        )
        if res["network_error"]:
            return {
                "success": False,
                "http_status": 0,
                "code": "NETWORK_ERROR",
                "message": f"Gagal menghubungi server Petani App: {res['network_error']}",
                "request_id": "",
                "data": {},
                "latency_ms": res["latency_ms"],
            }

        status = res["http_status"]
        data = res["data"]
        code = str(data.get("code", "")).strip() or f"HTTP_{status}"
        msg = str(data.get("message", "")).strip()
        req_id = str(data.get("request_id", "")).strip()

        if status == 200 and data.get("success") is True:
            self.last_sync_status = "Sukses (Petani API)"
            self.last_sync_time = time.strftime("%Y-%m-%d %H:%M:%S")
            return {
                "success": True,
                "http_status": 200,
                "code": code,
                "message": msg or "OK",
                "request_id": req_id,
                "data": data,
                "latency_ms": res["latency_ms"],
            }

        # Error response (401/403/404/409/422/500)
        err_details = data.get("errors")
        if isinstance(err_details, dict) and err_details:
            flat_errs = []
            for k, v in err_details.items():
                if isinstance(v, list):
                    flat_errs.append(f"{k}: {', '.join(str(x) for x in v)}")
                else:
                    flat_errs.append(f"{k}: {v}")
            if flat_errs:
                msg = f"{msg} ({'; '.join(flat_errs)})" if msg else "; ".join(flat_errs)
        if not msg:
            msg = res["raw_text"][:200] or f"HTTP Error {status}"
        self.last_error = f"{code}: {msg}"
        return {
            "success": False,
            "http_status": status,
            "code": code,
            "message": msg,
            "request_id": req_id,
            "data": data,
            "latency_ms": res["latency_ms"],
        }

    @staticmethod
    def format_petani_date_create(raw_ts=None) -> str:
        """
        Konversi timestamp apapun ke format wajib API Petani App: YYYY-MM-DD HH:MM:SS (WIB).
        Jika kosong/tidak valid, gunakan waktu lokal saat ini.
        """
        s = str(raw_ts or "").strip()
        if s and s not in ("-", "nan", "None"):
            # Normalisasi pemisah ISO 'T'
            s_norm = s.replace("T", " ").split(".")[0].strip()
            for fmt in (
                "%Y-%m-%d %H:%M:%S",
                "%d-%m-%Y %H:%M:%S",
                "%Y/%m/%d %H:%M:%S",
                "%d/%m/%Y %H:%M:%S",
                "%Y-%m-%d",
                "%d-%m-%Y",
            ):
                try:
                    dt = datetime.datetime.strptime(s_norm, fmt)
                    return dt.strftime("%Y-%m-%d %H:%M:%S")
                except ValueError:
                    continue
        return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    @staticmethod
    def build_petani_result_payload(record: dict, batch_code: str = "", default_no: str = "1", fallback_ts: str = None) -> dict:
        """
        Memetakan satu record produksi Omega MX menjadi JSON payload POST /api/printer/result.
        Aturan kontrak API Petani App:
        - status: PASS | FAILED | UNUSED (REMOVED/NG/FAIL -> FAILED, OK -> PASS, READY -> UNUSED)
        - cam1 & cam2: max 50 karakter; dikosongkan ("") saat UNUSED
        - date_create: WAJIB diisi format YYYY-MM-DD HH:MM:SS (WIB), termasuk untuk UNUSED
        """
        rec = record if isinstance(record, dict) else {}

        sku = str(
            rec.get("Product SKU")
            or rec.get("SKU")
            or rec.get("sku")
            or ""
        ).strip()
        coupon_code = str(
            rec.get("Coupon Code")
            or rec.get("QR")
            or rec.get("Coupon")
            or rec.get("coupon_code")
            or ""
        ).strip()
        material_code = str(
            rec.get("Material Code")
            or rec.get("Material")
            or rec.get("material_code")
            or ""
        ).strip()
        bcode = str(
            rec.get("Batch")
            or rec.get("batch_code")
            or batch_code
            or ""
        ).strip()
        no_prod = str(
            rec.get("No")
            or rec.get("no_product")
            or default_no
            or "1"
        ).strip()

        raw_st = str(rec.get("Status") or rec.get("status") or "UNUSED").strip().upper()
        if raw_st in ("PASS", "OK"):
            norm_status = "PASS"
        elif raw_st in ("FAILED", "FAIL", "NG", "REMOVED"):
            norm_status = "FAILED"
        elif raw_st in ("UNUSED", "READY", "", "NAN", "NONE"):
            norm_status = "UNUSED"
        else:
            norm_status = "FAILED"

        if norm_status == "UNUSED":
            cam1 = ""
            cam2 = ""
            date_create = APIManager.format_petani_date_create(fallback_ts)
        else:
            raw_c1 = str(rec.get("Reader 1") or rec.get("Scanner 1") or rec.get("cam1") or "").strip()
            raw_c2 = str(rec.get("Reader 2") or rec.get("Scanner 2") or rec.get("cam2") or "").strip()
            cam1 = "" if raw_c1 in ("-", "nan", "None") else raw_c1[:50]
            cam2 = "" if raw_c2 in ("-", "nan", "None") else raw_c2[:50]
            raw_ts = (
                rec.get("Tanggal Packing")
                or rec.get("Timestamp")
                or rec.get("date_create")
                or rec.get("Judged_Time")
                or fallback_ts
            )
            date_create = APIManager.format_petani_date_create(raw_ts)

        return {
            "sku": sku,
            "coupon_code": coupon_code,
            "material_code": material_code,
            "cam1": cam1,
            "cam2": cam2,
            "status": norm_status,
            "date_create": date_create,
            "no_product": no_prod,
            "batch_code": bcode,
        }

    def send_petani_coupon_result(
        self,
        payload: dict,
        base_url=None,
        printer_key=None,
        printer_secret=None,
        timeout=None,
        max_retries: int = 2,
    ) -> dict:
        """
        Outbound Endpoint 2: POST {{base_url}}/api/printer/result (per 1 kupon).
        - HTTP 200 dengan code OK atau DUPLICATE dianggap BERHASIL (idempoten).
        - Retry otomatis hanya untuk error jaringan atau HTTP 5xx.
        """
        b_url = self._get_petani_base_url(base_url)
        if not b_url:
            return {"success": False, "duplicate": False, "http_status": 0, "code": "NO_BASE_URL", "message": "Base URL kosong.", "request_id": ""}
        t_out = float(timeout or self.config.get("petani_timeout", 8) or 8)
        full_url = f"{b_url}/api/printer/result"

        attempts = max(1, int(max_retries) + 1)
        last_out = None
        for attempt in range(attempts):
            res = self._petani_post_json(
                full_url,
                payload,
                printer_key=printer_key,
                printer_secret=printer_secret,
                timeout=t_out,
            )
            status = res["http_status"]
            data = res["data"]
            code = str(data.get("code", "")).strip().upper() or (f"HTTP_{status}" if status else "NETWORK_ERROR")
            msg = str(data.get("message", "")).strip()
            req_id = str(data.get("request_id", "")).strip()

            if status == 200 and data.get("success") is True:
                return {
                    "success": True,
                    "duplicate": (code == "DUPLICATE"),
                    "http_status": 200,
                    "code": code,
                    "message": msg or "OK",
                    "request_id": req_id,
                }

            if res["network_error"]:
                last_out = {
                    "success": False,
                    "duplicate": False,
                    "http_status": 0,
                    "code": "NETWORK_ERROR",
                    "message": res["network_error"],
                    "request_id": "",
                }
                if attempt + 1 < attempts:
                    time.sleep(0.4 * (attempt + 1))
                    continue
                return last_out

            last_out = {
                "success": False,
                "duplicate": False,
                "final_conflict": (status == 409 and code == "STATUS_FINAL"),
                "http_status": status,
                "code": code,
                "message": msg or res["raw_text"][:160] or f"HTTP {status}",
                "request_id": req_id,
            }
            # Hanya retry pada HTTP 5xx (server transient error)
            if status >= 500 and attempt + 1 < attempts:
                time.sleep(0.4 * (attempt + 1))
                continue
            return last_out

        return last_out or {"success": False, "duplicate": False, "http_status": 0, "code": "UNKNOWN", "message": "Gagal kirim", "request_id": ""}

    def send_petani_batch_results(
        self,
        records: list,
        batch_code: str = "",
        base_url=None,
        printer_key=None,
        printer_secret=None,
        timeout=None,
        max_workers: int = 4,
        progress_callback=None,
    ) -> dict:
        """
        Mengirimkan seluruh hasil kupon dalam 1 batch ke POST /api/printer/result secara paralel
        (max_workers thread) agar cepat namun tetap ramah server.
        """
        recs = list(records or [])
        total = len(recs)
        if total == 0:
            return {
                "total": 0,
                "sent_ok": 0,
                "duplicate": 0,
                "failed_count": 0,
                "failed_records": [],
                "errors_sample": [],
                "last_request_id": "",
            }

        b_url = self._get_petani_base_url(base_url)
        key = str(printer_key if printer_key is not None else self.config.get("petani_printer_key", "")).strip()
        secret = str(printer_secret if printer_secret is not None else self.config.get("petani_printer_secret", "")).strip()
        if not b_url or not key or not secret:
            return {
                "total": total,
                "sent_ok": 0,
                "duplicate": 0,
                "failed_count": total,
                "failed_records": recs,
                "errors_sample": ["Konfigurasi API Petani App (Base URL / Key / Secret) belum lengkap."],
                "last_request_id": "",
            }

        batch_sync_ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        tasks = []
        for idx, rec in enumerate(recs, start=1):
            payload = self.build_petani_result_payload(
                rec,
                batch_code=batch_code,
                default_no=str(idx),
                fallback_ts=batch_sync_ts,
            )
            tasks.append((rec, payload))

        sent_ok = 0
        duplicate = 0
        failed_count = 0
        failed_records = []
        errors_sample = []
        last_request_id = ""
        done_count = 0

        workers = max(1, min(int(max_workers or 4), total))
        with ThreadPoolExecutor(max_workers=workers) as executor:
            future_map = {
                executor.submit(
                    self.send_petani_coupon_result,
                    payload,
                    base_url=b_url,
                    printer_key=key,
                    printer_secret=secret,
                    timeout=timeout,
                ): (rec, payload)
                for (rec, payload) in tasks
            }
            for fut in as_completed(future_map):
                rec, payload = future_map[fut]
                try:
                    res = fut.result()
                except Exception as e:
                    res = {"success": False, "duplicate": False, "code": "EXCEPTION", "message": str(e), "request_id": ""}

                if res.get("request_id"):
                    last_request_id = res["request_id"]
                if res.get("success"):
                    if res.get("duplicate"):
                        duplicate += 1
                    else:
                        sent_ok += 1
                else:
                    failed_count += 1
                    failed_records.append(rec)
                    if len(errors_sample) < 5:
                        cpn = payload.get("coupon_code", "?")
                        errors_sample.append(f"{cpn}: [{res.get('code', 'ERR')}] {res.get('message', '')}")

                done_count += 1
                if progress_callback:
                    try:
                        progress_callback(done_count, total, sent_ok + duplicate, failed_count)
                    except Exception:
                        pass

        self.last_sync_status = "Sukses (Petani API)" if failed_count == 0 else f"Parsial ({failed_count} gagal)"
        self.last_sync_time = time.strftime("%Y-%m-%d %H:%M:%S")
        return {
            "total": total,
            "sent_ok": sent_ok,
            "duplicate": duplicate,
            "failed_count": failed_count,
            "failed_records": failed_records,
            "errors_sample": errors_sample,
            "last_request_id": last_request_id,
        }

    @staticmethod
    def get_api_documentation_markdown():
        """Menghasilkan dokumentasi kontrak REST API lengkap untuk IT / Developer Sistem Utama"""
        return """# PANDUAN SPESIFIKASI KONTRAK REST API OMEGA MX (v2.0)

Dokumen ini menjelaskan spesifikasi antarmuka pemrograman aplikasi (REST API) 
untuk integrasi dua arah antara **Omega MX Batch & QC System** dengan **Sistem Utama (ERP / MES / Core Server)**.

---

## 1. ALUR KOMUNIKASI (DATA FLOW)

```
+---------------------+                      +---------------------+
|    SISTEM UTAMA     |                      |   OMEGA MX SYSTEM   |
|     (ERP / MES)     |                      |     (HMI Lini)      |
+---------------------+                      +---------------------+
           │                                            │
           │  1. GET /work-orders/active                │
           │◄───────────────────────────────────────────┤ (Tarik SPK/Batch)
           │  2. Return JSON list work orders           │
           ├───────────────────────────────────────────►│ (Muat ke tabel)
           │                                            │
           │                                            │ [Cetak & QC Dual-Scan]
           │                                            │
           │  3. POST /production/qc-box (Opsional)     │
           │◄───────────────────────────────────────────┤ (Realtime telemetry)
           │                                            │
           │  4. POST /production/batch-summary         │
           │◄───────────────────────────────────────────┤ (Kirim laporan akhir)
           │  5. Return 200 OK                          │
           ├───────────────────────────────────────────►│
```

---

## 2. INBOUND: SISTEM UTAMA -> OMEGA MX (TARIK WORK ORDER)

### Endpoint: `GET /work-orders/active`
Dipanggil oleh Omega MX saat operator menekan tombol **"Tarik Data dari API"** di HMI.

#### Headers:
```http
Accept: application/json
Authorization: Bearer <API_KEY_ANDA>
X-API-Key: <API_KEY_ANDA>
```

#### Contoh Format Respons JSON yang Diharapkan:
```json
{
  "status": "success",
  "data": [
    {
      "work_order_id": "WO-2026-00105",
      "batch_no": "BCH-SYN-9981",
      "product_name": "BENIH JAGUNG NK 212",
      "sku": "NK212-KG05",
      "material_code": "MAT-08912-A",
      "total_target": 500,
      "items": [
        {
          "no": 1,
          "sku": "NK212-KG05",
          "qr": "SYN2026000001",
          "material_code": "MAT-08912-A"
        },
        {
          "no": 2,
          "sku": "NK212-KG05",
          "qr": "SYN2026000002",
          "material_code": "MAT-08912-A"
        }
      ]
    }
  ]
}
```

---

## 3. OUTBOUND: OMEGA MX -> SISTEM UTAMA (KIRIM HASIL BATCH)

### Endpoint: `POST /production/batch-summary`
Dipanggil otomatis oleh Omega MX di latar belakang saat sebuah batch selesai diproses dan di-QC.

#### Headers:
```http
Content-Type: application/json
Authorization: Bearer <API_KEY_ANDA>
```

#### Contoh Payload JSON yang Dikirim Omega MX:
```json
{
  "source": "WO-2026-00105",
  "batch_start_time": "2026-10-27 08:30:00",
  "batch_end_time": "2026-10-27 09:15:22",
  "duration": "00:45:22",
  "total_load_data": 500,
  "total_printed": 500,
  "total_pass": 498,
  "total_fail": 2,
  "total_unused": 0,
  "operator": "operator",
  "system_version": "v2.0-API",
  "records": [
    {
      "no": 1,
      "sku": "NK212-KG05",
      "qr": "SYN2026000001",
      "material_code": "MAT-08912-A",
      "status": "PASS",
      "scanner1": "SYN2026000001",
      "scanner2": "SYN2026000001",
      "cycle": 1,
      "timestamp": "2026-10-27 08:30:15"
    },
    {
      "no": 2,
      "sku": "NK212-KG05",
      "qr": "SYN2026000002",
      "material_code": "MAT-08912-A",
      "status": "FAIL",
      "scanner1": "NOREAD",
      "scanner2": "SYN2026000002",
      "cycle": 1,
      "timestamp": "2026-10-27 08:30:20"
    }
  ]
}
```

---

## 4. LOCAL EMBEDDED API SERVER OMEGA MX (Port 5022)

Omega MX juga menyediakan endpoint lokal yang dapat diakses oleh Sistem Utama di jaringan pabrik:
- `GET http://<IP_PC_OMEGA>:5022/api/v1/status` : Mengambil status real-time mesin & batch berjalan.
- `GET http://<IP_PC_OMEGA>:5022/api/v1/history` : Mengambil riwayat produksi master.
- `POST http://<IP_PC_OMEGA>:5022/api/v1/work-order/push` : Menerima penugasan batch baru langsung dari Sistem Utama.
"""
