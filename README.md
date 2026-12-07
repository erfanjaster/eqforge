<div align="center">

<img src="docs/assets/banner.svg" alt="EQForge — profile-driven audio for Linux" width="100%">

**System-wide EQ, loudness, and true-peak safety for Linux.**

A native C11 DSP core that never allocates in the real-time path, first-class
PipeWire/JACK integration, and a terminal studio that looks like it belongs on
your desktop.

<a href="#license"><img src="https://img.shields.io/badge/license-GPLv3_or_commercial-bec6de?style=flat-square&amp;labelColor=131315" alt="License: GPLv3 or commercial"></a>
<a href="https://github.com/erfanjaster/eqforge"><img src="https://img.shields.io/badge/version-1.1.0-e2bbdb?style=flat-square&amp;labelColor=131315" alt="Version 1.1.0"></a>
<a href="#requirements"><img src="https://img.shields.io/badge/python-%E2%89%A53.10-bec6de?style=flat-square&amp;labelColor=131315" alt="Python 3.10+"></a>
<a href="#requirements"><img src="https://img.shields.io/badge/platform-Linux-ffb4ab?style=flat-square&amp;labelColor=131315" alt="Platform: Linux"></a>
<a href="#architecture"><img src="https://img.shields.io/badge/audio-PipeWire_%C2%B7_JACK-bec6de?style=flat-square&amp;labelColor=131315" alt="Audio: PipeWire and JACK"></a>
<a href="#the-terminal-studio"><img src="https://img.shields.io/badge/TUI-Nocturne-e2bbdb?style=flat-square&amp;labelColor=131315" alt="TUI: Nocturne"></a>

