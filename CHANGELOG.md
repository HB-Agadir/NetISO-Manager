# Changelog

## 2.2.0

A guided first installation, an install helper for emulators and homebrew, Brazilian Portuguese, and a new look.

Tested on one real console (RGH Slim, dashboard 17559, Aurora 0.7b.2) where it says so. Those tests ran this version's code from the project, not by clicking through the installed app.

### First installation, step by step

- **Five steps, from the PC to the first game:** your games, your console, the plugin, the restart, the first game. Each step is ticked only when it really works. It opens on a first start, and later from the settings.
- The page was checked on the PC. It was not followed from start to finish on a console that never had NetISO.

### Emulators and apps

The Manager is not a store. It knows a list of scene projects, where their files come from and where they go on the console.

- **Known projects:** emulators, games ported to the 360, apps and plugins, among them Harissa64, SwanStation, XenonDS, Moonlight360 and Tube360. Most install in one click: the file comes from the project's own release or from the signed catalogue of xenosworks' Homebrew App Store, and is checked before anything is copied. Plugins go through the plugin editor, and a few projects only show where to download them.
- **Install a downloaded file:** give it an archive or a folder. It says whether it is an app, a plugin, a game update, a XeLL program or source code, and puts an app in the right place.
- **Send my files:** copies your own games to the folder the emulator reads, checked, skipping those already there. No game, BIOS or key is supplied.
- **New from the scene:** projects updated recently on GitHub. Nobody checked them for you, so read their page first.
- **Tested on the console:** Harissa64 2.2.2 downloaded, installed on the hard disk (12 files, checked) and started up to its language screen. No N64 game was tried, and neither were the other projects.
- Aurora lists an app only when its folder is in Aurora's scan paths. The Manager tells you which folder to add.

### A faster start

- **Your games show at once.** The Manager remembers the library and shows it before reading the disks again. On a first start the list no longer waits for the full check of every ISO, which goes on behind and keeps its results even if you close the app. Measured on the PC with 174 games on two hard disks: 1.6 seconds before the list appears on a first start, against 41 seconds for the full check.
- A cut or damaged ISO can therefore show for a moment, until its check removes it from the list. The log says why.

### Playing from the PC

- **The PC changed address?** The Manager gives the new one to the running plugin, with no restart. Tested on the console: it reconnected 11 seconds after the right address was written.
- **Play right after the server starts** used to send the console back to Aurora, because the plugin was not ready. Play now waits for it. Tested on the console with Call of Duty: Advanced Warfare.

### Plugins

- **NetISOHub with two plugins:** tested on the console, it loaded JRPC2 and X360Remap ("2 loaded, 0 failed") from a single DashLaunch slot.
- **Saving from the plugin editor:** tested on the console. One line of `launch.ini` changed out of 300, and the backup was identical to the old file.
- **"The console has not loaded these plugins yet":** leaving Aurora does not reload plugins, the console must be fully switched off. The console page now says so when the console still runs the old ones. Without NetISOHub it sees plugins you added, not plugins you removed.

### Install and back up

- **Games on a USB drive (GOD):** tested on the console. Superstars V8 Racing (3.5 GB) was installed on a USB stick and started from it, without the PC. It took 24 minutes on that stick, about 2.4 MB/s, against about 7 MB/s for the hard disk. The question now gives a time for each drive.
- **Full DLC backup:** tested on the console, 19 DLC (16 GB), each file checked by CRC. The console restarted in the middle: the second run skipped the 4 files already copied.

### The look

- **An opening animation:** four ribbons of light close into the console's ring. A click or a key skips it, and a switch in the settings turns it off.
- **Six styles for the game shelf:** arc, line-up, big wheel, orbit, cards and wave. Choose one next to the view buttons, the Manager remembers it.
- **Frosted glass panels** and one scale of spacing and text for every page.
- **Backgrounds:** waves, aurora, bubbles, sparks, rings, or none, in the settings. Nothing moves when Windows has animations switched off.
- **Support page:** the heart in the bottom bar. It sends a few bubbles once, 4 minutes after the start.
- **One question after your first game:** does it work? "No" leads to the problem page on GitHub. Nothing is sent by itself.

### Languages and guides

- **Brazilian Portuguese** joins French, English and Arabic. No native speaker has reviewed it yet: corrections are welcome.
- The app starts in the language of Windows when it has it.
- The guides are rewritten for the new interface, in French, English and Portuguese.

### Fixed

- Changing the language left the old window's live sound running.
- A crash while the settings were being saved could damage the file.
- Some texts and buttons were hidden in a small window.
- A console that is off could look as if it answered when an antivirus filters the network. Only a real FTP greeting counts now.
- The app said "The game is up to date" from the update file alone. It now says the console may refuse to apply it.

### Known issues

