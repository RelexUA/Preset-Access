<img width="150" height="267" alt="image" src="https://github.com/user-attachments/assets/6c4b2c53-392f-40c2-9ac3-97658c805732" />

# Preset Access

[Русский](README.ru.md)

A lightweight Windows tray app that switches Dolby Access presets in two clicks, without digging through the Dolby Access interface.

## Features

- All presets in the tray: Game, Movie, Music, Voice, Custom 1–3
- Keeps the Dolby Access window off screen while switching
- Compact dark menu
- Run at startup option
- English and Russian interface

## Installation

1. Download the installer from [Releases](https://github.com/RelexUA/Preset-Access/releases).
2. Run it and follow the steps.

## Build from source

1. Install [Python](https://www.python.org/downloads/) and [Inno Setup](https://jrsoftware.org/isdl.php) 6.6 or newer.
2. Run `build.bat`.
3. Open `installer.iss` in Inno Setup and press Compile. The installer appears in the `installer` folder.

## Requirements and limitations

- Windows 10/11 with Dolby Access and your own license.
- The app presses buttons inside Dolby Access, so a Dolby Access update may break it.
- Dolby Access must show the preset names in English.
- The Dolby Access window may flash briefly when it is first launched.
- Tested only in Dolby Atmos for Headphones; the home theater version isn't available to me.
## License

[MIT](LICENSE) © 2026 RelexUA

## Disclaimer

Unofficial project, not affiliated with or endorsed by Dolby Laboratories. Dolby and Dolby Access are trademarks of Dolby Laboratories.

## Credits

Created with the help of Claude.
