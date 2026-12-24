# NetISO Manager

<img src="icon.png" alt="NetISO Manager" width="128">

English | [Français](README.fr.md)

**Manage and access your Xbox 360 game library stored on your PC through your local network.** Extend your console's storage without filling its internal hard drive. Built for RGH/JTAG consoles and Aurora Dashboard.

Your games stay on the PC. They show up in Aurora like installed games, with their covers, and start over the network. Or click **Play** in the app and the game starts on the TV.

**[Download the latest version](https://github.com/HB-Agadir/NetISO-Manager/releases/latest)** · Free and open source (GPL-3.0) · [Support the project on Ko-fi](https://ko-fi.com/x360remap)

**Watch the 2-minute video:**

[![Watch the NetISO Manager video on YouTube](https://i.ytimg.com/vi/OpM56HxGazg/maxresdefault.jpg)](https://www.youtube.com/watch?v=OpM56HxGazg)

![The games page: your library on a shelf, Play and the actions](docs/screenshots/2.2.0/games.png)

## What you can do

**Play from the PC**
- ISO files, extracted game folders, Games on Demand and XBLA games, from any folder of the PC. Nothing is converted or copied to the console.
- One tile per game in Aurora, with its cover. Multi-disc games get one tile and a disc choice.
- **Play** in the app: the game starts on the console, read from the PC.
- About twice the read speed of the stock NetISO setup (8.9 MB/s measured against 4.1).
- Your library on a shelf, in six animated styles, or as a grid or a list.

![The six styles of the game shelf](docs/screenshots/2.2.0/shelf-styles.png)

**See and look after the console**

![The console page: storage, plugins, updates and DLC](docs/screenshots/2.2.0/console.png)

- Free space on the hard disk and each USB drive.
- The DashLaunch plugins, loaded or not, and an editor for `launch.ini`, with a backup before each save.
- **NetISOHub:** one DashLaunch slot that loads as many plugins as you list.
- Title updates Aurora downloaded but did not turn on, and the DLC of each game.
- Install a game on the console as Games on Demand, on the hard disk or a USB drive.
- Back up all the console's DLC to the PC, each file checked.

![The plugin editor, inside the console page](docs/screenshots/2.2.0/plugin-editor.png)

**Emulators and apps**

![The install helper for emulators and apps](docs/screenshots/2.2.0/emulators.png)

- Not a store: the app knows a list of scene projects, where their files come from and where they go on the console. Most install in one click, from the author's own release, checked before the copy.
- Give it an archive you downloaded: it says what it is and puts an app in the right place.
- Sends your own games to the folder the emulator reads. No game, BIOS or key is supplied.

**Capture**
- Screenshots of the console's exact picture (1280x720 PNG), clips with sound, a small live preview and live sound on the PC.

**Made to be easy**
- A guided first installation in five steps, each ticked only when it really works. "Test my setup" says what to fix.

![The guided first installation](docs/screenshots/2.2.0/first-installation.png)

- Finds the console on the network and follows the PC's address when the router changes it.
- Plays a game on the PC in the Xenia emulator (not included) in one click.
- Interface in English, French, Arabic and Brazilian Portuguese.
- Internet access: the version check and the emulators and apps on GitHub, the catalogue of xenosworks' Homebrew App Store, and the covers and title updates from XboxUnity. Nothing about you is sent.

## Download

Get `NetISOManager-<version>-x64.msi` from the [releases page](https://github.com/HB-Agadir/NetISO-Manager/releases/latest). It installs the app, the console plugin and the user guide. Installed copies offer the next version by themselves.

Windows may show an "unknown publisher" warning because the installer is not signed: click "More info", then "Run anyway".

The user guide opens from the app. It is also in [docs/Guide_en.html](docs/Guide_en.html), [docs/Guide_fr.html](docs/Guide_fr.html) and [docs/Guide_pt.html](docs/Guide_pt.html).

## Requirements

- An RGH or JTAG Xbox 360 with DashLaunch and Aurora 0.7b.
- A 64-bit Windows PC on the same network as the console, wired if you can.
- Your own ISOs or game folders, from games you own.
- Running from source needs Python 3 and PySide6 (`pip install PySide6-Essentials`).

## Quick start

The app walks you through these steps the first time it opens.

1. Install and open NetISO Manager.
2. Add the folders that hold your games.
3. Enter the console's IP address (or click Find), with Aurora open on the console.
4. On the console page, click "Install the plugin on the console" and switch the console fully off, then on: leaving Aurora does not reload plugins. This is done once.
5. Click "Sync with Aurora".
6. In Aurora, add `Hdd1:\NetISO` to the game scan paths with a depth of at least 2, then run a scan. This is done once.
7. Launch a game from Aurora, or click Play in the app.

Keep the app open while you play: it serves the games. With the PC off, games installed on the console still work; the PC's tiles stay visible but do not start.

### Setting the console up by hand

If you would rather not use the setup button: copy `app/plugin/NetISO.xex` to the console (for example `Hdd1:\Apps\`), create `NetISO.xex.txt` next to it holding only the PC's IP address, and add the plugin to a free slot of the `[Plugins]` section of `launch.ini`:

```
plugin4 = Hdd:\Apps\NetISO.xex
```

## How it works

The `NetISO.xex` plugin can present a game stored on the PC as a disc in the drive. NetISO Manager does the rest:

- each tile is a small launcher (`stub/`) carrying the game's Title ID, which lets Aurora identify it;
- when launched, it asks the plugin to mount the game, waits for the disc to be readable, then boots it;
- the built-in server (`app/netiso_server.py`) speaks the protocol of the original NetISO server, and presents folders, Games on Demand and XBLA packages as discs on the fly.

Technical details, including the obstacles met along the way, are in [docs/NOTES_TECHNIQUES.md](docs/NOTES_TECHNIQUES.md) (in French). What changed in each version is in [CHANGELOG.md](CHANGELOG.md).

## Known limits

- TCP port 4323 is fixed by the plugin. If another program holds it (an antivirus, for instance), the server cannot start.
- Speed is capped by the console's 100 Mbit/s Ethernet port.
- The live preview is small (320x180, 15 images a second): it is for seeing the screen from the PC, not for playing.
- A title update Aurora downloaded must be turned on in Aurora. The console may still refuse to apply it: on the test console, update 17 of Call of Duty: Advanced Warfare was ignored, both from the PC and from the hard disk.
- The disc of a multi-disc game is chosen when it starts. Switching disc without leaving the game is not possible.
- Tested on a single console: Trinity, dashboard 17559, Aurora 0.7b.2.

## Building

`app/stub.xex` ships prebuilt. To rebuild the launcher: Visual Studio with the Xbox 360 SDK, configuration `Release Retail | Xbox 360`, and the xkelib library. Adjust the path to xkelib in `stub/stub.vcxproj` (property `XkelibDir`).

`build_msi.bat` creates `dist\NetISOManager-<version>-x64.msi` with PyInstaller and WiX 5. The installer puts the app in `Program Files`, creates the shortcuts, and adds a firewall rule limited to this program, TCP port 4323, private networks and the local subnet. `build_exe.bat` produces a single portable executable instead.

## Tests

```
python -m unittest discover -s app/tests
```

## Support the project

NetISO Manager is free and will stay free. If you find it useful, you can support its development: **[ko-fi.com/x360remap](https://ko-fi.com/x360remap)**

By the same author: [X360Remap](https://github.com/HB-Agadir/X360Remap).

## Thanks

NetISO Manager makes other people's work easier to use. It would not exist without them.

- **cOz**, author of the NetISO plugin and of DashLaunch. His plugin is what makes the console believe a disc is in the drive: everything else rests on it. Thanks also to those he thanks himself in his original readme: SpkLeader, Swizzy, Phoenix, vgcrepairs, Team Xecuter, RF1911 and tydye.
- **ConfusionRS**, for the NetISO package adapted to Aurora 0.7b, which made this method known and working on today's consoles.
- **tuxuser**, for `netiso-srv`, the open server whose code served as the reference for the protocol.
- **muradbu**, for the `netiso` project, which showed the idea of one launcher per game recognised by Aurora.
- **Team Phoenix**, for Aurora, its script system and its web server, used here to clean up the game list, read the title updates and start games.
- **iliazeus**, for [iso2god-rs](https://github.com/iliazeus/iso2god-rs) (MIT licence): the Games on Demand install follows it byte for byte. Its licence ships in `app/plugin/`.
- **XboxUnity**, for the covers and the title update list.
- **xenosworks**, for the signed catalogue of the [Homebrew App Store](https://github.com/xenosworks/homebrew-app-store) (MIT licence), which the emulators and apps page reads, and the authors of every project listed there.
- The **Xenia** team, for the emulator the app can start, and for its documentation of the console's graphics formats, used by the screenshots and clips.
- **Warranty Voider (zeroKilo)** and **SaveEditors**, for XEXLoaderWV, and the **Ghidra** team: the tools that made it possible to understand how to talk to the plugin.
- The authors of **xkelib**, used to build the launcher and the console modules.
- **Qt for Python (PySide6)**, **PyInstaller** and **WiX**, for the window, the executable and the installer.
- The **ConsoleMods** community, for its documentation.

NetISO Manager is not affiliated with any of them.

**About the bundled plugin.** `app/plugin/NetISO.xex` is cOz's NetISO 1.0, included exactly as he released it, together with his original readme (`app/plugin/NetISO-README-cOz.txt`). It is bundled for one reason: the launcher only works with this exact build, and asking newcomers to find the right file elsewhere was the main obstacle to getting started. It remains entirely his work. If cOz or anyone holding rights to it would rather it not be distributed here, open an issue and it will be removed.

## License

NetISO Manager is released under the GNU GPL version 3: see the `LICENSE` file. You may use, modify and redistribute it, provided you keep this license and publish your source.
