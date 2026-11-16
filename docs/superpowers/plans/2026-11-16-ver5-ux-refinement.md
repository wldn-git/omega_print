# ver5.0 UX Refinement Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

This plan refines the user experience and architecture of branch `ver5.0` based on operator feedback and user UX guidelines:
1. Re-ordering sidebar tabs so **Cetak QR (`main`)** is on top and **Upload File (`upload`)** is directly underneath.
2. Eliminating auto-import on Tab Cetak QR: requiring explicit manual PO/Batch selection and confirmation before initializing.
3. Streamlining table display to show only processed/judged items (TERAKHIR) in reverse chronological order, with the next active coupon in the "Sedang Diproses" card, avoiding 1,000+ blank row preloading.
4. Auto-removing completed batches from the backend master queue (`master_queue.csv`) upon completion while keeping historical retention.
5. Interactive "PRODUKSI SELESAI" modal dialog allowing report download or loading a new batch.
6. Cleaning/resetting the Print QR tab upon completion.
7. Strict prohibition of text-based icons / emojis across all UI elements.

---

## Proposed Changes

### 1. `main.py`
- Reorder `self.nav_items_order = ["main", "upload", "history", "conn", "logs", "master"]`.
- Update `populate_po_batch_selectors()` to NOT automatically load batch items on startup or tab switch.
- Add `self.btn_init_batch` ("Inisialisasi Batch" / "Initialize Batch") and confirmation dialog.
- Update `record_judgment()` to insert finished items at index 0 in `self.tree` (reverse chronological).
- Update `check_completion()` to delete completed batch from `master_queue.csv`, display the interactive "PRODUKSI SELESAI" dialog, and clean the print screen.
- Remove all text icons (replace "↻" with "Segarkan", remove emojis like 📥, 🔄, ✓).

### 2. `data_manager.py`
- Ensure `delete_completed_batch(po, batch)` or `clear_master_items(po, batch)` cleanly removes processed batch items.
- Ensure `export_batch_report_csv(po, batch, target_path)` is available for instant CSV report download.

### 3. `i18n.py`
- Add bilingual translations for:
  - `btn_init_batch`, `confirm_init_batch_title`, `confirm_init_batch_body`
  - `btn_download_report_csv`, `btn_load_new_batch`, `lbl_batch_ready_count`
  - Ensure no text-based icons or emojis in translation strings.

### 4. Tests
- Update `test_reprint_flow.py` and `test_ver4_features.py` to verify:
  - Tab order (`main` before `upload`).
  - No auto-import on PO/batch selection until initialized.
  - Reverse chronological insertion of judged items.
  - Deletion of finished batch from `master_queue.csv`.
  - No text-based icons in UI button labels.

---

## Tasks

- [x] **Task 1: Sidebar Reordering & Icon Cleanup**
  - Reorder `self.nav_items_order = ["main", "upload", "history", "conn", "logs", "master"]`.
  - Replace `"↻"` with text `tr("btn_refresh")` on all refresh buttons in `main.py`.
  - Verify no text-based icons exist in any UI strings.

- [x] **Task 2: Manual PO/Batch Selection & Inisialisasi Batch Flow**
  - Update `populate_po_batch_selectors()` so it leaves selection prompt and doesn't auto-import.
  - Implement `btn_init_batch` with confirmation modal dialog before loading batch into active memory.
  - Set active coupon card to display the first coupon waiting in queue.

- [x] **Task 3: Streamlined Production Table (TERAKHIR)**
  - Clear `self.tree` on initialization.
  - Update `record_judgment` to insert judged records at top (index 0) with Timestamp, Coupon, R1, R2, and Status.
  - Update active coupon card to show the next coupon in `waiting_queue`.

- [x] **Task 4: Completion Flow & Master Queue Deletion**
  - In `check_completion`, remove completed items from `master_queue.csv`.
  - Build interactive "PRODUKSI SELESAI" modal with `[ Unduh Laporan ]`, `[ Muat Batch Baru ]`, and `[ OK ]`.
  - Implement `reset_print_screen()` to clear table and reset cards to clean ready state.

- [x] **Task 5: Verification & Unit Tests**
  - Update and run unit test suite to 100% pass.
  - Commit all changes to branch `ver5.0`.