- **A title update in the right place is not always applied.** On the test console, update 17 of Call of Duty: Advanced Warfare was ignored, both from the PC and from the copy on the hard disk, although it was made for that exact disc. The game itself runs. The cause is not known, and no other game's update was tried. Check the version number shown in the game.
- Installing the NetISO plugin itself on a USB drive was not tried on the console.
- `launch.ini` stays where it was. A console with no hard disk at all is still not covered.
- "Empty the console's clips" was not tried on the console.
- GitHub answers 60 questions an hour. Past that, the list of apps shows what it already knows.

## 2.1.3

Tested on a real console (RGH Slim, dashboard 17559, Aurora 0.7b.2) unless marked otherwise.

### A new look

- **Four pages instead of three columns:** games, console, capture and settings, in a bar at the top. A dark theme with Xbox green, animated green waves in the background (they can be switched off in the settings), and the chosen game's cover, blurred, behind the window.
- **Connection ring in the header:** four quarters for the PC server, the console plugin, FTP and xbdm, checked every 15 seconds. "Xbox ready" when the console answers.
- **Bottom bar:** the page's actions as A, X, Y and B (click them or press the letter), the last log line and the server's state. B first closes a tool open in the page, then goes back to the games.
- **Tools open inside their page,** in the room on the right, instead of windows over the window: the setup test, the plugin's drive choice, the console's screen, data to install, the plugin editor, the logins and the console folders. Back (or B) closes them.
- **The log** is now a small window of its own, switched on in the settings ("Log window"). The bottom bar still shows the last line.

### Games page

- **Play:** a click starts the game on the console. The tile is sent if it is missing, then Aurora launches the game. Tested with Braid: it started on the TV, read from the PC.
- **The shelf (carousel):**
  - covers drawn from XboxUnity's full 440x600 picture, so they are sharp;
  - covers turned in an arc, with a green frame around the chosen one;
  - the name in a bar with the previous and next arrows.
- **The motion:**
  - holding an arrow glides through the games instead of freezing, then jumping;
  - the frame and the name fade in;
  - drawing a frame went from 53 to about 18 ms.
- **Under the shelf:**
  - where the game is read from;
  - the actions for the chosen game: Play, Capture, Clip, Tile, Change disc (games with several discs), Install (hidden for XBLA and installed games), More;
  - the free space on the console.

### Console page

Read from the console in one pass (0.7 s on the test console):

- **Storage:** free space and size of the hard disk and each USB drive, in red under 10 % free.
- **Plugins:** the five DashLaunch slots, with whether each plugin is loaded, not loaded or missing, and the plugins loaded by NetISOHub.
- **Updates and DLC:**
  - title updates Aurora downloaded but did not turn on, for example Call of Duty Advanced Warfare TU 17 and Black Ops III TU 8 on the test console;
  - the DLC of each game;
  - the apps.
- **Check update and DLC:** right-click a game (or More). For each disc it shows the update the console really loads, one downloaded but not turned on, the latest one on XboxUnity for that exact disc, and the DLC installed.

### Plugins

- **Plugin editor:** "Edit plugins" (or Y) on the console page.
  - Change the order of the five slots, empty one, or add a `.xex` from the PC: it is copied and checked into the drive's `Plugins` folder.
  - Conflicts are shown in red: a plugin loaded twice, a missing file, NetUsb360 not in slot 1, NetISO.xex next to NetISO360.xex.
  - `launch.ini` is backed up to `launch.ini.netiso.bak` before each save, and can be restored with one click.
  - The editor read the test console's real `launch.ini`. A save from the editor was not tried on the console.
- **NetISOHub (new, ships with the app):** one DashLaunch slot that loads any number of plugins listed in `plugins.ini` next to it, and writes `hub_log.txt`.
  - Tested on the console: it loaded JRPC2 ("1 loaded, 0 failed"), which freed a slot.
  - The editor shows its list and installs it.
  - Only one plugin was tried through the hub so far.
- **Plugin install:** choose the hard disk or the USB stick. A plugin already on the hard disk can be moved to the stick. Not tried on the console.

### Install and back up

- **GOD install:** pick the console drive (hard disk or each USB drive), with its free space. A drive too small for the game cannot be picked. The drives and their free space were read on the test console. Installing a game to USB was not tried.
- **Back up my DLC to the PC:** copies every DLC on the console (hard disk and USB) to a PC folder, in `<TitleID>\00000002\`, each file checked by CRC. A second backup copies only the new ones.
  - Tested on the console: it found 19 DLC (14.9 GB) and copied one (6.2 MB), checked.
  - A full backup was not run.

### Capture page

- The last screenshot big, the recent clips with "Open", the live preview and the live sound.
- **Empty the console's clips** now sits under the record button, with what it does. By default it only deletes clips already on the PC. Not tried on the console with this version.

### Known issues

- A title update that Aurora downloaded must be turned on in Aurora. The app says so but has no button for it.
- It was not checked that a turned-on title update is loaded when the game is started from the PC.
- `launch.ini` stays where it was. A console with no hard disk at all is still not covered.
- The Arabic layout (right to left) was not reviewed with the new look.
- On screens scaled to 125 % or more, the side covers of the shelf were not checked for sharpness.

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
