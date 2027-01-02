# Sector-counter regression checks

The sector diamond must show the number of living ships in that fleet after every kill. A nonfatal hit must not reduce it. The charted-enemy HUD uses the same fleet lists; `+` continues to indicate off-chart reinforcements.

Python and browser JavaScript previously retained the original fleet until the sector was cleared. They now store the surviving ship types immediately. They also skip enemies already destroyed by another laser in the same frame. All four engines now clear the final ship from the map even when the player dies in that frame, while retaining the loss outcome and suppressing the sector-clear bonus on death.

Each engine has six matching counter regression scenarios:

1. Three sequential kills show **3 → 2 → 1 → cleared**, and the HUD total follows.
2. A nonfatal hit leaves the count unchanged.
3. Multiple lasers in one frame count each destroyed ship once.
4. Leaving and returning to a partially cleared, stationary fleet preserves its survivors.
5. A cleared sector stays empty after returning; its 250-point clear bonus is awarded once.
6. The last kill still clears the map when the player dies in that frame; death remains a loss and does not earn the clear bonus.

The travel fixtures put the fleet next to a base so normal fleet movement does not change its sector during the test. Other charted and off-chart fleets remain present to check HUD totals and avoid an unrelated campaign victory.

Python tests call the real Pygame panel renderer and capture its text calls. Browser tests execute the actual inline script from `Raiderz.html` in Node's VM, with browser I/O stubbed, and check the text emitted by the real panel renderer. Native tests exercise actual laser collisions and assert the fleet counts and HUD labels consumed by both native map renderers.

## Ship durability

An additional test in each engine spawns all three ship types with their actual configured health and fires successful laser hits through the real collision code. Python/JavaScript use base hits of Hawk 2, Raider 1, and Striker 3, times 1 at skill level 1 rising evenly to times 6 at skill level 10, rounded (checked at skill levels 1, 4 and 10); iPhone/Android use one hit for every type. The test verifies no premature kill or score award, then checks the counter and ship points plus the sector-clear bonus on the final hit. The six counter-only scenarios use controlled health to isolate their individual edge cases.

## Enemy speed and the How To Play screen

