# Raiderz — web and Python desktop game

David W. Irish’s Raiderz game, with a self-contained browser version and a standalone Python desktop port. The current game revision is **F1**. **`Raiderz.html` is the canonical filename for browser updates.**

The game is a self-contained HTML file with inline JavaScript and styling. Open `Raiderz.html` in a modern browser and click or tap the game to start and enable audio. The game panel offers mouse, keyboard, joystick, and touch controls. No build step or package installation is required.

Original game credit: **David W. Irish, using Claude AI**. The original credits remain in the game. Native apps are maintained separately in [Raiderz-iOS](https://github.com/Old-Fart-Software/Raiderz-iOS) and [Raiderz-Android](https://github.com/Old-Fart-Software/Raiderz-Android). See [HOW_TO_PLAY.md](HOW_TO_PLAY.md) for the player's guide.

## Imported source history

The three supplied snapshots were imported as successive versions of the same `Raiderz.html` path, making their changes visible in Git. These are import commits created on December 12, 2026; their timestamps do not represent the original development dates.

| Supplied filename | Version | Import commit |
| --- | --- | --- |
| `Raiderz_PHONE.html` | Original phone version | [897ac45](https://github.com/Old-Fart-Software/Raiderz/commit/897ac45a31c49bd0eb5f44a4d9794081766b03ed) |
| `Raiderz_Final2.html` | Final2 update | [1ce15f4](https://github.com/Old-Fart-Software/Raiderz/commit/1ce15f4076eb843edc9ec4811eecbb8a5c0db435) |
| `Raiderz_DONE4.html` | DONE4 snapshot | [b489def](https://github.com/Old-Fart-Software/Raiderz/commit/b489def77add664e86fbb195dd046629aa9afd3c) |

DONE4 adds eight-second red-shift warps, off-chart enemy reinforcements, revised engine/warp audio, and music cleanup.

## Python desktop version — Mac, Windows, and Linux

`raiderz.py` is a standalone Python/Pygame port of `Raiderz.html` (Revision F1). Graphics and audio are generated locally, except twenty-six sounds it loads from the `sounds` folder: the opening-screen music, the start of Beethoven's "Moonlight" Sonata (3rd movement) played as rock at a steady 168 BPM, 21 seconds, once each time the opening screen comes up (`title-music.wav`, made from `music/moonlight-sonata-3rd.mid` by `tools/make_title_music.py`, which needs `pip install mido`; without it the opening screen is silent); the victory music, Charpentier's Te Deum prelude played at double tempo as industrial rock: the tune on two sawtooth synths an octave apart, with power-chord guitars, bass and a rock drum kit (`win-music.wav`, made from `music/te-deum-prelude.mid` by `tools/make_win_music.py`, which needs `pip install mido`; without it the game plays its old synthesized fanfare); the music for losing, when your ship is destroyed or the last starbase is lost, Thoinot Arbeau's 1589 pavane "Belle qui tiens ma vie", moved from G minor to A minor and an octave lower than written, for sawtooth synths, electronic brass, violas, electric bass guitar and snare drums in a concert hall, played once (`loss-music.wav`, made from `music/arbeau-pavane-belle-qui-tiens-ma-vie.mid` by `tools/make_loss_music.py`, which needs `pip install mido`; without it losing is silent); a starbase being destroyed, three long alarm tones (`starbase-destroyed.wav`) with a male voice saying "A Starbase has been destroyed." (`voice-starbase.wav`); the two spoken warnings, "Fuel status critical!" and, lower, "Damage status critical!" (`voice-fuel.wav`, `voice-damage.wav`); the loss sequences' voices, "Hull integrity lost. Ship destroyed." when your ship is destroyed (`voice-hull.wav`), and "The last Starbase has been destroyed." then "The Federation has fallen." when the last starbase is lost (`voice-lastbase.wav`, `voice-fallen.wav`); the docking chime, a two-note "dong-ding" bell (`dock-bell.wav`, made by `tools/make_dock_bell.py`, NumPy only; without it two plain tones); the docking announcements, "Docking sequence initiated. ... Prepare to accept repair drone." (`voice-dockready.wav`, with a second's pause), "Fuel status full. Damage repaired." (`voice-repaired.wav`) and "It is now safe to depart." (`voice-depart.wav`; all nine voices recorded with the open-source eSpeak NG speech engine by `tools/make_voice_lines.py`, which needs `pip install espeakng_loader`; without them it uses the system's `spd-say` or `espeak`); the repair drone's tools, a power drill, a hammer driving a nail and an orbital sander (`drone-drill.wav`, `drone-hammer.wav`, `drone-sander.wav`, synthesized by `tools/make_drone_sounds.py`, NumPy only); your laser, a laser shot recording (`player-laser.wav`); the cockpit engine sound, a looped rocket-engine recording (`cockpit-engine.wav`); the warp sound, a jet fly-by (`warp-flyby.wav`); enemy fire, a rocket launcher (`enemy-fire.wav`); the rush of nearby enemy engines, a seamless 4-second loop (`enemy-whoosh.wav`); an enemy lighting its afterburners, a whoosh over a low bass rumble (`afterburner.wav`); a Hawk's laser hitting you, a laser impact recording (`laser-hit.wav`); the low-fuel warning, a recording of two falling beeps (`low-fuel.wav`, from the freesound community's "warning sound 6686"); and the damage-critical alarm, a recording of two harsh warning buzzes, looped (`damage-alarm.wav`, from Soundshelf Studio's "UI warning buzz 515667"). Without the player laser, the first three after it or the last two it falls back to its synthesized laser, hum, warp rush, enemy-fire beeps, two-note fuel tone and wailing siren; without the enemy engine and laser-hit sounds those are simply left out. `tools/make_enemy_sounds.py` makes `enemy-whoosh.wav` and `afterburner.wav` (NumPy only, the same files every run). `Raiderz.html` has its own built-in copies of all twenty-six (the three pieces of music as MP3s, to keep the file smaller). Browsers only allow sound after your first click or key press, so in the browser the opening music starts with your first click that doesn't launch a game. It also loads the space background pictures from the `backgrounds` folder next to `raiderz.py` (one picture per sector, cycling after each warp; without the folder it falls back to generated nebulae). Any JPEG or PNG in that folder is used, in number order (`Background2` before `Background10`, letter case ignored); each is shrunk to at most 1600 pixels wide and its edges are faded to black as it loads. The Python version does not need a browser, a web server, or the HTML file at runtime. `Raiderz.html` has its own built-in copies of the pictures (1600 pixels wide, edges already faded), so after changing the folder those copies have to be rebuilt for the browser version to match.

The opening screen's title, "Raiderz!" spray-painted like graffiti, is `art/title-logo.png`, made by `tools/make_title_logo.py` (NumPy and Pillow); `Raiderz.html` carries its own copy, and `raiderz.py` loads it from the `art` folder (without it, the title is plain red text).

The Mac/Windows setup uses **standard CPython 3.13**, with exactly two third-party Python dependencies pinned in [requirements.txt](requirements.txt): **Pygame 2.6.1** (window, input, fonts, SDL audio) and **NumPy 2.5.5** (graphics and sound synthesis). All other imports are Python standard-library modules. Binary wheels include the needed SDL libraries, so this setup does not require a compiler or a separate SDL installation.

Use **3.13**, rather than the default `python3` on this Mac, which is 3.14. Pygame 2.6.1 publishes regular CPython 3.13 wheels for Apple Silicon, Intel Mac, and Windows x64, but no CPython 3.14 wheels. A plain `pip install pygame` under 3.14 can attempt a source build and fail. See the [official Pygame downloads](https://pypi.org/project/pygame/2.6.1/#files) and [NumPy downloads](https://pypi.org/project/numpy/2.5.5/#files). The free-threaded Python build is outside this tested setup.

### macOS

Run these commands in Terminal. With [Homebrew](https://brew.sh/) installed, install Python 3.13, then create a project-local environment:

```sh
brew install python@3.13
cd ~/git-projects/Raiderz
python3.13 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install --only-binary=:all: -r requirements.txt
.venv/bin/python -m pip check
.venv/bin/python raiderz.py
```

If you already use [uv](https://docs.astral.sh/uv/), you can replace the Homebrew install and `python3.13 -m venv .venv` steps with `uv venv --python 3.13 --managed-python --seed .venv`, run from the repository. This downloads Python 3.13 if needed; run the same `.venv/bin/python -m pip ...` commands afterward. This was the interpreter setup used for the Mac validation below. Neither method changes your default `python3`.

For later launches, only these commands are needed:

```sh
cd ~/git-projects/Raiderz
.venv/bin/python raiderz.py
# Optional: start in a window instead of fullscreen
.venv/bin/python raiderz.py --windowed
```

The game starts fullscreen. On keyboards that reserve F11 for a macOS shortcut, use Fn/Globe-F11, or start with the `--windowed` option. Use Esc to leave fullscreen. Keep Terminal open while playing so any errors remain visible.

### Windows

Install **standard 64-bit CPython 3.13** from [python.org's Windows downloads](https://www.python.org/downloads/windows/), including the Python launcher when offered, then reopen PowerShell. These instructions target Windows x64; Windows ARM64 Python and the free-threaded build are not covered.

Open PowerShell in your Raiderz checkout, in the folder containing `raiderz.py` and `requirements.txt` (for example, `cd "$HOME\git-projects\Raiderz"`), then run:

```powershell
py -3.13 --version
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe raiderz.py
```

For later launches, open PowerShell in the same folder and run:

```powershell
.\.venv\Scripts\python.exe raiderz.py
# Optional: start in a window instead of fullscreen
.\.venv\Scripts\python.exe raiderz.py --windowed
```

No environment activation or PowerShell execution-policy change is needed. If `py` is unavailable, use the full path to your installed Python 3.13 `python.exe` for the first two commands. Do not double-click `raiderz.py` to diagnose a failure: the window may close before you can read the error.

### Linux

The Linux version uses the system Python (3.8 or newer) with the distribution's Pygame 2 and NumPy packages. No virtual environment or GitHub account is needed. To install it on a Linux computer, run these steps in a terminal.

**1. Install the requirements.** On Ubuntu, Debian or Mint:

```sh
sudo apt install git python3-pygame python3-numpy
```

On Fedora, use `sudo dnf install git python3-pygame python3-numpy`; on Arch, `sudo pacman -S git python-pygame python-numpy`.

**2. Download the game** into the home folder:

```sh
cd ~
git clone https://github.com/Old-Fart-Software/Raiderz.git
```

Without git, download the ZIP from the repository page (**Code** → **Download ZIP**) and unzip it; the folder is then called `Raiderz-main` instead of `Raiderz`.

**3. Check that it runs:**

```sh
cd ~/Raiderz
python3 raiderz.py
```

**4. Add the launcher.** To add Raiderz to the applications menu (under Games) and put an icon on the desktop, run:

```sh
~/Raiderz/linux/install-launcher.sh
```

The script is **Linux-only** and uses the system `python3` with the packages from step 1. It points the launcher at wherever the game folder is; re-run it if you move the folder.

To update to the newest version later, run `cd ~/Raiderz && git pull`. To play with nothing installed at all, open `Raiderz.html` in a web browser instead: it is a single file with the pictures and sounds built in.

Alternatively, use Python 3.13 with a virtual environment and `requirements.txt` as in the Mac setup, omitting the Homebrew step; the launcher script does not use that environment. If the recorded voice files are missing from `sounds`, spoken alerts fall back to `spd-say` (speech-dispatcher), `espeak-ng`, or `espeak` when one is installed. These speech tools are not required to launch or play.

The game starts fullscreen (add `--windowed` to start in a window). F11 toggles fullscreen, and Esc leaves it. Controls match the browser version: mouse, keyboard, joystick/gamepad (stick, button 1 fires, D-pad or W/S for speed), and touch on touchscreens. EXIT GAME closes the program. Sounds are generated when the game starts, which takes a second or two. The cockpit engine sound is a seamless 6.3-second loop cut from "Large Rocket Engine" by freesound_community on Pixabay; it plays faster, higher and brighter as speed rises, and `Raiderz.html` has the same loop built in. The warp sound is "F-106 Fly By" by freesound_community on Pixabay, mixed to mono with its abrupt ending faded out; the jet passes about 2.4 seconds in, as the red shift reaches full. Enemy fire is "Rocket Launcher" (Pixabay sound 307512), trimmed of its leading silence; enemies fire from 750 to 2600 units away, and its volume follows (750 / distance)^1.5: full at 750, about a third at 1500, a sixth at 2600. When `Raiderz.html` changes, the Python port must be updated separately.

### Dependency troubleshooting

- **`ModuleNotFoundError: pygame` or `numpy`:** run the install command using the same `.venv` Python used to launch the game. A separate global `pip` may install into a different interpreter.
- **`externally-managed-environment`:** use the `.venv` commands above; they keep game packages separate from Homebrew or OS Python. Do not use `sudo pip` or `--break-system-packages`.
- **`No matching distribution found`, SDL headers missing, or a compiler error:** check `.venv/bin/python --version` (Mac) or `.\.venv\Scripts\python.exe --version` (Windows). It must be standard Python 3.13 for this setup. Create a fresh environment with that interpreter if the existing `.venv` uses 3.14 or another incompatible build. The `--only-binary=:all:` install deliberately avoids compiling SDL/Pygame from source.
- **Missing `pip`:** run the environment's Python with `-m ensurepip --upgrade`, then repeat the install steps.
- **An old environment still fails after updating:** virtual environments are local and not portable between machines. Rename the old `.venv`, create a new one with Python 3.13, and reinstall `requirements.txt`.
- **No spoken alerts on Mac/Windows:** expected with the current speech implementation. Effects/music do not need a speech package. If audio initialization fails, the game continues silently; check the selected system output device.

### Validation — December 14, 2026

Tested on **macOS 26.7.3, Apple Silicon**, using **CPython 3.13.18, Pygame 2.6.1, and NumPy 2.5.5** in a fresh virtual environment. Both packages installed from binary wheels, and `pip check` found no broken requirements. The actual Cocoa game window rendered the title and flight scenes; Space started a game, firing worked, and P paused/resumed play. Starting with `--fullscreen`, leaving fullscreen with Esc, and toggling it with F11 also passed. SDL audio initialized at 44.1 kHz, 16-bit stereo, and the game generated all eight effects, eleven engine loops, twenty blips, twelve impact crackles, and both music tracks without errors.

The same pinned requirements also downloaded successfully as **Windows x64 CPython 3.13 wheels**, including dependency resolution. Windows game execution has not been tested on a Windows machine; the Mac run does not establish Windows audio, input, or fullscreen behavior.

## Laser hit requirements

The browser and Python versions use the same durability. The native mobile apps use one successful laser hit for every ship type.

| Ship | Python / JavaScript | iPhone / Android |
| --- | --- | --- |
| Raider | 3 hits | 1 hit |
| Hawk | 5 hits | 1 hit |
| Striker | 7 hits | 1 hit |

Ship point values and enemy missile damage keep their existing values. The regression checks spawn each ship with its configured health, confirm it survives until the required hit, and check the kill score, sector counter, and clear bonus.

## Sector-counter checks

Sector diamonds and the charted-enemy HUD update after **each destroyed ship**, including partial fleet losses. Nonfatal hits leave the count unchanged. Destroyed ships stay removed when you warp away and return. The final ship is removed even if the player dies in the same frame; death still takes priority over victory and the sector-clear bonus.

The four-platform fix and its regression checks are described in [tests/README.md](tests/README.md), with commands to repeat the checks. The Python dependencies above are sufficient for the Python tests; the browser regression tests additionally use Node's built-in test runner.

## Record the next update

Start in the repository and get the latest committed version:

```sh
cd ~/git-projects/Raiderz
git pull --ff-only
```

Replace `Raiderz.html` with the updated game, keeping that filename. Review the differences, then commit and push:

```sh
git diff -- Raiderz.html
git add Raiderz.html
git commit -m "Describe this update"
git push
```

Git retains the previous versions, so each new update can use the same filename.

## Inspect changes

```sh
git log --follow --oneline -- Raiderz.html
git log -p -- Raiderz.html
```

The repository is private under **Old Fart Software**. Its remote is `https://github.com/Old-Fart-Software/Raiderz.git`, and its main branch is `main`.

## Shared mobile engine audio

The iPhone and Android apps bundle the Python engine mix as eleven four-second, 48 kHz mono PCM loops. The exporter uses the existing `amb_loop()` synthesis, cyclic filters, and a shared fixed noise seed so neighboring throttle levels blend smoothly. Mobile apps load these files locally; Python and NumPy are only needed when regenerating them during development.

From this repository, regenerate both banks with the project virtual environment:

```sh
.venv/bin/python tools/export_engine_audio.py --output ../Raiderz-iOS/Raiderz/Engine
.venv/bin/python tools/export_engine_audio.py --output ../Raiderz-Android/app/src/main/assets/engine
```

`manifest.json` records the source revision/hash, generator hash, file checksums, and signal levels. Both mobile copies must match. Run the Python regression suite to check reproduction, waveform format, clipping, and loop boundaries.
