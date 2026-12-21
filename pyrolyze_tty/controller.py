"""Synchronous, pane-scoped terminal actions and observable facts."""
import logging
import sys
from collections import deque
from dataclasses import dataclass
from enum import Enum, auto
from itertools import count
from types import MappingProxyType

from .core import ResizeMode
from .encoding import ALT, CTRL, KEYS, SHIFT, SUPER

_generations = count(1)
_log = logging.getLogger(__name__)
_UNSHIFTED = str.maketrans("!@#$%^&*()_+{}|:\"<>?~", "1234567890-=[]\\;',./`")


class Action(Enum):
    COPY = auto()
    PASTE = auto()
    SELECT_ALL = auto()
    SCROLL = auto()  # signed row delta
    PAGE = auto()  # signed viewport count
    THEME = auto()
    FAMILY = auto()
    RESIZE_MODE = auto()


class Result(Enum):
    APPLIED = auto()
    UNAVAILABLE = auto()
    INVALID = auto()
    STALE = auto()


@dataclass(frozen=True)
class Command:
    action: Action
    argument: str | int | ResizeMode | None = None


@dataclass(frozen=True)
class HostAction:
    name: str


@dataclass(frozen=True)
class Chord:
    key: str
    mods: int = 0

    def __post_init__(self):
        if isinstance(self.key, str) and len(self.key) == 1 and self.key.isascii():
            key = self.key.translate(_UNSHIFTED) if type(self.mods) is int and self.mods & SHIFT else self.key
            object.__setattr__(self, "key", key.upper())


@dataclass(frozen=True)
class TrustedBytes:
    data: bytes


@dataclass(frozen=True)
class PassThrough:
    """Bypass the default mapping and encode the original key."""


@dataclass(frozen=True)
class Config:
    theme: str | None = None
    family: str | None = None
    resize_mode: ResizeMode | None = None
    mappings: tuple[tuple[Chord, Command | HostAction | Chord | TrustedBytes | PassThrough], ...] = ()
    host_action_ids: frozenset[str] = frozenset()


@dataclass(frozen=True)
class Event:
    pane_id: str
    generation: int
    serial: int
    kind: str
    value: object
    source: str | None = None


def _identifier(name):
    return type(name) is str and bool(name.strip())


def _command(command):
    if not isinstance(command, Command) or not isinstance(command.action, Action):
        return False
    action, arg = command.action, command.argument
    if action in (Action.SCROLL, Action.PAGE):
        return type(arg) is int
    if action == Action.FAMILY:
        return _identifier(arg)
    if action == Action.THEME:
        return type(arg) is str and arg in ("dark", "light")
    if action == Action.RESIZE_MODE:
        return isinstance(arg, ResizeMode)
    return arg is None


def _chord(value):
    return (isinstance(value, Chord) and type(value.key) is str and value.key in KEYS
            and type(value.mods) is int and 0 <= value.mods <= (SHIFT | CTRL | ALT | SUPER))


def _host(value, ids):
    return isinstance(value, HostAction) and _identifier(value.name) and value.name in ids


def _validate(config):
    if not isinstance(config, Config):
        return False
    ids = config.host_action_ids
    if (type(ids) is not frozenset or not all(map(_identifier, ids))
            or type(config.mappings) is not tuple):
        return False
    for action, value in ((Action.THEME, config.theme), (Action.FAMILY, config.family),
                          (Action.RESIZE_MODE, config.resize_mode)):
        if value is not None and not _command(Command(action, value)):
            return False
    seen = set()
    for entry in config.mappings:
        if type(entry) is not tuple or len(entry) != 2:
            return False
        chord, target = entry
        if not _chord(chord) or chord in seen:
            return False
        seen.add(chord)
        if not (_command(target) or _chord(target) or _host(target, ids)
                or isinstance(target, PassThrough)
                or (isinstance(target, TrustedBytes) and type(target.data) is bytes and target.data)):
            return False
    return True


def defaults():
    shortcut = SUPER if sys.platform == "darwin" else CTRL | SHIFT
    return {
        Chord("A", shortcut): Command(Action.SELECT_ALL),
        Chord("C", shortcut): Command(Action.COPY),
        Chord("V", shortcut): Command(Action.PASTE),
        Chord("PageUp", SHIFT): Command(Action.PAGE, -1),
        Chord("PageDown", SHIFT): Command(Action.PAGE, 1),
    }


