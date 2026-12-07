"""Terminal UI: launch behavior, real backend integration, and screen smoke tests."""
from __future__ import annotations

import asyncio


class StubBackend:
    """A complete in-memory backend for UI interaction tests."""

    def __init__(self):
        self.active_profile = "flat"
        self.slot_a = "flat"
        self.slot_b = "music"
        self.active_slot = "A"
        self.bypass = False
        self.activated: list[tuple[str, str | None]] = []
        self._profiles = [
            {"id": "flat", "name": "Flat", "builtin": True, "tags": ["reference"],
             "description": "Flat response with safety limiting."},
            {"id": "music", "name": "Music", "builtin": True, "tags": ["warm"],
             "description": "A gentle musical curve."},
            {"id": "voice", "name": "Voice", "builtin": True, "tags": ["speech"],
             "description": "Presence for spoken word."},
        ]

    def profiles(self):
        return list(self._profiles)

    def profile(self, profile_id):
        entry = next(p for p in self._profiles if p["id"] == profile_id)
        return {
            **entry,
            "dsp": {"preamp_db": -1.5,
                    "eq": {"filters": [
                        {"type": "peak", "freq": 1200, "gain_db": 2.5,
                         "q": 0.9, "enabled": True},
                    ]}},
            "curve": {"freqs": [20, 100, 1000, 10000, 20000],
                      "db": [-1.5, 0.5, 1.0, -0.5, -1.5]},
            "stages": {"crossfeed": False, "compressor": False,
                       "limiter": True},
        }

    def runtime_snapshot(self):
        return {
            "version": "1.1.0",
            "daemon": False,
            "active_profile": self.active_profile,
            "slot_a": self.slot_a,
            "slot_b": self.slot_b,
            "active_slot": self.active_slot,
            "bypass": self.bypass,
            "rt": {"running": False, "momentary_lufs": -23.4,
                   "latency_frames": 1024, "sample_rate": 48000},
            "native": {"available": True, "version": "1.1.0"},
            "pipewire": {"available": True},
            "default_sink": "alsa_output.test",
        }

    def activate(self, profile_id, slot=None):
        self.activated.append((profile_id, slot))
        if slot in ("A", "B"):
            if slot == "A":
                self.slot_a = profile_id
            else:
                self.slot_b = profile_id
        else:
            if self.active_slot == "A":
                self.slot_a = profile_id
            else:
                self.slot_b = profile_id
        self.active_profile = profile_id
        return self.runtime_snapshot()

    def toggle_bypass(self, value=None):
        self.bypass = (not self.bypass) if value is None else bool(value)
        return self.runtime_snapshot()

    def switch_ab(self, slot=None):
        self.active_slot = ("B" if self.active_slot == "A" else "A") \
            if slot is None else slot
        self.active_profile = self.slot_a if self.active_slot == "A" \
            else self.slot_b
        return self.runtime_snapshot()


# --------------------------------------------------------------------- CLI --

def test_bare_interactive_eqforge_launches_tui():
    from eqforge.cli.main import should_launch_tui

    assert should_launch_tui([], stdin_tty=True, stdout_tty=True)
    assert not should_launch_tui([], stdin_tty=False, stdout_tty=True)
    assert not should_launch_tui([], stdin_tty=True, stdout_tty=False)
    assert not should_launch_tui(["status"], stdin_tty=True, stdout_tty=True)
    assert not should_launch_tui(["--json"], stdin_tty=True, stdout_tty=True)


def test_bare_noninteractive_eqforge_prints_help(capsys):
    from eqforge.cli.main import main

    assert main([]) == 0
    captured = capsys.readouterr()
    assert "usage: eqforge" in captured.out
    assert "tui" in captured.out


def test_tui_subcommand_dispatches_to_runner(monkeypatch):
    from eqforge.cli import main as cli_main

    calls = []
    monkeypatch.setattr(cli_main, "_launch_tui", lambda: calls.append(True) or 0)
    assert cli_main.main(["tui"]) == 0
    assert calls == [True]


