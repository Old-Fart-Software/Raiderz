# Raiderz — HTML/JavaScript

The browser version of David W. Irish’s Raiderz game. **`Raiderz.html` is the canonical filename for all future updates.** Its current contents match the supplied `Raiderz_DONE4.html` exactly.

The game is a self-contained HTML file with inline JavaScript and styling. Open `Raiderz.html` in a modern browser and click or tap the game to start and enable audio. The game panel offers mouse, keyboard, joystick, and touch controls. No build step or package installation is required.

Original game credit: **David W. Irish, using Claude AI**. The original credits remain in the game. The native Swift iPhone app is maintained separately in [Raiderz-iOS](https://github.com/Old-Fart-Software/Raiderz-iOS).

## Imported source history

The three supplied snapshots were imported as successive versions of the same `Raiderz.html` path, making their changes visible in Git. These are import commits created on December 12, 2026; their timestamps do not represent the original development dates.

| Supplied filename | Version | Import commit |
| --- | --- | --- |
| `Raiderz_PHONE.html` | Original phone version | [897ac45](https://github.com/Old-Fart-Software/Raiderz/commit/897ac45a31c49bd0eb5f44a4d9794081766b03ed) |
| `Raiderz_Final2.html` | Final2 update | [1ce15f4](https://github.com/Old-Fart-Software/Raiderz/commit/1ce15f4076eb843edc9ec4811eecbb8a5c0db435) |
| `Raiderz_DONE4.html` | Latest supplied version | [b489def](https://github.com/Old-Fart-Software/Raiderz/commit/b489def77add664e86fbb195dd046629aa9afd3c) |

DONE4 adds eight-second red-shift warps, off-chart enemy reinforcements, revised engine/warp audio, and music cleanup.

## Linux desktop version (Python)

`raiderz.py` is a standalone Python/pygame port of `Raiderz.html` (Revision D.7) for Linux. It has the same gameplay, ships, sector map, cockpit, synthesized sound effects and music, and spoken alerts.

Requirements: Python 3.8+, `pygame` 2 and `numpy` (on Ubuntu/Debian: `sudo apt install python3-pygame python3-numpy`). Spoken alerts use `spd-say` (speech-dispatcher) or `espeak-ng` if either is installed.

```sh
./raiderz.py               # or: python3 raiderz.py
./raiderz.py --fullscreen
```

To add Raiderz to the applications menu (under Games) and put an icon on the desktop, run:

```sh
linux/install-launcher.sh
```

The script points the launcher at wherever this folder is; re-run it if you move the folder.

F11 toggles fullscreen, and Esc leaves it. Controls match the browser version: mouse, keyboard, joystick/gamepad (stick, button 1 fires, D-pad or W/S for speed), and touch on touchscreens. EXIT GAME closes the program. Sounds are generated when the game starts, which takes a second or two. When `Raiderz.html` changes, the Python port must be updated separately.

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
