# Maintaining and publishing

## Build the release archive

From a clean checkout, run:

```sh
make package
```

This creates `dist/poor-mans-tablet-<tag>.tar.gz` and its `.sha256` file. The
archive includes the Python package, scripts, gesture assets and usage guide; it
does not bundle system Python/GTK/evdev dependencies. Users need neither Git nor
a compiler to install it.

The archive includes `scripts/setup.sh`, which runs the one-time `uinput` setup
when needed and then installs the app for the current user. `scripts/install.sh`
is the user-side install/update step; use it directly only after device
permissions have already been configured.

## Publish a release

Create a GitHub Release and upload the archive using the exact name
`poor-mans-tablet-<tag>.tar.gz`. Keep the matching `.sha256` asset with it; the
release updater verifies the archive against the SHA-256 reported by GitHub.

This is a regular Python package, not a PyInstaller binary. GTK, PyGObject,
evdev and Xlib remain distribution packages. Bundling them would not remove the
one-time root step for `uinput` and the `input` group.

## Media files

README demos use the optimized GIFs under `media/demos/`. Original MP4 captures
are ignored by Git so raw recordings do not inflate the repository. If a new
demo is recorded, convert it to an optimized GIF and link the result from both
language READMEs.