# ----------------------------------------------------------------- backend --

def test_backend_reads_real_profiles_without_spawning_daemon(isolated_home):
    from eqforge.tui.backend import TuiBackend

    backend = TuiBackend()
    snapshot = backend.runtime_snapshot()
    profiles = backend.profiles()

    assert snapshot["daemon"] is False
    assert snapshot["version"]
    assert snapshot["active_profile"] == "flat"
    assert any(p["id"] == "flat" for p in profiles)
    assert not (isolated_home / "run" / "eqforge" / "daemon.sock").exists()


def test_profile_detail_contains_resolved_dsp_and_curve(isolated_home):
    from eqforge.tui.backend import TuiBackend

    detail = TuiBackend().profile("bass-boost")

    assert detail["id"] == "bass-boost"
    assert detail["dsp"]["eq"]["filters"]
    assert len(detail["curve"]["freqs"]) == len(detail["curve"]["db"])
    assert len(detail["curve"]["freqs"]) >= 64
    assert any(abs(v) > 0.1 for v in detail["curve"]["db"])
    assert set(detail["stages"]) == {"crossfeed", "convolver",
                                     "compressor", "limiter"}


def test_activation_uses_real_daemon_rpc_state(isolated_home):
    from eqforge.daemon.server import Daemon
    from eqforge.tui.backend import TuiBackend

    daemon = Daemon()
    try:
        backend = TuiBackend(rpc=daemon.rpc)
        result = backend.activate("music", slot="B")
        assert result["slot_b"] == "music"
        assert result["active_slot"] == "A"  # loading B does not switch to it
        assert daemon.state.slot_b == "music"
        switched = backend.switch_ab("B")
        assert switched["active_slot"] == "B"
        assert switched["active_profile"] == "music"
    finally:
        daemon.stop()


def test_analysis_and_target_match_use_real_dsp(isolated_home, wav_file):
    from eqforge.tui.backend import TuiBackend

    backend = TuiBackend()
    result = backend.analyze_file(str(wav_file), profile_id="flat")
    report = result["report"]

    assert report["sample_rate"] == 48000
    assert report["integrated_lufs"] < 0
    assert report["spectrum"]["freqs"]
    assert isinstance(result["advice"]["findings"], list)

    suggestion = backend.suggest_eq(report["spectrum"], target="flat",
                                    max_filters=3)
    assert suggestion["target"] == "flat"
    assert "suggested_filters" in suggestion


def test_save_suggestion_as_user_profile(isolated_home):
    from eqforge.profiles.store import ProfileStore
    from eqforge.tui.backend import TuiBackend

    backend = TuiBackend()
    result = backend.save_profile({
        "id": "my.tui.profile",
        "name": "My TUI Profile",
        "preamp": {"mode": "auto"},
        "eq": {"filters": [
            {"type": "peak", "freq": 1000, "gain_db": -3.0, "q": 1.2},
        ]},
    })

    assert result["id"] == "my.tui.profile"
    loaded = ProfileStore().load("my.tui.profile")
    assert loaded.name == "My TUI Profile"
    assert loaded.filters[0].gain_db == -3.0


def test_create_import_export_and_validate_profile(isolated_home, tmp_path):
    from eqforge.profiles.store import ProfileStore
    from eqforge.tui.backend import TuiBackend

    backend = TuiBackend()
    created = backend.create_profile("my.new", "My New", base="flat")
    assert created["id"] == "my.new"
    assert ProfileStore().load("my.new").name == "My New"

    exported = backend.export_profile("my.new", tmp_path / "my.new.json")
    assert exported["path"].endswith("my.new.json")
    assert '"id": "my.new"' in (tmp_path / "my.new.json").read_text()

    report = backend.validate_profile("my.new")
    assert report["valid"] is True
    assert report["errors"] == []

    imported = backend.import_profile(str(tmp_path / "my.new.json"),
                                      profile_id="my.imported")
    assert imported["id"] == "my.imported"
    assert ProfileStore().load("my.imported").name == "My New"