[Install](#60-second-start) · [Terminal studio](#the-terminal-studio) · [Features](#whats-inside) · [Architecture](#architecture) · [Docs](docs/) · [License](#license)

</div>

<img src="docs/assets/tui-dashboard.png" alt="EQForge Nocturne terminal studio — dashboard with response curve and signal card" width="100%">

<p align="center"><sub><b>Nocturne</b> — the EQForge terminal studio. Filled response curve, live loudness, processing chain, A/B slots, and engine controls, all in one screen.</sub></p>

---

## Why EQForge is built this way

> **The real-time path never allocates, never locks, and never touches Python.**
> Everything around audio — profiles, analysis, automation, UI — is flexible,
> scriptable, and pleasant to change.

That separation is the whole design. A dependency-free C11 core does the
sample-level work inside a fixed memory budget. A Python control plane does the
human-level work: validating profiles, measuring files, resolving inheritance,
importing other tools' corrections, serving the GUI, and keeping the audio
graph wired. They meet at exactly one place — a resolved `dsp-config` JSON
document that both sides validate independently.

A rejected configuration is a reported error, not a click, a dropout, or
silence.

## 60-second start

One script builds, installs, and verifies EQForge:

```sh
curl -fsSL https://raw.githubusercontent.com/erfanjaster/eqforge/main/scripts/eqforge.sh -o eqforge.sh
head -n 1 eqforge.sh        # must print exactly: #!/usr/bin/env bash
bash eqforge.sh --install
```

It compiles the native core, installs the Python app into a private
environment, adds a desktop launcher, verifies the install, and enables the
audio services when the required JACK/PipeWire pieces and a user systemd
session are available.

<details>
<summary><b>Prefer to build from a checkout?</b></summary>

```sh
make -C core                       # native DSP core (gcc + make, ~5 s)
python3 -m pip install --user -e . # Python control plane
eqforge doctor                     # engine, hosts, JACK, PipeWire tools
```

</details>

Then:

```sh
eqforge            # terminal studio (interactive TTY)
eqforge gui        # browser studio on localhost
eqforge doctor     # end-to-end diagnostics
```

> [!TIP]
> Type `eqforge` in a terminal and you get the TUI. Pipe or capture the output
> and you get normal CLI help instead — scripts never receive full-screen
> escape sequences. Use `eqforge tui` to launch it explicitly.

System-wide processing, once you are ready:

```sh
eqforge system setup
eqforge system start
eqforge set-profile music
```

## One engine, three faces

| Interface | Open it with | What it gives you |
|---|---|---|
| **Terminal studio** | `eqforge` · `eqforge tui` | A full-screen keyboard-first studio with live curves, meters, profiles, analysis, and system control |
| **Browser studio** | `eqforge gui` | A local, dependency-free EQ canvas with live SSE meters, device management, A/B, and bypass |
| **CLI / JSON-RPC** | `eqforge …` | Every operation scriptable, with `--json` on every command and a Unix-socket daemon |

## The terminal studio

The Nocturne interface is built around the same palette as a Material You /
DMS desktop: near-black `#131315`, periwinkle `#bec6de`, pink `#e2bbdb`, and
coral `#ffb4ab`. It uses broadly available box and geometric glyphs — no Nerd
Font private-use icons — so it survives a plain terminal as well as a fully
riced one.

<img src="docs/assets/tui-tour.gif" alt="EQForge TUI tour: Dashboard, Profiles, Analyze and System" width="100%">

<p align="center"><sub>Dashboard → Profiles → Analyze → System · captured at 140×44</sub></p>

- **Four workspaces** — Dashboard, Profiles, Analyze, System. `1`–`4` switch instantly.
- **Live signal** — filled log-frequency response, LUFS meter with target tick and peak hold, chain capsules, clickable A/B slots.
- **Real profile work** — search by name/id/tag, preview the curve, activate, load into A or B, duplicate, delete, import, export, validate.
- **Keyboard first** — `b` bypass, `a` A/B, `r` refresh, `?` help, `q` quit. Mouse works too.
- **Honest states** — offline daemon and unavailable PipeWire are shown as such; nothing fakes a running engine.

Press `?` inside the studio for the full keyboard map.
[docs/tui.md](docs/tui.md) has the details.

## The browser studio

Prefer pixels? `eqforge gui` serves a fast local UI with no web framework, no
CDN, and no account. It exposes the same engine and profile store as the TUI.

<table>
  <tr>
    <td width="50%">
      <a href="demo/studio-profiles.jpg"><img src="demo/studio-profiles.jpg" alt="EQForge browser studio: profile library, interactive EQ curve and signal chain"></a>
      <sub><b>Profiles</b> — searchable library, interactive EQ canvas, processing chain.</sub>
    </td>
    <td width="50%">
      <a href="demo/studio-analysis.jpg"><img src="demo/studio-analysis.jpg" alt="EQForge browser studio: loudness and spectrum analysis"></a>
      <sub><b>Analyze</b> — loudness, spectrum, advisor findings, target-matched EQ.</sub>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <a href="demo/studio-system.jpg"><img src="demo/studio-system.jpg" alt="EQForge browser studio: routing, real-time engine and startup controls"></a>
      <sub><b>System</b> — routing, real-time engine, startup services, diagnostics.</sub>
    </td>
    <td width="50%">
      <img src="demo/curve-music.svg" alt="Shipped Music profile drawn over the measured spectrum of analyzed content">
      <sub><b>Overlay</b> — a shipped profile drawn over the measured spectrum of your content.</sub>
    </td>
  </tr>
</table>

## What's inside

| | |
|---|---|
| **EQ with real range** — up to 64 bands per channel: peaking, low/high shelves, low/high-pass, band-pass, notch, all-pass. Per-channel filters, smooth parameter ramps, instant bypass, A/B slots. | **Profiles as data** — versioned JSON with inheritance (`flat → headphone-base → my-sonnet`), schema validation, migration, import from AutoEQ / REW / EqualizerAPO / CSV, and self-contained export. |
| **Measurement-grade analysis** — ITU-R BS.1770-4 integrated/momentary/short-term LUFS, EBU Tech 3342 loudness range, 4× oversampled true peak, crest factor, clipping/DC detection, 1/3-octave balance, spectral flatness/centroid, resonance detection. | **A useful advisor** — auto-preamp from worst-case headroom, clipping-risk prediction for a profile × content pair, resonance-to-notch suggestions, conservative Harman target matching, and plain-English warnings with machine-readable actions. |
| **PipeWire-native** — a compiled SPA filter node with hot-reloading config, a JACK/PipeWire-JACK real-time host, graph discovery, rule-based device/app switching, desktop notifications, systemd user units, XDG paths. | **Self-maintaining** — login units, an event-driven watcher that re-links streams in tens of milliseconds, optional zero-gap WirePlumber policy, and automatic host recovery after a crash. |
| **Offline rendering** — `apply` and `batch` run the same native chain with bit-identical behavior, latency compensation, two-pass LUFS normalization with true-peak ceiling, TPDF dither, and metadata preservation. | **Hard on itself** — profile schema errors *and* warnings, independent native config validation, NumPy fallback when the core cannot load, corrupt-config quarantine, stale-socket recovery, and `eqforge doctor`. |

## Architecture

```mermaid
flowchart TB
    subgraph control["Control plane · Python"]
        CLI[CLI]
        TUI[Terminal studio]
        GUI[Browser studio]
        D[JSON-RPC daemon]
        A[analysis + advisor]
    end

    CFG[(resolved<br/>dsp-config JSON)]
    subgraph rtt["Real-time · native"]
        SPA[PipeWire SPA filter]
        HOST[eqforge-rt · JACK]
    end
    CORE[libeqforge · C11<br/>no allocs · no locks]

    CLI --> D
    TUI --> D
    GUI --> D
    D --> A
    D --> CFG
    CFG --> SPA
    CFG --> HOST
    SPA --> CORE
    HOST --> CORE
```

Core limits are compile-time constants, not runtime surprises
([`core/include/eqforge/types.h`](core/include/eqforge/types.h)): **16 channels**,
**64 bands per channel**, **8192 FIR taps per channel**, 8192-sample blocks.

## A profile is a program for your ears

Profiles are human-readable JSON, versioned, inheritable, and validated before
anything reaches the engine:

```json
{
  "format": "eqforge.profile",
  "format_version": 2,
  "id": "hd650.desk",
  "extends": ["headphone-base"],
  "preamp": { "mode": "auto" },
  "eq": {
    "filters_op": "append",
    "filters": [
      { "type": "highpass", "freq": 28, "q": 0.71, "name": "sub-sonic guard" },
      { "type": "peak", "freq": 105, "gain_db": 5.1, "q": 1.10, "name": "bass body" },
      { "type": "notch", "freq": 4210, "q": 12.0, "name": "driver resonance" }
    ]
  },
  "crossfeed": { "enabled": true, "level_db": -6.5, "fc_hz": 700 },
  "limiter": { "enabled": true, "ceiling_db": -1.0 }
}
```

```
flat                 safety limiter, nothing else
└── headphone-base   gentle Harman-ish tilt
    └── hd650.desk           per-unit correction  ← the profile above
        └── hd650.late-night adds compression for the apartment
```

`eqforge show hd650.desk --resolved` prints the exact document the native core
parses. Inheritance is resolved, disabled filters are dropped, auto-preamp
becomes a concrete headroom value, and the C core re-validates the result
independently.

<details>
<summary><b>See the resolved output</b></summary>

```jsonc
{
  "preamp_db": -9.6,                     // -(4.5 + 5.1) dB of positive gain
  "eq": {
    "filters": [                       // inherited + local bands, flattened
      {"type": "lowshelf", "freq": 105.0, "gain_db": 4.5, "q": 0.9, "enabled": true, "use_q": false, "slope": 0.71},
      {"type": "peak", "freq": 2800.0, "gain_db": -1.0, "q": 1.5, "enabled": true},
      {"type": "highpass", "freq": 28.0, "gain_db": 0.0, "q": 0.71, "enabled": true},
      {"type": "notch", "freq": 4210.0, "gain_db": 0.0, "q": 12.0, "enabled": true}
    ]
  },
  "post_gain_db": 0.0,
  "crossfeed": {"enabled": true, "level_db": -6.5, "fc_hz": 700.0},
  "compressor": {"enabled": false, "threshold_db": -18.0, "ratio": 3.0, "knee_db": 6.0, "attack_ms": 10.0, "release_ms": 120.0, "makeup_db": 0.0, "stereo_link": true, "rms_detect": false},
  "limiter": {"enabled": true, "ceiling_db": -1.0, "attack_ms": 5.0, "release_ms": 60.0, "lookahead_ms": 1.5, "knee_db": 3.0}
}
```

</details>

The full format — filter ranges, matching rules, inheritance semantics, and
validation — is specified in [docs/profile-format.md](docs/profile-format.md).

## Set it once

System audio normally needs a human: start the host, wire it into the graph,
and re-wire every time a player restarts a stream. EQForge handles that itself.

```sh
eqforge system setup             # native integration + systemd user units
eqforge system start             # JACK host + daemon
eqforge system autostart on      # login persistence
eqforge system always-on on --now # optional: streams start on EQForge
```

What stays running:

| Unit | Runs | Supervision |
|---|---|---|
| `eqforge-rt.service` | the real-time host, wrapped in `pw-jack` when PipeWire provides JACK | `Restart=on-failure`, `RestartSec=2`, `Nice=-11` |
| `eqforge-daemon.service` | the control daemon with `--auto-wire` | ordered after PipeWire, WirePlumber and the host |

Units are generated from *your* install, so paths are absolute and correct:
your venv interpreter, your host binary, `PYTHONPATH` for an in-tree checkout,
and `XDG_RUNTIME_DIR=%t` for the control sockets.

- **Streams are re-linked automatically.** The daemon fingerprints the PipeWire
  graph each tick; when a player restarts and comes back wired straight to the
  sink, it is moved back through the processor — typically in a second or two.
- **A crashed host comes back.** systemd restarts it; a deliberate
  `eqforge system stop` stays stopped.
- **Zero-gap is available.** The optional WirePlumber policy creates new
  streams directly on EQForge's inputs, so they are processed from their first
  sample.

Automatic graph rewriting is **off by default** and only happens when you ask
for it. Details: [docs/pipewire-integration.md](docs/pipewire-integration.md).

## One-minute tour

```console
$ eqforge suggest vocal-demo.wav --target harman-overear --save-as auto-match
  Target: harman-overear
  rms deviation  4.2 dB
  max deviation  8.9 dB

  Suggested corrective filters:
  type      freq     gain    q
  ----------------------------
  lowshelf  63 Hz    -4.2    0.71
  peak      250 Hz   -2.8    1.3
  peak      6300 Hz  +3.1    1.3
  saved as profile auto-match → ~/.config/eqforge/profiles/auto-match.json

$ eqforge apply auto-match --normalize -16 vocal-demo.wav final.flac
  ✓ final.flac  (native engine, 71.3× realtime, normalized +4.2 dB)
```

## Command map

| Group | Commands |
|---|---|
| **Analyze & render** | `analyze` · `apply` · `batch` · `suggest` · `synth` |
| **Profiles** | `list-profiles` · `show` · `new` · `import` · `export` · `diff` · `validate` · `delete` |
| **Live session** | `status` · `devices` · `streams` · `set-profile` · `bypass` · `ab` |
| **System** | `system setup\|start\|stop\|status\|wire\|autostart\|always-on` · `daemon start\|stop\|restart\|status\|run` · `gui` |
| **Meta** | `tui` · `doctor` · `version` |

Global flags: `--json` on every command, plus `--verbose` and `--quiet`. The
daemon speaks JSON-RPC over a Unix socket and HTTP with an SSE event stream.
See [docs/cli.md](docs/cli.md) and [docs/configuration.md](docs/configuration.md).

## Requirements

- Linux with PipeWire (recommended) or JACK; Python ≥ 3.10
- `gcc` and `make` for the native core, or use the NumPy fallback
- Python: `numpy`, `scipy`, `soundfile`
- Optional: `ffmpeg` (MP3/M4A/OPUS), PipeWire CLI tools (`pw-dump`, `pw-link`),
  `pipewire-jack` (provides `pw-jack`)

## Docs

| | |
|---|---|
| [Quick start](docs/installation.md) | Install, build options, rollback |
| [Terminal studio](docs/tui.md) | Workspaces, keys, Nocturne design |
| [Browser studio](docs/gui.md) | GUI features and controls |
| [CLI reference](docs/cli.md) | Every command and flag |
| [Configuration](docs/configuration.md) | XDG paths, app config, matching rules |
| [Profile format](docs/profile-format.md) | The normative profile spec |
| [Architecture](docs/architecture.md) | Design decisions and boundaries |
| [PipeWire](docs/pipewire-integration.md) | Graph wiring, zero-gap policy, events |
| [Development](docs/development.md) | Build, test, and contribution workflow |
| [Troubleshooting](docs/troubleshooting.md) | When audio does not cooperate |

## Development

```sh
make -C core     # native core only
make             # core + PipeWire module + JACK host (optional parts skip cleanly)
make test        # C core, SPA module, JACK host, Python suite
make lint        # pyflakes over eqforge/ and tests/
```

The native core currently passes **1,181 checks**; the Python suite has
**300+ tests** covering parity with the native engine, analysis, profiles and
inheritance, CLI, daemon RPC, wiring, autostart, rt-host supervision, and the
terminal studio.

Three documents record how the codebase got here and are worth reading if you
are evaluating it seriously: [AUDIT_REPORT.md](AUDIT_REPORT.md),
[REPAIR_LOG.md](REPAIR_LOG.md), and [TEST_RESULTS.md](TEST_RESULTS.md). The rule
they follow is simple:

> **An exit code is not evidence.** A fix is proven by a test that checks
> observable behavior, or by a number produced by a command.

## License

EQForge is **dual-licensed**.

- **GPLv3** — free for individuals, the Linux community, and open-source
  projects. Derivative works and redistributions stay under GPLv3.
- **Commercial** — for proprietary integration, OEM/hardware products, DAW or
  plugin bundling, and any distribution that cannot release its own source
  under GPLv3.

See [LICENSE](LICENSE) and [LICENSE.COMMERCIAL.md](LICENSE.COMMERCIAL.md).
Licensing questions: [erfanjaster@gmail.com](mailto:erfanjaster@gmail.com)
(kept confidential).

Contributions are welcome and must be offered under both licenses. By opening a
pull request you agree to that.

## Support the project

The contributions that help most are not financial:

- **Report precisely.** A reproducible bug with `eqforge doctor` output beats
  ten vague ones.
- **Send measurements.** Correction data for gear you own and real latency
  numbers improve the advisor for everyone.
- **Send patches — especially tests.** An unproven fix is an unfinished one.
- **Tell the Linux audio community it exists.**

If you would rather fund development directly, donations are accepted on the
networks below. **Each address belongs to one network; cross-network transfers
are unrecoverable.**

<details>
<summary><b>Donation addresses</b></summary>

| Network | Address |
|---|---|
| **Bitcoin** (BTC, bech32) | `bc1q3lu39kkt2ycajj49wyk0ckvch448vjhxll6urp` |
| **Ethereum** (ETH / ERC-20, mainnet) | `0x0AAd5b9a08F43eEbeaC51d3E229D9905b6e1a17f` |
| **Solana** (SOL / SPL) | `5JsqSfVyJgXyYLg9p6Yc6ChvVtdob6pL8hGQ7953hjxk` |

Donations are gifts, not purchases: they confer no commercial license, priority
support, or roadmap claim. No tiers, no perks.

</details>

## Acknowledgements

**PipeWire** for a graph-based audio session that a filter node and a JACK
client can both join; **WirePlumber** for device and session policy; **JACK**
for the real-time client model; and the wider Linux audio community, including
**Ardour**, **AutoEQ**, **Room EQ Wizard**, and **Equalizer APO**, whose formats
EQForge imports and whose work it builds on. Standards implemented here belong
to their authors: ITU-R BS.1770-4 and EBU Tech 3342.

---

<div align="center">

**EQForge** · profile-driven smart audio processing for Linux
· [docs](docs/) · [issues](https://github.com/erfanjaster/eqforge/issues)
· GPLv3 or commercial

</div>
