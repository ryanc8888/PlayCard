# PlayCard
Free, local-first gaming session recaps for Windows. No account, no uploads, no Discord integration.

## Download and run
Get `PlayCard.exe` from the repository's **Releases** page and double-click it. Python isn't needed.
The app is unsigned, so Windows SmartScreen may warn (**More info > Run anyway**, if you trust the source).

## Build the .exe
You need Windows and Python 3.10+ from python.org (keep "tcl/tk" ticked) on the build PC only.
1. Double-click `build.bat`. It needs internet the first time.
2. It installs Pillow and PyInstaller into `.venv`, runs the tests, builds, and checks the result.
3. The app is `dist\PlayCard.exe`. It bundles Python, Tkinter and Pillow. No other assets are needed;
   the recap uses fonts already in Windows.

**Without Python:** push the project to GitHub and open **Actions > build > latest run > Artifacts**
(sign-in required). Pushing a tag such as `v1.0.0` also publishes the `.exe` on Releases.

## Run from source (development)
Double-click `run.bat`.

## Window
Resize or maximize freely. The preview scales to fit, buttons wrap, and the Recap controls scroll
when the window is short.

## Use
1. Keep PlayCard open while you play. Minimized is fine.
2. **Recap**: pick a period, theme and stats, then **Save PNG**. Press Enter after typing custom dates.
3. **History**: add, edit or delete sessions, rename games, or stop tracking one.
4. Game missing? Start it, then **History > Add running game**.

## How detection and timing work
- Every 3 seconds, programs with a visible window are checked. Games under Steam `steamapps\common`,
  `Epic Games`, `GOG Galaxy\Games`, `Riot Games` and `XboxGames` folders are recognized by folder name.
  Other programs count only if you add them.
- The end time is saved at each check, so a crash loses a few seconds. A gap over 30 seconds (sleep,
  freeze, clock change) ends the session, and a new one starts if the game is still open.
- Automatic sessions under 30 seconds are discarded.

## Limits
- Nothing is recorded while PlayCard is closed. Idle or minimized games still count.
- Unusual folders, emulators, browser games and some Store or protected games may need adding by hand.
- A non-game installed in a game library may be picked up: use **Stop tracking game**.
- Two games open at once both count, so total game time can exceed clock time.
- Sessions crossing a period boundary count only the part inside it.
- The image shows the top 5 games and latest 5 sessions; History has everything.

## Data and backup
Everything is in `%APPDATA%\PlayCard\playcard.db`. **Export CSV** and **Back up JSON** save your
sessions. There is no in-app import: for a restorable backup, close PlayCard and copy the `.db` file.
Data from the earlier overlay version (`data.json`) is left untouched and not imported, because it
holds only daily totals.

## Project and licensing
`app.py` UI, `core.py` tracking, stats and export, `recap.py` image, `winapi.py` Windows calls.
Tests: `python -m unittest tests.test_core`. MIT licensed. Pillow and Python keep their own licenses.