# -------------------------------------------------------------------- UI --

def run_ui(app, scenario):
    async def runner():
        async with app.run_test(size=(140, 44)) as pilot:
            await pilot.pause()
            await scenario(pilot)

    asyncio.run(runner())


def run_ui_size(app, scenario, size):
    async def runner():
        async with app.run_test(size=size) as pilot:
            await pilot.pause()
            await scenario(pilot)

    asyncio.run(runner())


def test_tui_dashboard_and_navigation(isolated_home):
    from textual.widgets import Static
    from eqforge.tui.app import EQForgeApp

    app = EQForgeApp(backend=StubBackend())

    async def scenario(pilot):
        assert "FLAT" in str(app.query_one("#dash-active", Static).render()).upper()
        assert app.query_one("#content").current == "dashboard"

        await pilot.press("2")
        await pilot.pause()
        assert app.query_one("#content").current == "profiles"

        await pilot.press("3")
        await pilot.pause()
        assert app.query_one("#content").current == "analyze"

        await pilot.press("4")
        await pilot.pause()
        assert app.query_one("#content").current == "system"

        await pilot.press("1")
        await pilot.pause()
        assert app.query_one("#content").current == "dashboard"

    run_ui(app, scenario)


def test_profile_search_and_activation(isolated_home):
    from textual.widgets import Input, ListView
    from eqforge.tui.app import EQForgeApp

    backend = StubBackend()
    app = EQForgeApp(backend=backend)

    async def scenario(pilot):
        await pilot.press("2")
        await pilot.pause()
        search = app.query_one("#profile-search", Input)
        search.value = "voice"
        await pilot.pause()
        profile_list = app.query_one("#profile-list", ListView)
        assert len(profile_list.children) == 1

        profile_list.index = 0
        await pilot.pause()
        await pilot.click("#activate-profile")
        await pilot.pause()
        assert backend.activated[-1] == ("voice", None)
        assert backend.active_profile == "voice"

    run_ui(app, scenario)


def test_bypass_and_ab_shortcuts_update_live_state(isolated_home):
    from eqforge.tui.app import EQForgeApp

    backend = StubBackend()
    app = EQForgeApp(backend=backend)

    async def scenario(pilot):
        await pilot.press("b")
        await pilot.pause()
        assert backend.bypass is True

        await pilot.press("a")
        await pilot.pause()
        assert backend.active_slot == "B"
        assert backend.active_profile == "music"

    run_ui(app, scenario)


def test_analysis_result_renders_metrics_and_relative_spectrum(isolated_home):
    from eqforge.tui.app import EQForgeApp, CurveView, MetricCard

    app = EQForgeApp(backend=StubBackend())

    async def scenario(pilot):
        await pilot.press("3")
        await pilot.pause()
        app._analysis_done({
            "path": "/tmp/song.wav",
            "report": {
                "integrated_lufs": -14.2,
                "loudness_range_lu": 7.5,
                "true_peak_db": -1.1,
                "peak_db": -1.3,
                "crest_factor_db": 9.0,
                "duration_s": 12.0,
                "sample_rate": 48000,
                "channels": 2,
                "clipping_events": 0,
                "spectrum": {
                    "freqs": [100, 500, 1000, 5000, 10000],
                    "db": [-50.0, -40.0, -42.0, -45.0, -60.0],
                },
            },
            "advice": {"findings": [
                {"severity": "info", "message": "A test finding",
                 "hint": "A useful hint"},
            ]},
        })
        await pilot.pause()
        assert "-14.2" in str(
            app.query_one("#analysis-lufs", MetricCard)._value)
        curve = app.query_one("#analysis-spectrum", CurveView)._curve
        assert len(curve["freqs"]) == 5
        assert max(curve["db"]) == 2.0  # median of the 250 Hz..8 kHz band
        assert min(curve["db"]) < 0.0

    run_ui(app, scenario)


