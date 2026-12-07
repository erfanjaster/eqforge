"""Backend facade for the terminal UI.

The TUI is a client of the same primitives as the CLI, daemon and web GUI.
Read-only views never spawn the daemon; actions that change live audio do.
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable

from eqforge.profiles.store import ProfileStore

RpcCallable = Callable[[str, dict], dict]


class TuiBackend:
    """Small, testable facade over profiles, analysis and daemon RPC."""

    def __init__(self, rpc: RpcCallable | None = None,
                 store: ProfileStore | None = None):
        self._rpc = rpc
        self.store = store or ProfileStore()

    # ---------------------------------------------------------------- rpc --
    def _call(self, method: str, params: dict | None = None, *,
              autostart: bool = False, timeout: float = 3.0) -> dict:
        if self._rpc is not None:
            return self._rpc(method, params or {})
        from eqforge.daemon import client
        return client.call(method, params, autostart=autostart,
                           timeout=timeout)

    def _daemon_running(self) -> bool:
        if self._rpc is not None:
            return True
        from eqforge.daemon import client
        return client.daemon_running(timeout=0.2)

    # ----------------------------------------------------------- profiles --
    def profiles(self) -> list[dict]:
        return self.store.list_ids()

    def profile(self, profile_id: str) -> dict:
        from eqforge.profiles.resolve import to_dsp_config
        from eqforge.render.curve import FREQS, response_db

        entry = next((p for p in self.profiles()
                      if p["id"] == profile_id), None)
        if entry is None:
            raise ValueError(f"no such profile: {profile_id}")
        resolved = self.store.resolve_any(profile_id)
        dsp = to_dsp_config(resolved, base_dir=Path(entry["path"]).parent)
        response = response_db(dsp["eq"]["filters"]) + dsp["preamp_db"]
        # 160 log-spaced points is enough for a terminal curve while keeping
        # redraws cheap; the source grid is 512 points.
        import numpy as np
        idx = np.unique(np.linspace(0, len(FREQS) - 1, 160).astype(int))
        stages = {name: bool((resolved.get(name) or {}).get("enabled"))
                  for name in ("crossfeed", "convolver", "compressor",
                               "limiter")}
        return {
            **entry,
            "resolved": resolved,
            "dsp": dsp,
            "curve": {
                "freqs": [round(float(FREQS[i]), 3) for i in idx],
                "db": [round(float(response[i]), 4) for i in idx],
            },
            "stages": stages,
        }

    def activate(self, profile_id: str, slot: str | None = None) -> dict:
        params = {"profile": profile_id}
        if slot:
            params["slot"] = slot
        return self._call("set_profile", params, autostart=True)

    def switch_ab(self, slot: str | None = None) -> dict:
        return self._call("ab", {"slot": slot or "toggle"}, autostart=True)

    def toggle_bypass(self, value: bool | None = None) -> dict:
        params = {} if value is None else {"value": bool(value)}
        return self._call("bypass", params, autostart=True)

    def save_profile(self, raw: dict) -> dict:
        from eqforge.profiles.model import Profile
        profile = Profile.from_dict(raw)
        path = self.store.save(profile, raw=raw)
        warnings = [str(w) for w in getattr(self.store, "last_warnings", [])]
        result = {"id": profile.id, "name": profile.name, "path": str(path)}
        if warnings:
            result["warnings"] = warnings
        return result

    def create_profile(self, profile_id: str, name: str,
                       base: str | None = None) -> dict:
        import time
        from eqforge.profiles.model import Profile

        if any(p["id"] == profile_id and not p.get("builtin")
               for p in self.profiles()):
            raise ValueError(f"user profile {profile_id!r} already exists")
        if base:
            profile = Profile.from_dict(self.store.resolve_any(base))
            profile.id = profile_id
            profile.name = name
            profile.builtin = False
            profile.extends = []
            profile.created = time.time()
            profile.modified = 0.0
        else:
            profile = Profile(id=profile_id, name=name,
                              created=time.time())
        path = self.store.save(profile)
        return {"id": profile.id, "name": profile.name, "path": str(path)}

    def import_profile(self, path: str, profile_id: str | None = None,
                       name: str | None = None) -> dict:
        from eqforge.importers.detect import detect_and_import

        profile = detect_and_import(Path(path), store=self.store,
                                    new_id=profile_id or None)
        if name:
            profile.name = name
        profile.builtin = False
        saved = self.store.save(profile)
        return {"id": profile.id, "name": profile.name, "path": str(saved),
                "filters": len(profile.filters)}

    def export_profile(self, profile_id: str, dest: str | Path) -> dict:
        path = self.store.export(profile_id, Path(dest))
        return {"id": profile_id, "path": str(path)}

    def validate_profile(self, profile_id: str) -> dict:
        from eqforge.profiles.schema import validate_profile
        from eqforge.profiles.versioning import migrate, needs_migration

        raw = self.store.load_raw(profile_id)
        if needs_migration(raw):
            raw = migrate(raw)
        issues = validate_profile(raw)
        errors = [str(i) for i in issues if i.severity == "error"]
        warnings = [str(i) for i in issues if i.severity == "warning"]
        return {"valid": not errors, "errors": errors,
                "warnings": warnings}

    def duplicate(self, source_id: str, new_id: str) -> dict:
        path = self.store.duplicate(source_id, new_id)
        return {"id": new_id, "path": str(path)}

    def delete(self, profile_id: str) -> dict:
        if self._daemon_running():
            return self._call("delete_profile", {"profile": profile_id},
                              autostart=False)
        self.store.delete(profile_id)
        cfg = self.store.config()
        changed = False
        fallback = "flat" if profile_id != "flat" else None
        if fallback:
            for key in ("profile_a", "profile_b"):
                if cfg.get(key) == profile_id:
                    cfg[key] = fallback
                    changed = True
        if changed:
            self.store.save_config(cfg)
        return {"ok": True, "active_profile": cfg.get(
            "profile_a" if cfg.get("active_slot", "A") == "A"
            else "profile_b", "flat")}

    # ------------------------------------------------------------ runtime --
    def runtime_snapshot(self, detailed: bool = True) -> dict:
        from eqforge.native.loader import info as native_info
        from eqforge.version import __version__

        running = self._daemon_running()
        status = None
        if running:
            try:
                status = self._call("status", autostart=False, timeout=1.0)
            except Exception:  # noqa: BLE001 - status must stay renderable
                status = None
        cfg = self.store.config()
        slot = str((status or {}).get("active_slot")
                   or cfg.get("active_slot", "A"))
        slot_a = str((status or {}).get("slot_a")
                     or cfg.get("profile_a", "flat"))
        slot_b = str((status or {}).get("slot_b")
                     or cfg.get("profile_b", "flat"))
        active = str((status or {}).get("active_profile")
                     or (slot_a if slot == "A" else slot_b))
        snapshot = {
            "version": __version__,
            "daemon": bool(running and status is not None),
            "active_profile": active,
            "slot_a": slot_a,
            "slot_b": slot_b,
            "active_slot": slot,
            "bypass": bool((status or {}).get("bypass",
                                              cfg.get("bypass", False))),
            "auto_wire": bool((status or {}).get(
                "auto_wire", cfg.get("auto_wire", False))),
            "rt": (status or {}).get("rt") or {"running": False},
            "watch": (status or {}).get("watch") or {},
            "native": native_info(),
            "profiles": self.profiles(),
        }
        if detailed:
            snapshot.update(self._pipewire_summary())
        return snapshot

    def _pipewire_summary(self) -> dict:
        from eqforge.system import pipewire as pw
        try:
            available = pw.pipewire_available()
            return {
                "pipewire": {"available": available},
                "default_sink": pw.default_sink() if available else None,
            }
        except Exception as exc:  # noqa: BLE001 - optional system service
            return {"pipewire": {"available": False, "error": str(exc)},
                    "default_sink": None}

    def system_overview(self) -> dict:
        if self._daemon_running():
            try:
                return self._call("system_overview", autostart=False,
                                  timeout=3.0)
            except Exception:  # noqa: BLE001 - fall through to local view
                pass
        from eqforge.native.loader import info as native_info
        from eqforge.system import always_on, rthost
        from eqforge.cli import commands_system as cs
        from eqforge.daemon.state import EngineState

        units = cs._autostart_units()
        autostart = []
        for key in ("rt", "daemon"):
            unit = units[key]
            installed = unit.exists()
            autostart.append({
                "name": unit.name,
                "installed": installed,
                "enabled": cs._unit_word("is-enabled", unit.name,
                                          cs._ENABLED_WORDS)
                if installed else "not-found",
                "active": cs._unit_word("is-active", unit.name,
                                        cs._ACTIVE_WORDS)
                if installed else "not-found",
            })
        try:
            always = always_on.status()
        except Exception as exc:  # noqa: BLE001
            always = {"installed": False, "ok": False, "error": str(exc)}
        binary = rthost.find_binary()
        return {
            "native": native_info(),
            "rt_binary": str(binary) if binary else None,
            "autostart": autostart,
            "always_on": always,
            "auto_wire": bool(self.store.config().get("auto_wire")),
            "manage_rt": False,
            "rt": EngineState(self.store).rt_status(),
            **self._pipewire_summary(),
        }

    def devices(self) -> dict:
        if self._daemon_running():
            return self._call("devices", autostart=False)
        from eqforge.system import pipewire as pw
        if not pw.pipewire_available():
            return {"devices": [], "default_sink": None, "available": False}
        return {"devices": [d.to_dict() for d in pw.list_devices()],
                "default_sink": pw.default_sink(), "available": True}

    def start_rt(self) -> dict:
        return self._call("start_rt", {"channels": 2}, autostart=True,
                          timeout=15.0)

    def stop_rt(self) -> dict:
        return self._call("stop_rt", autostart=True)

    def wire(self) -> dict:
        return self._call("wire", autostart=True, timeout=15.0)

    def set_device(self, node_name: str) -> dict:
        return self._call("set_device", {"device": node_name}, autostart=True)

    def set_auto_wire(self, value: bool) -> dict:
        return self._call("set_auto_wire", {"value": value}, autostart=True)

    def set_autostart(self, value: bool) -> dict:
        return self._call("autostart", {"value": value}, autostart=True,
                          timeout=30.0)

    def set_always_on(self, value: bool) -> dict:
        return self._call("always_on", {"value": value}, autostart=True,
                          timeout=30.0)

    def doctor(self) -> dict:
        if self._daemon_running():
            return self._call("doctor", autostart=False, timeout=30.0)
        from eqforge.gui import actions
        return actions.doctor()

    def runtime_log(self, lines: int = 80) -> dict:
        if self._daemon_running():
            return self._call("runtime_log", {"lines": lines},
                              autostart=False)
        from eqforge.gui import actions
        return actions.runtime_log(lines)

    # ----------------------------------------------------------- analysis --
    def analyze_file(self, path: str, profile_id: str | None = None) -> dict:
        from eqforge.analysis.report import analyze
        from eqforge.audio.io import read
        from eqforge.smart.advisor import advise

        audio = read(path)
        report = analyze(audio.data, audio.sample_rate)
        resolved = None
        if profile_id:
            try:
                resolved = self.store.resolve_any(profile_id)
            except Exception:  # noqa: BLE001 - analysis is still useful
                profile_id = None
        advice = advise(report, resolved, audio.sample_rate)
        return {"path": str(path), "report": report.to_dict(),
                "advice": advice.to_dict(), "profile": profile_id}

    def suggest_eq(self, spectrum: dict, target: str = "harman-overear",
                   max_gain: float = 6.0, max_filters: int = 8) -> dict:
        from eqforge.gui import actions
        return actions.suggest_eq(spectrum, target, max_gain, max_filters)

    def save_suggestion(self, profile_id: str, name: str,
                        filters: list[dict]) -> dict:
        return self.save_profile({
            "id": profile_id,
            "name": name,
            "preamp": {"mode": "auto"},
            "eq": {"filters": filters},
            "limiter": {"enabled": True, "ceiling_db": -1.0},
        })