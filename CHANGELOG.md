# Changelog

## 2.1.2

Tested on a real console (RGH, Aurora 0.7b.2) unless marked otherwise.

### XBLA games from the PC

- **Play XBLA games from the PC, nothing installed on the console.** The app finds XBLA packages in your folders (also under `<TitleID>\000D0000`), names them from the package, and serves them to NetISO like a disc. The game is read from the package as the console asks for it: nothing is extracted on the PC and nothing is copied to the console's hard disk. Tested with Braid and Shadow Complex.

### Install a game on the console

- **Install on the console (GOD):** right-click a game, "Install on the console (GOD)". The ISO is converted to Games on Demand while it is sent over FTP, with no temporary file on the PC. Each part is checked (CRC32) once on the console, then Aurora is asked to scan. The game goes under your first console game folder (`Hdd1:\Games\<game>` by default). The app checks the free space first and shows the size and the time it will take. Tested with Superstars V8 Racing: 3.4 GB in about 8 minutes (7.6 MB/s), launched from Aurora. The conversion follows iso2god-rs (MIT); its header template and licence ship in `plugin\`.

### Games window

- **Carousel view** next to List and Tiles: the chosen cover big in the middle, its neighbours turned towards it. Mouse wheel, arrow keys or a click to move.
- **Send one game's tile:** right-click a game, "Send the tile to the console". Only that tile is sent, the others are not touched.

### Tools

- **Console plugins and apps:** a new Tools button lists the DashLaunch plugins from `launch.ini` (loaded or not, file present or missing) and the apps Aurora knows, such as X360Remap Studio.

### Console module

- **NetISO360 takes one DashLaunch slot:** it loads `NetISO.xex` (unmodified) next to itself, then the capture module. The setup test warns about the old two-slot layout.
- The PC address is also written to `netiso.xex.txt`, the file NetISO reads when NetISO360 loads it.
- The setup asks for a console restart when only the capture module was replaced.

### Clips

These should work but were not all checked on a console:

- Clips up to 30 minutes, to the console's hard disk or a USB drive. The file stays under 3.75 GB and within the free space.
- Clips recorded in RGB565 and converted on the console: half the size, about 38 minutes per 4 GB file in Light.
- Frames up to 1280x720 are accepted (Splatterhouse draws 1024x720).
- Colours: clips and the live view now use the screen's own byte order. Spec Ops: The Line clips came out yellow-green before.

### Fixes

- **Free space on the console was always "unknown":** the console replies to the free-space request on several lines and the app only read one line. The cleaning tool and the GOD install now get the real figure.

### Known issues

- XBLA: only Braid and Shadow Complex were tried. A game that needs its DLC or title update installed on the console may not find them when it is launched from the PC.
- XBLA packages are read without checking their hashes. A damaged package gives bad data rather than a clear error.
- GOD install: multi-disc games, XGD3 games (Gears of War 3 and Forza Horizon have "Dirty Disc" reports as GOD elsewhere) and installing to a USB drive were not tried. An interrupted install leaves parts on the console: install again and they are overwritten.
- Clips to USB: not checked on a console yet.

## 2.1.1

- **The capture module ships with the app.** "Install the plugin on the console" now also copies `NetIsoCapture.xex` to `Hdd:\NetISO` and gives it a free DashLaunch plugin slot, or says when none is left. Screenshot, live view, live sound and clips need it, and xbdm on the console. Restart the console after the setup.

## 2.1.0

Everything below is new since 2.0.0. It was tested on a real console (RGH, Aurora 0.7b.2).

### GOD and XBLA games

- **Games on Demand (GOD) stream like ISOs.** The app finds GOD packages (the header file and its `.data` folder) in your folders, also under `<TitleID>\00007000`, shows their name and cover, and serves them to NetISO as if they were a disc image. Completeness is checked against the size the package declares. "Delete from PC" also removes the `.data` folder.
- **Copy an XBLA game or a DLC:** a new button in Tools picks package files on the PC and copies each one by FTP to the right console folder, read from the package's own header (XBLA goes to `Content\0000000000000000\<TitleID>\000D0000`).

### Console screen, sound and clips

These need the NetISO capture module running on the console (shipped from 2.1.1).

- **Screenshot:** one button, fully automatic. The format comes from the console itself, nothing to choose. The picture opens in its own window, with a button to open the folder. 10-bit screens (2101010) are saved as 16-bit PNG, so no colour depth is lost; 8-bit screens as 8-bit PNG. Under Aurora the screenshot works without playing a game first.
- **Live view** of the console screen in the console window, low resolution presets (320x180 at 15 fps by default), reconnects by itself. Aurora's own view is the fallback.
- **Live sound** from the console on the PC: on/off switch, volume, output device choice (remembered), low or normal latency, reconnects across games and restarts.
- **Clips with sound:** recordings come back as MP4 (H.264 and AAC) when ffmpeg is on the PC, else AVI and WAV. The app says when a recording ended and when its video is ready. A button empties the console's clip folder, with confirmation, by default only clips already on the PC.

### Other changes

- **"Data to install" is optional:** the window after a sync has a "Don't show again" box, and a Tools button opens the list at any time.
- **Tips on hover** for the main buttons (Switch discs, Push, server, capture, sound, tools) during the first 5 launches.
- Running from source also needs `sounddevice` for live sound (`pip install sounddevice`).

## 2.0.0

Everything below is new since 1.3.0. It was tested on a real console (RGH, Aurora 0.7b.2).

### A new window

- **Three columns:** your PC folders, the games found, and the console with Aurora. The journal is at the bottom.
- **List or tiles:** the games show as a table or as a grid of covers, your choice, remembered between launches.
- **Real covers.** The app reads the cover addresses Aurora already keeps for each game and downloads the front covers from XboxUnity, once per game (`%APPDATA%\NetISOManager\covers`). It needs the console on and the game scanned by Aurora at least once.
- **Choose your own cover:** right-click a tile, "Choose a cover...", and pick any picture on the PC. A full box scan (back, spine and front) keeps its front. "Use Aurora's cover again" undoes it.
- **PC, NetISO, Xbox 360 at a glance:** the console panel shows the path of your games, with data running along it while the server is on.
- New look: brushed metal, green light, Lucide line icons (ISC licence), a new logo. French, English and Arabic as before.
- Logins and console folders now have their own windows.
- With no console address saved (first launch), the app looks for the console by itself.
- The version number shows under the title.

### Automatic updates

- At launch, an installed copy checks GitHub for a newer release, downloads its installer in the background, checks it against the SHA-256 GitHub publishes, then asks before installing. The update installs with a progress bar only (Windows asks for the administrator's approval); open the app again from the Start menu afterwards.
- Never during a game: while the console reads from the PC, the question waits.
- A portable copy or the sources still get a link to the download page.
- Starts with 2.0.0: version 1.3.0 will only point to the download page.

### PC games hidden for good when the PC is off

- **Fixed: every tile visible with the app closed.** The file that tells Aurora the PC is there stayed on the console when the app could not delete it (console already off, PC shut down, crash). It is now used up: Aurora deletes it each time it starts, and the app writes it again every few seconds while its server runs. With the PC gone, the next Aurora start hides its games.
- **Fixed: "Available games" falling back to "Show All".** A view saved with an older filter name lost its filter. Old names keep working now. If your Aurora opens on "Show All", run "NetISO Setup" once more.

### Install data left in game folders

- After a sync, the app lists game folders holding data the console never installed (Battlefield 4's HD content, without which the game waits on its loading screen; GTA V's install parts) and offers to copy them to the console. Required items are ticked; DLC and language packs are not. The destination comes from each package's own header, and every copy is CRC32-checked.

### Other changes

- Setup test window: "Report on GitHub" opens a new issue holding the diagnostic report, for you to read and send.
- Start menu: "Uninstall NetISO Manager".
- Running from source needs PySide6 (`pip install PySide6-Essentials`). The installer is about 28 MB, against 12 MB before: it now carries the Qt toolkit.

### Known limits

- If the PC disappears while Aurora is on screen, its tiles stay until Aurora's next start. The console's "PC not reachable" message remains the safety net.
- Covers download only for games Aurora has scanned.

## 1.3.0

Everything below is new since 1.2.0. It was tested on a real console (RGH, Aurora 0.7b.2).

### Aurora shows only the games you can play

- **"Available games" view.** Each sync installs small scripts in Aurora. Run **"NetISO Setup"** once from Aurora's utility scripts, and Aurora opens on a view where:
  - the games played from the PC are hidden while NetISO Manager's server is not running, and come back when it runs;
  - installation discs and voice packs, which are not games, are hidden (for example the Resident Evil 6 voice pack, which Aurora lists as "RESIDENT EVIL 6" while the game itself is "BIOHAZARD 6"). Every game disc stays visible: Battlefield 4 starts its campaign from disc 2.
- **The list follows the server.** Aurora only applies its filters when it builds its list, so NetISO Manager restarts Aurora when the server starts or stops. Only when Aurora is on screen, never during a game.
- **"NetISO" subtitle** (optional, chosen in Aurora): under each game, "On the console", "Played from the PC" or "PC off: start NetISO Manager".
- How it works: while its server runs, the app keeps a small file, `pc_online.txt`, in the tiles folder on the console, and deletes it when the server stops. After a crash or a power cut the file stays, the PC games stay visible, and the console's "PC not reachable" message remains the safety net.

### Multi-disc games

- A tile now starts on the **game disc**, not on an installation or voice disc. Watch_Dogs starts on disc 2 (the game) instead of disc 1 (the installation). The installation disc stays one trigger pull away.
- The game list shows each disc's role, for example "1 of 2 (install)" or "2 of 2 (add-on)".

### Setting up and fixing problems

- **"Test my setup"** checks, in one click: the PC's server, the Windows network type, the console's address, the FTP login, `launch.ini`, the plugin version, the PC address the plugin uses, and Aurora's web server. Every problem comes with what to do.
- **"Copy a diagnostic report"** prepares a text to paste in a forum post or an issue. It holds no password, no full address and no user name.
- **"Find" button** next to the console's address: looks for the console on the local network and fills in its address.
- **The PC's address is followed.** When the router gives the PC a new address (often after it restarts), the console kept asking the old one and every game failed. The app now checks at start-up, every 5 minutes and at each sync, writes the new address on the console, and asks you to restart the console.
- **Windows "Public" network detected.** When Windows files the network as Public, its firewall blocks the console. The app now says so and offers to set it to Private, through Windows' own administrator prompt. It never changes it without your answer.
- **Incomplete ISOs reported.** Every ISO is checked: a file shorter than its disc (interrupted download or copy) is reported instead of crashing on the console. A file is checked once per version, so start-up stays fast.

### Playing

- **The PC stays awake** while the console reads a game: a PC that went to sleep made the game crash. Ten minutes after the last read, Windows may sleep again as usual.
- **"Play on this PC (Xenia)"** starts the selected game in the Xenia emulator, which you install yourself. Not every game runs in Xenia.

### Fixes

- The console's **"PC not reachable" message now stays on screen**. The launcher used to go back to Aurora at once and the message was lost, which looked like a crash.
- The message for a refused Aurora web login now reminds the factory login (`xboxhttp` / `xboxhttp`).

### Other changes

- **Application icon**, in the windows, on the shortcuts and in Windows' installed apps.
- **Version number in the window title.**
- **New version notice**: once per version, the app tells you when a newer release is out. This request to GitHub at start-up is the app's only Internet access; nothing about you is sent.
- **Portable zip** next to the installer, for people who would rather not install. Without the installer, Windows asks about the firewall the first time the server starts.
- **User guides** (English and French) updated: the "Available games" view, Xenia, and new troubleshooting entries ("PC not reachable", Public network, installed games stuck on their loading screen).

### Under the hood

Ready and tested, with screens to come in a later version:

- Console storage: the drives plugged in, and their free space.
- Copies to and from the console checked with a CRC32 computed on the console itself.
- Installed games sorted by how long ago they were last played.
- Game covers, as JPEG and PNG, from the addresses Aurora keeps.
- Launching a game on the console from the PC.
- Installing title updates and DLC from the PC to the right console folder.
- Extracting an ISO to a game folder.

### Known limits

- After a power cut or a crash of the PC, the PC games stay visible in Aurora until NetISO Manager runs again.
- Changing discs still means going back to Aurora and launching the tile again (right trigger for the next disc).
- Installed games: Aurora's list does not group the discs of one game. Since every game disc stays visible, a two-disc game installed on the console shows twice.

## 1.2.0

- The NetISO.xex plugin by cOz ships with the installer (unmodified) and is installed on the console by one button.
- Fast loading: about twice as fast (8.9 MB/s measured against 4.1 MB/s).
- See the console's screen on the PC while setting things up.
- Extracted game folders work next to ISO files.
- The game list shows how many games, ISOs and game folders were found.

Earlier versions: see the [releases page](https://github.com/HB-Agadir/NetISO-Manager/releases).