def test_analysis_file_summary_and_system_health(isolated_home):
    from textual.widgets import Static
    from eqforge.tui.app import EQForgeApp

    app = EQForgeApp(backend=StubBackend())

    async def scenario(pilot):
        await pilot.press("3")
        await pilot.pause()
        app._analysis_done({
            "path": "/tmp/song.wav",
            "report": {"integrated_lufs": -14.2, "loudness_range_lu": 7.5,
                       "true_peak_db": -1.1, "peak_db": -1.3,
                       "crest_factor_db": 9.0, "duration_s": 12.0,
                       "sample_rate": 48000, "channels": 2,
                       "clipping_events": 0,
                       "spectrum": {"freqs": [100, 1000, 10000],
                                    "db": [-50.0, -42.0, -60.0]}},
            "advice": {"findings": []},
        })
        await pilot.pause()
        assert "song.wav" in str(
            app.query_one("#analysis-file", Static).render())
        await pilot.press("4")
        await pilot.pause()
        assert "offline" in str(
            app.query_one("#sys-health", Static).render()).lower()

    run_ui(app, scenario)


def test_quit_shortcut_exits_cleanly(isolated_home):
    from eqforge.tui.app import EQForgeApp

    app = EQForgeApp(backend=StubBackend())

    async def scenario(pilot):
        await pilot.press("q")
        await pilot.pause()
        assert app.return_code == 0

    run_ui(app, scenario)


def test_chrome_replaces_footer_and_keeps_navigation(isolated_home):
    from eqforge.tui.app import EQForgeApp
    from eqforge.tui.widgets import KeyBar, TopBar

    app = EQForgeApp(backend=StubBackend())

    async def scenario(pilot):
        assert app.query_one("#topbar", TopBar)
        assert app.query_one("#keybar", KeyBar)
        assert app.query_one("#nav-dashboard").has_class("active")
        assert len(app.query("Footer")) == 0
        bar = app.query_one("#keybar", KeyBar)
        bar.set_status("Analyzing song…")
        assert "Analyzing song" in bar.render().plain

    run_ui(app, scenario)


def test_layout_smoke_at_wide_and_minimum_sizes(isolated_home):
    from eqforge.tui.app import EQForgeApp

    for size in ((140, 44), (100, 30), (90, 26)):
        app = EQForgeApp(backend=StubBackend())

        async def scenario(pilot):
            for key in "2341":
                await pilot.press(key)
                await pilot.pause()

        run_ui_size(app, scenario, size)


def test_profile_list_tags_and_detail_chain(isolated_home):
    from textual.widgets import Static
    from eqforge.tui.app import EQForgeApp

    app = EQForgeApp(backend=StubBackend())

    async def scenario(pilot):
        await pilot.press("2")
        await pilot.pause()
        first = app.query_one("#profile-list").children[0]
        text = str(first.query_one("Label").render())
        assert "reference" in text or "warm" in text
        chain = app.query_one("#profile-chain", Static)
        assert "LIMIT" in str(chain.render()).upper()

    run_ui(app, scenario)


def test_dashboard_signal_card_and_slot_click(isolated_home):
    from textual.widgets import Static
    from eqforge.tui.app import EQForgeApp

    backend = StubBackend()
    app = EQForgeApp(backend=backend)

    async def scenario(pilot):
        chain = app.query_one("#dash-chain", Static)
        assert "EQ" in str(chain.render()).upper()
        assert app.query_one("#slot-a") and app.query_one("#slot-b")
        await pilot.click("#slot-b")
        await pilot.pause()
        assert backend.active_slot == "B"
        app._apply_runtime({**backend.runtime_snapshot(),
                            "default_sink": "alsa_output." + "very-long-" * 6 +
                                            "analog-stereo"})
        await pilot.pause()
        value = app.query_one("#dash-output")._value
        assert "…" in value and len(value) <= 28

    run_ui(app, scenario)