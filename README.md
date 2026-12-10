<h1 align="center">StemForge</h1>

<p align="center">
  <em>Split a song into its tracks. Drag them into the project you already have open.</em>
</p>

<p align="center">
  <a href="#download"><b>Download</b></a> ·
  <a href="#install">Install</a> ·
  <a href="#usage">Usage</a> ·
  <a href="#faq">FAQ</a> ·
  <a href="docs/it/README.md">Guida in italiano</a> ·
  <a href="https://giovanniavino.github.io/stemforge/">Website</a>
</p>

---

Drop in a song, tick the instruments you want, press **Separate**, then
drag the stems into Ableton, Logic, FL Studio, Reaper or any other DAW.
No plugin, no import step, no account, no cloud: everything runs on your
computer.

<p align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/home-dark.png">
  <img src="docs/images/home-light.png" width="420" alt="StemForge start screen: drag a song here or choose a file">
</picture>
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/picker-dark.png">
  <img src="docs/images/picker-light.png" width="420" alt="Choosing the instruments: vocals, drums, bass, other, guitar, piano">
</picture>
</p>

## Download

<!-- shortcut: i link puntano alla pre-release di prova prova-69a3a4a; da aggiornare a ogni nuova prova e alla prima release v1.0.0 -->

**Current build: [1.0.0 test build](https://github.com/Giovanniavino/stemforge/releases/tag/prova-69a3a4a)** (pre-release, not signed yet: see [The app won't open](#the-app-wont-open)) · [What's new](CHANGELOG.md).

| System | Download | Size | Runs on | Tested |
|---|---|---|---|---|
| **macOS** · Apple Silicon (M1–M4), macOS 14+ | [`StemForge-1.0.0-macos-arm64.dmg`](https://github.com/Giovanniavino/stemforge/releases/download/prova-69a3a4a/StemForge-1.0.0-macos-arm64.dmg) | 155 MB | Apple GPU after a correctness check, otherwise CPU | Automated only |
| **macOS** · Intel, macOS 10.15+ | [`StemForge-1.0.0-macos-x86_64.dmg`](https://github.com/Giovanniavino/stemforge/releases/download/prova-69a3a4a/StemForge-1.0.0-macos-x86_64.dmg) | 238 MB | CPU only | Automated only |
| **macOS** · old Intel Macs, alternative | [`StemForge-Installer.zip`](https://github.com/Giovanniavino/stemforge/releases/download/prova-69a3a4a/StemForge-Installer.zip) | 1.3 MB | CPU only | Real Mac, earlier versions (2012 Mac mini) |
| **Windows** 10 / 11, 64-bit | [`StemForge-1.0.0-windows-x64-setup.exe`](https://github.com/Giovanniavino/stemforge/releases/download/prova-69a3a4a/StemForge-1.0.0-windows-x64-setup.exe) | 138 MB | CPU only | Real PC (Windows 11) + automated |
| **Linux** x64 | [`StemForge-1.0.0-linux-x86_64.AppImage`](https://github.com/Giovanniavino/stemforge/releases/download/prova-69a3a4a/StemForge-1.0.0-linux-x86_64.AppImage) | 272 MB | CPU only | Automated only |
| Checksums | [`SHA256SUMS.txt`](https://github.com/Giovanniavino/stemforge/releases/download/prova-69a3a4a/SHA256SUMS.txt) | | | [how to check](#check-the-sha-256) |

**What "Tested" means.** *Automated*: every package is built, installed and
run on its own system by GitHub's machines, with a real separation, every
audio format and the interface (on Windows also install, "Open with" and
uninstall). *Real*: someone also used it by hand on that kind of computer.
GitHub's Macs have no usable GPU, so the Apple GPU path has not been tried
yet. Reports from real Macs and Linux PCs are very welcome:
[open an issue](https://github.com/Giovanniavino/stemforge/issues/new/choose).

Not sure which Mac you have? Apple menu → **About This Mac**: "Chip Apple
M…" is Apple Silicon, "Processor Intel…" is Intel. The Intel build also
runs on Apple Silicon through Rosetta, without the GPU: take the `arm64`
file. Windows on ARM runs the x64 build through Windows' own emulation.

All releases: [Releases page](https://github.com/Giovanniavino/stemforge/releases).

## Requirements

| Profile | Minimum system |
|---|---|
| Mac Intel (`legacy-intel`) | macOS 10.15 Catalina, any Intel Mac that runs it (a 2012 Mac mini is enough) |
| Mac Apple Silicon (`mac-arm64`) | macOS 14 Sonoma — every Apple Silicon Mac can install it |
| Windows (`win-x64`) | Windows 10 version 1809 or Windows 11, x64 |
| Linux (`linux-x64`) | glibc 2.28 or newer (Ubuntu 20.04, Debian 11, Fedora 29 and later), x64 |

- **Disk:** about 1 GB for the separation models (downloaded once), plus
  room for your stems: a 24-bit stereo stem takes about 15 MB per minute of
  audio. StemForge checks the free space *before* it starts.
- **Memory:** 8 GB of RAM is enough (one model is loaded at a time). If
  memory runs out, StemForge tells you: close other apps or pick the
  `Fast` preset.
- **Internet:** only once, on first launch, to download the models.

## Install

**Mac** — open the `.dmg` and drag **StemForge** into **Applications**.
The first time, macOS will warn you that the developer can't be verified:
see [The app won't open](#the-app-wont-open).

**Old Intel Macs (alternative)** — `StemForge-Installer.zip` builds the
app directly on your Mac; it is the route that has run on a 2012 Mac mini
for months, and it stays until the Intel DMG has been checked on that
machine. Unzip it, double-click **"Installa StemForge.command"** and
follow the Terminal (the scripts speak Italian). It needs an internet
connection during installation: it downloads the official Python and the
libraries, each verified by SHA-256. **"Aggiorna StemForge.command"**
updates an installation made this way.

**Windows** — run `StemForge-<version>-windows-x64-setup.exe`. No
administrator rights are needed (the installer offers "install for all
users" if you want it). You get a Start menu entry, an optional desktop
icon and an "Open with" entry for audio files; your default player is
left alone.

**Linux** — make the file executable and run it:

```bash
chmod +x StemForge-<version>-linux-x86_64.AppImage
./StemForge-<version>-linux-x86_64.AppImage
```

## First launch

On first launch StemForge downloads the separation models (about 1 GB,
once) from the official Demucs server, `dl.fbaipublicfiles.com`, with a
progress bar. Every file is checked against a fixed SHA-256, so an
interrupted download is detected and fetched again. It also runs a short
one-time test for its time estimates. After that it works offline.

On Apple Silicon it also checks the GPU: it separates the same short
sample on the GPU and on the CPU, and uses the GPU only if the results
match. If the GPU ever fails during a job, that pass is redone on the CPU
with a notice.

## Usage

1. **Drop a song** into the window (or choose a file): `wav`, `mp3`,
   `flac`, `ogg`, `m4a`, `aiff`, `aif`. Several files or whole folders work
   too.
2. **Tick the instruments**: vocals, drums, bass, guitar, piano, other,
   instrumental. Two shortcuts at the top: **Everything** and **Vocals
   only**. The time estimate updates with every tick — *asking for less
   costs less.*
3. Press **Separate**. You can cancel at any time: the work stops within a
   second and no half-written files are left behind.
4. When it's done, **select the stems and drag them into your DAW**: one
   track per file, sample-aligned with the original. You can preview each
   stem before dragging, or open the folder (**Show in Finder** on macOS,
   **Show in File Explorer** on Windows, **Show in Folder** on Linux).
   Dragging never moves the files: they stay in the StemForge folder, and
   whether the DAW copies them into the project depends on its settings.

Stems land in `~/Music/StemForge/<song name>/` as 24-bit WAV (or FLAC;
32-bit float WAV when a stem would go over 0 dBFS, so nothing is clipped),
with the same sample rate and exactly the same length in samples as your
original, plus a `manifest.json`. No normalization, no limiting, no fades:
the stems add back up to the mix.

**Quality presets:** `Best` *(default — always the full model ensemble,
no shortcuts)*, `Balanced` *(faster: runs only the parts of the model you
asked for)*, `Fast` *(previews)*. **Vocals only** switches to `Balanced`
on its own.

Drum detail (kick, snare, toms, hi-hat, cymbals), lead/backing vocals and
vocal de-reverb appear in the app only once their models pass the quality
bar: an option that doesn't sound good isn't shown.

The interface is in English and Italian (it follows your system; you can
also pick it by hand, and the choice is kept), works
fully from the keyboard (Enter = Separate, Esc = Cancel/Back,
Cmd/Ctrl+O = choose file) and with VoiceOver / NVDA.

## The app won't open

StemForge is not signed with a paid Apple or Microsoft certificate yet, so
the system warns you the first time. That warning is expected; what
matters is that the file is the one we published —
[check the SHA-256](#check-the-sha-256) first. You only have to do this
once.

### macOS 10.15 Catalina to 14 Sonoma

1. Open the **Applications** folder in Finder.
2. **Control-click** (or right-click) **StemForge** → **Open**.
3. In the dialog, click **Open** again.

If there is no **Open** button: try to open the app once, then go to
**System Preferences / System Settings → Security & Privacy (Privacy &
Security) → General**, and click **Open Anyway** next to the StemForge
message.

### macOS 15 Sequoia and later

Control-click → Open no longer bypasses the warning.

1. Double-click StemForge. When macOS says it was not opened, click **Done**.
2. Open **System Settings → Privacy & Security** and scroll down to
   **Security**.
3. Next to *"StemForge" was blocked…* click **Open Anyway**, confirm with
   your password or Touch ID, then click **Open**.

### "StemForge is damaged and can't be opened" (macOS)

This can happen when a download tool strips or alters the signature.
First check the SHA-256. If it matches, remove the download quarantine
flag in Terminal, then open the app as above:

```bash
xattr -dr com.apple.quarantine /Applications/StemForge.app
```

### Windows — SmartScreen

1. On the blue *"Windows protected your PC"* screen, click **More info**.
2. Click **Run anyway**.

If your browser blocks the download ("isn't commonly downloaded"), open
the download list, choose **Keep** → **Keep anyway**.

### Linux — the AppImage doesn't start

- Make sure it is executable: `chmod +x StemForge-*.AppImage`.
- If it complains about **FUSE**, install your distribution's FUSE package,
  or start it without FUSE: `./StemForge-<version>-linux-x86_64.AppImage --appimage-extract-and-run`.

### Check the SHA-256

Download `SHA256SUMS.txt` from the same release and compare:

| System | Command | Compare with |
|---|---|---|
| macOS | `shasum -a 256 ~/Downloads/StemForge-*.dmg` | the line for that file in `SHA256SUMS.txt` |
| Windows (PowerShell) | `Get-FileHash $HOME\Downloads\StemForge-*-setup.exe -Algorithm SHA256` | same |
| Linux | `sha256sum -c SHA256SUMS.txt --ignore-missing` (in the download folder) | prints `OK` |

If the value differs, **don't open the file**: download it again from the
Releases page.

## FAQ

**Does it send my music anywhere?** No. Separation happens entirely on
your computer. The only network connection StemForge ever makes is the
one-time model download. No account, no telemetry, no auto-update. See
[PRIVACY.md](PRIVACY.md).

**Which DAWs does it work with?** Any DAW that accepts files dragged from
the desktop: StemForge uses the operating system's own drag & drop, with
no code specific to any DAW. The targets are Ableton Live, Logic Pro, FL
Studio, Reaper, Cubase, Studio One and Bitwig, on every system where they
exist. Drag & drop cannot be tested automatically: each DAW is checked by
hand with a checklist, and the release notes say which combinations have
been checked for that version.

**Why isn't it a VST/AU plugin?** A plugin runs on the DAW's audio thread,
with a few milliseconds per buffer and a hard ban on allocating memory.
Neural separation needs minutes and gigabytes of RAM. The two are
fundamentally incompatible: every product offering separation "inside a
plugin" in fact processes offline and hands back files, exactly like
StemForge.

**Will it use my NVIDIA / AMD / Intel GPU on Windows or Linux?** Not in
this version. A GPU build of PyTorch weighs about 2.5 GB, more than the
2 GB per-file limit of GitHub releases, and would be a huge download for
everyone without that GPU. AMD/Intel acceleration on Windows (DirectML)
cannot run the models' core operation. Only the Apple Silicon GPU is used,
and only after it has proven to give the same result as the CPU.

**What about long files?** Files over 15 minutes are processed in blocks
that join seamlessly; files over 30 minutes are refused with an
explanation.

**Mono, surround, odd sample rates?** Mono stays mono. 5.1/7.1 files are
mixed down to stereo (with a notice) and the stems are stereo. Any sample
rate goes in, and the stems come out at that same rate.

**Can it make drum kits, slices, loops, or remove reverb from a mix?** No:
StemForge separates and delivers stems, and nothing else. Slicing, kits,
effects and editing belong in your DAW or sampler. (The one exception is
the **Remove reverb** option on the *already separated vocals*, once its
model is available: even then StemForge also writes the untouched
version, `vocals_wet.wav`.)

**Is it free?** Yes, and open source under the MIT license. If it is
useful to you, see [Support and donations](#support-and-donations).

## Troubleshooting

| Message or symptom | What to do |
|---|---|
| "Not enough memory" | Close other apps, or use the `Fast` preset. The job can be started again. |
| "Not enough disk space" | StemForge checks before starting, from what you asked for: free the space it indicates, or ask for fewer stems. |
| The model download fails | Check the connection; a firewall or proxy must let you reach `dl.fbaipublicfiles.com`. Then retry. A file damaged by an interrupted download is recognised by its SHA-256 and downloaded again. |
| A file is refused when dropped | The format isn't supported, or it isn't audio. DRM-protected files (e.g. `.m4p` purchases from the old iTunes Store, Apple Music downloads) cannot be read. |
| "Almost silent" notice on a stem | That instrument is (nearly) absent from the song. The file is written anyway. |
| One song in a batch fails | The others carry on; you get a summary at the end. |
| "The file is longer than 30 minutes" | Split it in your DAW or audio editor first: StemForge refuses files over 30 minutes. |
| An MP3's stems are a little longer or shorter than the song | Some MP3s carry a damaged length header, and the decoder trusts it. Re-save the file (or convert it to WAV) in an audio editor and drop it again. |
| The estimate was wrong | It improves with every completed job. If it is far off, [export diagnostics](#export-diagnostics) and open an issue. |
| Dragging into the DAW does nothing | Drag the stems into a track area/arrangement, not onto a plugin. Or use **Show in Finder/Explorer** and drag from there. |

Where StemForge keeps its files:

| | Models and calibration | Log |
|---|---|---|
| macOS | `~/Library/Application Support/StemForge/` | `~/Library/Logs/StemForge/` |
| Windows | `%LOCALAPPDATA%\StemForge\` | `%LOCALAPPDATA%\StemForge\logs\` |
| Linux | `~/.local/share/stemforge/` (or `$XDG_DATA_HOME/stemforge/`) | `~/.local/state/stemforge/` |

**Uninstall** — macOS: drag StemForge from Applications to the Trash, and
delete the two folders above if you want the ~1 GB back. Windows: Settings
→ Apps → StemForge → Uninstall; the uninstaller asks whether to delete the
models and calibration too. Linux: delete the AppImage and the folders
above.

## Export diagnostics

If something goes wrong, StemForge can put everything needed to understand
it into one file — nothing is sent anywhere:

1. On the start screen, click **Export diagnostics** (on macOS also
   **Help → Export diagnostics**).
2. Choose where to save the zip.
3. Look inside if you like: it contains the log, the StemForge version,
   your system, the result of the built-in self-test (offline), and the
   GPU check results. **The log contains the names of the songs you
   processed** — you decide whether and to whom to send it.
4. Attach it to a [bug report](https://github.com/Giovanniavino/stemforge/issues/new/choose).

Advanced: the same self-test can be run from a terminal, writing its result
to a file:

```bash
# macOS
/Applications/StemForge.app/Contents/MacOS/StemForge --selftest --offline --report ~/Desktop/selftest.json
# Linux
./StemForge-<version>-linux-x86_64.AppImage --selftest --offline --report ~/selftest.json
```

On Windows (Command Prompt, from the installation folder — by default
`%LOCALAPPDATA%\Programs\StemForge`):
`StemForge.exe --selftest --offline --report "%USERPROFILE%\Desktop\selftest.json"`.
Without `--offline` the self-test also checks the HTTPS connection to the
model server and runs a short real separation (downloading the models first
if they are missing).

## Support and donations

- **Bugs and questions:** [GitHub Issues](https://github.com/Giovanniavino/stemforge/issues/new/choose),
  in English or Italian. Please attach the [diagnostics file](#export-diagnostics).
- **Feature requests:** welcome, but read the
  [non-goals](docs/dev/BUILD_SPEC.md#non-obiettivi--da-rifiutare-se-emergono-in-corso-dopera)
  first: StemForge separates and delivers stems, and nothing else.
- **Privacy:** StemForge collects nothing — see [PRIVACY.md](PRIVACY.md).
- **Donations:** StemForge is free and will stay free. If it saves you
  time, you can [sponsor it on GitHub](https://github.com/sponsors/Giovanniavino)
  or [buy it a coffee on Ko-fi](https://ko-fi.com/giovanniavino).
  A star on the repository and a [report of how it ran on your computer](https://github.com/Giovanniavino/stemforge/discussions/categories/how-it-ran-on-my-computer)
  help just as much.

## Development

Contributions are welcome — read **[CONTRIBUTING.md](CONTRIBUTING.md)**
first: environments, build profiles, tests and the hard rules. The full
specification, with every decision and the reasoning behind it, is in
**[docs/dev/BUILD_SPEC.md](docs/dev/BUILD_SPEC.md)** (Italian).

From source, the same pipeline runs headless:

```bash
stemforge song.mp3 --stems vocals,drums,bass,other
stemforge song.mp3 --stems vocals --quality balanced   # about 1/4 of the time
stemforge song.mp3 --stems vocals,drums --dry-run      # print the plan and the estimate
```

Other options: `--format wav|flac`, `--device auto|cpu|…`, `--out FOLDER`,
`--dereverb`.

## Signed distribution

*(Referred to as "Distribuzione firmata" in the build scripts.)*

Releases are not signed with paid certificates yet (BUILD_SPEC §9.3): the
macOS app is signed ad-hoc and the user follows
[The app won't open](#the-app-wont-open). The pipeline is ready to sign
as soon as credentials exist:

- **macOS** (first priority: from macOS 15 an unsigned app can only be
  opened from System Settings): an Apple Developer Program membership and
  a *Developer ID Application* certificate. `packaging/notarize.sh` signs
  from the inside out with the hardened runtime and a timestamp (never
  `--deep`), notarizes with `notarytool`, staples the DMG, and refuses to
  build if any model weight with a non-commercial or unverified license is
  referenced. It reads `APPLE_SIGNING_IDENTITY`, `APPLE_ID`,
  `APPLE_TEAM_ID` and `APPLE_APP_PASSWORD` (an app-specific password);
  in CI they come from repository secrets, together with the certificate
  itself, under the names used by the release workflow.
- **Windows**: an Authenticode code-signing certificate; `signtool` then
  signs `StemForge.exe` and the installer, and SmartScreen stops warning
  once the certificate has built a reputation.

Until then every release publishes `SHA256SUMS.txt`.

## Built on

[Demucs](https://github.com/facebookresearch/demucs) by Alexandre Défossez
and Meta AI Research · [PyTorch](https://pytorch.org) ·
[Qt for Python](https://www.qt.io/qt-for-python) ·
[libsndfile](https://libsndfile.github.io/libsndfile/) ·
[FFmpeg](https://ffmpeg.org) (LGPL build). Every bundled component and its
license is listed in [THIRD_PARTY_NOTICES](THIRD_PARTY_NOTICES).

## Ideas

Ideas that are not in the specification are collected here instead of
being built (BUILD_SPEC §11, rule 10). None recorded yet.

## License

MIT — see [LICENSE](LICENSE). Third-party components keep their own
licenses: see [THIRD_PARTY_NOTICES](THIRD_PARTY_NOTICES).
