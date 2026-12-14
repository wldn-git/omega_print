# api_manager.py
"""
Modul Integrasi API Klien Benderang v2 (Petani NK) untuk Omega MX (ver9.0).
Mendukung komunikasi dua arah menggunakan header X-Client-Key & X-Client-Secret:
1. Inbound Daftar Batch (30 Hari Terakhir): POST /api/printer/qr-file
2. Inbound Kupon Belum Cetak per Batch:     POST /api/printer/coupon
3. Outbound Hasil Cetak & QC per Kupon:     POST /api/printer/result (PASS / FAILED / UNUSED)
"""

import json
import time
import datetime
import threading
import urllib.request
import urllib.error
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed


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

    # =====================================================================
    # PETANI NK - API KLIEN BENDERANG v2 (ver9.0)
    # =====================================================================
    def _get_petani_base_url(self, base_url=None) -> str:
        raw = base_url if base_url is not None else self.config.get("petani_base_url", "https://petani-nk.com")
        return str(raw or "").strip().rstrip("/")

    def _resolve_petani_credentials(self, client_key=None, client_secret=None, printer_key=None, printer_secret=None) -> tuple:
        raw_key = client_key if client_key is not None else printer_key
        if raw_key is None:
            raw_key = self.config.get("petani_client_key") or self.config.get("petani_printer_key", "")
        raw_sec = client_secret if client_secret is not None else printer_secret
        if raw_sec is None:
            raw_sec = self.config.get("petani_client_secret") or self.config.get("petani_printer_secret", "")
        return str(raw_key or "").strip(), str(raw_sec or "").strip()

    def _build_petani_headers(self, printer_key=None, printer_secret=None, client_key=None, client_secret=None) -> dict:
        key, secret = self._resolve_petani_credentials(
            client_key=client_key,
            client_secret=client_secret,
            printer_key=printer_key,
            printer_secret=printer_secret,
        )
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "OmegaMX-HMI/v9.0",
        }
        if key:
            headers["X-Client-Key"] = key
        if secret:
            headers["X-Client-Secret"] = secret
        return headers

    def _petani_post_json(self, full_url: str, payload: dict, printer_key=None, printer_secret=None, client_key=None, client_secret=None, timeout=10) -> dict:
        """
        Helper POST JSON ke API Klien Petani NK v2 yang selalu mem-parse JSON response
        baik pada HTTP 2xx maupun HTTPError 4xx/5xx agar code, message, errors, request_id terjaga.
        """
        headers = self._build_petani_headers(
            printer_key=printer_key,
            printer_secret=printer_secret,
            client_key=client_key,
            client_secret=client_secret,
        )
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

    def test_petani_connection(self, base_url=None, printer_key=None, printer_secret=None, client_key=None, client_secret=None, timeout=None):
        """
        Uji koneksi, otentikasi (X-Client-Key & X-Client-Secret), dan hak scope Cetak ke API Klien Petani NK v2.
        Memanggil POST /api/printer/qr-file dengan {} (daftar batch 30 hari terakhir):
        - HTTP 200 OK -> Koneksi, Auth, Status Klien, & Scope Cetak VALID!
        - HTTP 401 -> AUTH_REQUIRED / AUTH_INVALID.
        - HTTP 403 -> CLIENT_INACTIVE / SCOPE_DENIED.
        Return: (success: bool, message: str, latency_ms: float)
        """
        b_url = self._get_petani_base_url(base_url)
        if not b_url:
            return False, "Base URL API Petani App belum diisi.", 0.0
        key, secret = self._resolve_petani_credentials(
            client_key=client_key,
            client_secret=client_secret,
            printer_key=printer_key,
            printer_secret=printer_secret,
        )
        if not key or not secret:
            return False, "X-Client-Key dan X-Client-Secret wajib diisi.", 0.0

        t_out = float(timeout or self.config.get("petani_timeout", 8) or 8)
        res = self._petani_post_json(
            f"{b_url}/api/printer/qr-file",
            {},
            client_key=key,
            client_secret=secret,
            timeout=t_out,
        )
        latency = res["latency_ms"]
        if res["network_error"]:
            self.is_connected = False
            return False, f"Gagal menghubungi server Petani App ({res['network_error']}). Periksa URL/Internet.", latency

        status = res["http_status"]
        data = res["data"]
        code = str(data.get("code", "")).strip()
        msg = str(data.get("message", "")).strip()
        req_id = str(data.get("request_id", "")).strip()
        req_suffix = f" [req: {req_id}]" if req_id else ""

        if status == 200 and data.get("success") is True:
            self.is_connected = True
            tb = data.get("total_batch", len(data.get("items", []) or []))
            return True, f"Koneksi & Otentikasi API Klien Berhasil! ({tb} batch aktif 30 hari terakhir | HTTP 200, {latency} ms)", latency
        self.is_connected = False
        if status == 401:
            return False, f"Otentikasi Gagal (HTTP 401 {code or 'AUTH_INVALID'}): {msg or 'Periksa X-Client-Key & X-Client-Secret.'}{req_suffix}", latency
        if status == 403:
            if code.upper() == "SCOPE_DENIED":
                return False, f"Hak Akses Ditolak (HTTP 403 SCOPE_DENIED): {msg or 'Klien tidak memiliki hak Cetak.'}{req_suffix}", latency
            return False, f"Klien Nonaktif (HTTP 403 {code or 'CLIENT_INACTIVE'}): {msg or 'Akses klien dinonaktifkan admin.'}{req_suffix}", latency
        return False, f"Server merespons HTTP {status} ({code or 'ERROR'}): {msg or res['raw_text'][:120]}{req_suffix}", latency

    def fetch_petani_recent_batches(
        self,
        batch_code: str = "",
        base_url=None,
        printer_key=None,
        printer_secret=None,
        client_key=None,
        client_secret=None,
        timeout=None,
    ) -> dict:
        """
        Inbound Endpoint 3 (API Klien v2): POST {{base_url}}/api/printer/qr-file
        Mengambil daftar batch Benderang yang dibuat dalam 30 hari terakhir (body {} atau {"batch_code": ...}).
        """
        bcode = str(batch_code or "").strip()
        if len(bcode) > 64:
            return {
                "success": False, "http_status": 0, "code": "BATCH_TOO_LONG",
                "message": "Kode Batch maksimal 64 karakter.", "total_batch": 0,
                "items": [], "request_id": "", "latency_ms": 0.0,
            }

        b_url = self._get_petani_base_url(base_url)
        if not b_url:
            return {
                "success": False, "http_status": 0, "code": "NO_BASE_URL",
                "message": "Base URL API Petani App belum dikonfigurasi di Tab Koneksi.", "total_batch": 0,
                "items": [], "request_id": "", "latency_ms": 0.0,
            }
        key, secret = self._resolve_petani_credentials(
            client_key=client_key,
            client_secret=client_secret,
            printer_key=printer_key,
            printer_secret=printer_secret,
        )
        if not key or not secret:
            return {
                "success": False, "http_status": 0, "code": "NO_CREDENTIALS",
                "message": "X-Client-Key dan X-Client-Secret belum dikonfigurasi di Tab Koneksi.", "total_batch": 0,
                "items": [], "request_id": "", "latency_ms": 0.0,
            }

        payload = {"batch_code": bcode} if bcode else {}
        t_out = float(timeout or self.config.get("petani_timeout", 10) or 10)
        res = self._petani_post_json(
            f"{b_url}/api/printer/qr-file",
            payload,
            client_key=key,
            client_secret=secret,
            timeout=t_out,
        )
        if res["network_error"]:
            return {
                "success": False, "http_status": 0, "code": "NETWORK_ERROR",
                "message": f"Gagal menghubungi server Petani App: {res['network_error']}", "total_batch": 0,
                "items": [], "request_id": "", "latency_ms": res["latency_ms"],
            }

        status = res["http_status"]
        data = res["data"]
        code = str(data.get("code", "")).strip() or f"HTTP_{status}"
        msg = str(data.get("message", "")).strip()
        req_id = str(data.get("request_id", "")).strip()

        if status == 200 and data.get("success") is True:
            self.is_connected = True
            raw_items = data.get("items") or []
            norm_items = []
            for it in raw_items:
                if not isinstance(it, dict):
                    continue
                norm_items.append({
                    "batch_code": str(it.get("batch_code", "") or "").strip(),
                    "material_code": str(it.get("material_code", "") or "").strip(),
                    "tanggal_generate": str(it.get("tanggal_generate", "") or "").strip(),
                    "total_epg": int(it.get("total_epg", 0) or 0),
                    "file_url": str(it.get("file_url", "") or "").strip(),
                    "file_expires_at": str(it.get("file_expires_at", "") or "").strip(),
                })
            return {
                "success": True,
                "http_status": 200,
                "code": code,
                "message": msg or "OK",
                "total_batch": int(data.get("total_batch", len(norm_items)) or len(norm_items)),
                "items": norm_items,
                "request_id": req_id,
                "latency_ms": res["latency_ms"],
            }

        err_details = data.get("errors")
        if isinstance(err_details, dict) and err_details:
            flat_errs = []
            for k, v in err_details.items():
                flat_errs.append(f"{k}: {', '.join(str(x) for x in v)}" if isinstance(v, list) else f"{k}: {v}")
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
            "total_batch": 0,
            "items": [],
            "request_id": req_id,
            "latency_ms": res["latency_ms"],
        }

    def fetch_petani_batch_coupons(self, batch_code: str, base_url=None, printer_key=None, printer_secret=None, client_key=None, client_secret=None, timeout=None) -> dict:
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
        key, secret = self._resolve_petani_credentials(
            client_key=client_key,
            client_secret=client_secret,
            printer_key=printer_key,
            printer_secret=printer_secret,
        )
        if not key or not secret:
            return {"success": False, "http_status": 0, "code": "NO_CREDENTIALS", "message": "X-Client-Key dan X-Client-Secret belum dikonfigurasi di Tab Koneksi.", "request_id": "", "data": {}, "latency_ms": 0.0}

        t_out = float(timeout or self.config.get("petani_timeout", 10) or 10)
        res = self._petani_post_json(
            f"{b_url}/api/printer/coupon",
            {"batch_code": bcode},
            client_key=key,
            client_secret=secret,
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
            self.is_connected = True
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
        client_key=None,
        client_secret=None,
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
                client_key=client_key,
                client_secret=client_secret,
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
        client_key=None,
        client_secret=None,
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
        key, secret = self._resolve_petani_credentials(
            client_key=client_key,
            client_secret=client_secret,
            printer_key=printer_key,
            printer_secret=printer_secret,
        )
        if not b_url or not key or not secret:
            return {
                "total": total,
                "sent_ok": 0,
                "duplicate": 0,
                "failed_count": total,
                "failed_records": recs,
                "errors_sample": ["Konfigurasi API Klien Petani App (Base URL / X-Client-Key / X-Client-Secret) belum lengkap."],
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
