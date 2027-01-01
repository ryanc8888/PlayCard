PlayCard tracks your PC gaming sessions and turns them into shareable recaps. It runs locally on Windows, with no account, cloud sync, or Discord integration.

<p align="center">
  <img width="309" height="483" alt="playcard-recap" src="https://github.com/user-attachments/assets/409f9063-a3dc-4c0f-b82f-ffeaa8cf7f9c" />
</p>

## Goals

| Version | Memory Usage | New Features | # of Modified Lines |
| :--- | :--- | :--- | :--- |
| **Version 0.1** | 42 mb (default size, no f11) | - | - |
| **Version 0.2** | ~37 mb | - | - |
| **Version 1.0** | 29.8 mb | - | - |
| **Version 2.0** | 22.7 mb | Added native game support for Roblox, Font, Font Size, new graph, new 'modern' look. Fixed overlapping text and color issues | - |
| **Version 3.0 alpha** | 90.2 mb | More Modern UI Overhaul (Very buggy) | +417 / -64 |
| **Version 3.5** | ~72 mb | • **Overhauled the entire application**<br>• Redesigned the app UI with an Aura Glass style.<br>• Reworked Recap and History layouts.<br>• Improved resizing and small-window behavior.<br>• Restyled recap image exports. | +1,674 / -357 |
| **Version 4.0** | ~47 mb | • Pause/resume tracking<br>• Import JSON backups with validation and duplicate skipping<br>• Sortable History columns and clearer search<br>• Keyboard shortcuts and keyboard navigation<br>• Apply custom recap date ranges<br>• Faster previews, resizing, and lower image-cache memory<br>• Improved settings validation and error handling<br>• GitHub release workflow handles existing releases | +573 / -114 |
| **Version 4.5** | 38.2 mb | • App styles now switch instantly without Apply<br>• Smoother resizing with less flicker and layout jumping<br>• Verified all 7 styles and normal, maximized, and small layouts | +255 / -106 |


Suggestions or any reports of issues are welcome!

## Screenshots

<p align="center">
  <img width="700" alt="Swiss / Editorial switched live without Apply" src="docs/v45_style_swiss.png" />
  <br><em>Swiss / Editorial switched live without Apply</em>
</p>

<p align="center">
  <img width="700" alt="Neumorphism switched live without Apply" src="docs/v45_style_neumorphism.png" />
  <br><em>Neumorphism switched live without Apply</em>
</p>

<p align="center">
  <img width="700" alt="Clay switched live on History without Apply" src="docs/v45_style_clay.png" />
  <br><em>Clay switched live on History without Apply</em>
</p>

<p align="center">
  <img width="700" alt="Resized normal after rapid sweep" src="docs/v45_resize_normal.png" />
  <br><em>Resized normal after rapid sweep</em>
</p>

<p align="center">
  <img width="900" alt="Maximized Recap" src="docs/v45_resize_max.png" />
  <br><em>Maximized Recap</em>
</p>

<p align="center">
  <img width="600" alt="Smaller Recap" src="docs/v45_resize_small.png" />
  <br><em>Smaller Recap (796 × 560)</em>
</p>

## Download and run

Download `PlayCard.exe` from the repository’s **Releases** page and double-click it. You don’t need Python to run the `.exe`.

Windows may show a SmartScreen warning because the app is unsigned. Only run it if you trust the source.

## PlayCard 4.5.0

- **Instant style switching:** Changing App style now immediately updates the full app and Appearance dialog, without stale corners or mismatched panels.
- **Smoother resizing:** Coalesced redraws and persistent canvas images reduce flicker; Recap layout no longer jumps around the tall-window threshold.
- **Verified fixes:** All 7 styles were switched live, and Recap/History were checked during rapid resize sweeps and at normal, maximized, and smaller sizes.
- Retains the v4.0.0 memory optimizations, Pause/Resume tracking, JSON backup import, sortable History, and keyboard shortcuts.


## PlayCard 4.0.0

