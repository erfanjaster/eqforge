# Terminal UI

EQForge ships a full-screen terminal studio for people who would rather stay in
the shell than open a browser.

```sh
eqforge          # on an interactive terminal
eqforge tui      # explicit, also works from launchers/scripts with a tty
```

Bare `eqforge` only launches the TUI when both stdin and stdout are terminals.
If output is piped or captured, it prints the normal CLI help instead, so
scripts never receive full-screen escape sequences. Every existing command
(`eqforge status`, `eqforge set-profile …`, `eqforge --json …`) keeps its
current behavior.

The TUI needs [Textual](https://textual.textualize.io/) (`textual>=8.2,<9`),
which is a normal Python dependency installed with EQForge.

## Nocturne design

The studio uses the Nocturne visual system, matched to a Material You / DMS
terminal rice: near-black `#131315`, text `#e4e2e3`, periwinkle `#bec6de`,
pink `#e2bbdb`, and coral `#ffb4ab`. The screen background is the terminal's
background colour, so terminal opacity and blur show through; the app does not
fake transparency.

Chrome is deliberately flat: a one-row status bar, a slim navigation rail, a
one-row key bar, and floating rounded cards with one-cell gaps. The key bar is
also the status line — it shows context key hints when idle and a transient
progress or error message when something is running. There is no stock
`Footer`. Navigation uses broadly available geometric glyphs, not Nerd Font
private-use icons.

Widths adapt at 120 columns (rail collapses to icons), 110 (metric strips
become a 2×2 grid), and 100 (split panes stack). The smallest supported layout
is 90×26; panes scroll rather than clipping fixed-height rows.

## Workspaces

### 1 · Dashboard

A hero response card with a filled, log-frequency EQ curve sits beside a
signal card: active profile and slot, momentary loudness meter, peak/rate,
processing chain, clickable A/B capsules, output device, engine and latency,
and start/stop, bypass, and A/B controls. There is no playback transport;
EQForge is not a player.

### 2 · Profiles

A searchable library of built-in and user profiles. Each row shows the name,
id/origin, and tags; the detail card shows the profile description, action
chips, processing chain, live log-frequency response, resolved preamp, band
count, and tags.

- **Enter** activates the highlighted profile.
- **Activate** applies it to the active slot.
- **Load A / Load B** stores it in a slot without changing the active slot;
  press `a` to compare.
- **Duplicate** copies a preset into your user profiles.
- **Delete** removes a user profile after confirmation. Built-ins are
  read-only.
- **New / Import / Export / Validate** create a profile, import
  AutoEQ/REW/EqualizerAPO/CSV/JSON files, export a self-contained resolved
  profile, and run schema/safety validation.

### 3 · Analyze

Enter a path to a WAV, FLAC, MP3, or any other supported audio file. Analysis
runs in a worker thread, so the interface stays responsive. A file summary sits
beside the hero, and the workspace shows integrated loudness, loudness range,
true peak, duration, the measured spectrum, and Smart Advisor findings.

Choose a target curve and select **Suggest EQ** to generate conservative,
gain-limited corrective bands, then **Save suggestion** to create a user
profile. Analysis and suggestions never overwrite an existing profile by
themselves.

### 4 · System

Daemon, RT engine, output and native-core state, plus a one-line health
summary; output-device selection; start/stop, stream wiring, auto-wire, login
autostart and always-on routing controls; Doctor checks and recent logs.
Optional components that are not installed are reported as such rather than
shown as successful.

## Keys

| Key | Action |
|---|---|
| `1` / `2` / `3` / `4` | Dashboard / Profiles / Analyze / System |
| `b` | Toggle bypass |
| `a` | Switch A/B slot |
| `r` | Refresh the current workspace |
| `?` | Keyboard help |
| `q` | Quit |
| `Enter` | Activate the highlighted profile / run the focused action |

## How it fits together

The TUI is a client, not a second audio engine. Read-only views use the real
profile store and local system probes; live operations go through the same
daemon JSON-RPC methods as the web GUI. Launching the TUI does not start the
daemon or change audio routing. Actions that need the daemon start it on
demand, exactly like the CLI.