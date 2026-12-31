# Raiderz player's guide

December 13, 2026 · David W. Irish

## Your mission

Destroy every enemy fleet in the galaxy before the enemy destroys all of your starbases. You fly a starfighter in first person, hunt fleets sector by sector across an 8 × 8 map, and dock at starbases to refuel and repair.

- **You win** when every enemy fleet is gone, including fleets that have not yet arrived on the map.
- **You lose** when your ship reaches 100% damage, or when the enemy destroys your last starbase.

Win or lose, the game ends with a short sequence while its music plays. You can't steer, fire or change speed, and the summary appears a line at a time. You can click or press Space to go back to the opening screen once the whole summary is up, about 9 seconds in.

- **Victory:** the ship coasts on while the last explosion fades. Once it has burned out, the victory music starts and the summary begins: "Congratulations!", the starbases you saved and your score.
- **Ship destroyed:** a white flash, and the alarms cut out. The wreck tumbles through its own debris and sparks, any enemies left still flying round it, while the cockpit readouts flicker and die one by one, and a voice says "Hull integrity lost. Ship destroyed." Then come how many enemy ships you destroyed, how many starbases still stand, and your score.
- **Last starbase destroyed:** a voice announces "The last Starbase has been destroyed." The sector map lights up each lost starbase in red while the enemy fleets close in. Your ship powers down and drifts to a stop. Then "The Federation has fallen", how many enemy ships you destroyed, and your score.

Each game starts with 2 to 4 starbases near the middle of the map and enemy fleets of 2 to 4 ships each. How many fleets depends on the skill level: 12 at levels 1 to 6, 15 at 7 to 9 and 20 at level 10. So does how many of them are big 4-ship fleets: a third at levels 1 to 3, half at level 4, rising to three quarters at level 8 and above. The rest are split evenly between 2-ship and 3-ship fleets.

## Starting the game

Raiderz is a single web page, `Raiderz.html`, that runs in any modern browser with nothing to install. Turn your sound on: much of the game's information comes through audio.

1. Open `Raiderz.html` in your browser. The title screen shows **RAIDERZ** and the revision number.
2. Pick a control mode with the buttons in the control panel on the right: **Joystick**, **Mouse**, **Keyboard** or **Touch**. Mouse is selected at first.
3. Click the cockpit view, tap it, or press **Space** to launch. The opening-screen music stops as the game begins.

   In the browser version, right after the page opens, the prompt says **CLICK OR TAP FOR SOUND**: browsers don't allow sound until you click, tap or press a key, so that first click, tap or Space turns the sound on and starts the opening music. The prompt then changes to **CLICK OR TAP TO LAUNCH**, and the next one starts the game.

After a win or a loss, click, tap or press Space to return to the title screen, then launch again for a new game.

**On a phone or tablet:** hold the device sideways. Tapping the view on the title screen starts the game in Touch mode. On Android, the game goes full screen on your first tap. On an iPhone or iPad, open the game in Safari, tap **Share**, then **Add to Home Screen**, and launch it from the new icon to play full screen.

## Controls

Choose a control mode in the control panel at any time; the highlighted button is the active mode. Space always fires, and **W** and **S** always change speed, whichever mode you pick.

| Action | Mouse | Keyboard | Joystick | Touch |
| --- | --- | --- | --- | --- |
| Steer | Move the mouse away from the center of the view | Arrow keys | Move the stick | Drag one finger anywhere in the view |
| Fire lasers | Hold the left mouse button, or Space | Hold Space | Button 1, or Space | Automatic when an enemy is in front of you |
| Speed up | W | W | W or D-pad up | **+** button at the right edge of the view |
| Slow down | S | S | S or D-pad down | **−** button at the right edge of the view |

Speed runs from 0 (stopped) to 10 (fastest), one step per press.

**Controls in every mode**