- **Lower memory & faster resizing:** Switched card backgrounds to corner-only 2x supersampling owned per card instead of caching resized full-window bitmaps, capped the small-control image cache, skipped redundant preview/chart redraws when nothing changed, and stopped polling the full session table during idle ticks.
- **Pause / Resume tracking:** Pause recording directly from the bottom status bar without closing PlayCard, cleanly closing any active session.
- **Restorable JSON import:** Import PlayCard JSON backups from **History > Import JSON** with duplicate skipping and validation.
- **History & keyboard polish:** Clickable column sorting (`Game`, `Started`, `Duration`, `Source`), search box border with one-click clear (`×`), `Apply` button for custom dates, in-memory search filtering, focusable pill buttons and toggles, and shortcuts (**Ctrl+1 / Ctrl+2** tabs, **Ctrl+S** save PNG, **Ctrl+F** search, **Ctrl+R / F5** refresh, **Enter / Delete** on the History table, **Esc / Enter** in dialogs).
- **Reliability fixes:** Safer validation/clamping of saved settings, `OSError` handling on export/save, proper cancellation of scheduled callbacks on exit, `INVALID_HANDLE_VALUE` guard on process snapshots, modal `grab_set()` and duplicate-window guard for `Appearance`, and safe tag-release updates in GitHub Actions.
- Retains the v3.5 glass-inspired redesign, pill navigation, recap KPIs, trend chart, History bar breakdown, and local SQLite database.

## PlayCard 3.5.0

- A redesigned glass-inspired interface with pill navigation, custom controls, and a larger live recap preview.
- Recap KPI cards, an activity trend chart, period shortcuts, and a clearer options panel.
- A redesigned History view with search, session actions, top-game bars, and CSV/JSON export.
- Multiple app appearance styles, plus adjustable font and text size. Use **Ctrl - / Ctrl +** to resize text.
- Existing session tracking and the local database are retained.

## PlayCard 2.0

- Refreshed, resizable interface with font, text-size, and color controls.
- Press **Ctrl + +** or **Ctrl + -** to change text size.
- Compare playtime over a selected period with stacked bars or overlaid lines.
- Create PNG recaps with a selectable font, size, color theme, and stats.
- Existing session history remains in the same local database when upgrading from v1.
- Added automatic detection for the Roblox desktop player.
- The recap preview is rendered at a smaller size so the app doesn't keep a full-resolution poster
  in memory while you browse. Total RAM use still depends on Windows and needs measurement on the
  target PC.


## Build the `.exe`

To build PlayCard yourself, use a Windows PC with Python 3.10 or newer installed. Keep the Tcl/Tk option enabled during Python setup.

1. Double-click `build.bat`. An internet connection is needed the first time.
2. The script installs the build tools in `.venv`, runs the tests, builds the app, and checks it.
3. Find the app at `dist\PlayCard.exe`.

The `.exe` bundles Python, Tkinter, and Pillow. Other people don’t need Python installed to run it.

GitHub Actions can build the app too. Open **Actions**, select the latest `build` run, and download the `PlayCard` artifact. A version tag such as `v1.0.0` publishes a release.

## Run from source

To run the Python version during development, double-click `run.bat`.

## Using PlayCard

1. Keep PlayCard open while you play. It can be minimized.
2. In **Recap**, choose a time period, theme, and stats, then select **Save PNG**.
3. In **History**, add, edit, or delete sessions, rename games, or stop tracking a game.
4. If a running game wasn’t detected, go to **History → Add running game** and select its program.

You can choose today, the past 6 or 24 hours, this week, this month, or a custom date range.

## Game detection and timing

PlayCard checks every three seconds for programs with visible windows. It recognizes games installed in common Steam, Epic, GOG, Riot, and Xbox folders. Other games can be added while they’re running.

PlayCard must be open to record sessions. Idle and minimized games still count. Automatic sessions shorter than 30 seconds aren’t saved. If the computer sleeps or PlayCard stops checking for over 30 seconds, the session ends at the last check.

Some games, emulators, browser games, and Microsoft Store games may need to be added manually. If two games are open at once, both may be counted.

## Data and backups

Session data is stored locally at `%APPDATA%\PlayCard\playcard.db`.

Use **Export CSV** or **Back up JSON** in History to save your session data. JSON backup can’t currently be imported into PlayCard. To restore the database itself, close PlayCard and keep a copy of `playcard.db`.

PlayCard does not import data from the older overlay version.

## Project files

- `app.py` — application interface
- `core.py` — session tracking, storage, stats, and exports
- `recap.py` — recap image generation
- `winapi.py` — Windows game detection
- `tests/` — automated tests
- `.github/workflows/build.yml` — GitHub Actions build and release workflow

## Version history

(Moved to the top)

## License

PlayCard is licensed under the MIT License. Pillow and Python are provided under their own licenses.
