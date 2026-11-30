# Ver6.7 Robust and Practical Printer Connection Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

## Overview
Implement an industrial-grade, robust, and hassle-free TCP connection lifecycle for the Omega MX printer in branch `ver6.7`.
Eliminates ghost/zombie sockets and "Connection Refused" issues caused by single-client printer firmware limits, avoiding the need for manual printer power-cycling / reboots.

## User Constraints & Rules
- Branch: `ver6.7`.
- Language: Indonesian response.
- Clean look: No text emojis or icons in response or code.
- File links: Use `file:///` format.
- High test coverage and zero regression on existing hardware alarm & batch flows.

---

## File Structure & Responsibilities
- `printer_omega.py`:
  - Socket option `SO_LINGER` (1, 0) for hard TCP `RST` on disconnect/recovery.
  - Increased read timeout (from 2.5s to 4.0s).
  - 1.0s cooldown delay between socket teardown and reconnection.
  - Robust greeting banner (`SERVER CONNECTED`) drainage.
- `main.py`:
  - Watchdog loop relaxation: 8-10s interval when idle/standby.
  - Watchdog printer bypass during active batch printing (`is_printing = True`).
- `test_ver6_7_printer_connection.py`:
  - Unit tests verifying socket options, cooldown behavior, watchdog logic, and recovery.

---

## Task Decomposition

### Task 1: Update `printer_omega.py` with Hard RST (`SO_LINGER`), Extended Timeout, and Cooldown Delay
- [ ] Add `import struct` in `printer_omega.py`.
- [ ] In `_ensure_connected`, set `SO_LINGER` with `l_onoff=1, l_linger=0` (`struct.pack('ii', 1, 0)`).
- [ ] Increase default socket connect and read timeout to 4.0s.
- [ ] Ensure `disconnect()` sets `SO_LINGER` before `close()` so RST is emitted.
- [ ] In `send_and_read`, add `time.sleep(1.0)` cooldown before attempting auto-recovery reconnect.
- [ ] Drain greeting banner properly.

### Task 2: Update Watchdog in `main.py`
- [ ] In `_start_hardware_watchdog_thread`, separate printer check timing from scanner checks.
- [ ] Set printer standby check interval to 10 seconds (or 8-10s counter).
- [ ] Ensure printer `check_status` is skipped while `is_printing = True`.
- [ ] Preserve 2x debounce filter and auto-dismiss behavior.

### Task 3: Create Comprehensive Unit Tests
- [ ] Create `test_ver6_7_printer_connection.py`.
- [ ] Test `SO_LINGER` configuration and socket options.
- [ ] Test `disconnect` teardown.
- [ ] Test `send_and_read` cooldown recovery.
- [ ] Test watchdog loop behavior.
- [ ] Run all unit tests.

### Task 4: Regression Testing & Git Commit
- [ ] Run `test_hardware_alarm_popup.py`.
- [ ] Run `test_ver6_6_admin_authorization.py`.
- [ ] Commit all changes to branch `ver6.7`.
