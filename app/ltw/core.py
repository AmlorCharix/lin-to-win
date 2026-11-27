"""Wine runtime and prefix management for Lin-to-Win.

The Windows compatibility implementation is Wine itself. This module keeps
application records and isolated prefixes, and always starts Wine as a normal
Linux process (no guest OS or container is involved).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Sequence


class LinToWinError(RuntimeError):
    """An expected user-facing runtime or configuration error."""


@dataclass(frozen=True)
class Paths:
    data: Path
    runtime: Path | None = None

    @classmethod
    def discover(cls) -> "Paths":
        override = os.environ.get("LIN_TO_WIN_HOME")
        if override:
            data = Path(override).expanduser()
        else:
            data = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "lin-to-win"

        runtime_override = os.environ.get("LIN_TO_WIN_RUNTIME")
        runtime = Path(runtime_override).expanduser() if runtime_override else None
        return cls(data=data, runtime=runtime)

    @property
    def prefixes(self) -> Path:
        return self.data / "prefixes"

    @property
    def logs(self) -> Path:
        return self.data / "logs"

    @property
    def registry(self) -> Path:
        return self.data / "apps.json"


@dataclass
class AppRecord:
    app_id: str
    name: str
    prefix: str
    installer: str = ""
    executable: str = ""
    windows_version: str = "win10"
    dll_overrides: str = ""
    environment: dict[str, str] | None = None
    created_at: str = ""


def slugify(name: str) -> str:
    value = re.sub(r"[^a-z0-9._-]+", "-", name.strip().lower()).strip("-._")
    if not value:
        raise LinToWinError("Choose a name containing letters or numbers.")
    if len(value) > 48:
        value = value[:48].rstrip("-._")
    if not re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,47}", value):
        raise LinToWinError("Names may use letters, numbers, dots, underscores, and hyphens.")
    return value


class WineEngine:
    """Resolve the project runtime first, then the host Wine installation."""

    def __init__(self, paths: Paths, which: Callable[[str], str | None] = shutil.which):
        self.paths = paths
        self.which = which

    def tool(self, name: str) -> str:
        explicit = os.environ.get("LIN_TO_WIN_WINE")
        if explicit and name == "wine":
            return explicit
        if explicit:
            sibling = Path(explicit).expanduser().parent / name
            if sibling.is_file():
                return str(sibling)

        runtime = self.paths.runtime
        if runtime:
            candidate = runtime / "bin" / name
            if candidate.is_file():
                return str(candidate)

        system_candidate = Path("/usr/lib/lin-to-win/wine/bin") / name
        if system_candidate.is_file():
            return str(system_candidate)

        found = self.which(name)
        if found:
            return found

        if name == "winetricks":
            raise LinToWinError(
                "Winetricks is not installed. Install it from your Linux distribution to add common Windows components."
            )
        raise LinToWinError(
            f"Could not find '{name}'. Build the bundled Wine runtime with scripts/build-wine.sh "
            "or install Wine from your Linux distribution."
        )


class AppStore:
    WINDOWS_VERSIONS = {"win10", "win11", "win81", "win8", "win7", "winxp"}

    def __init__(self, paths: Paths | None = None, engine: WineEngine | None = None):
        self.paths = paths or Paths.discover()
        self.engine = engine or WineEngine(self.paths)

    def list_apps(self) -> list[AppRecord]:
        if not self.paths.registry.exists():
            return []
        try:
            raw = json.loads(self.paths.registry.read_text(encoding="utf-8"))
            if not isinstance(raw, dict) or not isinstance(raw.get("apps", []), list):
                raise ValueError("registry must be an object containing an apps array")
            apps: list[AppRecord] = []
            for item in raw.get("apps", []):
                if not isinstance(item, dict):
                    raise ValueError("app entries must be JSON objects")
                app = AppRecord(**item)
                if slugify(app.app_id) != app.app_id or app.prefix != app.app_id:
                    raise ValueError("app id or prefix is invalid")
                if app.windows_version not in self.WINDOWS_VERSIONS:
                    raise ValueError(f"invalid Windows version for {app.app_id}")
                if app.environment is not None:
                    if not isinstance(app.environment, dict) or not all(
                        isinstance(key, str) and isinstance(value, str)
                        for key, value in app.environment.items()
                    ):
                        raise ValueError(f"invalid environment settings for {app.app_id}")
                    if {key.upper() for key in app.environment} & {
                        "WINEPREFIX", "WINEARCH", "WINEDLLOVERRIDES", "HOME"
                    }:
                        raise ValueError(f"reserved environment setting for {app.app_id}")
                apps.append(app)
            return apps
        except (OSError, ValueError, TypeError) as exc:
            raise LinToWinError(f"Could not read {self.paths.registry}: {exc}") from exc

    def _save(self, apps: list[AppRecord]) -> None:
        self.paths.data.mkdir(parents=True, exist_ok=True, mode=0o700)
        payload = {"schema_version": 1, "apps": [asdict(app) for app in apps]}
        temp = self.paths.registry.with_suffix(".json.tmp")
        temp.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        os.chmod(temp, 0o600)
        temp.replace(self.paths.registry)

    def get_app(self, name: str) -> AppRecord:
        app_id = slugify(name)
        for app in self.list_apps():
            if app.app_id == app_id:
                return app
        raise LinToWinError(f"No managed app named '{name}' was found.")

    def create_prefix(self, name: str, windows_version: str = "win10") -> Path:
        if windows_version not in self.WINDOWS_VERSIONS:
            raise LinToWinError(f"Unsupported Windows version setting: {windows_version}")

        app_id = slugify(name)
        prefix = self.paths.prefixes / app_id
        marker = prefix / ".lin-to-win-prefix.json"
        if marker.exists():
            if prefix.is_symlink() or marker.is_symlink():
                raise LinToWinError(f"Refusing to use a symbolic-link prefix: {prefix}")
            try:
                owner = json.loads(marker.read_text(encoding="utf-8")).get("app_id")
            except (OSError, ValueError, AttributeError) as exc:
                raise LinToWinError(f"Could not verify prefix ownership: {prefix}") from exc
            if owner != app_id:
                raise LinToWinError(f"Prefix ownership does not match '{app_id}': {prefix}")
            self.set_windows_version_for_prefix(prefix, windows_version)
            return prefix

        # Never adopt or overwrite an existing directory that we do not own.
        if prefix.exists() and any(prefix.iterdir()):
            raise LinToWinError(f"Refusing to use non-empty unmanaged prefix directory: {prefix}")

        self.paths.prefixes.mkdir(parents=True, exist_ok=True, mode=0o700)
        prefix.mkdir(mode=0o700, exist_ok=True)
        env = os.environ.copy()
        env["WINEPREFIX"] = str(prefix)
        env.setdefault("WINEDEBUG", "-all")
        result = subprocess.run(
            [self.engine.tool("wineboot"), "--init"],
            env=env,
            check=False,
            text=True,
            capture_output=True,
        )
        if result.returncode:
            detail = (result.stderr or result.stdout).strip()
            raise LinToWinError(f"Wine could not create the prefix ({result.returncode}). {detail}")

        marker.write_text(
            json.dumps({"schema_version": 1, "app_id": app_id, "created_at": _now()}, indent=2) + "\n",
            encoding="utf-8",
        )
        os.chmod(marker, 0o600)
        self.set_windows_version_for_prefix(prefix, windows_version)
        return prefix

    def set_windows_version_for_prefix(self, prefix: Path, version: str) -> None:
        if version not in self.WINDOWS_VERSIONS:
            raise LinToWinError(f"Unsupported Windows version setting: {version}")
        env = os.environ.copy()
        env["WINEPREFIX"] = str(prefix)
        result = subprocess.run(
            [self.engine.tool("winecfg"), "-v", version], env=env, check=False, text=True, capture_output=True
        )
        if result.returncode:
            detail = (result.stderr or result.stdout).strip()
            raise LinToWinError(f"Wine could not set the Windows version ({result.returncode}). {detail}")

    def set_windows_version(self, name: str, version: str) -> AppRecord:
        if version not in self.WINDOWS_VERSIONS:
            raise LinToWinError(f"Unsupported Windows version setting: {version}")
        app = self.get_app(name)
        self.set_windows_version_for_prefix(self.paths.prefixes / app.prefix, version)
        app.windows_version = version
        self._replace(app)
        return app

    def install(self, name: str, installer: Path, windows_version: str = "win10") -> int:
        installer = installer.expanduser().resolve()
        if not installer.is_file() or installer.suffix.lower() not in {".exe", ".msi"}:
            raise LinToWinError("Choose an existing .exe or .msi installer.")

        app_id = slugify(name)
        if any(app.app_id == app_id for app in self.list_apps()):
            raise LinToWinError(f"An app named '{name}' is already managed.")

        prefix = self.create_prefix(app_id, windows_version)
        record = AppRecord(
            app_id=app_id,
            name=name.strip(),
            prefix=app_id,
            installer=str(installer),
            windows_version=windows_version,
            created_at=_now(),
        )
        self._save([*self.list_apps(), record])
        env = self._environment(record, prefix)
        if installer.suffix.lower() == ".msi":
            command = [self.engine.tool("wine"), "msiexec", "/i", str(installer)]
        else:
            command = [self.engine.tool("wine"), str(installer)]
        return self._run_logged(record, prefix, command, env)

    def add_executable(self, name: str, executable: Path, windows_version: str = "win10") -> AppRecord:
        executable = executable.expanduser().resolve()
        if not executable.is_file() or executable.suffix.lower() != ".exe":
            raise LinToWinError("Choose an existing .exe file.")
        app_id = slugify(name)
        if any(app.app_id == app_id for app in self.list_apps()):
            raise LinToWinError(f"An app named '{name}' is already managed.")
        self.create_prefix(app_id, windows_version)
        app = AppRecord(
            app_id=app_id,
            name=name.strip(),
            prefix=app_id,
            executable=str(executable),
            windows_version=windows_version,
            created_at=_now(),
        )
        self._save([*self.list_apps(), app])
        return app

    def set_executable(self, name: str, executable: Path) -> AppRecord:
        executable = executable.expanduser().resolve()
        if not executable.is_file() or executable.suffix.lower() != ".exe":
            raise LinToWinError("Choose an existing .exe file.")
        app = self.get_app(name)
        app.executable = str(executable)
        self._replace(app)
        return app

    def set_dll_overrides(self, name: str, overrides: str) -> AppRecord:
        if len(overrides) > 1024 or any(c in overrides for c in "\n\r\0"):
            raise LinToWinError("DLL overrides must be a single line of at most 1024 characters.")
        app = self.get_app(name)
        app.dll_overrides = overrides.strip()
        self._replace(app)
        return app

    def set_environment(self, name: str, key: str, value: str) -> AppRecord:
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key):
            raise LinToWinError("Environment variable names must use letters, numbers, and underscores.")
        if key.upper() in {"WINEPREFIX", "WINEARCH", "WINEDLLOVERRIDES", "HOME"}:
            raise LinToWinError(f"'{key}' is managed by Lin-to-Win and cannot be overridden here.")
        if "\0" in value or "\n" in value or "\r" in value:
            raise LinToWinError("Environment variable values must be a single line.")
        app = self.get_app(name)
        app.environment = app.environment or {}
        app.environment[key] = value
        self._replace(app)
        return app

    def install_dependencies(self, name: str, verbs: Sequence[str]) -> int:
        if not verbs:
            raise LinToWinError("Enter one or more Winetricks dependency names.")
        if len(verbs) > 16 or any(
            not isinstance(verb, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._+-]{0,63}", verb)
            for verb in verbs
        ):
            raise LinToWinError("Dependency names must be simple Winetricks verbs (letters, numbers, dots, +, _ or -).")

        app = self.get_app(name)
        prefix = self.paths.prefixes / app.prefix
        marker = prefix / ".lin-to-win-prefix.json"
        if prefix.is_symlink() or marker.is_symlink() or not marker.is_file():
            raise LinToWinError(f"Managed prefix is missing or damaged: {prefix}")
        try:
            owner = json.loads(marker.read_text(encoding="utf-8")).get("app_id")
        except (OSError, ValueError, AttributeError) as exc:
            raise LinToWinError(f"Could not verify prefix ownership: {prefix}") from exc
        if owner != app.app_id:
            raise LinToWinError(f"Prefix ownership does not match '{app.name}': {prefix}")

        env = self._environment(app, prefix)
        env["WINE"] = self.engine.tool("wine")
        env["WINESERVER"] = self.engine.tool("wineserver")
        command = [self.engine.tool("winetricks"), "-q", *verbs]
        return self._run_logged(app, prefix, command, env)

    def launch(self, name: str, executable: str | None = None, args: Sequence[str] = ()) -> int:
        app = self.get_app(name)
        target = executable or app.executable
        if not target:
            raise LinToWinError(f"No executable is set for '{app.name}'. Choose an .exe in the desktop app.")
        target_path = Path(target).expanduser()
        if not _looks_like_windows_path(target) and not target_path.is_file():
            raise LinToWinError(f"Executable does not exist: {target}")

        prefix = self.paths.prefixes / app.prefix
        if not (prefix / ".lin-to-win-prefix.json").is_file():
            raise LinToWinError(f"Managed prefix is missing or damaged: {prefix}")
        env = self._environment(app, prefix)
        command = [self.engine.tool("wine"), target, *args]
        return self._run_logged(app, prefix, command, env)

    def remove_app(self, name: str, delete_prefix: bool = False) -> None:
        app = self.get_app(name)
        prefix = self.paths.prefixes / app.prefix
        if delete_prefix:
            marker = prefix / ".lin-to-win-prefix.json"
            if prefix.is_symlink() or not marker.is_file():
                raise LinToWinError(f"Refusing to remove an unrecognized prefix: {prefix}")
            try:
                owner = json.loads(marker.read_text(encoding="utf-8")).get("app_id")
            except (OSError, ValueError, AttributeError) as exc:
                raise LinToWinError(f"Could not verify prefix ownership: {prefix}") from exc
            if owner != app.app_id:
                raise LinToWinError(f"Prefix ownership does not match '{app.name}': {prefix}")
            shutil.rmtree(prefix)
            log = self.log_path(app.app_id)
            if log.exists():
                log.unlink()
        self._save([item for item in self.list_apps() if item.app_id != app.app_id])

    def list_prefixes(self) -> list[tuple[str, Path]]:
        if not self.paths.prefixes.is_dir():
            return []
        result: list[tuple[str, Path]] = []
        for prefix in self.paths.prefixes.iterdir():
            marker = prefix / ".lin-to-win-prefix.json"
            if prefix.is_symlink() or not prefix.is_dir() or not marker.is_file():
                continue
            try:
                owner = json.loads(marker.read_text(encoding="utf-8")).get("app_id")
            except (OSError, ValueError, AttributeError):
                continue
            if owner == prefix.name:
                result.append((prefix.name, prefix))
        return sorted(result, key=lambda item: item[0])

    def delete_prefix(self, name: str) -> None:
        prefix = self.paths.prefixes / slugify(name)
        if prefix.is_symlink():
            raise LinToWinError(f"Refusing to remove a symbolic-link prefix: {prefix}")
        marker = prefix / ".lin-to-win-prefix.json"
        if not marker.is_file():
            raise LinToWinError(f"Refusing to remove an unrecognized prefix: {prefix}")
        try:
            owner = json.loads(marker.read_text(encoding="utf-8")).get("app_id")
        except (OSError, ValueError, AttributeError) as exc:
            raise LinToWinError(f"Could not verify prefix ownership: {prefix}") from exc
        if owner != prefix.name:
            raise LinToWinError(f"Prefix ownership does not match its directory: {prefix}")
        shutil.rmtree(prefix)
        apps = self.list_apps()
        self._save([app for app in apps if app.prefix != prefix.name])
        log = self.log_path(prefix.name)
        if log.exists():
            log.unlink()

    def log_path(self, name: str) -> Path:
        return self.paths.logs / f"{slugify(name)}.log"

    def _environment(self, app: AppRecord, prefix: Path) -> dict[str, str]:
        env = os.environ.copy()
        env["WINEPREFIX"] = str(prefix)
        env.setdefault("WINEDEBUG", "-all")
        if app.dll_overrides:
            env["WINEDLLOVERRIDES"] = app.dll_overrides
        env.update(app.environment or {})
        return env

    def _run_logged(self, app: AppRecord, prefix: Path, command: list[str], env: dict[str, str]) -> int:
        self.paths.logs.mkdir(parents=True, exist_ok=True, mode=0o700)
        log = self.log_path(app.app_id)
        if log.is_symlink():
            raise LinToWinError(f"Refusing to write to a symbolic-link log: {log}")
        descriptor = os.open(log, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        os.chmod(log, 0o600)
        with os.fdopen(descriptor, "a", encoding="utf-8") as stream:
            stream.write(f"\n[{_now()}] $ {command!r}\n")
            stream.flush()
            result = subprocess.run(
                command,
                cwd=prefix / "drive_c",
                env=env,
                stdout=stream,
                stderr=subprocess.STDOUT,
                check=False,
            )
            stream.write(f"\n[exit {result.returncode}]\n")
        return result.returncode

    def _replace(self, updated: AppRecord) -> None:
        apps = self.list_apps()
        for index, app in enumerate(apps):
            if app.app_id == updated.app_id:
                apps[index] = updated
                self._save(apps)
                return
        raise LinToWinError(f"No managed app named '{updated.name}' was found.")


def _looks_like_windows_path(value: str) -> bool:
    return bool(re.match(r"^[A-Za-z]:[\\/]", value))


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
