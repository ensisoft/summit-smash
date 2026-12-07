# Summit Smash

A turn based artillery game about a very large mountain.

![Summit Smash](screenshot.png)

Summit Smash is a 2.5D pixel art game made with the [DETONATOR 2D](https://github.com/ensisoft/detonator) game engine and its editor.
It runs on Linux, Windows and in the browser (HTML5 / WebAssembly).

**Play it in your browser:<br>
<https://games123.net><br>
<https://ensisoft.itch.io/summit-smash>**

## Building and running

The game is a DETONATOR 2D project. Download the engine from  <https://github.com/ensisoft/detonator/releases>
then open this folder as a workspace/project in the editor. The edito can then play the game and package it
for Linux, Windows and the web.

The game needs a recent version of the engine. (Release-11 or newer)

## Project layout

| Folder                           | What                                                                             |
|----------------------------------|----------------------------------------------------------------------------------|
| `lua/`                           | The game scripts (`game.lua` is the main script), the entity, map and UI scripts |
| `textures/`                      | The pixel art                                                                    |
| `sounds/`                        | The sound effects and the music (see the credits below)                          |
| `music`                          | The game music (see the credits below)                                           |
| `data/`                          | The tilemap data of the battleground                                             |
| `html5/`                         | The web page of the game (`game.html`)                                           |
| `art/`                           | The Python scripts that generate most of the art, the sounds and the UI          |
| `content.json`, `workspace.json` | The workspace: the resources of the game and the project settings                |

The scripts in `art/` need Python with Pillow and numpy, and ffmpeg for the sounds. Every `build_*.py` has a description of what it builds at the top.

## Credits

* Game and art: Sami V&auml;is&auml;nen
* Engine: [DETONATOR 2D](https://github.com/ensisoft/detonator)
* Music: *Battle March (Epic Orchestral Music Loop)* by PlayOnLoop, from
  [OpenGameArt.org](https://opengameart.org/content/battle-march-epic-orchestral-music-loop),
  licensed under [CC-BY 3.0](https://creativecommons.org/licenses/by/3.0/)
* The sound effects and the stingers of the leaders are synthesized by the scripts in `art/`
* Fonts, both from the font library of the engine (`editor/dist/fonts` in the engine repository, with their licenses next to them):
  * [Orbitron](https://github.com/theleagueof/orbitron) by Matt McInerney, SIL Open Font License 1.1
  * Atari Font by Genshichi Yasui, freeware, free for personal and commercial use

All leaders and nations in the game are entirely fictional and any resemblance to real life countries
and people are coincidental.

## License

Summit Smash is free software, licensed under the GNU General Public License version 3 (see [LICENSE](LICENSE)),
the same license as the [DETONATOR 2D](https://github.com/ensisoft/detonator) engine.

Copyright (C) 2026 Sami V&auml;is&auml;nen

The third party works keep their own licenses: the music (*Battle March* by PlayOnLoop, CC-BY 3.0, see `music/README.md`) and the fonts
(see the credits above).
