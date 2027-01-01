# PlayCard v4.0.0

## What's new

### Memory & performance
- Replaced full-card 2x supersampling with corner-only 2x supersampling for large cards.
- Owned card background bitmaps directly per card instead of retaining every resized copy in the global cache, and capped the small-control LRU cache at 96 entries.
- Added state-signature caching for the recap preview, activity trend chart, and top-games charts so unchanged frames skip re-rendering.
- Tightened preview render scale and estimated recap overlay heights to avoid oversized RGBA allocations.
- Cached loaded sessions in memory for History search filtering and skipped full-table SQLite queries during idle tracking ticks.
- Cached measured Tk font instances instead of recreating them on style updates.

Measured on Windows with the same 60-session test database and resize stress script (`bench.py`):
- **After 12 resizes RSS:** `85.27 MB` → `65.72 MB` (`-19.55 MB`, `-22.9%`)
- **Peak RSS during resizes:** `122.36 MB` → `83.81 MB` (`-38.55 MB`, `-31.5%`)
- **12 resizes total time:** `8250.4 ms` → `5107.5 ms` (`-38.1%`)
- **15 repeated preview renders (unchanged state):** `2754.1 ms` → `0.3 ms`
- **Retained image cache:** `24.97 MB` (147 entries) → `1.29 MB` (96 entries)
- **Idle tick DB queries (5 ticks):** `5` → `0`

### New features
- **Pause / Resume tracking:** Added a Pause/Resume pill in the status bar with an amber paused indicator so you can pause recording cleanly without closing PlayCard.
- **Restorable JSON backup import:** Added **History > Import JSON** to restore exported PlayCard JSON backups while validating entries and skipping exact duplicates.

### Usability & keyboard navigation
- Clickable History column sorting (`Game`, `Started`, `Duration`, `Source`) with sort-direction arrows.
- Clearer bordered History search box with a one-click `×` clear button.
- Added an **Apply** pill alongside custom `From` / `To` dates on Recap.
- Added keyboard shortcuts: **Ctrl+1 / Ctrl+2** (Recap / History), **Ctrl+S** (save recap PNG), **Ctrl+F** (focus History search), **Ctrl+R / F5** (refresh), **Enter / Delete** (edit / delete selected History row), and **Enter / Esc** inside dialogs.
- Made custom pill buttons and toggle switches tab-focusable with keyboard activation and focus borders.

### Reliability & release readiness
- Safely validated and clamped saved `font_family`, `font_size`, `theme`, `chart_mode`, and color settings on startup.
- Added `OSError` handling with friendly error dialogs when saving PNGs or exporting CSV/JSON.
- Cancelled pending `after()` timers cleanly on exit.
- Guarded `CreateToolhelp32Snapshot` against `INVALID_HANDLE_VALUE` in `winapi.py`.
- Added `grab_set()` and duplicate-window protection to `Appearance`, plus `grab_set()` and `Path(exe).stem` in `Add running`.
- Excluded `playcard.exe` from the `Add running` list and added status confirmations for ignoring or adding games.
- Updated GitHub Actions release publishing so re-running a `v*` tag updates the existing release asset (`gh release upload --clobber`) instead of failing when the release already exists.
- Added unit tests for JSON backup import (round-trip, deduplication, invalid/partial files) and empty-section recap rendering.

## Notes
- Automatic sessions shorter than 30 seconds are still discarded, and PlayCard must remain open (and unpaused) to track games.
- The executable is unsigned and has not been independently rescanned on VirusTotal for v4.0.0; verify the exact file hash before distributing it.
