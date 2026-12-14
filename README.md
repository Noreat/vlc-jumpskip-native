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
sudo apt install ./vlc-jumpskip-native_3.0.20-3build6+js1_amd64.deb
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
