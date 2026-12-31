# PlayCard

PlayCard tracks your PC gaming sessions and turns them into shareable recaps. It runs locally on Windows, with no account, cloud sync, or Discord integration.

## Goals


|  | Version 0.1 | Version 0.2 | Version 1.0 | (Future) Version 2.0 |
| --- | --- | --- | --- | --- |
| Memory Usage | 42 mb (default size, no f11) | ~37 mb | 29.8 mb | 22.7 mb |
| New Features | - | - | - | Added native game support for Roblox, Font, Font Size, new graph, new 'modern' look, Fixed overlapping text and color issues |


## Download and run

Download `PlayCard.exe` from the repository’s **Releases** page and double-click it. You don’t need Python to run the `.exe`.

Windows may show a SmartScreen warning because the app is unsigned. Only run it if you trust the source.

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

### 1.0.0

First full release of PlayCard. Includes session tracking, editable history, period stats, PNG recaps, and CSV/JSON export.

## License

PlayCard is licensed under the MIT License. Pillow and Python are provided under their own licenses.
