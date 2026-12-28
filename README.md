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

## How to Run (One-Click Automatic)

1. Click **`<> Code` → `Download ZIP`** on GitHub and extract it (or `git pull` if you cloned it).
2. Double-click **`PLAY.bat`** in the main folder!
   - It **automatically finds Godot 4** on your PC (or **auto-downloads portable Godot 4.8** if you don't have it installed).
   - It **automatically imports** all 3D models, textures, and scripts on first run (or after an update) with live progress.
   - Then it launches straight into the game — zero manual setup or pressing F5!
3. Scan the **QR code** from any phone on the same Wi-Fi network — or click **`+ TEST ON PC (WASD)`** and **`+ BOT`** in the lobby to jump right in!

*(Prefer opening manually? You can still open `godot_project/project.godot` in Godot 4.8 and press `F5`.)*

## Project Structure

- `godot_project/` — Complete Godot 4 project (`scenes/`, `scripts/`, `web/controller.html`, and all 122 `.glb` models under `assets/`).
- `blender_scripts/` — Python scripts used to procedurally build and export the tanks, arena props, projectiles, and companion mini-tanks in Blender 5.3.

## License

Licensed under the [MIT License](LICENSE) — free to download, fork, copy, and modify your own version!