class Handle:
    """One generation. A request token is valid only inside its callback."""

    def __init__(self, grid, pane_id=None, callback=None):
        self.grid = grid
        self.pane_id = pane_id
        self.generation = next(_generations)
        self._callback = callback
        self._serial = count(1)
        self._queue = deque()
        self._dispatching = False
        self._facts = {}
        self._reply = None
        self.config = Config()
        self.keymap = MappingProxyType(defaults())

    def _queue_event(self, kind, value, source=None):
        event = Event(self.pane_id, self.generation, next(self._serial), kind, value, source)
        self._queue.append((event, self.grid._epoch))

    def publish(self):
        if not self._callback or self.grid is None:
            return
        for kind, value in self.grid.controller_facts():
            if self._facts.get(kind) != value:
                self._facts[kind] = value
                self._queue_event(kind, value)
        self._drain()

    def _drain(self):
        if self._dispatching:
            return
        self._dispatching = True
        try:
            while self._queue and self.grid is not None:
                event, self._reply_epoch = self._queue.popleft()
                self._reply = event if event.kind == "request" else None
                try:
                    self._callback(event)
                except Exception:
                    # Never format arbitrary callback exceptions or arguments.
                    _log.warning("Terminal callback failed for %s", _label(event.value, event.kind))
                finally:
                    self._reply = None
        finally:
            self._dispatching = False

    def configure(self, config):
        if self.grid is None:
            return Result.STALE
        if not _validate(config) or (not self._callback and config.host_action_ids):
            return Result.INVALID
        if config == self.config:
            return Result.APPLIED
        self._reply = None
        self._queue = deque(item for item in self._queue if item[0].kind != "request")
        old = self.config
        self.config = config
        self.keymap = MappingProxyType(defaults() | dict(config.mappings))
        for field, action in (("theme", Action.THEME), ("family", Action.FAMILY),
                              ("resize_mode", Action.RESIZE_MODE)):
            value = getattr(config, field)
            if value is not None and value != getattr(old, field):
                if self.grid is None or self.config is not config:
                    return Result.STALE
                self.execute(Command(action, value))
        return Result.APPLIED

    def request(self, target, source):
        if self.grid is None:
            return Result.STALE
        if source not in ("menu", "shortcut") or not (
                _command(target) or _host(target, self.config.host_action_ids)):
            return Result.INVALID
        if not self._callback:
            return self.execute(target)
        self._queue_event("request", target, source)
        self._drain()
        return Result.APPLIED

    def execute(self, command, *, request=None):
        if self.grid is None:
            return Result.STALE
        if request is not None:
            if request is not self._reply or request.value != command:
                return Result.STALE
            self._reply = None
            if (command == Command(Action.PASTE)
                    and (self._reply_epoch != self.grid._epoch or not self.grid.owns_paste(request.source))):
                return Result.STALE
        if not _command(command):
            return Result.INVALID
        try:
            return self._execute(command)
        except Exception:
            _log.warning("Terminal action failed for %s", command.action.name)
            return Result.UNAVAILABLE

    def _execute(self, command):
        grid, action, arg = self.grid, command.action, command.argument
        if action == Action.COPY:
            if not grid.can_copy:
                return Result.UNAVAILABLE
            grid.copy()
        elif action == Action.PASTE:
            if not grid.paste_action():
                return Result.UNAVAILABLE
        elif action == Action.SELECT_ALL:
            grid.select_all()
        elif action in (Action.SCROLL, Action.PAGE):
            grid.scroll_by(arg if action == Action.SCROLL else arg * grid.terminal.size[1])
        elif action == Action.FAMILY:
            grid.set_font_family(arg)
        elif action == Action.THEME:
            if not self._callback and grid.choose_theme:
                grid.choose_theme(arg)
            else:
                grid.set_theme(arg)
        elif action == Action.RESIZE_MODE:
            grid.resize_mode = arg
        return Result.APPLIED if self.grid is grid else Result.STALE

    def close(self):
        if self.grid is not None:
            self.grid._replace_handle(None, None, Config())

    def _invalidate(self):
        self._callback = self._reply = self.grid = None
        self._queue.clear()
        self._facts.clear()
        self.keymap = MappingProxyType({})
        self.config = Config()


def _label(value, fallback):
    if isinstance(value, Command):
        return value.action.name
    return value.name if isinstance(value, HostAction) else fallback


class Controlled:
    """Shared surface interface. Native callbacks and geometry outlive bindings."""

    choose_theme = None
    _handle = None
    _view_changing = False

    def bind_controller(self, pane_id, on_event, config=Config()):
        if not _identifier(pane_id) or not callable(on_event) or not _validate(config):
            raise ValueError("Invalid terminal binding")
        if not self._attached or not self._handle or self._handle.pane_id is not None:
            raise RuntimeError("Terminal is detached or already bound")
        return self._replace_handle(pane_id, on_event, config)

    def _replace_handle(self, pane_id, callback, config):
        if self._handle:
            self._handle._invalidate()
            self._handle = None
            self.retire_input()
            self.cancel_context()
            self.dismiss_menu()
        if not self._attached:
            return
        handle = self._handle = Handle(self, pane_id, callback)
        handle.configure(config)
        handle.publish()
        return handle

    def owns_paste(self, source):
        return self.owns_keyboard()

    def dismiss_menu(self):
        """Native adapters close an open menu when its binding ends."""

    def configure_controller(self, config):
        return self._handle.configure(config) if self._handle else Result.STALE

    def request(self, command, source="menu"):
        return self._handle.request(command, source) if self._handle else Result.STALE

    def controller_facts(self):
        return (("focus", self.owns_keyboard()), ("copy_available", self.can_copy),
                ("viewport", self.scroll_state))

    def publish(self):
        if self._handle and not self._view_changing:
            self._handle.publish()
