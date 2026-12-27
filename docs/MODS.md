# Installing mods

ss-delta takes two kinds of mods for *Soul Sacrifice Delta*:

| Kind | What it looks like | Example |
|---|---|---|
| **rePatch mod** | a folder named `rePatch` (often in a `.7z`), made for the Vita's rePatch plugin | [Undub patch](https://archive.org/details/soul_sacrifice_delta_undub_patch): Japanese voices from the start |
| **Packaged mod** | a `.zip` with an `ss-delta-mod.json` inside, made for ss-delta | [The Original Raiments: ARKS Armor and Dragonslayer](https://www.moddb.com/mods/the-original-raiments-arks-armor-dragonslayer) (ModDB) |

Both mod formats work with the US, EU and Asia games and can be installed
in either order. ss-delta keeps mods beside the game in `fs/ux0/rePatch/`.
The Asia release includes Japanese voices by default, so it needs no
Undub patch.

A packaged mod can also be a translation: see [Language packs](#language-packs).

A third kind, **texture packs** (replacement images drawn in place of the
game's textures), isn't installed this way: see [Texture packs](#texture-packs).

## Before you start

* Build the game once: start ss-delta and finish the first setup from
  your dump ([INSTALLING](INSTALLING.md)).
* Packaged mods need release 0.4.2 or newer; rePatch mods need 0.4.0 or
  newer.

## 1. Get the mod ready

* **The download is a `.7z` or `.rar`:** unpack it first. ss-delta reads
  folders and `.zip` files only.
* **rePatch mod:** you'll give ss-delta the folder that *holds* `rePatch`
  (not `rePatch` itself), or a `.zip` of that folder.
* **Packaged mod:** you'll give ss-delta the `.zip` that holds
  `ss-delta-mod.json` as it is. Don't unpack it.

## 2. Add it

Adding a mod takes a few seconds and doesn't build the game again.

* **Windows:** close the game, then from the game's folder run
  ```
  ss-delta.exe --dump "C:\path\to\the-mod.zip"
  ```
  Or start `ss-delta.exe --install` and put the mod in the importer's
  add-on row, leaving the game's rows empty.
* **Linux / Steam Deck:** `./ss-delta.x86_64 --dump "/path/to/the-mod.zip"`
* **macOS:**
  `"Soul Sacrifice Delta.app/Contents/MacOS/ss-delta" --dump "/path/to/the-mod.zip"`
* **Android:** long-press the ss-delta icon, choose **Add an add-on**, and
  pick the mod. It has to be a `.zip`; for a rePatch mod, zip the folder
  that holds `rePatch`.
* **RecompLauncher:** use the Add-ons step of the game's setup.

ss-delta then starts the game. The log (`ss-delta/vita3k.log`) names
each mod it installed and the files the game reads from it.

## 3. Check it's on

Open the settings menu (F1, or hold Select on a gamepad). On its Game page,
**Mods (rePatch)** must be on. It's on by default.

For **The Original Raiments**, **Add-ons (DLC)** must be on as well. Then
the two raiments appear in Portraiture → Appearance → Raiments, marked
new. Wear each one as both top and bottom: press △ "Match with Above" in
the bottom list. The [gallery](GALLERY.md#from-the-original-game-mod)
shows them.

## Removing a mod

* **Packaged mod:** `ss-delta --remove-mod <id>` (for The Original
  Raiments: `--remove-mod og-raiments`). The install log names the id.
  If you remove a raiment mod, put on another raiment first: a save that
  wears a removed raiment shows no body until you choose another one.
* **rePatch mod:** delete its folder in `fs/ux0/rePatch/`.
* **All mods:** delete `fs/ux0/rePatch/`, or turn **Mods (rePatch)** off to
  keep them without using them. On Android that toggle is the only way to
  turn mods off for now.

## Language packs

A language pack is a packaged mod that translates the game. ss-delta lists
it beside the game's own languages and uses it only while it is the chosen
one. It needs release 0.7.0 or newer.

### Using one

1. Add the pack's `.zip` like any other mod ([Add it](#2-add-it)).
2. Choose its language under **Game → Language** in the settings menu, or
   set `[game] language` in `ss-delta.ini` to the pack's key (the install
   log names it), and start the game again. **Mods (rePatch)** must be on.
3. To go back, choose one of the game's own languages and restart. The
   pack stays installed; `--remove-mod <id>` takes it out.

Other mods keep working. Where a mod and the language pack replace the same
file, the pack's is used, and the log says so.

If the pack isn't in the list, the log says why: its key is one of the
game's own languages, or it runs on a language your region's game doesn't
have. Only one pack per language can be installed.

### Making one

A language pack is a [packaged mod](BUILDING.md#packaged-mods) with up to
three more lines in its `ss-delta-mod.json`:

```json
{
 "ss-delta-mod": 1,
 "id": "my-translation",
 "name": "My translation",
 "version": "1",
 "titles": ["PCSA00152", "PCSF00532"],
 "archive": "resource/data/pack/mount/retail/archive_patch3",
 "language": "polish",
 "language_label": "Polski",
 "base_language": "english"
}
```

* `language`: the key `[game] language` takes: lower-case letters, digits
  and `_`, starting with a letter. It can't be one the game has already.
* `language_label`: the name in the menu. Without it, the key with a
  capital letter.
* `base_language`: the game's own language the pack runs on, whose files it
  replaces. Without it, `english`. A pack for several regions can name one
  for each: `{"PCSA00152": "english", "PCSD00079": "chinese_t"}`. The Asia
  game has no English, so a pack for it has to name one.

The translated files go in `files/<path in the archive>`. Things to know:

* **Start from 1.30's files.** `tools/lspk.py` lists and extracts them. The
  game has two archives, and a file in `archive_patch3` replaces the one of
  the same path in `archive`, so translate `archive_patch3`'s copy wherever
  there is one. The older tables lack the rows that the updates added
  (names of pacts, offerings and sigils, for example), and the pack's file
  replaces the newer one whole.
* **Keep every row and its key.** Change only the text column of a table,
  and keep the file's encoding and line ends.
* **Region:** the US game's English text is in the files ending in `_us`,
  the EU game's in `_ue`. A pack for both needs both.
* **Test it with other mods.** ss-delta's own `spirits-offerings` mod
  changes the item names too, and the pack's file wins. In 1.30's
  English the Spirits' Falconfeather (`601800` in `item_param_text`) is
  called "test", so give it a real name.
* **Letters the game's fonts lack** need fonts of your own in the pack.

`tools/djonmarvel-ru.py` builds one from an existing translation.

## DjonMarvel Russian translation (EU 1.30)

For just the Russian interface, select **Русский** in **Setup language** or
in **Game → Menu language** (F1, or hold Select). Both choices are available
with a stock US, EU, or Asia installation. The pack below translates the game itself.

In builds with the DjonMarvel importer, install the **European game
(`PCSF00532`) at update 1.30**, then:

1. Use the desktop setup's add-on row or Android's **Add an add-on** and
   pick the May 2024 translation's original **`rePatch.zip`**. A ZIP
   previously converted by `tools/djonmarvel-ru.py` works here too.
2. Confirm **Install and select Russian**. The next launch uses the EU
   game with **Русский** selected. The CLI accepts either ZIP through
   `--dump` and selects Russian automatically.
3. To switch back, choose **Game → Language → English** and restart.
   The installed pack remains available. On desktop, remove it with
   `--remove-mod djonmarvel-ru`.

The importer reads 430 translated game assets and names the restored
Spirits' Falconfeather offering «Соколиное перо духов». The 26 Vita
manual pages stay in the original ZIP. On v0.7.0–v0.7.2, import a
previously converted ZIP and select **Русский** manually.

The [translation team's credits](https://cloud.mail.ru/public/ogH3/RPPJJpWZf/Soul%20Sacrifice%20Delta.txt)
cover the translation, editing, textures, fonts, manual and tools.

## The Original Raiments without ModDB

The two raiments come from the first *Soul Sacrifice*, and ss-delta can't
ship them. If you own the original game (update 1.30, any region), you can
make the same mod yourself with `tools/og-raiments.py`
([INSTALLING](INSTALLING.md#what-you-need)). [ORIGINAL-CONTENT](ORIGINAL-CONTENT.md#the-collaboration-raiments)
explains why they're missing from Delta.

## Texture packs

A texture pack is a folder of images that ss-delta draws in place of the
game's own textures, for example sharper or repainted ones. It needs a
build with **Custom textures** (0.7.0 or later).

### Using one

1. Put the pack's files in `ss-delta/textures/import/<title ID>/` in the
   game's folder: `PCSA00152` for the US game, `PCSF00532` for the EU one,
   `PCSD00079` for the Asian one. Subfolders are fine. Every player
   (`--player 2` and up) reads this same folder.
2. Turn on **Custom textures** (settings menu, Display page, or
   `[display] custom_textures = true` in `ss-delta.ini`) and start the game
   again. The log (`ss-delta/vita3k.log`) says where it reads from and how
   many textures it found.

**F9** reads the folder again while the game runs, so you can change a
file and see it without restarting. A key or button bound to F9 still
works as before.

### Making one

Each file replaces one texture and is named after that texture's hash:
`<hash>.dds` or `<hash>.png`, any size, like `0A1B2C3D4E5F6071.png`.
There are two ways to find the names.

* **Export what you see:** set `[debug] export_textures = png` (or `dds`,
  which keeps the game's compression) in `ss-delta.ini` and play the
  scenes you want. Every texture the game draws is written once to
  `ss-delta/textures/export/<title ID>/` under the name the import looks
  for. Edit a copy and put it in the import folder.
* **Name every texture at once:** `tools/texture-hashes.py` reads the
  game's archives from your own install and lists every texture with its
  name, without playing through the scenes. With `--extract` it also
  writes each one as a DDS to start from:
  ```
  pip install xxhash
  python -I tools/texture-hashes.py <vita_fs> --out texture-hashes --extract
  ```
  `<vita_fs>` is the folder `vita_fs` in `ss-delta.ini` points to.
  `texture-hashes/index.tsv` lists each texture's archive path, format and
  size, and its two names (see "Gamma" below). It reads the archives the
  game reads with your packaged mods installed (`--no-mods` for the
  game's own), so a texture a mod changes gets the name the game will look
  for. `--check <export folder>` compares it with an export. Textures the
  game makes while it runs aren't in the archives; only an export names
  those.

To enlarge the game's own textures without drawing any, see
[An HD pack from your own game](#an-hd-pack-from-your-own-game).

Things to get right:

* **Gamma:** the same picture has two names, one for each way the game can
  sample it (with gamma correction or without), and only the game knows
  which. The import takes gamma from the file, not from the game: a DDS
  in an `_SRGB` format (`BC7_UNORM_SRGB`, for example) is read as gamma
  corrected, any other DDS and every PNG as not.
  * From an export this is already right: a `dds` export of a texture the
    game samples with gamma on is in an `_SRGB` format, and a `png` export
    of one is converted to linear colours (save your edit of it as a PNG
    or a plain `_UNORM` DDS).
  * From `texture-hashes.py` you don't know which name the game uses, so
    put the file under both: under `hash_gamma0` as a PNG or a plain
    `_UNORM` DDS, and under `hash_gamma1` as a DDS in an `_SRGB` format.
    The wrong one for a texture looks washed out.
* **Mips:** a DDS can carry its own mip levels (a full chain looks best
  when the texture is drawn small); a PNG gets none.
* **Button prompts:** a pack that replaces the button atlases (`com_001_*`)
  or a font page wins over the Xbox, Nintendo and keyboard prompts
  ss-delta draws for your controller (**Button prompts** on the settings
  menu's Game page), and an export skips textures those prompts are
  drawing.
* **Speed:** with Custom textures on, textures are hashed in a way that
  costs a little more. Turn it off when you aren't using a pack.

### An HD pack from your own game

`tools/hd-textures.py` makes a whole pack without any drawing: it takes the
textures from your installed game, enlarges them with an upscaling model on
your PC and writes them, compressed (BC7) and with mip levels, under the
right names. The result is made of the game's art, so keep it to yourself:
share the recipe, not the pack.

1. Install Python 3.10 or newer, [PyTorch](https://pytorch.org/get-started/locally/)
   for your graphics card, and the rest:
   ```
   pip install spandrel etcpak pillow numpy xxhash
   ```
2. Download an upscaling model. `RealESRGAN_x4plus.pth` from
   [Real-ESRGAN's releases](https://github.com/xinntao/Real-ESRGAN/releases/tag/v0.1.0)
   works well. Any model that [spandrel](https://github.com/chaiNNer-org/spandrel)
   loads will do; each has its own licence.
3. Try a few textures, then make them all, into the import folder:
   ```
   python -I tools/hd-textures.py <vita_fs> <game folder>/ss-delta/textures/import/PCSA00152 --model RealESRGAN_x4plus.pth --limit 50
   python -I tools/hd-textures.py <vita_fs> <game folder>/ss-delta/textures/import/PCSA00152 --model RealESRGAN_x4plus.pth
   ```
   You can stop it at any time; run it again and it goes on.
4. Turn on **Custom textures** and start the game.

The whole game (US) is about 7,500 textures and 39 GB. Judging by parts of
it, an RTX 4080 needs one to two hours; a processor alone takes many seconds
per texture and suits only a small `--export`.

* **Only what you play:** export the scenes you want first (`[debug]
  export_textures`, above), turn the export off, and pass its folder with
  `--export`. Then only those textures are made, each under the one name the
  game used.
* **Smaller:** with `--max-side 1024` the whole pack is about 14 GB.
* **Too smooth or too grainy:** `--detail` (0.6) sets how much of the
  original's grain is added back.

Fonts, menus and the HUD are left as they are, so the button prompts
ss-delta draws keep working. `--dry-run` shows the count and the size, and
the script's first lines list every option.

## Troubleshooting

* **Nothing changed in the game:** check that Mods (rePatch) is on and that
  the log lists the mod. A `.7z` is ignored; unpack it.
* **A mod's install log shows your title ID** (`PCSA00152`, `PCSF00532`
  or `PCSD00079`), even if the mod's folder uses another region's ID.
* **The Undub and the raiments together:** add them in any order. A
  packaged mod is merged into the archive the game reads, so it doesn't
  replace the Undub.
