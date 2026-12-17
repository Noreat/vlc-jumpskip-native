# vlc-jumpskip-native

Full native integration of [vlc-jumpskip](https://github.com/Noreat/vlc-jumpskip)
into VLC 3.0's Qt interface: **no helper process, no `jumpskipctl` at runtime**.

The provider queries, title resolution and the local segment cache run inside
the VLC process. The seek bar shows colored intro/recap/outro segments and the
context menu offers skip, automatic skipping and reporting.

## What you get

- **Colored segments on VLC's own seek bar** (inside the groove):
  intro amber, recap blue, outro red, preview green, post-credits violet.
- **Seek bar context menu**:
  - "JumpSkip-Einstellungen…" (API keys, priorities, cache TTL)
  - "Aktuelles Segment überspringen"
  - "Automatisch überspringen" (toggle, off by default)
  - "Segmente neu laden"
  - "Segment melden" for intro/recap/outro/preview/post-credits
- **Direct C integration** (no subprocess):
  - `libjumpskip` is vendored into `modules/gui/qt/jumpskip/`
  - the loader runs in a `QThread`, the GUI never blocks
  - cache lookup, Cinemeta/TMDb resolution, provider queries and storage all
    happen in-process
- **Shared data** with the rest of the family:
  - cache: `~/.cache/vlc-jumpskip/` (or `$XDG_CACHE_HOME/vlc-jumpskip`)
  - config: `~/.config/vlc-jumpskip/config.ini` (provider keys, TTL, priority)
  - entries written by `jumpskipctl` are reused and vice versa

## Requirements

- VLC 3.0.x source tree **with `debian/`** for the .deb build (for example
  from `apt-get source vlc`)
- Qt 5 development packages, libcurl development headers
- `apt-get build-dep vlc`

## Prebuilt package (single .deb)

The [latest release](https://github.com/Noreat/vlc-jumpskip-native/releases)
ships **one package** for Ubuntu 24.04 (amd64):

```sh
sudo apt install ./vlc-jumpskip-native_*_amd64.deb
```

It bundles VLC, the libraries and all plugins and declares
`Provides/Conflicts/Replaces` for the distribution packages, so apt removes
`vlc`, `vlc-plugin-*`, `libvlc5` and `libvlccore9` in the same transaction.
Keep the original packages or a snapshot to roll back.

To build the single package yourself after `scripts/build-deb.sh` produced the
individual packages:

```sh
./scripts/make-single-deb.py /path/to/debs
```

The script merges every non-`-dev` package, drops internal dependencies and
generates maintainer scripts for `ldconfig`, the VLC plugin cache and the
desktop/icon/mime caches.

## Build a .deb

```sh
./scripts/build-deb.sh            # apt-get source vlc + patch + build
# or with an existing Debian source tree:
./scripts/build-deb.sh /path/to/vlc-3.0.20
```

The script copies the vendored sources into the tree, applies
`patches/*.patch`, runs `dpkg-buildpackage -b -us -uc` and prints the
resulting packages plus the `apt install` command.

> Installing the patched packages replaces your distribution's VLC packages.
> Keep the original .deb files around if you want to roll back.

## Apply to a VLC source tree only

```sh
./scripts/apply.sh /path/to/vlc-3.0.20
cd /path/to/vlc-3.0.20
./bootstrap && ./configure --enable-qt && make -j"$(nproc)"
```

## How it works

| Component | Location | Purpose |
|---|---|---|
| vendored core | `vendor/` → `modules/gui/qt/jumpskip/` | media identity, cache, resolver, providers, HTTP, jsmn |
| loader | `modules/gui/qt/util/jumpskip.{hpp,cpp}` | threaded load + submit, JSON → segment list |
| UI | `modules/gui/qt/util/input_slider.{hpp,cpp}` | overlay painting, context menu, auto-skip |
| build | `Makefile.am` patch | sources, include paths, `-DJSMN_STATIC`, `-lcurl` |

On every input change VLC identifies the media, looks it up in the cache and,
on a miss, resolves the title and queries the configured providers. Results are
stored with the usual TTL, so playback stays offline-capable afterwards.

## Relationship to the other repositories

- [vlc-jumpskip](https://github.com/Noreat/vlc-jumpskip) — CLI, daemon, Lua
  extension and the cache/providers implementation that is vendored here.
- [vlc-jumpskip-qt](https://github.com/Noreat/vlc-jumpskip-qt) — the earlier
  variant that called `jumpskipctl` as a subprocess. This repository replaces
  it with the in-process implementation.

## Marking segments while watching

Open the seek bar context menu and pick a type (Intro, Recap, Outro, Preview,
Post-Credits). The menu adapts:

- "Intro-Start setzen" -> after setting: "Intro-Ende setzen" -> then
  "Zeitpunkte bearbeiten…"

Shortcuts (application-wide while VLC is focused):

| Key | Action |
|---|---|
| `F7` | set start at the current playback position |
| `F8` | set end at the current playback position |
| `F9` | open the precise seconds dialog |
| `Ctrl+Shift+Left/Right` | move start by -/+ 1 s |
| `Ctrl+Alt+Left/Right` | move end by -/+ 1 s |

The draft is drawn on the timeline as a fully transparent range with a dashed
outline and one white handle per end; both handles can be dragged with the
mouse. Automatic end rules when setting the start:

- **Outro**: end = file end if it is at most 100 s away, otherwise start + 90 s
- **Intro**: end = start + 90 s
- **Recap / Preview / Post-Credits**: wait for a manual end

"Segment melden" sends the draft to the configured providers.

## Suggestions from the previous episode

When a new episode is not cached, the integration looks up the previous
episode of the same season (episode - 1). Its segments are shown as a pale,
dotted "ghost" range on the timeline. Outro and preview ends are anchored to
the current file end instead of the old runtime.

The seek bar context menu offers "Vorschlag übernehmen (vorherige Folge)";
picking an entry copies it into the draft, where it can be moved and reported
as usual. Suggestions never skip automatically.

## Multiple markers, colours and offline queue

- Every draft/suggestion is drawn with the colour of its segment type.
- Several markers can exist at once; `F7` starts a new one after a complete
  draft. Click a marker to make it active, drag its handles, or right-click
  it to change the type, submit it, remove it (and remove all when there are
  several).
- Failed submissions are kept in `~/.cache/vlc-jumpskip/pending.json` and
  shown as a solid coloured bar with a white dashed outline. They are loaded
  as soon as the file starts and are skipped like cached segments: by
  "Aktuelles Segment überspringen" and automatically when "Automatisch
  überspringen" is enabled for their type (the toggle is persisted in
  `config.ini`). The context menu offers "Ausstehende Meldungen senden (N)".
- "Medien-Daten bearbeiten…" lets you correct title, IMDb id, year, season and
  episode; "Automatisch ergänzen" resolves through Cinemeta/TMDb. Saved
  overrides apply to later loads and submissions.
- `file://` URIs are percent-decoded before parsing (`%20` etc.), and only the
  cleaned series/movie name is used for title resolution and submissions -
  the raw file name (release tags, parentheses, encoding) is never sent.

## Settings

Open the settings dialog with a right click on the seek bar and
"JumpSkip-Einstellungen…". It edits the same file as the CLI:

- IntroDB, TheIntroDB, SkipDB and TMDb API keys (only needed for reporting)
- provider priority for series, movies and anime
- provider timeout, cache TTL, "no match" TTL and the cache directory
- **automatic skipping** on/off plus the segment types to skip
  (intro, recap, outro, preview, post-credits)

Changes apply to the next load; saving also reloads the current file.

## Why is this not a plugin for the installed VLC?

The integration patches VLC's Qt interface at source level. It relies on the
`SeekSlider` implementation and the input API of VLC 3.0.x. VLC 4 rewrote the
interface in QML, and 3.0.21/distribution builds can carry different Qt files,
so a patch has to be rebased for each target. That is why the single .deb ships
VLC itself: it is a self-contained build, not an add-on for an arbitrary
installed player.

## Limitations

- Requires rebuilding VLC; it is not a plugin for an installed player.
- Reporting needs provider API keys in `~/.config/vlc-jumpskip/config.ini`.
- Title resolution needs network access on first use; afterwards the cache is
  authoritative until its TTL expires.
- The overlay follows the groove of the active Qt style; unusual custom styles
  may need a different rectangle.

## License

GPL-2.0-or-later, matching VLC. The vendored library keeps its MIT license
(`vendor/`), the integration files are GPL-2.0-or-later.