`test_enemy_motion.py` checks the Python version only. It flies each ship type in a straight line at skill levels 1, 5 and 10 and checks its speed: Hawk 4 to 9, Raider 5 to 10 or Striker 7 to 12 from skill 1 to 10, in even steps, at 100 units a second per step (the steps of the player's speed dial). It also starts games at several skill levels and checks the number of enemy fleets, on the map and still off it: 12 at skill 1-6, 15 at 7-9 and 20 at 10. And it opens the How To Play screen, whose cockpit picture draws enemy ships without their in-flight state.

`test_win_sequence.py` also checks the Python version only. It destroys the last enemy and checks the victory sequence: the victory music and summary wait until the last explosion has burned out, and start then; the summary appears a line at a time, 2 seconds apart, each line with one explosion sound; the ship keeps coasting while steering, speed keys and pausing do nothing; and clicking or pressing Space to continue works only once the whole summary is up. It also checks that the opening screen, after a game, puts the background picture straight ahead and drifts the ship forward at speed 3 without steering. And it checks the two loss sequences: losing, whether the ship is destroyed or the last starbase is lost, starts the loss music; when the ship is destroyed the wreck tumbles out of your control, any enemies left keep flying round it without firing, the voice speaks once, and the summary appears a line at a time, 2 seconds apart, each with a far-off explosion; when the last starbase is lost the ordinary starbase alarm is left out, the lost starbases light up on the map one by one, each with a low tone, the ship powers down to a stop, and the two voices speak in turn; and after either, clicking or pressing Space to continue works only once the whole summary is up.

## Run the Python and browser checks

From the repository, after installing the Python dependencies as described in the main README:

```sh
.venv/bin/python -m unittest discover -s tests -p 'test_*.py' -v
node --test tests/sector-counts.test.cjs
```

On Windows, use `.\.venv\Scripts\python.exe` in place of `.venv/bin/python`. The Python tests use SDL's dummy display/audio drivers and do not open a window. Node is needed only for these JavaScript checks; browser gameplay still requires no Node/npm installation. There are no npm test dependencies.

## Native checks

The corresponding tests live in `GameModelTests.swift` in Raiderz-iOS and `GameModelTest.kt` in Raiderz-Android. Run the iOS scheme's tests in Xcode, or:

```sh
xcodebuild -project Raiderz.xcodeproj -scheme Raiderz \
  -destination 'platform=iOS Simulator,name=iPhone 18 Pro Max' \
  -derivedDataPath .build-counters -parallel-testing-enabled NO \
  CODE_SIGNING_ALLOWED=NO test
```

For Android, use the JDK supplied by Android Studio and an available emulator:

```sh
./gradlew :app:testDebugUnitTest :app:assembleDebug :app:lintDebug
./gradlew :app:connectedDebugAndroidTest
```

## Sector-counter validation — December 14, 2026

| Version | Passing checks |
| --- | --- |
| Python | 6 regression tests; CPython 3.13.18, Pygame 2.6.1, NumPy 2.5.5 on Mac |
| Browser JavaScript | 6 regression tests; actual inline game script under Node 26.13.0 |
| iPhone | 37 rule tests and 5 UI tests on iPhone 18 Pro Max / iOS 27.2 |
| Android | 30 JVM tests and 13 emulator tests on Medium Phone API 37.0 |

Android debug builds and lint also passed with zero lint errors and the existing fixed-orientation warning. The Android UI run used software graphics, 4 GB RAM, and four cores, after the iPhone simulator run completed; this avoided system-UI startup ANRs seen with concurrent cold boots on this Mac.

Before the fix, the kill-count cases reproduced **3 instead of 2** in Python and JavaScript, and the simultaneous-death case reproduced **1 instead of 0** in every engine. The corrected incoming-bolt case retains a loss and the ship's kill points, with no sector-clear bonus.

## Durability validation — December 14, 2026

The updated durability checks passed on all four engines: **7 Python tests**, **7 browser JavaScript tests**, **38 iPhone model/regression tests on the simulator**, and **31 Android JVM tests**. The Android debug build and lint also passed, with zero lint errors and the existing fixed-orientation warning. Each durability test checks all three ship types using freshly spawned, configured health; counter-only cases continue to use controlled health for their individual edge conditions.

`test_cockpit_fx.py` checks the sparks and smoke from the instrument panel: one short each time damage passes another 20%, each running until its sparks and smoke have died away, and the count starting over after repairs.

`test_sounds.py` checks that every synthesized sound in the Python version renders, and that its sound system (on SDL's dummy audio driver, so no sound card is needed) prepares them all along with the recorded voices, the docking chime and the music. One broken sound stops all the rest from being prepared and leaves the game silent, so this test catches that.

`test_starbase_look.py` checks the starbase's and the drone's lettering and shading in the Python version: every letter used on the name plates has a rounded outline; the starbase's name and number (01 to 04) land on its hangar pods' drums, each piece cut to the panel it falls on; the drone's plate gets its REPAIR DRONE lettering and number; and the starbase has a smooth-shading normal at every corner of every face.

`test_fleets_and_docking.py` checks the Python version only:

- Fleets move by size: 4 ships on every warp, 3 on every 2nd, 2 on every 3rd. They park next to a starbase.
- A starbase falls only when fleets fill all 8 squares around it.
- No more than 10 fleets are on the map, and they do surround a starbase.
- A blocked fleet gets room instead of going round: fleets parked around a starbase slide along to open a square for it.
- Starbases start at least two squares apart.
- The share of 4-ship fleets goes from a third at skill 1 to 3, to half at 4, to three quarters at 8 and above.
- Docking doesn't start while the ship is moving or more than 200 units from the starbase. Once you stop within 200, the whole sequence runs in order: a chime and "Docking sequence initiated...", the hangar door opening, the drone coming out (the door shut while it works), the repair noises, the drone working at 6 places round the window for 60% damage with fuel and damage coming back as it goes (and 1, 4, 6 or 9 places for each band of damage), fuel and damage restored with "Fuel status full...", a slow turn (no sudden jump), the door open again for the drone to go in, a second chime and "It is now safe to depart.". Steering and speed stay locked the whole time and work again afterwards.