- **P**, or the **Pause** button, pauses and resumes the game.
- **Exit game**, on the opening screen, closes Raiderz. Your browser may not let it close the tab; if not, close the tab yourself.
- **Abort** takes the place of Exit game while you play. It ends the current game at once and goes back to the opening screen, where the button is Exit game again.
- The mouse or a tap always works in the control panel: the sector map, Pause, Exit game or Abort, and the mode buttons.

**Mode notes**

- **Mouse:** the farther the pointer is from the center, the faster you turn.
- **Keyboard and Joystick:** the mouse does not steer or fire; use it only in the control panel.
- **Joystick:** your browser notices a controller only after you press a button or move the stick. Click **Reverse Y-axis** to flip up and down, for a flight-style stick where pulling back climbs.
- **Touch:** where your finger first lands becomes the center; drag from there to steer and lift to stop turning. Tap the speed buttons with a second finger.

## Reading the screen

The screen has two parts: the cockpit view on the left, where you fly and fight, and the control panel on the right, which holds the map and your ship's status.

**Cockpit view**

- **The sky:** distant fixed stars of many colours and brightnesses all round you, with small faint nebulae among them, and in each sector a deep-space picture blended into them. They're so far away that they turn as you turn but never come closer, whether you're flying, fighting or docking. Only a warp moves them: they stream toward you with the near stars, out past the edges, then spread back out from the middle to their places as you arrive. The streaking stars nearby show your speed.
- **Targeting reticle:** the green crosshair in the center. Your lasers fire straight at it.
- **Target brackets:** red corner brackets around the enemy you are targeted on, the one closest to straight ahead.
- **Front radar** (upper left) and **rear radar** (upper right): dots show enemies ahead of and behind you. A dot left of center is to your left, and one above center is above you; the rear radar is drawn as if you were looking back. Hawks are orange, Raiders red and Strikers yellow, your current target has a white ring, and a starbase is a yellow circle.
- **Dials** on the dashboard: SPD (speed), ENG (energy), FUEL and DMG (damage). The FUEL needle turns red at 25% or less, and the DMG needle above 50%.
- **Status lights:** flash for high damage, low fuel, a target locked, a starbase in the sector and laser fire.

**Control panel, top to bottom**

| Item | What it shows |
| --- | --- |
| Sector map | The 8 × 8 galaxy: enemy fleets, starbases and your position |
| Pause and Exit game / Abort | Pause or resume the game; on the opening screen, close Raiderz; during a game, Abort ends it and goes back to the opening screen |
| Control mode buttons | Joystick, Reverse Y-axis, Mouse, Keyboard, Touch, with a short hint below |
| Skill level | **−** and **+** set the skill level from 1 to 10 before you launch; it can't be changed during a game. Each level makes the enemies a little tougher: more laser hits to destroy, more speed, faster fire, and more dodging and afterburners. The table under **Enemy ships** gives every level |
| Energy, Fuel, Damage bars | Each from 0 to 100% |
| Speed, Score, Sector, Enemies | Your speed out of 10, your points, where you are, and enemy ships on the map; a **+** after the count means more fleets are waiting off the map |
| Target readout | The targeted ship's type, its points, its distance and its X, Y, Z position from you |
| Starbase distance | Shown when a starbase is in your sector |
| Alerts | Red warning messages (see Warnings and alerts) |

## Getting around

You travel between sectors by warping: click any sector on the map to jump there, as long as you have the fuel.

**Sector map symbols**

- **Red diamond with a number:** an enemy fleet; the number is how many ships it has.
- **Yellow circle:** a starbase.
- **Green square:** your current sector.

**Warping**

1. Point at a sector. The top of the panel shows the warp cost, in red with "LOW" if you can't afford it.
2. Click the sector. If you don't have enough fuel, a message tells you how much you need.
3. The warp takes about 8 seconds. The view shifts to red as the engines rev up, holds at full warp for about 3 seconds, then fades back to normal as you arrive. Your targeting reticle stays green throughout.

