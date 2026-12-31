# PlayCard v2.0.0

## What's new

- Refreshed the Windows interface with saved appearance settings.
- Choose a font, font size, background color, text color, and accent color.
- Use **Ctrl + +** and **Ctrl + -** to scale interface text.
- Added stacked-bar and overlaid-line charts to compare playtime across the selected period.
- PNG recaps can include the chart and use the selected font and colors.
- Preview images are rendered smaller and are not kept as full-resolution copies in memory.
- Added automatic detection for the Roblox desktop player.
- Existing v1 session history stays in the same database.

## Notes

- Automatic sessions shorter than 30 seconds are still discarded.
- Some games still need to be added manually, and PlayCard must remain open to track them.
- RAM use has not been measured on Windows; this release only reduces the size of the retained preview image.
- The earlier v1 executable had VirusTotal detections, including Microsoft Defender. The v2 executable must be built and checked separately; do not assume that changing versions clears the detection.
