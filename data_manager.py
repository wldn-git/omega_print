# data_manager.py
import os
import sys
import time
import datetime
import json
import pandas as pd

class DataManager:
    def __init__(self, base_dir=None, history_dir=None, log_dir=None, data_dir=None):
        if base_dir:
            self.base_dir = base_dir
        elif getattr(sys, 'frozen', False):
            self.base_dir = os.path.dirname(os.path.abspath(sys.executable))
        else:
            self.base_dir = os.path.dirname(os.path.abspath(__file__))
        self.history_dir = history_dir if history_dir else os.path.join(self.base_dir, "history")
        self.log_dir = log_dir if log_dir else os.path.join(self.base_dir, "logs")
        self.data_dir = data_dir if data_dir else os.path.join(self.base_dir, "data")
        self.checkpoint_dir = os.path.join(self.history_dir, "checkpoints")
        self.rejected_uploads_dir = os.path.join(self.data_dir, "rejected_uploads")
        self.config_file = os.path.join(self.data_dir, "config.json")
        self.ink_cache_file = os.path.join(self.data_dir, "ink_cache.json")

        os.makedirs(self.history_dir, exist_ok=True)
        os.makedirs(self.log_dir, exist_ok=True)
        os.makedirs(self.data_dir, exist_ok=True)
        os.makedirs(self.checkpoint_dir, exist_ok=True)
        os.makedirs(self.rejected_uploads_dir, exist_ok=True)
        
        self.history_log_file = os.path.join(self.history_dir, "history_summary_log.csv")
        self.coupon_index_file = os.path.join(self.history_dir, "printed_coupons_index.csv")
        self.master_queue_file = os.path.join(self.data_dir, "master_queue.csv")
        self.rejected_history_file = os.path.join(self.data_dir, "rejected_upload_history.csv")
        self.active_checkpoint_file = os.path.join(self.checkpoint_dir, "active_batch_checkpoint.json")
        self.active_session_file = os.path.join(self.checkpoint_dir, "active_batch_session.json")
        self.bulan_indo = {1:"Januari", 2:"Februari", 3:"Maret", 4:"April", 5:"Mei", 6:"Juni", 
                           7:"Juli", 8:"Agustus", 9:"September", 10:"Oktober", 11:"November", 12:"Desember"}
        self.ensure_coupon_index()
        self.ensure_master_queue()

    def load_last_ink_levels(self):
        """Memuat data level tinta terakhir yang tersimpan di disk"""
        if not hasattr(self, 'ink_cache_file'):
            self.ink_cache_file = os.path.join(self.data_dir, "ink_cache.json")
        if not os.path.exists(self.ink_cache_file):
            return [], None
        try:
            with open(self.ink_cache_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
                return data.get("levels", []), data.get("last_updated", None)
        except Exception as e:
            print(f"Error loading ink_cache.json: {e}")
            return [], None

    def save_last_ink_levels(self, levels, timestamp):
        """Menyimpan data level tinta terakhir ke disk secara aman & atomik"""
        if not hasattr(self, 'ink_cache_file'):
            self.ink_cache_file = os.path.join(self.data_dir, "ink_cache.json")
        try:
            temp_file = os.path.join(self.data_dir, f"temp_ink_{int(time.time()*1000)}.json")
            with open(temp_file, 'w', encoding='utf-8') as f:
                json.dump({"levels": levels, "last_updated": timestamp}, f, indent=4)
            os.replace(temp_file, self.ink_cache_file)
            return True
        except Exception as e:
            print(f"Error saving ink_cache.json: {e}")
            return False

    def load_config(self):
        """Memuat konfigurasi hardware & sistem dari data/config.json"""
        if not os.path.exists(self.config_file):
            return {}
        try:
            with open(self.config_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            print(f"Error loading config.json: {e}")
            return {}

    def save_config(self, config_dict):
        """Menyimpan konfigurasi hardware & sistem secara aman ke data/config.json"""
        try:
            temp_file = os.path.join(self.data_dir, f"temp_cfg_{int(time.time()*1000)}.json")
            with open(temp_file, 'w', encoding='utf-8') as f:
                json.dump(config_dict, f, indent=4)
            os.replace(temp_file, self.config_file)
            return True
        except Exception as e:
            print(f"Error saving config.json: {e}")
            return False

    def get_history_retention_days(self) -> int:
        """Mendapatkan batas masa simpan / overwrite riwayat kupon & log dari konfigurasi (default 30 hari)"""
        cfg = self.load_config()
        try:
            return max(1, int(cfg.get("history_retention_days", 30)))
        except (ValueError, TypeError):
            return 30

    def set_history_retention_days(self, days: int) -> bool:
        """Menyimpan batas masa simpan / overwrite riwayat kupon & log ke config.json"""
        try:
            days = max(1, int(days))
            cfg = self.load_config()
            cfg["history_retention_days"] = days
            return self.save_config(cfg)
        except Exception as e:
            print(f"Error setting retention days: {e}")
            return False

    def cleanup_old_logs(self, days: int = None):
        """Menghapus file txt log yang umurnya melebihi batas masa simpan (retention days)"""
        try:
            if days is None:
                days = self.get_history_retention_days()
            now_time = time.time()
            cutoff_seconds = days * 86400
            for filename in os.listdir(self.log_dir):
                filepath = os.path.join(self.log_dir, filename)
                if os.path.isfile(filepath):
                    if os.stat(filepath).st_mtime < (now_time - cutoff_seconds):
                        os.remove(filepath)
                        print(f"File log lama dihapus otomatis (> {days} hari): {filename}")
        except Exception as e: 
            print(f"Error cleanup logs: {e}")

    def _normalize_history_summary_df(self, df: pd.DataFrame) -> pd.DataFrame:
        """Normalisasi & migrasi kolom history_summary_log (Total_OK/Total_NG/Total_FAIL -> Total_PASS/Total_FAILED)"""
        standard_cols = [
            "Waktu_Mulai", "Waktu_Selesai", "Durasi", "Source", "PO", "Batch",
            "Total_Data", "Total_Print", "Total_PASS", "Total_FAILED", "Total_Unused", "Report_File"
        ]
        if df is None or df.empty:
            return pd.DataFrame(columns=standard_cols)

        df = df.copy()
        tot_p = pd.to_numeric(df.get("Total_Print", 0), errors="coerce").fillna(0)
        tot_d = pd.to_numeric(df.get("Total_Data", 0), errors="coerce").fillna(0)

        # Migrasi Total_NG / Total_FAIL -> Total_FAILED
        s_fail = pd.to_numeric(df["Total_FAILED"], errors="coerce") if "Total_FAILED" in df.columns else pd.Series([float("nan")] * len(df), index=df.index)
        if "Total_FAIL" in df.columns:
            s_fail = s_fail.fillna(pd.to_numeric(df["Total_FAIL"], errors="coerce"))
        if "Total_NG" in df.columns:
            s_fail = s_fail.fillna(pd.to_numeric(df["Total_NG"], errors="coerce"))
        df["Total_FAILED"] = s_fail.fillna(0).astype(int)

        # Migrasi Total_OK -> Total_PASS
        s_pass = pd.to_numeric(df["Total_PASS"], errors="coerce") if "Total_PASS" in df.columns else pd.Series([float("nan")] * len(df), index=df.index)
        if "Total_OK" in df.columns:
            s_ok = pd.to_numeric(df["Total_OK"], errors="coerce")
            s_pass = s_pass.fillna(s_ok)
        fallback_pass = (tot_p - df["Total_FAILED"]).apply(lambda v: max(0, int(v)))
        df["Total_PASS"] = s_pass.fillna(fallback_pass).astype(int)

        # Pastikan Total_Unused, PO, Batch tersedia
        if "Total_Unused" not in df.columns or df["Total_Unused"].isna().any():
            s_un = pd.to_numeric(df["Total_Unused"], errors="coerce") if "Total_Unused" in df.columns else pd.Series([float("nan")] * len(df), index=df.index)
            fallback_un = (tot_d - tot_p).apply(lambda v: max(0, int(v)))
            df["Total_Unused"] = s_un.fillna(fallback_un).astype(int)
        else:
            df["Total_Unused"] = pd.to_numeric(df["Total_Unused"], errors="coerce").fillna(0).astype(int)

        if "PO" not in df.columns:
            df["PO"] = "-"
        if "Batch" not in df.columns:
            df["Batch"] = "-"

        for legacy_col in ("Total_OK", "Total_NG", "Total_FAIL", "NG_Level"):
            if legacy_col in df.columns:
                df = df.drop(columns=[legacy_col])

        ordered_cols = [c for c in standard_cols if c in df.columns] + [c for c in df.columns if c not in standard_cols]
        return df[ordered_cols]

    def export_summary_csv(self, target_filepath: str, filter_val: str = None, start_date: str = None, end_date: str = None) -> bool:
        """Mengekspor data ringkasan riwayat produksi ke file CSV mentah"""
        try:
            if filter_val:
                df = self.get_filtered_history(filter_val, start_date, end_date)
            elif os.path.exists(self.history_log_file):
                df = pd.read_csv(self.history_log_file)
            else:
                df = pd.DataFrame()

            standard_cols = [
                "Waktu_Mulai", "Waktu_Selesai", "Durasi", "Source", "PO", "Batch",
                "Total_Data", "Total_Print", "Total_PASS", "Total_FAILED", "Total_Unused", "Report_File"
            ]

            if df.empty:
                pd.DataFrame(columns=standard_cols).to_csv(target_filepath, index=False, encoding='utf-8')
            else:
                df = self._normalize_history_summary_df(df)
                export_cols = [c for c in standard_cols if c in df.columns]
                df[export_cols].to_csv(target_filepath, index=False, encoding='utf-8')
            return True
        except Exception as e:
            print(f"Error exporting summary CSV: {e}")
            return False

    def export_raw_coupons_csv(self, target_filepath: str) -> bool:
        """Mengekspor data mentah seluruh index kupon kardus tercetak ke file CSV"""
        try:
            self.ensure_coupon_index()
            if os.path.exists(self.coupon_index_file):
                df = pd.read_csv(self.coupon_index_file, dtype=str, keep_default_na=False)
            else:
                df = pd.DataFrame(columns=['Coupon', 'Timestamp', 'Status', 'Source_File', 'Report_File'])
            df.to_csv(target_filepath, index=False, encoding='utf-8')
            return True
        except Exception as e:
            print(f"Error exporting raw coupons CSV: {e}")
            return False

    @staticmethod
    def sanitize_field(val: str) -> str:
        """Membersihkan karakter ilegal yang dapat merusak protokol printer (| : \\r \\n)"""
        if val is None:
            return ""
        s = str(val).strip()
        # Ganti pembatas protokol dengan strip/spasi aman agar tidak terjadi protocol injection
        s = s.replace('\r', ' ').replace('\n', ' ').replace('|', '-').replace(':', '-')
        return s.strip()

    @staticmethod
    def _normalize_batch_int(val):
        """
        Memvalidasi dan menormalisasi nilai Batch sebagai INTEGER.
        Mengembalikan tuple: (is_valid: bool, int_val: int|None, str_val: str)
        """
        if val is None:
            return False, None, ""
        s = str(val).strip()
        if not s or s.lower() == "nan" or s == "-":
            return False, None, ""
        # Tangani angka float dari Excel (misal '12344321.0')
        if s.endswith(".0"):
            s_cand = s[:-2]
            if s_cand.lstrip("+-").isdigit():
                s = s_cand
        try:
            if s.lstrip("+-").isdigit():
                iv = int(s)
                return True, iv, str(iv)
        except Exception:
            pass
        return False, None, s

    @staticmethod
    def _format_date_dmy(val) -> str:
        """Mempertahankan atau memformat tanggal ke DD-MM-YYYY (misal '26-11-2026'). Kosong -> ''."""
        if val is None:
            return ""
        s = str(val).strip()
        if not s or s.lower() == "nan" or s == "-":
            return ""
        # Jika pandas/Excel mengembalikan format ISO 'YYYY-MM-DD' atau 'YYYY-MM-DD 00:00:00'
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%d-%m-%Y %H:%M:%S", "%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d"):
            try:
                dt = datetime.datetime.strptime(s, fmt)
                return dt.strftime("%d-%m-%Y")
            except ValueError:
                continue
        return s

    @staticmethod
    def _format_packing_ts(val) -> str:
        """Memformat timestamp Tanggal Packing ke DD-MM-YYYY HH:MM:SS (misal '02-12-2026 06:35:12'). Kosong -> ''."""
        if val is None:
            return ""
        s = str(val).strip()
        if not s or s.lower() == "nan" or s == "-":
            return ""
        for fmt in ("%d-%m-%Y %H:%M:%S", "%Y-%m-%d %H:%M:%S", "%d/%m/%Y %H:%M:%S", "%Y/%m/%d %H:%M:%S", "%d-%m-%Y", "%Y-%m-%d"):
            try:
                dt = datetime.datetime.strptime(s, fmt)
                return dt.strftime("%d-%m-%Y %H:%M:%S")
            except ValueError:
                continue
        return s

    @staticmethod
    def _to_iso_ts(val) -> str:
        """Mengonversi timestamp DD-MM-YYYY HH:MM:SS atau ISO menjadi YYYY-MM-DD HH:MM:SS untuk index internal."""
        if val is None:
            return ""
        s = str(val).strip()
        if not s or s.lower() == "nan" or s == "-":
            return ""
        for fmt in ("%Y-%m-%d %H:%M:%S", "%d-%m-%Y %H:%M:%S", "%d/%m/%Y %H:%M:%S", "%Y-%m-%d", "%d-%m-%Y"):
            try:
                dt = datetime.datetime.strptime(s, fmt)
                return dt.strftime("%Y-%m-%d %H:%M:%S")
            except ValueError:
                continue
        return s

    def load_source_file(self, file_path):
        """Membaca file Excel/CSV dengan tipe data string (mempertahankan leading zero seperti '00123')"""
        filename = os.path.basename(file_path)
        ext = os.path.splitext(file_path)[1].lower()
        if ext in ('.xlsx', '.xls'):
            df = pd.read_excel(file_path, dtype=str, keep_default_na=False)
        else:
            df = pd.read_csv(file_path, dtype=str, keep_default_na=False)
        
        # Bersihkan spasi tepi tanpa mengubah teks atau angka
        for col in df.columns:
            df[col] = df[col].astype(str).str.strip()

        return df, filename

    MASTER_QUEUE_COLUMNS = [
        "ID", "Upload_Time", "Source_File", "SKU", "Coupon", "Material", "PO", "Batch",
        "Tanggal_Packing", "Remark", "Tanggal_Generate",
        "Status", "Reader1", "Reader2", "Judged_Time"
    ]

    def ensure_master_queue(self):
        """Membangun database CSV antrean master (master_queue.csv) jika belum ada"""
        if not os.path.exists(self.master_queue_file):
            df = pd.DataFrame(columns=self.MASTER_QUEUE_COLUMNS)
            df.to_csv(self.master_queue_file, index=False)

    def _read_master_queue_df(self) -> pd.DataFrame:
        """Membaca master_queue.csv dengan migrasi kolom otomatis agar kompatibel dengan skema lama"""
        self.ensure_master_queue()
        if not os.path.exists(self.master_queue_file) or os.stat(self.master_queue_file).st_size == 0:
            return pd.DataFrame(columns=self.MASTER_QUEUE_COLUMNS)
        df = pd.read_csv(self.master_queue_file, dtype=str, keep_default_na=False)
        for col in self.MASTER_QUEUE_COLUMNS:
            if col not in df.columns:
                df[col] = ""
        return df[self.MASTER_QUEUE_COLUMNS]

    def generate_excel_template(self, target_filepath: str) -> bool:
        """Membuat file Excel template kosong dengan 8 kolom standar terbaru"""
        try:
            columns = [
                "ProductSKU", "CouponCode", "MaterialCode", "PO",
                "Batch", "Tanggal Packing", "Remark", "Tanggal Generate"
            ]
            today_dmy = datetime.datetime.now().strftime("%d-%m-%Y")
            sample_data = [
                {
                    "ProductSKU": "NK6172",
                    "CouponCode": "L6DJMTH7CX",
                    "MaterialCode": "NK6172-E084A-10256",
                    "PO": "",
                    "Batch": 21272301,
                    "Tanggal Packing": "",
                    "Remark": "",
                    "Tanggal Generate": today_dmy
                },
                {
                    "ProductSKU": "NK6172",
                    "CouponCode": "L6J3YL1ZCZ",
                    "MaterialCode": "NK6172-E084A-10257",
                    "PO": "",
                    "Batch": 21272301,
                    "Tanggal Packing": "",
                    "Remark": "",
                    "Tanggal Generate": today_dmy
                }
            ]
            df = pd.DataFrame(sample_data, columns=columns)
            df.to_excel(target_filepath, index=False, engine='openpyxl')
            return True
        except Exception as e:
            print(f"Error generating template: {e}")
            return False

    def upload_and_clean_files(self, file_paths: list, retention_days: int = None) -> dict:
        """
        Membaca banyak file Excel/CSV, melakukan normalisasi kolom, validasi, dan cleaning:
        - Deteksi kolom SKU, CouponCode, MaterialCode, PO, Batch
        - Validasi kolom kosong
        - Deduplikasi dalam berkas (intra-file & antar file upload)
        - Deduplikasi terhadap antrean master (cross-file / master queue)
        - Deduplikasi terhadap riwayat kupon yang sudah pernah dicetak (fleksibel sesuai batas hari retensi user di app)
        Menyimpan baris sah ke master_queue.csv dan mengembalikan ringkasan serta baris tidak sah.
        """
        self.ensure_master_queue()
        self.ensure_coupon_index()

        if isinstance(file_paths, str):
            file_paths = [file_paths]

        if retention_days is None:
            retention_days = self.get_history_retention_days()
        else:
            try:
                retention_days = max(1, int(retention_days))
            except (ValueError, TypeError):
                retention_days = self.get_history_retention_days()

        # Ambil kupon yang sudah ada di master queue
        existing_master_coupons = {}
        try:
            if os.path.exists(self.master_queue_file) and os.stat(self.master_queue_file).st_size > 0:
                mq_df = pd.read_csv(self.master_queue_file, dtype=str, keep_default_na=False)
                if not mq_df.empty and 'Coupon' in mq_df.columns:
                    for _, r in mq_df.iterrows():
                        c_str = str(r.get('Coupon', '')).strip()
                        if c_str and c_str != 'nan':
                            existing_master_coupons[c_str] = {
                                "batch": str(r.get('Batch', '-')).strip(),
                                "po": str(r.get('PO', '-')).strip(),
                                "file": str(r.get('Source_File', '-')).strip(),
                                "status": str(r.get('Status', '')).strip().upper(),
                            }
        except Exception as ex:
            print(f"Error reading existing master queue: {ex}")

        # Ambil kupon yang sudah pernah tercetak dari index riwayat produksi sesuai rentang retensi hari
        printed_coupons_info = self.get_coupons_in_last_days(days=retention_days)
        printed_coupons = set(printed_coupons_info.keys())

        seen_in_this_upload = {}  # coupon -> {"file": fname, "row": row_no}
        valid_records = []
        rejected_records = []
        total_loaded = 0
        now_ts = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')

        # Hitung id awal master queue
        next_id = 1
        try:
            if os.path.exists(self.master_queue_file) and os.stat(self.master_queue_file).st_size > 0:
                mq_df = pd.read_csv(self.master_queue_file, dtype=str, keep_default_na=False)
                if not mq_df.empty and 'ID' in mq_df.columns:
                    valid_ids = [int(x) for x in mq_df['ID'] if str(x).strip().isdigit()]
                    if valid_ids:
                        next_id = max(valid_ids) + 1
        except Exception:
            pass

        for fp in file_paths:
            if not os.path.exists(fp):
                continue
            fname = os.path.basename(fp)
            try:
                df, _ = self.load_source_file(fp)
            except Exception as e:
                rejected_records.append({
                    "Row": "-", "File": fname, "SKU": "-", "Coupon": "-", "Material": "-", "PO": "-", "Batch": "-",
                    "History_Status": "-",
                    "Reason": f"Gagal membaca file: {e}"
                })
                continue

            if df.empty:
                continue

            # Petakan nama kolom secara fleksibel & case-insensitive (8 kolom standar)
            col_map = {}
            for col in df.columns:
                c_clean = str(col).strip().lower().replace("_", "").replace(" ", "").replace("-", "")
                if c_clean in ("productsku", "productskl", "sku", "itemcode", "produk"):
                    col_map["sku"] = col
                elif c_clean in ("couponcode", "coupon", "barcode", "qr", "qrcode", "kupon", "kodekupon"):
                    col_map["coupon"] = col
                elif c_clean in ("materialcode", "material", "kodematerial"):
                    col_map["material"] = col
                elif c_clean in ("po", "ponumber", "nopurchaseorder", "nopo", "purchasenumber"):
                    col_map["po"] = col
                elif c_clean in ("batch", "batchnumber", "nobatch", "lot", "lotnumber"):
                    col_map["batch"] = col
                elif c_clean in ("tanggalpacking", "tglpacking", "packingdate", "packingtime", "packingtimestamp"):
                    col_map["tanggal_packing"] = col
                elif c_clean in ("remark", "remarks", "catatan", "keterangan", "note", "notes"):
                    col_map["remark"] = col
                elif c_clean in ("tanggalgenerate", "tglgenerate", "generatedate", "createddate", "tglbuat"):
                    col_map["tanggal_generate"] = col

            if "coupon" not in col_map:
                for r_idx in range(len(df)):
                    total_loaded += 1
                    rejected_records.append({
                        "Row": str(r_idx + 2),
                        "File": fname,
                        "SKU": "-",
                        "Coupon": "-",
                        "Material": "-",
                        "PO": "",
                        "Batch": "-",
                        "History_Status": "-",
                        "Reason": "Kolom kupon (CouponCode) tidak ditemukan dalam berkas"
                    })
                continue

            for r_idx, row in df.iterrows():
                total_loaded += 1
                row_no = str(r_idx + 2)
                
                sku_val = self.sanitize_field(row.get(col_map["sku"], "-")) if "sku" in col_map else "-"
                coupon_val = self.sanitize_field(row.get(col_map["coupon"], ""))
                mat_val = self.sanitize_field(row.get(col_map["material"], "-")) if "material" in col_map else "-"
                raw_po = self.sanitize_field(row.get(col_map["po"], "")) if "po" in col_map else ""
                po_val = "" if (not raw_po or raw_po == "-" or raw_po.lower() == "nan") else raw_po
                raw_batch = self.sanitize_field(row.get(col_map["batch"], "")) if "batch" in col_map else ""
                raw_tgl_pack = self.sanitize_field(row.get(col_map["tanggal_packing"], "")) if "tanggal_packing" in col_map else ""
                tgl_pack_val = "" if (not raw_tgl_pack or raw_tgl_pack == "-" or raw_tgl_pack.lower() == "nan") else self._format_packing_ts(raw_tgl_pack)
                raw_remark = self.sanitize_field(row.get(col_map["remark"], "")) if "remark" in col_map else ""
                remark_val = "" if (not raw_remark or raw_remark == "-" or raw_remark.lower() == "nan") else raw_remark
                raw_tgl_gen = row.get(col_map["tanggal_generate"], "") if "tanggal_generate" in col_map else ""
                tgl_gen_val = self._format_date_dmy(raw_tgl_gen)

                # 1. Validasi Kolom Wajib (CouponCode wajib, Batch wajib INTEGER; PO & Remark boleh kosong/null)
                if not coupon_val or coupon_val.lower() == 'nan':
                    rejected_records.append({
                        "Row": row_no, "File": fname, "SKU": sku_val, "Coupon": coupon_val,
                        "Material": mat_val, "PO": po_val, "Batch": raw_batch,
                        "History_Status": "-",
                        "Reason": "Kolom kupon kosong"
                    })
                    continue

                if not raw_batch or raw_batch == "-" or raw_batch.lower() == 'nan':
                    rejected_records.append({
                        "Row": row_no, "File": fname, "SKU": sku_val, "Coupon": coupon_val,
                        "Material": mat_val, "PO": po_val, "Batch": raw_batch,
                        "History_Status": "-",
                        "Reason": "Kolom Batch kosong"
                    })
                    continue

                is_batch_int, _batch_int, batch_val = self._normalize_batch_int(raw_batch)
                if not is_batch_int:
                    rejected_records.append({
                        "Row": row_no, "File": fname, "SKU": sku_val, "Coupon": coupon_val,
                        "Material": mat_val, "PO": po_val, "Batch": raw_batch,
                        "History_Status": "-",
                        "Reason": f"Kolom Batch harus bertipe INTEGER (nilai tidak valid: '{raw_batch}')"
                    })
                    continue

                # 2. Validasi Kupon Ganda di Dalam Berkas (Intra-file / multi-file upload)
                if coupon_val in seen_in_this_upload:
                    orig = seen_in_this_upload[coupon_val]
                    if isinstance(orig, dict):
                        if orig.get("file") == fname:
                            reason_msg = f"Kupon ganda di dalam berkas (duplikat baris #{orig.get('row', '-')})"
                        else:
                            reason_msg = f"Kupon ganda di dalam berkas (duplikat berkas '{orig.get('file', '-')}' baris #{orig.get('row', '-')})"
                    else:
                        reason_msg = "Kupon ganda di dalam berkas"

                    rejected_records.append({
                        "Row": row_no, "File": fname, "SKU": sku_val, "Coupon": coupon_val,
                        "Material": mat_val, "PO": po_val, "Batch": batch_val,
                        "History_Status": "-",
                        "Reason": reason_msg
                    })
                    continue

                # 3. Validasi Kupon Sudah Ada di Antrean Master
                if coupon_val in existing_master_coupons:
                    mq_info = existing_master_coupons.get(coupon_val, {})
                    mq_st = str(mq_info.get("status", "")).strip().upper() if isinstance(mq_info, dict) else ""
                    if mq_st == "OK":
                        mq_st = "PASS"
                    elif mq_st in ("NG", "FAIL"):
                        mq_st = "FAILED"
                    extra = []
                    if isinstance(mq_info, dict):
                        if mq_info.get("batch") and mq_info["batch"] != "-":
                            extra.append(f"batch '{mq_info['batch']}'")
                        if mq_info.get("file") and mq_info["file"] != "-":
                            extra.append(f"berkas '{mq_info['file']}'")
                    if extra:
                        reason_msg = f"Kupon sudah ada di antrean master ({', '.join(extra)})"
                    else:
                        reason_msg = "Kupon sudah ada di antrean master"

                    is_reusable_mq = (mq_st == "UNUSED")
                    if is_reusable_mq:
                        seen_in_this_upload[coupon_val] = {"file": fname, "row": row_no}

                    rejected_records.append({
                        "Row": row_no, "File": fname, "SKU": sku_val, "Coupon": coupon_val,
                        "Material": mat_val, "PO": po_val, "Batch": batch_val,
                        "Remark": remark_val, "Tanggal_Generate": tgl_gen_val,
                        "History_Status": mq_st if mq_st else "-",
                        "Reusable": is_reusable_mq,
                        "Reason": reason_msg
                    })
                    continue

                # 4. Validasi Kupon Sudah Pernah Dipakai (Riwayat Produksi dalam rentang retensi hari)
                if coupon_val in printed_coupons:
                    past_info = printed_coupons_info.get(coupon_val, {})
                    ts_val = past_info.get('timestamp', '') if isinstance(past_info, dict) else ''
                    ts_date = str(ts_val).strip()[:10] if ts_val else ''
                    past_status = str(past_info.get('status', '')).strip().upper() if isinstance(past_info, dict) else ''
                    if not past_status or past_status == 'NAN':
                        past_status = '-'
                    elif past_status == 'OK':
                        past_status = 'PASS'
                    elif past_status in ('NG', 'FAIL'):
                        past_status = 'FAILED'

                    status_str = f" [Status: {past_status}]" if past_status != '-' else ""
                    if ts_date:
                        reason_msg = f"Kupon duplikat riwayat produksi{status_str} (tgl {ts_date} - {retention_days} hari terakhir)"
                    else:
                        reason_msg = f"Kupon duplikat riwayat produksi{status_str} ({retention_days} hari terakhir)"

                    is_reusable_hist = (past_status == "UNUSED")
                    if is_reusable_hist:
                        seen_in_this_upload[coupon_val] = {"file": fname, "row": row_no}

                    rejected_records.append({
                        "Row": row_no, "File": fname, "SKU": sku_val, "Coupon": coupon_val,
                        "Material": mat_val, "PO": po_val, "Batch": batch_val,
                        "Remark": remark_val, "Tanggal_Generate": tgl_gen_val,
                        "History_Status": past_status,
                        "Reusable": is_reusable_hist,
                        "Reason": reason_msg
                    })
                    continue

                # Lolos seluruh kriteria validasi
                seen_in_this_upload[coupon_val] = {"file": fname, "row": row_no}
                existing_master_coupons[coupon_val] = {"file": fname, "batch": batch_val, "po": po_val, "status": "READY"}

                valid_records.append({
                    "ID": str(next_id),
                    "Upload_Time": now_ts,
                    "Source_File": fname,
                    "SKU": sku_val,
                    "Coupon": coupon_val,
                    "Material": mat_val,
                    "PO": po_val,
                    "Batch": batch_val,
                    "Tanggal_Packing": tgl_pack_val,
                    "Remark": remark_val,
                    "Tanggal_Generate": tgl_gen_val,
                    "Status": "READY",
                    "Reader1": "",
                    "Reader2": "",
                    "Judged_Time": ""
                })
                next_id += 1

        # Simpan valid records ke master_queue.csv (migrasi kolom otomatis jika file lama)
        if valid_records:
            df_valid = pd.DataFrame(valid_records, columns=self.MASTER_QUEUE_COLUMNS)
            if os.path.exists(self.master_queue_file) and os.stat(self.master_queue_file).st_size > 0:
                try:
                    df_existing_mq = self._read_master_queue_df()
                    df_combined = pd.concat([df_existing_mq, df_valid], ignore_index=True)
                    df_combined.to_csv(self.master_queue_file, index=False, encoding='utf-8')
                except Exception:
                    df_valid.to_csv(self.master_queue_file, mode='a', header=False, index=False, encoding='utf-8')
            else:
                df_valid.to_csv(self.master_queue_file, index=False, encoding='utf-8')

        return {
            "total_loaded": total_loaded,
            "valid_count": len(valid_records),
            "invalid_count": len(rejected_records),
            "rejected_rows": rejected_records,
            "valid_rows": valid_records,
            "files_processed": len(file_paths),
            "retention_days": retention_days,
        }

    def ingest_petani_api_batch(self, api_response: dict, retention_days: int = None) -> dict:
        """
        Memasukkan daftar kupon hasil tarikan POST /api/printer/coupon (API Petani App)
        ke master_queue.csv melalui pipeline validasi & deduplikasi standar.
        Mendukung batch_code alfanumerik (mis. 'NK212-2611-0001') maupun angka murni.
        """
        self.ensure_master_queue()
        self.ensure_coupon_index()

        if retention_days is None:
            retention_days = self.get_history_retention_days()

        batch_code = self.sanitize_field(api_response.get("batch_code", ""))
        sku_val = self.sanitize_field(api_response.get("sku", ""))
        mat_val = self.sanitize_field(api_response.get("material_code", ""))
        po_val = self.sanitize_field(api_response.get("po", ""))
        if po_val in ("-", "nan", "None"):
            po_val = ""
        tgl_gen_val = self._format_date_dmy(api_response.get("tanggal_generate", ""))
        items = api_response.get("items") or []
        source_name = f"API_PETANI:{batch_code}" if batch_code else "API_PETANI"

        printed_coupons_info = self.get_coupons_in_last_days(days=retention_days)
        printed_coupons = set(printed_coupons_info.keys())

        existing_master_coupons = {}
        mq_df = self._read_master_queue_df()
        next_id = 1
        if not mq_df.empty:
            for _, mr in mq_df.iterrows():
                c_ex = str(mr.get("Coupon", "")).strip()
                if c_ex:
                    existing_master_coupons[c_ex] = {
                        "file": str(mr.get("Source_File", "-")).strip(),
                        "batch": str(mr.get("Batch", "-")).strip(),
                        "po": str(mr.get("PO", "")).strip(),
                        "status": str(mr.get("Status", "READY")).strip()
                    }
            if 'ID' in mq_df.columns:
                valid_ids = [int(x) for x in mq_df['ID'] if str(x).strip().isdigit()]
                if valid_ids:
                    next_id = max(valid_ids) + 1

        now_ts = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        valid_records = []
        rejected_records = []
        seen_in_this_upload = {}
        total_loaded = len(items)

        for idx, it in enumerate(items, start=1):
            coupon_val = self.sanitize_field(it.get("coupon_code", "") if isinstance(it, dict) else str(it))
            if not coupon_val or not sku_val or not mat_val or not batch_code:
                missing = []
                if not sku_val: missing.append("sku")
                if not coupon_val: missing.append("coupon_code")
                if not mat_val: missing.append("material_code")
                if not batch_code: missing.append("batch_code")
                rejected_records.append({
                    "Row": idx, "File": source_name, "SKU": sku_val or "-", "Coupon": coupon_val or "-",
                    "Material": mat_val or "-", "PO": po_val, "Batch": batch_code or "-",
                    "Remark": "", "Tanggal_Generate": tgl_gen_val,
                    "History_Status": "-", "Reusable": False,
                    "Reason": f"Field API kosong: {', '.join(missing)}"
                })
                continue

            if coupon_val in seen_in_this_upload:
                prev = seen_in_this_upload[coupon_val]
                rejected_records.append({
                    "Row": idx, "File": source_name, "SKU": sku_val, "Coupon": coupon_val,
                    "Material": mat_val, "PO": po_val, "Batch": batch_code,
                    "Remark": "", "Tanggal_Generate": tgl_gen_val,
                    "History_Status": "-", "Reusable": False,
                    "Reason": f"Kupon duplikat pada respons API baris {prev['row']}"
                })
                continue

            if coupon_val in existing_master_coupons:
                mq_info = existing_master_coupons.get(coupon_val, {})
                mq_st = str(mq_info.get("status", "")).strip().upper() if isinstance(mq_info, dict) else ""
                if mq_st == "OK":
                    mq_st = "PASS"
                elif mq_st in ("NG", "FAIL"):
                    mq_st = "FAILED"
                is_reusable_mq = (mq_st == "UNUSED")
                if is_reusable_mq:
                    seen_in_this_upload[coupon_val] = {"file": source_name, "row": idx}
                rejected_records.append({
                    "Row": idx, "File": source_name, "SKU": sku_val, "Coupon": coupon_val,
                    "Material": mat_val, "PO": po_val, "Batch": batch_code,
                    "Remark": "", "Tanggal_Generate": tgl_gen_val,
                    "History_Status": mq_st if mq_st else "-",
                    "Reusable": is_reusable_mq,
                    "Reason": f"Kupon sudah ada di antrean master (batch '{mq_info.get('batch', '-')}', berkas '{mq_info.get('file', '-')}')"
                })
                continue

            if coupon_val in printed_coupons:
                past_info = printed_coupons_info.get(coupon_val, {})
                ts_val = past_info.get('timestamp', '') if isinstance(past_info, dict) else ''
                ts_date = str(ts_val).strip()[:10] if ts_val else ''
                past_status = str(past_info.get('status', '')).strip().upper() if isinstance(past_info, dict) else ''
                if not past_status or past_status == 'NAN':
                    past_status = '-'
                elif past_status == 'OK':
                    past_status = 'PASS'
                elif past_status in ('NG', 'FAIL'):
                    past_status = 'FAILED'
                status_str = f" [Status: {past_status}]" if past_status != '-' else ""
                if ts_date:
                    reason_msg = f"Kupon duplikat riwayat produksi{status_str} (tgl {ts_date} - {retention_days} hari terakhir)"
                else:
                    reason_msg = f"Kupon duplikat riwayat produksi{status_str} ({retention_days} hari terakhir)"
                is_reusable_hist = (past_status == "UNUSED")
                if is_reusable_hist:
                    seen_in_this_upload[coupon_val] = {"file": source_name, "row": idx}
                rejected_records.append({
                    "Row": idx, "File": source_name, "SKU": sku_val, "Coupon": coupon_val,
                    "Material": mat_val, "PO": po_val, "Batch": batch_code,
                    "Remark": "", "Tanggal_Generate": tgl_gen_val,
                    "History_Status": past_status,
                    "Reusable": is_reusable_hist,
                    "Reason": reason_msg
                })
                continue

            seen_in_this_upload[coupon_val] = {"file": source_name, "row": idx}
            existing_master_coupons[coupon_val] = {"file": source_name, "batch": batch_code, "po": po_val, "status": "READY"}
            valid_records.append({
                "ID": str(next_id),
                "Upload_Time": now_ts,
                "Source_File": source_name,
                "SKU": sku_val,
                "Coupon": coupon_val,
                "Material": mat_val,
                "PO": po_val,
                "Batch": batch_code,
                "Tanggal_Packing": "",
                "Remark": "",
                "Tanggal_Generate": tgl_gen_val,
                "Status": "READY",
                "Reader1": "",
                "Reader2": "",
                "Judged_Time": ""
            })
            next_id += 1

        if valid_records:
            df_valid = pd.DataFrame(valid_records, columns=self.MASTER_QUEUE_COLUMNS)
            if os.path.exists(self.master_queue_file) and os.stat(self.master_queue_file).st_size > 0:
                try:
                    df_existing_mq = self._read_master_queue_df()
                    df_combined = pd.concat([df_existing_mq, df_valid], ignore_index=True)
                    df_combined.to_csv(self.master_queue_file, index=False, encoding='utf-8')
                except Exception:
                    df_valid.to_csv(self.master_queue_file, mode='a', header=False, index=False, encoding='utf-8')
            else:
                df_valid.to_csv(self.master_queue_file, index=False, encoding='utf-8')

        return {
            "total_loaded": total_loaded,
            "valid_count": len(valid_records),
            "invalid_count": len(rejected_records),
            "rejected_rows": rejected_records,
            "valid_rows": valid_records,
            "files_processed": 1,
            "retention_days": retention_days,
            "source_type": "API_PETANI",
            "_source_files": [source_name],
            "petani_meta": {
                "batch_code": batch_code,
                "sku": sku_val,
                "material_code": mat_val,
                "tanggal_generate": tgl_gen_val,
                "total_alokasi": api_response.get("total_alokasi", total_loaded),
                "total_pass": api_response.get("total_pass", 0),
                "total_failed": api_response.get("total_failed", 0),
                "total_belum_cetak": api_response.get("total_belum_cetak", total_loaded),
                "request_id": api_response.get("request_id", ""),
            }
        }

    def reuse_unused_coupons(self, rows_to_reuse: list) -> dict:
        """
        Melepas kunci riwayat duplikasi khusus untuk kupon berstatus UNUSED
        (menghapus dari printed_coupons_index.csv tanpa mengubah arsip Excel laporan lama),
        dan langsung memasukkan kupon tersebut ke master_queue.csv sebagai READY.
        Kupon PASS/FAIL/REMOVED ditolak secara mutlak.
        """
        self.ensure_master_queue()
        self.ensure_coupon_index()

        if not rows_to_reuse:
            return {"reused_count": 0, "reused_coupons": [], "skipped_count": 0}

        # Filter ketat: hanya baris dengan History_Status == 'UNUSED' dan Reusable == True
        eligible_rows = []
        seen_coupons = set()
        skipped_count = 0

        for r in rows_to_reuse:
            if not isinstance(r, dict):
                skipped_count += 1
                continue
            h_st = str(r.get("History_Status", "")).strip().upper()
            is_reusable = bool(r.get("Reusable", h_st == "UNUSED"))
            coupon_val = self.sanitize_field(r.get("Coupon", ""))
            is_b_int, _b_int, batch_val = self._normalize_batch_int(r.get("Batch", ""))
            if not is_b_int:
                # Mendukung batch_code alfanumerik (mis. dari API Petani App: NK212-2611-0001)
                raw_b = self.sanitize_field(r.get("Batch", ""))
                if raw_b and raw_b not in ("-", "nan", "None") and len(raw_b) <= 64:
                    batch_val = raw_b
                else:
                    batch_val = ""

            if h_st != "UNUSED" or not is_reusable or not coupon_val or not batch_val or coupon_val in seen_coupons:
                skipped_count += 1
                continue

            seen_coupons.add(coupon_val)
            eligible_rows.append((r, coupon_val, batch_val))

        if not eligible_rows:
            return {"reused_count": 0, "reused_coupons": [], "skipped_count": skipped_count}

        # Cek master_queue.csv: tolak jika kupon sudah aktif (READY/PASS/FAIL/REMOVED), hapus jika UNUSED lama
        mq_df = self._read_master_queue_df()
        active_locked_coupons = set()
        if not mq_df.empty:
            for _, mr in mq_df.iterrows():
                c = str(mr.get("Coupon", "")).strip()
                st = str(mr.get("Status", "")).strip().upper()
                if c and st != "UNUSED":
                    active_locked_coupons.add(c)

        final_rows = []
        final_coupons = []
        for r, c_val, b_val in eligible_rows:
            if c_val in active_locked_coupons:
                skipped_count += 1
                continue
            final_rows.append((r, c_val, b_val))
            final_coupons.append(c_val)

        if not final_rows:
            return {"reused_count": 0, "reused_coupons": [], "skipped_count": skipped_count}

        coupons_set = set(final_coupons)

        # 1. Hapus kupon UNUSED terpilih dari printed_coupons_index.csv (arsip Excel lama tetap utuh untuk audit)
        try:
            if os.path.exists(self.coupon_index_file) and os.stat(self.coupon_index_file).st_size > 0:
                idx_df = pd.read_csv(self.coupon_index_file, dtype=str, keep_default_na=False)
                if not idx_df.empty and 'Coupon' in idx_df.columns:
                    # Hapus hanya entri yang berstatus UNUSED (atau cocok kupon yang terverifikasi UNUSED)
                    c_col = idx_df['Coupon'].astype(str).str.strip()
                    st_col = idx_df['Status'].astype(str).str.strip().str.upper() if 'Status' in idx_df.columns else pd.Series([""] * len(idx_df))
                    drop_mask = c_col.isin(coupons_set) & (st_col == "UNUSED")
                    idx_df = idx_df[~drop_mask]
                    idx_df.to_csv(self.coupon_index_file, index=False)
        except Exception as e_idx:
            print(f"Error removing reused UNUSED coupons from index: {e_idx}")

        # 2. Hapus baris UNUSED lama di master_queue.csv jika masih ada, lalu tambahkan sebagai READY
        if not mq_df.empty:
            mq_c = mq_df['Coupon'].astype(str).str.strip()
            mq_st = mq_df['Status'].astype(str).str.strip().str.upper()
            mq_df = mq_df[~(mq_c.isin(coupons_set) & (mq_st == "UNUSED"))].copy()

        next_id = 1
        if not mq_df.empty and 'ID' in mq_df.columns:
            valid_ids = [int(x) for x in mq_df['ID'] if str(x).strip().isdigit()]
            if valid_ids:
                next_id = max(valid_ids) + 1

        now_ts = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        new_mq_records = []
        for r, c_val, b_val in final_rows:
            po_s = self.sanitize_field(r.get("PO", ""))
            if po_s in ("-", "nan", "None"):
                po_s = ""
            rem_s = self.sanitize_field(r.get("Remark", ""))
            if rem_s in ("-", "nan", "None"):
                rem_s = ""
            tgen_s = self._format_date_dmy(r.get("Tanggal_Generate", r.get("Tanggal Generate", "")))
            new_mq_records.append({
                "ID": str(next_id),
                "Upload_Time": now_ts,
                "Source_File": str(r.get("File", r.get("Source_File", "REUSE")) or "REUSE"),
                "SKU": self.sanitize_field(r.get("SKU", "-")) or "-",
                "Coupon": c_val,
                "Material": self.sanitize_field(r.get("Material", "-")) or "-",
                "PO": po_s,
                "Batch": b_val,
                "Tanggal_Packing": "",
                "Remark": rem_s,
                "Tanggal_Generate": tgen_s,
                "Status": "READY",
                "Reader1": "",
                "Reader2": "",
                "Judged_Time": ""
            })
            next_id += 1

        df_new_mq = pd.DataFrame(new_mq_records, columns=self.MASTER_QUEUE_COLUMNS)
        df_combined = pd.concat([mq_df, df_new_mq], ignore_index=True) if not mq_df.empty else df_new_mq
        df_combined.to_csv(self.master_queue_file, index=False, encoding='utf-8')

        return {
            "reused_count": len(final_coupons),
            "reused_coupons": final_coupons,
            "skipped_count": skipped_count
        }

    def export_rejected_rows_csv(self, rejected_rows: list, target_filepath: str) -> bool:
        """Menyimpan daftar baris yang ditolak ke file CSV agar dapat diserahkan ke Admin"""
        try:
            if rejected_rows:
                df = pd.DataFrame(rejected_rows)
                for internal_col in ("Reusable",):
                    if internal_col in df.columns:
                        df = df.drop(columns=[internal_col])
            else:
                df = pd.DataFrame(columns=["Row", "File", "SKU", "Coupon", "Material", "PO", "Batch", "History_Status", "Reason"])
            df.to_csv(target_filepath, index=False, encoding='utf-8')
            return True
        except Exception as e:
            print(f"Error exporting rejected rows: {e}")
            return False

    REJECTED_HISTORY_COLUMNS = [
        "ID", "Timestamp", "User", "Source_Files",
        "Loaded", "Valid", "Invalid", "Reused", "CSV_File"
    ]

    def cleanup_old_rejected_uploads(self, days: int = None) -> int:
        """
        Membersihkan riwayat upload invalid & file CSV arsipnya yang umurnya
        melebihi data retention period (history_retention_days).
        """
        removed_count = 0
        try:
            if days is None:
                days = self.get_history_retention_days()
            days = max(1, int(days))
            os.makedirs(self.rejected_uploads_dir, exist_ok=True)
            now_dt = datetime.datetime.now()
            cutoff_dt = now_dt - datetime.timedelta(days=days)
            cutoff_epoch = time.time() - (days * 86400)

            retained_csv_names = set()
            if os.path.exists(self.rejected_history_file) and os.stat(self.rejected_history_file).st_size > 0:
                df = pd.read_csv(self.rejected_history_file, dtype=str, keep_default_na=False)
                for col in self.REJECTED_HISTORY_COLUMNS:
                    if col not in df.columns:
                        df[col] = ""
                df = df[self.REJECTED_HISTORY_COLUMNS]
                if not df.empty:
                    keep_indices = []
                    for idx, row in df.iterrows():
                        ts_val = str(row.get("Timestamp", "")).strip()
                        dt_val = pd.to_datetime(ts_val, errors='coerce')
                        csv_name = os.path.basename(str(row.get("CSV_File", "")).strip())
                        if pd.notna(dt_val) and dt_val.to_pydatetime() < cutoff_dt:
                            removed_count += 1
                            if csv_name:
                                csv_fp = os.path.join(self.rejected_uploads_dir, csv_name)
                                if os.path.isfile(csv_fp):
                                    try:
                                        os.remove(csv_fp)
                                    except Exception:
                                        pass
                        else:
                            keep_indices.append(idx)
                            if csv_name:
                                retained_csv_names.add(csv_name)

                    if removed_count > 0:
                        df_kept = df.loc[keep_indices].reset_index(drop=True)
                        df_kept.to_csv(self.rejected_history_file, index=False, encoding='utf-8')

            # Bersihkan file CSV orphan di folder rejected_uploads yang sudah melewati retensi
            for fname in os.listdir(self.rejected_uploads_dir):
                if fname in retained_csv_names:
                    continue
                fpath = os.path.join(self.rejected_uploads_dir, fname)
                if os.path.isfile(fpath):
                    try:
                        if os.stat(fpath).st_mtime < cutoff_epoch:
                            os.remove(fpath)
                    except Exception:
                        pass
        except Exception as e:
            print(f"Error cleaning up old rejected uploads: {e}")
        return removed_count

    def save_rejected_upload_history(self, summary: dict, username: str = "system", source_files: list = None, timestamp: str = None):
        """
        Menyimpan arsip otomatis setiap kali upload menghasilkan baris INVALID.
        Mengikuti retensi data retention period. Mengembalikan dict metadata arsip atau None jika tidak ada invalid.
        """
        if not isinstance(summary, dict):
            return None
        rejected_rows = summary.get("rejected_rows") or []
        if not rejected_rows:
            return None

        try:
            os.makedirs(self.rejected_uploads_dir, exist_ok=True)
            self.cleanup_old_rejected_uploads()

            if timestamp:
                ts_str = str(timestamp).strip()
                dt_parsed = pd.to_datetime(ts_str, errors='coerce')
                stamp = dt_parsed.strftime('%Y%m%d_%H%M%S') if pd.notna(dt_parsed) else datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
            else:
                now_dt = datetime.datetime.now()
                ts_str = now_dt.strftime('%Y-%m-%d %H:%M:%S')
                stamp = now_dt.strftime('%Y%m%d_%H%M%S')

            if source_files:
                file_names = []
                for p in source_files:
                    bn = os.path.basename(str(p).strip())
                    if bn and bn not in file_names:
                        file_names.append(bn)
            else:
                file_names = []
                for r in rejected_rows:
                    bn = os.path.basename(str(r.get("File", "")).strip())
                    if bn and bn != "-" and bn not in file_names:
                        file_names.append(bn)

            source_label = ", ".join(file_names) if file_names else "-"
            raw_slug = os.path.splitext(file_names[0])[0] if file_names else "upload"
            safe_slug = "".join(ch if (ch.isalnum() or ch in ("_", "-")) else "_" for ch in raw_slug).strip("_")[:40] or "upload"

            ms_part = f"{int(time.time() * 1000) % 1000:03d}"
            hist_id = f"REJ_{stamp}_{ms_part}"
            csv_filename = f"Rejected_{stamp}_{ms_part}_{safe_slug}.csv"
            csv_path = os.path.join(self.rejected_uploads_dir, csv_filename)
            suffix_n = 1
            while os.path.exists(csv_path):
                hist_id = f"REJ_{stamp}_{ms_part}_{suffix_n}"
                csv_filename = f"Rejected_{stamp}_{ms_part}_{suffix_n}_{safe_slug}.csv"
                csv_path = os.path.join(self.rejected_uploads_dir, csv_filename)
                suffix_n += 1

            if not self.export_rejected_rows_csv(rejected_rows, csv_path):
                return None

            entry = {
                "ID": hist_id,
                "Timestamp": ts_str,
                "User": str(username or "system").strip() or "system",
                "Source_Files": source_label,
                "Loaded": str(int(summary.get("total_loaded", len(rejected_rows)))),
                "Valid": str(int(summary.get("valid_count", 0))),
                "Invalid": str(len(rejected_rows)),
                "Reused": "0",
                "CSV_File": csv_filename,
            }

            df_new = pd.DataFrame([entry], columns=self.REJECTED_HISTORY_COLUMNS)
            if os.path.exists(self.rejected_history_file) and os.stat(self.rejected_history_file).st_size > 0:
                df_old = pd.read_csv(self.rejected_history_file, dtype=str, keep_default_na=False)
                for col in self.REJECTED_HISTORY_COLUMNS:
                    if col not in df_old.columns:
                        df_old[col] = ""
                df_all = pd.concat([df_old[self.REJECTED_HISTORY_COLUMNS], df_new], ignore_index=True)
            else:
                df_all = df_new
            df_all.to_csv(self.rejected_history_file, index=False, encoding='utf-8')

            result = dict(entry)
            result["CSV_Path"] = csv_path
            return result
        except Exception as e:
            print(f"Error saving rejected upload history: {e}")
            return None

    def update_rejected_upload_history_after_reuse(self, history_id: str, remaining_rejected_rows: list, valid_count: int, reused_delta: int) -> bool:
        """Memperbarui catatan arsip riwayat invalid saat sebagian/seluruh kupon UNUSED di-REUSE sebelum popup ditutup."""
        if not history_id or not os.path.exists(self.rejected_history_file):
            return False
        try:
            df = pd.read_csv(self.rejected_history_file, dtype=str, keep_default_na=False)
            if df.empty or "ID" not in df.columns:
                return False
            for col in self.REJECTED_HISTORY_COLUMNS:
                if col not in df.columns:
                    df[col] = ""
            mask = df["ID"].astype(str).str.strip() == str(history_id).strip()
            if not mask.any():
                return False

            idx = df.index[mask][0]
            try:
                prev_reused = int(str(df.at[idx, "Reused"]).strip() or "0")
            except Exception:
                prev_reused = 0

            df.at[idx, "Valid"] = str(int(valid_count))
            df.at[idx, "Invalid"] = str(len(remaining_rejected_rows or []))
            df.at[idx, "Reused"] = str(prev_reused + int(reused_delta))
            df[self.REJECTED_HISTORY_COLUMNS].to_csv(self.rejected_history_file, index=False, encoding='utf-8')

            csv_name = os.path.basename(str(df.at[idx, "CSV_File"]).strip())
            if csv_name:
                csv_path = os.path.join(self.rejected_uploads_dir, csv_name)
                self.export_rejected_rows_csv(remaining_rejected_rows or [], csv_path)
            return True
        except Exception as e:
            print(f"Error updating rejected upload history after reuse: {e}")
            return False

    def load_rejected_upload_rows(self, csv_filename_or_path: str) -> list:
        """Memuat daftar baris invalid dari file CSV arsip sesi upload (read-only)."""
        if not csv_filename_or_path:
            return []
        path_str = str(csv_filename_or_path).strip()
        if not os.path.isabs(path_str):
            path_str = os.path.join(self.rejected_uploads_dir, os.path.basename(path_str))
        if not os.path.isfile(path_str):
            return []
        try:
            if os.stat(path_str).st_size == 0:
                return []
            df = pd.read_csv(path_str, dtype=str, keep_default_na=False)
            if df.empty:
                return []
            return df.to_dict("records")
        except Exception as e:
            print(f"Error loading rejected upload rows from {path_str}: {e}")
            return []

    def get_rejected_upload_history(self, search_query: str = "", days: int = None) -> list:
        """
        Mengambil daftar riwayat sesi upload yang memiliki data invalid dalam periode retensi.
        Mendukung pencarian berdasarkan nama file, waktu, user, maupun kode kupon / alasan di dalam CSV arsip.
        """
        self.cleanup_old_rejected_uploads(days=days)
        if not os.path.exists(self.rejected_history_file) or os.stat(self.rejected_history_file).st_size == 0:
            return []
        try:
            df = pd.read_csv(self.rejected_history_file, dtype=str, keep_default_na=False)
            if df.empty:
                return []
            for col in self.REJECTED_HISTORY_COLUMNS:
                if col not in df.columns:
                    df[col] = ""
            df = df[self.REJECTED_HISTORY_COLUMNS]
            records = df.to_dict("records")
            records.reverse()  # Terbaru di paling atas

            q = str(search_query or "").strip().lower()
            result = []
            for rec in records:
                csv_name = os.path.basename(str(rec.get("CSV_File", "")).strip())
                csv_path = os.path.join(self.rejected_uploads_dir, csv_name) if csv_name else ""
                rec["CSV_Path"] = csv_path
                if not q:
                    result.append(rec)
                    continue

                header_haystack = " ".join([
                    str(rec.get("Timestamp", "")),
                    str(rec.get("User", "")),
                    str(rec.get("Source_Files", "")),
                    csv_name,
                ]).lower()
                if q in header_haystack:
                    result.append(rec)
                    continue

                # Cari di dalam isi CSV (Kode Kupon, Batch, PO, Alasan, File)
                rows = self.load_rejected_upload_rows(csv_path)
                matched_in_rows = any(
                    q in str(r.get("Coupon", "")).lower()
                    or q in str(r.get("File", "")).lower()
                    or q in str(r.get("Batch", "")).lower()
                    or q in str(r.get("PO", "")).lower()
                    or q in str(r.get("Reason", "")).lower()
                    for r in rows
                )
                if matched_in_rows:
                    result.append(rec)
            return result
        except Exception as e:
            print(f"Error reading rejected upload history: {e}")
            return []

    EXPORT_RECORD_COLUMNS = [
        "ProductSKU", "CouponCode", "MaterialCode", "PO", "Batch",
        "Tanggal Packing", "Remark", "Tanggal Generate",
        "Status", "Scanner 1", "Scanner 2"
    ]

    def _build_export_records_df(self, records: list, po: str = None, batch: str = None) -> pd.DataFrame:
        """
        Menyusun DataFrame laporan 11 kolom standar:
        ProductSKU, CouponCode, MaterialCode, PO, Batch (INTEGER jika numerik),
        Tanggal Packing (DD-MM-YYYY HH:MM:SS, kosong untuk UNUSED), Remark,
        Tanggal Generate (DD-MM-YYYY), Status, Scanner 1, Scanner 2.
        """
        if not records:
            return pd.DataFrame(columns=self.EXPORT_RECORD_COLUMNS)

        default_po = "" if (not po or str(po).strip() in ("-", "nan", "None")) else str(po).strip()
        default_batch = "" if (not batch or str(batch).strip() in ("-", "nan", "None")) else str(batch).strip()

        rows = []
        for r in records:
            st_val = str(r.get("Status", "")).strip()
            st_upper = st_val.upper()
            if st_upper in ("OK", "PASS"):
                st_val = "PASS"
                st_upper = "PASS"
            elif st_upper in ("NG", "FAIL", "FAILED"):
                st_val = "FAILED"
                st_upper = "FAILED"

            sku_val = str(r.get("ProductSKU", r.get("SKU", "")) or "").strip()
            qr_val = str(r.get("CouponCode", r.get("QR", r.get("Coupon", r.get("Coupon QR", "")))) or "").strip()
            mat_val = str(r.get("MaterialCode", r.get("Matl Code", r.get("Material", ""))) or "").strip()

            raw_po = r.get("PO", default_po)
            po_s = str(raw_po).strip() if raw_po is not None else ""
            if po_s in ("-", "nan", "None"):
                po_s = ""

            raw_batch = r.get("Batch", default_batch)
            is_b_int, b_int, b_str = self._normalize_batch_int(raw_batch)
            batch_cell = b_int if is_b_int else ("" if b_str in ("-", "nan", "None") else b_str)

            if st_upper == "UNUSED":
                tgl_packing = ""
            else:
                raw_tp = r.get("Tanggal Packing", r.get("Tanggal_Packing", r.get("Time Stamp", r.get("Timestamp", ""))))
                tgl_packing = self._format_packing_ts(raw_tp)

            raw_rem = r.get("Remark", "")
            rem_s = str(raw_rem).strip() if raw_rem is not None else ""
            if rem_s in ("-", "nan", "None"):
                rem_s = ""

            raw_tg = r.get("Tanggal Generate", r.get("Tanggal_Generate", ""))
            tgl_gen = self._format_date_dmy(raw_tg)

            rows.append({
                "ProductSKU": sku_val,
                "CouponCode": qr_val,
                "MaterialCode": mat_val,
                "PO": po_s,
                "Batch": batch_cell,
                "Tanggal Packing": tgl_packing,
                "Remark": rem_s,
                "Tanggal Generate": tgl_gen,
                "Status": st_val,
                "Scanner 1": str(r.get("Scanner 1", "") or ""),
                "Scanner 2": str(r.get("Scanner 2", "") or ""),
            })

        return pd.DataFrame(rows, columns=self.EXPORT_RECORD_COLUMNS)

    def export_batch_records_csv(self, records: list, target_filepath: str, po: str = None, batch: str = None) -> bool:
        """Mengekspor daftar kupon hasil produksi batch ke file CSV (format 11 kolom standar)"""
        try:
            df = self._build_export_records_df(records, po=po, batch=batch)
            df.to_csv(target_filepath, index=False, encoding='utf-8')
            return True
        except Exception as e:
            print(f"Error exporting batch records CSV: {e}")
            return False

    def get_master_queue(self, po: str = None, batch: str = None, status: str = None) -> pd.DataFrame:
        """Mengambil data antrean master berdasarkan filter PO, Batch, dan/atau Status"""
        try:
            df = self._read_master_queue_df()
            if df.empty:
                return df
            if po is not None:
                po_req = str(po).strip()
                if po_req.upper() in ("(TANPA PO)", "(NO PO)", "-"):
                    df = df[df['PO'].astype(str).str.strip().isin(["", "-"])]
                elif po_req.upper() not in ("SEMUA", "ALL", ""):
                    df = df[df['PO'].astype(str).str.strip() == po_req]
            if batch and str(batch).strip().upper() not in ("SEMUA", "ALL", ""):
                df = df[df['Batch'].astype(str).str.strip() == str(batch).strip()]
            if status and str(status).strip().upper() not in ("SEMUA", "ALL", ""):
                st_req = str(status).strip().upper()
                st_col = df['Status'].astype(str).str.strip().str.upper()
                if st_req in ("PASS", "OK"):
                    df = df[st_col.isin(["PASS", "OK"])]
                elif st_req in ("FAILED", "FAIL", "NG"):
                    df = df[st_col.isin(["FAILED", "FAIL", "NG", "REMOVED"])]
                else:
                    df = df[st_col == st_req]
            return df
        except Exception as e:
            print(f"Error reading master queue: {e}")
            return pd.DataFrame(columns=self.MASTER_QUEUE_COLUMNS)

    def get_available_pos(self, status: str = None) -> list:
        """Mendapatkan daftar nomor PO unik yang tersedia di master queue"""
        df = self.get_master_queue(status=status)
        if df.empty or 'PO' not in df.columns:
            return []
        pos = sorted(list(set(str(x).strip() for x in df['PO'] if str(x).strip() and str(x).strip() != "-")))
        return pos

    def get_available_batches(self, po: str = None, status: str = None) -> list:
        """Mendapatkan daftar nomor Batch unik yang tersedia untuk PO tertentu"""
        df = self.get_master_queue(po=po, status=status)
        if df.empty or 'Batch' not in df.columns:
            return []
        batches = sorted(list(set(str(x).strip() for x in df['Batch'] if str(x).strip() and str(x).strip() != "-")))
        return batches

    def get_pos_for_batch(self, batch: str, status: str = None) -> list:
        """Mendapatkan daftar nomor PO unik yang berelasi dengan nomor Batch tertentu"""
        if not batch:
            return []
        df = self.get_master_queue(batch=batch, status=status)
        if df.empty or 'PO' not in df.columns:
            return []
        pos = sorted(list(set(str(x).strip() for x in df['PO'] if str(x).strip() and str(x).strip() != "-")))
        return pos

    def export_history_batch_csv(self, report_relative_path: str, target_csv: str) -> bool:
        """Mengekspor data kupon produksi dari berkas Excel riwayat ke berkas CSV"""
        try:
            full_path = os.path.abspath(os.path.join(self.history_dir, str(report_relative_path)))
            if not os.path.exists(full_path):
                return False
            # Baca data produksi dari lembar kerja Excel (baris ke-8 ke bawah)
            try:
                df = pd.read_excel(full_path, sheet_name=0, skiprows=8)
            except Exception:
                df = pd.read_excel(full_path, sheet_name=0)
            if 'Cycle' in df.columns:
                df = df.drop(columns=['Cycle'])
            df.to_csv(target_csv, index=False, encoding='utf-8')
            return True
        except Exception as e:
            print(f"Error exporting history batch CSV: {e}")
            return False

    def get_batch_summary(self, po: str, batch: str) -> dict:
        """Mengambil ringkasan data untuk PO dan Batch tertentu"""
        df = self.get_master_queue(po=po, batch=batch)
        if df.empty:
            return {
                "total": 0, "ready": 0, "pass": 0, "failed": 0, "fail": 0, "ok": 0, "ng": 0, "unused": 0,
                "sku": "-", "material": "-"
            }
        statuses = df['Status'].astype(str).str.upper().tolist()
        sku = df['SKU'].iloc[0] if not df['SKU'].empty else "-"
        mat = df['Material'].iloc[0] if not df['Material'].empty else "-"
        pass_cnt = statuses.count("PASS") + statuses.count("OK")
        fail_cnt = statuses.count("FAILED") + statuses.count("FAIL") + statuses.count("NG") + statuses.count("REMOVED")
        return {
            "total": len(df),
            "ready": statuses.count("READY"),
            "pass": pass_cnt,
            "failed": fail_cnt,
            "fail": fail_cnt,
            "ok": pass_cnt,
            "ng": fail_cnt,
            "unused": statuses.count("UNUSED"),
            "sku": sku,
            "material": mat
        }

    def update_master_coupon_status(self, coupon: str, status: str, reader1: str = "", reader2: str = "", judged_time: str = None) -> bool:
        """Memperbarui status hasil print/inspeksi satu kupon di master_queue.csv"""
        self.ensure_master_queue()
        if not os.path.exists(self.master_queue_file):
            return False
        try:
            df = pd.read_csv(self.master_queue_file, dtype=str, keep_default_na=False)
            if df.empty or 'Coupon' not in df.columns:
                return False
            
            mask = df['Coupon'].astype(str).str.strip() == str(coupon).strip()
            if not mask.any():
                return False

            now_ts = judged_time if judged_time else datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            df.loc[mask, 'Status'] = str(status).strip().upper()
            if reader1:
                df.loc[mask, 'Reader1'] = str(reader1).strip()
            if reader2:
                df.loc[mask, 'Reader2'] = str(reader2).strip()
            df.loc[mask, 'Judged_Time'] = now_ts
            
            df.to_csv(self.master_queue_file, index=False, encoding='utf-8')
            return True
        except Exception as e:
            print(f"Error updating master coupon status: {e}")
            return False

    def mark_batch_unused(self, po: str, batch: str) -> int:
        """
        Menandai seluruh kupon berstatus 'READY' pada PO & Batch terpilih menjadi 'UNUSED'.
        Mendukung PO kosong/null (mencocokkan berdasarkan Batch + PO kosong).
        Dipanggil saat operator menekan tombol STOP untuk menutup batch.
        """
        self.ensure_master_queue()
        if not os.path.exists(self.master_queue_file):
            return 0
        try:
            df = self._read_master_queue_df()
            if df.empty or not batch:
                return 0

            po_s = str(po).strip() if po is not None else ""
            if po_s in ("", "-", "(Tanpa PO)", "(No PO)"):
                po_mask = df['PO'].astype(str).str.strip().isin(["", "-"])
            else:
                po_mask = df['PO'].astype(str).str.strip() == po_s

            mask = po_mask & \
                   (df['Batch'].astype(str).str.strip() == str(batch).strip()) & \
                   (df['Status'].astype(str).str.strip().str.upper() == 'READY')
            
            count_marked = int(mask.sum())
            if count_marked > 0:
                df.loc[mask, 'Status'] = 'UNUSED'
                df.to_csv(self.master_queue_file, index=False, encoding='utf-8')
            return count_marked
        except Exception as e:
            print(f"Error marking batch unused: {e}")
            return 0

    def clear_master_items(self, po: str = None, batch: str = None) -> int:
        """Menghapus baris dari antrean master data (berdasarkan PO/Batch atau keseluruhan, mendukung PO kosong/null)"""
        self.ensure_master_queue()
        if not os.path.exists(self.master_queue_file):
            return 0
        try:
            df = self._read_master_queue_df()
            if df.empty:
                return 0
            initial_count = len(df)
            po_raw = str(po).strip() if po is not None else ""
            batch_raw = str(batch).strip() if batch is not None else ""
            po_is_null_filter = po_raw in ("-", "(Tanpa PO)", "(No PO)")
            po_s = "" if (po_raw.upper() in ("SEMUA", "ALL", "") or po_is_null_filter) else po_raw
            batch_s = "" if batch_raw.upper() in ("SEMUA", "ALL", "") else batch_raw

            if po_s and batch_s:
                df = df[~((df['PO'].astype(str).str.strip() == po_s) & (df['Batch'].astype(str).str.strip() == batch_s))]
            elif po_s:
                df = df[df['PO'].astype(str).str.strip() != po_s]
            elif batch_s:
                if po_is_null_filter:
                    df = df[~(df['PO'].astype(str).str.strip().isin(["", "-"]) & (df['Batch'].astype(str).str.strip() == batch_s))]
                else:
                    df = df[df['Batch'].astype(str).str.strip() != batch_s]
            else:
                df = pd.DataFrame(columns=df.columns)
            deleted = initial_count - len(df)
            df.to_csv(self.master_queue_file, index=False, encoding='utf-8')
            return deleted
        except Exception as e:
            print(f"Error clearing master items: {e}")
            return 0

    def get_filtered_history(self, filter_val, start_date=None, end_date=None):
        """Membaca file master log dan mem-filter datanya"""
        if not os.path.exists(self.history_log_file):
            return pd.DataFrame()
            
        try:
            df = pd.read_csv(self.history_log_file)
            df = self._normalize_history_summary_df(df)

            df = df.sort_values(by="Waktu_Selesai", ascending=False) 
            
            if filter_val == "last_20":
                df = df.head(20)
            elif filter_val == "by_date" and start_date and end_date:
                df = df[(df['Waktu_Selesai'] >= start_date) & (df['Waktu_Selesai'] <= end_date)]
            
            return df
        except Exception as e:
            print(f"Gagal memuat tabel history: {e}")
            return pd.DataFrame()

    def _write_excel_report(self, target_path, df_summary, df_history, current_filename, print_cycle=1, po=None, batch=None):
        """Helper menulis lembar kerja report Excel: blok Summary di atas + tabel 11 kolom DATA PRODUKSI di bawah"""
        with pd.ExcelWriter(target_path, engine='openpyxl') as writer:
            po_clean = "" if (not po or str(po).strip() in ("-", "nan", "None")) else str(po).strip()
            batch_clean = "" if (not batch or str(batch).strip() in ("-", "nan", "None")) else str(batch).strip()
            if po_clean and batch_clean:
                title_batch = f"PO: {po_clean} | Batch: {batch_clean}"
            elif batch_clean:
                title_batch = f"Batch: {batch_clean}"
            else:
                title_batch = f"file name: {current_filename}"
            pd.DataFrame(columns=["history print"]).to_excel(writer, index=False, startrow=0, startcol=0)
            pd.DataFrame(columns=[title_batch]).to_excel(writer, index=False, startrow=1, startcol=0)
            pd.DataFrame(columns=["summary"]).to_excel(writer, index=False, startrow=3, startcol=3)
            df_summary.to_excel(writer, index=False, startrow=4, startcol=0)
            
            # Tulis data riwayat produksi (11 kolom standar)
            pd.DataFrame(columns=["DATA PRODUKSI"]).to_excel(writer, index=False, startrow=7, startcol=0)
            clean_df_history = df_history.copy()
            if 'Cycle' in clean_df_history.columns:
                clean_df_history = clean_df_history.drop(columns=['Cycle'])
            clean_df_history.to_excel(writer, index=False, startrow=8, startcol=0)

    def save_history_excel(self, current_filename, total_load_data, print_cycle=1, history_records=None, batch_start_time=None, po=None, batch=None, total_unused=0):
        """Bikin folder bulan & tahun, save Excel (dengan penanganan file lock), dan tambah ke master CSV log"""
        history_records = history_records or []
        if not history_records and total_unused == 0: return False, "Tidak ada data history."
        
        po_clean = "" if (not po or str(po).strip() in ("-", "nan", "None")) else str(po).strip()
        batch_clean = "" if (not batch or str(batch).strip() in ("-", "nan", "None")) else str(batch).strip()
        is_b_int, b_int, _ = self._normalize_batch_int(batch_clean)
        batch_summary_val = b_int if is_b_int else (batch_clean if batch_clean else "-")

        df_history = self._build_export_records_df(history_records, po=po_clean, batch=batch_clean)
        st_upper = df_history['Status'].astype(str).str.strip().str.upper() if 'Status' in df_history.columns else pd.Series(dtype=str)
        total_pass = int(st_upper.isin(['PASS', 'OK']).sum()) if 'Status' in df_history.columns else 0
        total_fail = int(st_upper.isin(['FAILED', 'FAIL', 'NG', 'REMOVED']).sum()) if 'Status' in df_history.columns else 0
        total_printed = int(st_upper.isin(['PASS', 'OK', 'FAILED', 'FAIL', 'NG', 'REMOVED']).sum()) if 'Status' in df_history.columns else len(df_history)

        summary_data = {
            "PO": [po_clean if po_clean else "-"],
            "Batch": [batch_summary_val],
            "Load Data": [total_load_data],
            "Total Print": [total_printed],
            "Total PASS": [total_pass],
            "Total FAILED": [total_fail],
            "Total Unused": [total_unused]
        }
        df_summary = pd.DataFrame(summary_data)
        
        now = datetime.datetime.now()
        year_str = now.strftime('%Y')
        month_str = f"{now.month:02d} - {self.bulan_indo.get(now.month, 'Unknown')}"
        
        target_folder = os.path.join(self.history_dir, year_str, month_str)
        os.makedirs(target_folder, exist_ok=True) 
        
        timestamp_now = now.strftime('%Y%m%d_%H%M%S')
        is_interrupted = bool(current_filename and "INTERRUPTED" in str(current_filename).upper())
        if po_clean and batch_clean:
            clean_base = f"PO_{po_clean}_Batch_{batch_clean}_INTERRUPTED" if is_interrupted else f"PO_{po_clean}_Batch_{batch_clean}"
        elif batch_clean:
            clean_base = f"Batch_{batch_clean}_INTERRUPTED" if is_interrupted else f"Batch_{batch_clean}"
        else:
            clean_base = os.path.splitext(current_filename)[0] if current_filename and str(current_filename).strip().lower() != 'nan' else "Batch"
        clean_source = current_filename if current_filename and str(current_filename).strip().lower() != 'nan' else f"{clean_base}.xlsx"
        report_filename = f"History_{clean_base}_{timestamp_now}.xlsx"
        save_path = os.path.join(target_folder, report_filename)
        relative_report_path = os.path.join(year_str, month_str, report_filename)
        
        notice_prefix = ""
        try:
            # 1. Tulis file Excel utama dengan proteksi File Lock (PermissionError)
            try:
                self._write_excel_report(save_path, df_summary, df_history, clean_source, print_cycle, po, batch)
            except PermissionError:
                # File sedang terbuka di Microsoft Excel oleh operator/user
                alt_filename = f"History_{clean_base}_{timestamp_now}_recovered_{int(time.time())}.xlsx"
                save_path = os.path.join(target_folder, alt_filename)
                relative_report_path = os.path.join(year_str, month_str, alt_filename)
                try:
                    self._write_excel_report(save_path, df_summary, df_history, clean_source, print_cycle, po, batch)
                    notice_prefix = "[FILE LOCK TERATASI] File utama sedang terbuka di Excel. Dialihkan ke: "
                except Exception as ex_alt:
                    # Emergency dump ke format CSV agar hasil produksi 100% terselamatkan
                    emergency_csv = os.path.join(target_folder, f"Emergency_{clean_base}_{timestamp_now}.csv")
                    df_history.to_csv(emergency_csv, index=False)
                    return False, f"File Excel terkunci dan gagal dialihkan ({ex_alt}). File Darurat CSV tersimpan di: {emergency_csv}"

            # 2. Tulis Data Ringkasan ke CSV (Master History Log)
            try:
                waktu_mulai_dt = datetime.datetime.strptime(batch_start_time, '%Y-%m-%d %H:%M:%S')
            except Exception:
                waktu_mulai_dt = now

            waktu_selesai_dt = datetime.datetime.now()
            waktu_selesai_str = waktu_selesai_dt.strftime('%Y-%m-%d %H:%M:%S')
            
            selisih_waktu = waktu_selesai_dt - waktu_mulai_dt
            jam, sisa = divmod(int(selisih_waktu.total_seconds()), 3600)
            menit, detik = divmod(sisa, 60)
            durasi_str = f"{jam:02d}:{menit:02d}:{detik:02d}"

            new_log = pd.DataFrame([{
                "Waktu_Mulai": batch_start_time if batch_start_time else waktu_selesai_str, 
                "Waktu_Selesai": waktu_selesai_str, 
                "Durasi": durasi_str, 
                "Source": clean_source, 
                "PO": po if po else "-",
                "Batch": batch if batch else "-",
                "Total_Data": total_load_data, 
                "Total_Print": total_printed, 
                "Total_PASS": total_pass,
                "Total_FAILED": total_fail,
                "Total_Unused": total_unused,
                "Report_File": relative_report_path
            }])
            
            if os.path.exists(self.history_log_file):
                try:
                    existing_df = pd.read_csv(self.history_log_file)
                    existing_df = self._normalize_history_summary_df(existing_df)
                    combined_df = pd.concat([existing_df, new_log], ignore_index=True)
                    combined_df.to_csv(self.history_log_file, index=False)
                except Exception:
                    new_log.to_csv(self.history_log_file, mode='a', header=False, index=False)
            else:
                new_log.to_csv(self.history_log_file, index=False)
                
            # 3. Rekam kupon yang tercetak ke index pencarian cepat 30 hari
            self.record_printed_coupons(history_records, clean_source, relative_report_path)

            return True, f"{notice_prefix}{save_path}"
        except Exception as e:
            return False, str(e)

    # ==========================================
    # SESSION JOURNALING & CRASH RECOVERY (ver6.0)
    # ==========================================

    def start_batch_session(self, po: str, batch: str, source_filename: str, total_target: int, raw_coupons: list = None, start_time: str = None, is_petani_api: bool = False, existing_judged_records: list = None) -> bool:
        """Membuat jurnal sesi produksi aktif di disk saat batch mulai berjalan / dilanjutkan dari checkpoint (ver8.2)"""
        try:
            start_ts = start_time if start_time else datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            session_data = {
                "session_id": f"PO_{po}_Batch_{batch}_{int(time.time())}",
                "is_active": True,
                "po": str(po).strip() if po else "-",
                "batch": str(batch).strip() if batch else "-",
                "source_filename": str(source_filename).strip() if source_filename else f"PO_{po}_Batch_{batch}",
                "is_petani_api": bool(is_petani_api),
                "total_target": int(total_target),
                "start_time": start_ts,
                "raw_coupons": raw_coupons or [],
                "judged_records": list(existing_judged_records) if existing_judged_records else [],
                "last_updated": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }
            self._save_session_atomic(session_data)
            return True
        except Exception as e:
            print(f"[SESSION ERROR] Gagal memulai sesi batch: {e}")
            return False

    def append_session_record(self, record: dict) -> bool:
        """Merekam 1 hasil judgement kardus (OK/NG) secara instan ke disk (ver6.0 Write-Ahead Journaling)"""
        try:
            session = self.get_active_batch_session()
            if not session:
                return False
            if "judged_records" not in session:
                session["judged_records"] = []
            session["judged_records"].append(record)
            session["last_updated"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            self._save_session_atomic(session)
            return True
        except Exception as e:
            print(f"[SESSION ERROR] Gagal append record sesi: {e}")
            return False

    def append_batch_session_coupons(self, new_raw_coupons: list, new_total_target: int) -> bool:
        """Memperbarui jurnal sesi aktif saat terjadi Live Batch Append (ver7.0) agar Crash Recovery akurat."""
        try:
            session = self.get_active_batch_session()
            if not session:
                return False
            if "raw_coupons" not in session or not isinstance(session["raw_coupons"], list):
                session["raw_coupons"] = []
            if new_raw_coupons:
                session["raw_coupons"].extend(new_raw_coupons)
            session["total_target"] = int(new_total_target)
            session["last_updated"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            self._save_session_atomic(session)
            return True
        except Exception as e:
            print(f"[SESSION ERROR] Gagal append kupon sesi live: {e}")
            return False

    def _save_session_atomic(self, session_data: dict):
        """Menulis file sesi secara aman dan cepat (atomic rename)"""
        temp_file = os.path.join(self.checkpoint_dir, f"temp_session_{os.getpid()}_{int(time.time()*1000)}.json")
        with open(temp_file, 'w', encoding='utf-8') as f:
            json.dump(session_data, f, ensure_ascii=False)
        os.replace(temp_file, self.active_session_file)

    def clear_batch_session(self) -> bool:
        """Menghapus jurnal sesi aktif setelah batch selesai tuntas atau di-STOP secara normal"""
        try:
            if hasattr(self, 'active_session_file') and os.path.exists(self.active_session_file):
                os.remove(self.active_session_file)
            return True
        except Exception as e:
            print(f"[SESSION ERROR] Gagal menghapus sesi aktif: {e}")
            return False

    def get_active_batch_session(self) -> dict:
        """Memeriksa apakah ada sesi batch yang sedang aktif di disk"""
        if not hasattr(self, 'active_session_file') or not os.path.exists(self.active_session_file):
            return None
        try:
            with open(self.active_session_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            if data and data.get("is_active", False):
                return data
            return None
        except Exception as e:
            print(f"[SESSION ERROR] Gagal membaca sesi aktif: {e}")
            return None

    def recover_interrupted_session(self, session_data: dict = None) -> dict:
        """
        Mengeksekusi penutupan otomatis (AUTO-STOP / Option A) untuk sesi yang terhenti akibat mati listrik / crash:
        - Mengumpulkan kardus yang sudah sempat OK dan NG
        - Menandai sisa kupon sebagai UNUSED
        - Menghasilkan file Excel resmi: Hasil_Produksi_PO_Batch_INTERRUPTED.xlsx
        - Memperbarui printed_coupons_index dan summary log
        - Menandai sisa kupon sebagai UNUSED di master_queue.csv
        - Menghapus jurnal sesi aktif
        """
        if session_data is None:
            session_data = self.get_active_batch_session()
        if not session_data:
            return {"success": False, "message": "Tidak ada sesi aktif untuk dipulihkan"}

        po = str(session_data.get("po", "-")).strip()
        batch = str(session_data.get("batch", "-")).strip()
        source_fn = str(session_data.get("source_filename", "")).strip()
        target_total = int(session_data.get("total_target", 0))
        start_time = session_data.get("start_time")
        judged_records = session_data.get("judged_records", [])
        raw_coupons = session_data.get("raw_coupons", [])

        total_judged = len(judged_records)
        total_pass = sum(1 for r in judged_records if str(r.get("Status", "")).upper() in ("PASS", "OK"))
        total_fail = sum(1 for r in judged_records if str(r.get("Status", "")).upper() in ("FAILED", "FAIL", "NG", "REMOVED"))
        total_unused = max(0, target_total - total_judged)

        records = list(judged_records)
        now_ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # Tambahkan kupon sisa sebagai UNUSED (Tanggal Packing dikosongkan sesuai spesifikasi)
        if total_unused > 0:
            if raw_coupons and len(raw_coupons) > total_judged:
                for idx, c_item in enumerate(raw_coupons[total_judged:]):
                    records.append({
                        "Cycle": 1,
                        "Time Stamp": "",
                        "No": total_judged + idx + 1,
                        "SKU": str(c_item.get("sku", c_item.get("SKU", c_item.get("ProductSKU", "-")))),
                        "QR": str(c_item.get("qr", c_item.get("coupon", c_item.get("Coupon", c_item.get("CouponCode", "-"))))),
                        "Matl Code": str(c_item.get("mat", c_item.get("Material", c_item.get("MaterialCode", "-")))),
                        "PO": str(c_item.get("po", c_item.get("PO", "" if po == "-" else po))),
                        "Batch": str(c_item.get("batch", c_item.get("Batch", batch))),
                        "Tanggal Packing": "",
                        "Remark": str(c_item.get("remark", c_item.get("Remark", ""))),
                        "Tanggal Generate": str(c_item.get("tanggal_generate", c_item.get("Tanggal_Generate", c_item.get("Tanggal Generate", "")))),
                        "Status": "UNUSED",
                        "Scanner 1": "-",
                        "Scanner 2": "-"
                    })
            else:
                for idx in range(total_unused):
                    records.append({
                        "Cycle": 1,
                        "Time Stamp": "",
                        "No": total_judged + idx + 1,
                        "SKU": "-",
                        "QR": f"UNUSED-{total_judged + idx + 1}",
                        "Matl Code": "-",
                        "PO": "" if po == "-" else po,
                        "Batch": batch,
                        "Tanggal Packing": "",
                        "Remark": "",
                        "Tanggal Generate": "",
                        "Status": "UNUSED",
                        "Scanner 1": "-",
                        "Scanner 2": "-"
                    })

        # Generate nama file laporan dengan keterangan INTERRUPTED
        clean_fn = source_fn if source_fn else (f"PO_{po}_Batch_{batch}" if (po and po != "-") else f"Batch_{batch}")
        if not clean_fn.endswith("_INTERRUPTED"):
            report_fn = f"{clean_fn}_INTERRUPTED"
        else:
            report_fn = clean_fn

        # Simpan file history Excel & perbarui index kupon
        success, msg_or_path = self.save_history_excel(
            current_filename=report_fn,
            total_load_data=target_total if target_total > 0 else len(records),
            print_cycle=1,
            history_records=records,
            batch_start_time=start_time,
            po=po,
            batch=batch,
            total_unused=total_unused
        )

        # Hapus batch yang sudah ditutup dari master_queue.csv agar konsisten dengan Force Stop / Selesai Normal (ver8.2 fix)
        if batch and batch != "-":
            try:
                po_clean_del = "" if po in ("-", "", "nan", "None") else po
                self.clear_master_items(po=(po_clean_del if po_clean_del else "-"), batch=batch)
                # Bersihkan juga PO tambahan dari Live Append bila ada pada raw_coupons
                extra_pos = set()
                for c_item in (raw_coupons or []):
                    c_po = str(c_item.get("po", c_item.get("PO", "")) or "").strip()
                    if c_po in ("-", "nan", "None"):
                        c_po = ""
                    if c_po != po_clean_del:
                        extra_pos.add(c_po)
                for e_po in extra_pos:
                    self.clear_master_items(po=(e_po if e_po else "-"), batch=batch)
            except Exception as e_del:
                print(f"[RECOVERY ERROR] Gagal clear_master_items di master_queue: {e_del}")

        # Hapus sesi aktif
        self.clear_batch_session()

        return {
            "success": success,
            "po": po,
            "batch": batch,
            "total_target": target_total,
            "total_pass": total_pass,
            "total_failed": total_fail,
            "total_fail": total_fail,
            "total_ok": total_pass,
            "total_ng": total_fail,
            "total_unused": total_unused,
            "is_petani_api": bool(session_data.get("is_petani_api", False) or str(source_fn).startswith("API_PETANI:")),
            "records": records,
            "report_path": msg_or_path,
            "records_count": len(records),
            "records": records
        }

    def save_batch_checkpoint(self, checkpoint_data):
        """Fitur checkpoint dinonaktifkan pada ver5.0 (digantikan Session Journaling ver6.0)"""
        return True

    def load_batch_checkpoint(self, current_filename=None):
        """Fitur checkpoint dinonaktifkan pada ver5.0 (digantikan Session Journaling ver6.0)"""
        return None

    def clear_batch_checkpoint(self):
        """Fitur checkpoint dinonaktifkan pada ver5.0 (digantikan Session Journaling ver6.0)"""
        return True

    def _parse_excel_for_coupons(self, filepath, source_name='', report_rel=''):
        """Membaca file report Excel (format 11 kolom baru maupun format lama) untuk mengekstrak kupon yang pernah tercetak"""
        coupons = []
        try:
            df = pd.read_excel(filepath, header=None, dtype=str, keep_default_na=False)
            for i, row in df.iterrows():
                row_vals = [str(v).strip() for v in row.values]
                is_new_hdr = ('ProductSKU' in row_vals and 'CouponCode' in row_vals)
                is_old_hdr = (len(row_vals) > 3 and row_vals[0] == 'Time Stamp' and row_vals[3] == 'QR')
                if is_new_hdr or is_old_hdr:
                    sub_df = df.iloc[i+1:].copy()
                    sub_df.columns = row_vals
                    fallback_ts = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                    for _, r in sub_df.iterrows():
                        qr = str(r.get('CouponCode', r.get('QR', ''))).strip()
                        raw_ts = str(r.get('Tanggal Packing', r.get('Time Stamp', ''))).strip()
                        ts_iso = self._to_iso_ts(raw_ts) if raw_ts else fallback_ts
                        st = str(r.get('Status', '')).strip()
                        if qr and qr != 'nan' and not qr.startswith('QR Selesai'):
                            coupons.append({
                                'Coupon': qr,
                                'Timestamp': ts_iso,
                                'Status': st,
                                'Source_File': source_name,
                                'Report_File': report_rel
                            })
                    break
        except Exception as e:
            print(f"Error parsing {filepath}: {e}")
        return coupons

    def ensure_coupon_index(self):
        """Membangun database index CSV kupon (printed_coupons_index.csv) jika belum ada"""
        if os.path.exists(self.coupon_index_file):
            return

        coupons = []
        if os.path.exists(self.history_log_file):
            try:
                sum_df = pd.read_csv(self.history_log_file, dtype=str, keep_default_na=False)
                for _, row in sum_df.iterrows():
                    p = os.path.join(self.history_dir, str(row.get('Report_File', '')))
                    if os.path.exists(p):
                        coupons.extend(self._parse_excel_for_coupons(
                            p, str(row.get('Source', '')), str(row.get('Report_File', ''))
                        ))
            except Exception as e:
                print(f"Error building coupon index: {e}")

        df_idx = pd.DataFrame(coupons, columns=['Coupon', 'Timestamp', 'Status', 'Source_File', 'Report_File'])
        df_idx.to_csv(self.coupon_index_file, index=False)

    def record_single_coupon(self, coupon, timestamp=None, status="Printed", source_file="", report_file=""):
        """Menambahkan satu kupon yang baru saja diterima printer ke database index CSV secara real-time"""
        coupon = str(coupon).strip()
        if not coupon or coupon == 'nan' or coupon.startswith('QR Selesai'):
            return

        ts = timestamp if timestamp else datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        new_row = pd.DataFrame([{
            'Coupon': coupon,
            'Timestamp': ts,
            'Status': status,
            'Source_File': source_file,
            'Report_File': report_file
        }])

        self.ensure_coupon_index()
        try:
            is_empty_or_new = not os.path.exists(self.coupon_index_file) or os.stat(self.coupon_index_file).st_size == 0
            new_row.to_csv(self.coupon_index_file, mode='a', header=is_empty_or_new, index=False)
        except Exception as e:
            print(f"Error recording single coupon: {e}")

    def remove_unprinted_coupons(self, coupon_list):
        """Menghapus kupon yang belum selesai dicetak/inspeksi dari database index CSV (misal saat batch di-STOP)"""
        if not coupon_list or not os.path.exists(self.coupon_index_file):
            return
        try:
            coupons_to_remove = set(str(c).strip() for c in coupon_list if str(c).strip())
            df = pd.read_csv(self.coupon_index_file, dtype=str, keep_default_na=False)
            if not df.empty and 'Coupon' in df.columns:
                df_filtered = df[~df['Coupon'].isin(coupons_to_remove)]
                df_filtered.to_csv(self.coupon_index_file, index=False)
        except Exception as e:
            print(f"Error removing unprinted coupons: {e}")

    def record_printed_coupons(self, history_records, current_filename, report_relative_path):
        """Menambahkan kupon yang diproses (OK, NG, maupun UNUSED) ke database index CSV pencegahan duplikasi"""
        if not history_records:
            return

        new_entries = []
        for r in history_records:
            qr = str(r.get('CouponCode', '') or r.get('QR', '') or r.get('Coupon', '') or r.get('Coupon QR', '')).strip()
            raw_ts = str(r.get('Tanggal Packing', '') or r.get('Time Stamp', '') or r.get('Timestamp', '')).strip()
            ts_iso = self._to_iso_ts(raw_ts) if raw_ts else datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            st = str(r.get('Status', '')).strip()
            if qr and qr != 'nan' and not qr.startswith('QR Selesai'):
                new_entries.append({
                    'Coupon': qr,
                    'Timestamp': ts_iso,
                    'Status': st,
                    'Source_File': current_filename,
                    'Report_File': report_relative_path
                })

        if not new_entries:
            return

        df_new = pd.DataFrame(new_entries, columns=['Coupon', 'Timestamp', 'Status', 'Source_File', 'Report_File'])
        self.ensure_coupon_index()
        try:
            if os.path.exists(self.coupon_index_file) and os.stat(self.coupon_index_file).st_size > 0:
                df_existing = pd.read_csv(self.coupon_index_file, dtype=str, keep_default_na=False)
                df_combined = pd.concat([df_existing, df_new], ignore_index=True)
                df_combined = df_combined.drop_duplicates(subset=['Coupon'], keep='last')
                df_combined.to_csv(self.coupon_index_file, index=False)
                return
        except Exception as e:
            print(f"Error updating coupon index: {e}")

        is_empty_or_new = not os.path.exists(self.coupon_index_file) or os.stat(self.coupon_index_file).st_size == 0
        df_new.to_csv(self.coupon_index_file, mode='a', header=is_empty_or_new, index=False)

    def get_coupons_in_last_days(self, days=30):
        """
        Mendapatkan semua kupon yang pernah tercetak dalam N hari terakhir.
        Mengembalikan dictionary: { coupon_code: { 'timestamp': ..., 'source': ..., 'report': ..., 'status': ... } }
        """
        self.ensure_coupon_index()
        if not os.path.exists(self.coupon_index_file):
            return {}

        try:
            df = pd.read_csv(self.coupon_index_file, dtype=str, keep_default_na=False)
            if df.empty or 'Timestamp' not in df.columns or 'Coupon' not in df.columns:
                return {}

            df['dt'] = pd.to_datetime(df['Timestamp'], errors='coerce')
            cutoff = datetime.datetime.now() - datetime.timedelta(days=days)
            recent_df = df[df['dt'] >= cutoff]

            result = {}
            for _, r in recent_df.iterrows():
                code = str(r['Coupon']).strip()
                if code and code != 'nan':
                    result[code] = {
                        'timestamp': str(r.get('Timestamp', '')),
                        'source': str(r.get('Source_File', '')),
                        'report': str(r.get('Report_File', '')),
                        'status': str(r.get('Status', ''))
                    }
            return result
        except Exception as e:
            print(f"Error reading coupon index: {e}")
            return {}