A warp costs 3% fuel plus 3% for each sector of distance: about 6% to a neighboring sector, 7% diagonally, and up to 33% across the whole map.

Flying also burns fuel slowly, faster at higher speeds: at speed 10 you use about 6% a minute. If fuel runs out, your ship stops and you cannot warp, so keep enough in reserve to reach a starbase.

Each warp gives the enemy fleets a chance to move one sector. How often a fleet moves depends on its size: see How fleets move, under Starbases.

## Combat

When you warp into a sector with an enemy fleet, its ships close in and attack. Destroy every ship in the sector to clear it.

**Lasers and energy**

- Your green lasers fire about 9 shots a second while you hold the fire control, alternating between the left and right guns.
- Each shot flies straight along the path it was fired on and does not bend if you turn afterwards, so lead moving targets.
- Each shot uses 0.9% energy, and energy recharges at 7% a second. You need at least 1% to fire, so holding fire for a long time slowly drains it.
- Each hit knocks off a piece of the enemy ship, and damaged ships trail debris and sparks.

**Enemy ships**

| Ship | Points | Laser hits to destroy (skill 1 to 10) | Speed (skill 1 to 10) | Damage per shot | Description |
| --- | --- | --- | --- | --- | --- |
| Hawk | 100 | 2 to 12 | 4 to 9 | 1% a laser bolt | White, boxy and slow to turn; the slowest and most common ship. Fires twin red lasers instead of missiles: weak, but rapid |
| Raider | 200 | 1 to 6 | 5 to 10 | 20% | Dark wedge with a red stripe; the quickest to turn, and fires most often |
| Striker | 300 | 3 to 18 | 7 to 12 | 30% | Gray fighter with four swept-forward wings; the fastest, toughest and most dangerous |

Enemy speeds use the same steps as your speed dial: a Hawk at skill level 1 flies at speed 4, a Striker at skill level 10 at speed 12, beyond your top speed of 10.

**How the skill level changes the enemies**

The skill level also sets how many enemy fleets you face: 12 at levels 1 to 6, 15 at 7 to 9 and 20 at level 10.

| Skill | Hawk hits | Raider hits | Striker hits | Hawk speed | Raider speed | Striker speed | Rate of fire | Dodges about every |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 2 | 1 | 3 | 4.0 | 5.0 | 7.0 | 1.00× | 3.2 s |
| 2 | 3 | 2 | 5 | 4.6 | 5.6 | 7.6 | 1.11× | 2.7 s |
| 3 | 4 | 2 | 6 | 5.1 | 6.1 | 8.1 | 1.22× | 2.4 s |
| 4 | 5 | 3 | 8 | 5.7 | 6.7 | 8.7 | 1.33× | 2.1 s |
| 5 | 6 | 3 | 10 | 6.2 | 7.2 | 9.2 | 1.44× | 1.9 s |
| 6 | 8 | 4 | 11 | 6.8 | 7.8 | 9.8 | 1.56× | 1.7 s |
| 7 | 9 | 4 | 13 | 7.3 | 8.3 | 10.3 | 1.67× | 1.6 s |
| 8 | 10 | 5 | 15 | 7.9 | 8.9 | 10.9 | 1.78× | 1.5 s |
| 9 | 11 | 5 | 16 | 8.4 | 9.4 | 11.4 | 1.89× | 1.4 s |
| 10 | 12 | 6 | 18 | 9.0 | 10.0 | 12.0 | 2.00× | 1.3 s |

Each level adds the same small step, so the game gets harder evenly from skill 1 to skill 10. Speeds use the steps of your speed dial (your top speed is 10). Lighting afterburners also gets more frequent, up to 2.5 times as often at skill 10.

Hawks and Raiders each make up about 40% of enemy ships, and Strikers about 20%.

**How enemies fight**

