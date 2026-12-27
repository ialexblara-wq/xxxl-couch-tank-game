# XXXL Couch Tank Game

A 2.5D couch multiplayer tank arena game built with **Godot 4.8**, **Blender 5.3**, and an **embedded smartphone WebSocket controller** — scan a QR code on the lobby screen to join from any phone over local Wi-Fi with zero app install.

## Features

- **10 Playable Modular 3D Tanks** (`Hull`, `Turret`, `Barrel`, `Muzzle` rigs with embedded PBR textures):
  - **Infantry:** Cowboy, Pyro, Slugger
  - **Scout:** Ninja, Spectre, Boomer
  - **Destroyer:** Artillery, Atomic, Toxic, Burster
- **5 Balanced Special Ammo Types:** AP-Slugs, Shrapnel/Flak, Thermite, Heavy Breacher, Ricochet Discs.
- **Unique Supers & Ultras:** 4-tier Ultra charging (kills + shell hits) with round carry-over in Last Tank Standing, plus Burster's live radar CLI Air Volley!
- **4 Match Modes:**
  - **Last Tank Standing** (BO3 / BO5)
  - **Deathmatch** (Timed)
  - **King of the Hill** (Rotating control zones)
  - **Co-op Zombies Wave Defense** — Shamblers, Runners, Brutes, Spitters, an in-match **Phone Shop** (destructible Sandbags, upgradeable 4-tier Gatling / Flame / Laser turrets), **AI Friend** teammate bots, and **4-tier branching Companion Mini-Tanks** (*M5 Stuart → M60 Patton → 1984 M1 Abrams → AbramsX or Ultimate Bradley*)!
- **Embedded Phone Controller:** Local HTTP (`:8080`) + WebSocket (`:8081`) server hosted right inside Godot 4. Supports **PRO** hold-drag aim pads with live projector reticles and beginner **SIMPLE** auto-fire/auto-aim mode, haptic vibration, and optional split phone-fire SFX.
- **2 Asymmetric Maps:** `Industrial Yard` and `Scorched Battlefield` with 3-state destructible cover (`intact → cracked → rubble`) and mid-match prop regeneration.
- **6-Tier Lighting Presets:** `NO LIGHTING`, `LOW`, `MEDIUM`, `HIGH`, `ULTRA`, `PC KILLER` (`F1–F6` live hotkeys).
- **122 Embedded `.glb` Assets:** 10 tanks, 70 modular arena prop variants, 37 projectiles/pickups/ability props, and 5 companion mini-tanks.
- **Procedural Audio:** 37+ in-memory WAV sound effects with zero external audio files required.

## How to Run

1. Install **Godot 4.3+** (built & tested with **Godot 4.8-stable**).
2. Open `godot_project/project.godot` in Godot and let it import the embedded `.glb` assets on first launch.
3. Press **Play (`F5`)** (or run `godot_project/run_game.bat` on Windows after updating the Godot path).
4. Scan the **QR code** from any phone on the same Wi-Fi network — or click **`+ TEST ON PC (WASD)`** and **`+ AI FRIEND`** in the lobby to jump right in!

## Project Structure

- `godot_project/` — Complete Godot 4 project (`scenes/`, `scripts/`, `web/controller.html`, and all 122 `.glb` models under `assets/`).
- `blender_scripts/` — Python scripts used to procedurally build and export the tanks, arena props, projectiles, and companion mini-tanks in Blender 5.3.

## License

Licensed under the [MIT License](LICENSE) — free to download, fork, copy, and modify your own version!
