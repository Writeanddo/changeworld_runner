# RealmShift (双界调律)

A first-person parkour adventure for Game Off 2026. A voice behind a sealed floodwall says the wind below Old North Bridge is still warm. Press Shift to step between two histories of the same city, slide and wall-run across split architecture, grapple over chasms, and follow the sound to the bell tower.

[Download the Windows x64 game on itch.io](https://altheacallahan246-lang.itch.io/realmshift)

## Playing

Extract the ZIP and open `RealmShift.exe`. Select **开始新游戏** to start or **继续巡检** to continue. The game uses Simplified Chinese.

| Input | Action |
| --- | --- |
| WASD and mouse | Move and look |
| Space | Jump, wall-kick, or swing-jump during a grapple or rail ride |
| C, Left Ctrl, or Mouse 4 | Slide under low gates (press Space while sliding to slide-jump) |
| Shift | Switch worlds after awakening the gauntlet |
| Right mouse | Grapple to anchors or mount magnetic rails |
| Left mouse | Stun nearby threats on the ground, or spring-jump off them in mid-air |
| E | Read or interact |
| Tab | Show the route and current objective |
| Esc | Pause |

## Game source

This repository contains the Unreal Engine 5.8.1 source for `RealmShift`, including the five-stage Old North Bridge progression refactor, smooth zero-deadzone slide and cross-realm wall-run, high-tension grapple and smart arrival arrest, native Windows IME shielding during gameplay, and safe fall recovery.

The C++ in `Source/RealmShift` implements movement, world switching, encounters, clearance checks, saving, and the interface. `Content` contains the five map files, gameplay Blueprints, and Niagara systems. `Config` contains the Windows project settings. The authoring scripts and verification routes are in `Build`.

The separately distributed Windows download includes the meshes, textures, fonts, and audio needed to play. A checkout of this source repository alone lacks those binary art and audio assets.

Windows ZIP SHA-256: `01f524c3baef433387d988f5c936ef844f2e5a3ac1af5e3a46f0ad205a062a21`.