- Each ship flies straight at you and fires when its nose points at you within range. Hawks fire pairs of red laser bolts, one from each pod, with a high double zap: a pair about every third of a second while lined up on you (faster at higher skill levels). Each bolt does only 1% damage, but they add up quickly. The bolts fly twice as fast as missiles, straight at where you are when they fire, so keep moving and turning to make them miss. Raiders and Strikers fire missiles with a rocket-launcher whoosh.
- When a ship gets close, it breaks away for 2 to 3 seconds, then turns back for another run.
- While a ship is in front of you and within range, it dodges: it swerves and speeds up or slows down at random moments. At skill level 1 it changes about every 3 seconds; at level 10, about every 1.3 seconds.
- Now and then a ship you are chasing, or one you have just hit, lights its afterburners. For up to 2 seconds it speeds up to nearly twice its speed and turns hard in one direction, trailing a longer white-hot plume. It can't burn again for 5 seconds. Higher skill levels burn sooner after that wait.
- Enemy engines glow and flicker, and flare brighter whenever a ship speeds up. When a ship comes within about 1300 units you hear the rush of its engines, louder as it closes, from its side of the view, higher in pitch as it comes at you and lower as it pulls away. An afterburner lights with a whoosh and a low rumble.
- A laser or missile hit adds its damage to your Damage bar, shakes the view and flashes it red. A laser bolt hits with a crackling laser impact and shakes the view less; a missile explodes. At 100% damage your ship is destroyed.
- Each time your damage passes another 20% (20, 40, 60, 80%), something in the instrument panel shorts out: a burst of crackling electrical sparks with blue-white flashes, then smoke curling up from the spot, for a few seconds. After repairs it starts counting again.

## Starbases

Starbases are your only way to refuel and repair, and losing all of them loses the game.

**Docking**

1. Warp to a sector with a yellow circle on the map.
2. Find the station: a slowly rotating double ring, marked by a yellow circle in the view and on the radars. The panel shows its distance.
3. Fly within 200 units of its center and **come to a full stop** (speed 0). Docking doesn't start while you're still moving.
4. A chime rings (dong-ding), and a voice says "Docking sequence initiated." and, a second later, "Prepare to accept repair drone."
5. A round iris door in the end of the station's hangar pod, on the side facing you (each pod's drum is marked EARTH FEDERATION STARBASE, with the base's number, 01 to 04, in white on black), spirals open, and as the opening widens you see into the lit drone bay behind it, with the drone waiting inside. The repair drone flies out, and the door shuts behind it. The drone is a small six-sided grey pod with a hazard-striped band at the back, a blue sensor lens in front, red and green running lights, hatches and vents, and six jointed arms folded along its sides: a power drill, a circular saw, two hands, a welding torch and a claw. Each side carries a plate reading REPAIR DRONE in blocky 1970s computer lettering, with the drone's number (1 to 12, a different one at each starbase) in white on black.
6. It flies up to you, unfolds its arms and works on the ship: the arms reach and sway, the drill and saw spin and throw sparks, the torch flashes blue, the fingers flex and the claw grips, with the sounds of its tools: a power drill whirring, a hammer driving nails and a power sander, among electric buzzes and whirs. It starts in the middle of your window, then glides from place to place round the very edges of it to work on different parts of the ship: along the bottom, then out at the far left or right, a top corner or the top, and so on, taking turns. At each place it leans its arms out past the edge of the window, so it looks like it's working on several things at once. How many times it moves depends on your damage when you docked: 3 times from 25% damage, 5 times from 50%, 8 times from 75% (below 25% it stays in the middle). Fuel and damage come back a little at a time as it goes.
7. Fuel fills to 100% and damage drops to 0. A rising tone plays, and the message "Fuel status full. Damage repaired." appears and a voice says it.
8. The drone folds its arms, turns slowly round, and the hangar door opens again. The drone flies home, lines up with the door and goes back into its bay, and the door shuts.
9. A second chime, and "It is now safe to depart." You're free to fly again.

