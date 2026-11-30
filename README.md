# RealmShift (双界调律)

A first-person parkour adventure for Game Off 2026. A voice behind a sealed floodwall says the wind below Old North Bridge is still warm. Press Shift to step between two histories of the same city, grapple across gaps, and follow the sound to the bell tower.

[Download the Windows x64 game on itch.io](https://altheacallahan246-lang.itch.io/realmshift)

## Playing

Extract the ZIP and open `RealmShift.exe`. Select **开始新游戏** to start or **继续巡检** to continue. The game uses Simplified Chinese.

| Input | Action |
| --- | --- |
| WASD and mouse | Move and look |
| Space | Jump or leave a rail |
| Shift | Switch worlds after awakening the gauntlet |
| Right mouse | Grapple after unlocking the ability |
| Left mouse | Pulse nearby creatures to rebound or activate mechanisms |
| E | Read or interact |
| Tab | Show the route and current objective |
| Esc | Pause |

## Game source

This is the November 30 jam snapshot for Unreal Engine 5.8.1. The C++ in `Source/RealmShift` implements movement, world switching, encounters, saving, and the interface. `Content` contains the five map files, gameplay Blueprints, and Niagara systems. `Config` contains the Windows project settings. The authoring scripts and route files are in `Build`.

The separately distributed Windows download includes the meshes, textures, fonts, and audio needed to play. A checkout of this source snapshot alone lacks those assets.

Windows ZIP SHA-256: `874e8d05b4dfbf2f3e587b2215270b66c08bb13d394846a7e85be38ce7f6afca`.