From the first chime to "It is now safe to depart." (about 35 seconds with light damage, up to about a minute with heavy damage) you can't steer, change speed or warp. To dock again, fly more than 260 units away, then come back. Your lasers are offline while you are in a starbase sector.

**How the enemy destroys starbases**

- A starbase is destroyed only when enemy fleets fill **all 8 sectors around it**, diagonals included. Destroy any one of them and the starbase is safe again until the gap is filled.
- That takes at least 8 fleets. Every skill level starts with at least 12, so every starbase is at risk.
- No starbase can be destroyed before your 6th warp.
- If you are fighting a fleet in a sector next to a starbase, that starbase is safe until you clear the sector.

**How fleets move**

- How often a fleet moves depends on its size: a fleet of 4 ships moves one sector on every warp, a fleet of 3 on every second warp, and a fleet of 2 on every third warp.
- The fleets gang up on one starbase at a time, the one with the fewest empty sectors around it. Each fleet heads for the nearest empty sector next to that starbase and parks there. The fleets work together. If one is blocked, the fleets already parked around the starbase slide along to open a sector for it, or a fleet in the way steps aside. If none of them can move, it waits for the next warp.
- Fleets never merge, never share a sector and never enter a starbase's sector.
- No more than 10 fleets are on the map at once. The rest wait just off the edge and move in as fleets leave the map or are destroyed.

## Warnings and alerts

The game warns you by sight and sound, so you can react without watching the panel.

| Alert | When it happens | What you see | What you hear |
| --- | --- | --- | --- |
| Damage level critical | Damage above 50% | "DAMAGE LEVEL CRITICAL" blinking red at the top of the view and "Damage level critical!" in the panel; DMG CRITICAL on the cockpit display; DMG needle turns red | A repeating double warning buzz until you repair, and on every 5th buzz (about every 6 seconds) a lower voice saying "Damage status critical!" |
| Fuel status critical | Fuel at 25% or less | "FUEL STATUS CRITICAL" blinking red at the top of the view and "Fuel status critical!" in the panel; FUEL CRITICAL on the cockpit display; FUEL needle turns red | A double warning beep every 2 seconds, and on every 5th beep (every 10 seconds) a voice saying "Fuel status critical!" |
| Starbase destroyed | Enemy fleets destroy a starbase | "Starbase Destroyed!" in red for 5 seconds | Three long alarm tones, and a male voice saying "A Starbase has been destroyed." |
| Lasers offline | You are in a starbase sector | "LASERS OFFLINE - STARBASE SECTOR" in yellow at the top of the view | Nothing |

When damage and fuel are both critical, the two voices take turns: one never starts while the other is still speaking.

The damage and fuel warnings stop as soon as you dock at a starbase. The spoken warnings are recordings built into the game, so they sound the same on every device.

## Scoring and tips

You score 100 points for each Hawk, 200 for each Raider and 300 for each Striker, plus a 250-point bonus for every sector you clear. When you destroy the last fleet you also get 1,000 points for each starbase still standing. Each starbase you lose costs you 1,000 points, though your score never drops below zero.

**Tips**

- Watch the map before you warp. When fleets are closing in around a starbase, breaking just one of them out of the ring saves it.
- Hunt the big fleets first: a 4-ship fleet moves on every warp, while a 2-ship fleet moves only on every third.
- Keep enough fuel to reach a starbase. Docking also repairs all damage, so it is worth a trip when you are above 50%. Clear the starbase's sector of enemies first, since you can't move while docking.
- Take Strikers seriously. Four of their missiles will destroy you, and they take 3 laser hits at skill level 1, rising to 18 at skill level 10.
- Use the radars. A dot on the rear radar means something is behind you; turn to face it before it lines up a shot.
- Lead moving targets, since your laser shots keep their original path.
- Ease off the trigger if your energy runs low; it recharges in a few seconds.
