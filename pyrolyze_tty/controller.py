"""Synchronous, pane-scoped terminal actions and observable facts."""
import logging
import sys
from collections import deque
from dataclasses import dataclass
from enum import Enum, auto
from itertools import count
from types import MappingProxyType

from .core import ResizeMode
from .search import Hit
from .geometry import ScaleState, valid_scales
from .encoding import ALT, CTRL, KEYS, SHIFT, SUPER

_generations = count(1)
_log = logging.getLogger(__name__)
_UNSHIFTED = str.maketrans("!@#$%^&*()_+{}|:\"<>?~", "1234567890-=[]\\;',./`")


class Action(Enum):
    FIND = auto()
    HIDE_FIND = auto()
    NEXT_MATCH = auto()
    PREVIOUS_MATCH = auto()
    SET_TERMS = auto()
    SET_RULES = auto()
    CLEAR_SEARCH = auto()
    REVEAL = auto()
    MENU_CHOICE = auto()
    COPY = auto()
    PASTE = auto()
    SELECT_ALL = auto()
    SCROLL = auto()  # signed row delta
    PAGE = auto()  # signed viewport count
    THEME = auto()
    FAMILY = auto()
    RESIZE_MODE = auto()
    FONT_INCREASE = auto()
    FONT_DECREASE = auto()
    FONT_RESET = auto()
    SCALE_INCREASE = auto()
    SCALE_DECREASE = auto()
    SCALE_RESET = auto()


_SCALE_ACTIONS = {
    Action.FONT_INCREASE: ("font", 1), Action.FONT_DECREASE: ("font", -1),
    Action.FONT_RESET: ("font", 0), Action.SCALE_INCREASE: ("layout", 1),
    Action.SCALE_DECREASE: ("layout", -1), Action.SCALE_RESET: ("layout", 0),
}


class Result(Enum):
    APPLIED = auto()
    UNAVAILABLE = auto()
    INVALID = auto()
    STALE = auto()


@dataclass(frozen=True)
class Command:
    action: Action
    argument: str | int | ResizeMode | Hit | tuple | None = None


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
    scale: float = 1.0
    font_scale: float = 10.0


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
    if action in (Action.SET_TERMS, Action.SET_RULES):
        from .search import Term
        from .rules import Rule
        cls = Term if action == Action.SET_TERMS else Rule
        return isinstance(arg,tuple) and all(isinstance(item,cls) for item in arg)
    if action == Action.REVEAL:
        return isinstance(arg, Hit)
    if action == Action.MENU_CHOICE:
        return (isinstance(arg, tuple) and len(arg)==2 and type(arg[0]) is int
                and (arg[1] is None or _identifier(arg[1])))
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
    if not isinstance(config, Config) or not valid_scales(config.scale, config.font_scale):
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
        Chord("F", shortcut): Command(Action.FIND),
        Chord("=", shortcut): Command(Action.FONT_INCREASE),
        Chord("-", shortcut): Command(Action.FONT_DECREASE),
        Chord("0", shortcut): Command(Action.FONT_RESET),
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
            return Result.UNAVAILABLE if self.grid.resize_error else Result.APPLIED
        state = self.grid._scale_state.bases(config)
        family = config.family if config.family != self.config.family else None
        try:
            prepared = self.grid._prepare_change(state, family)
        except Exception:
            return Result.INVALID
        return self._apply_config(config, state, family, prepared)

    def _apply_config(self, config, state, family, prepared, *, handoff=False):
        self._reply = None
        self._queue = deque(item for item in self._queue if item[0].kind != "request")
        old = self.config
        self.config = config
        self.keymap = MappingProxyType(defaults() | dict(config.mappings))
        if config.resize_mode is not None and config.resize_mode != old.resize_mode:
            self.grid.resize_mode = config.resize_mode
        self.grid._commit_change(state, family, prepared, handoff=handoff,
                                 mappings_changed=old.mappings != config.mappings)
        if self.grid is None or self.config is not config:
            return Result.STALE
        if config.theme is not None and config.theme != old.theme:
            result = self.execute(Command(Action.THEME, config.theme))
            if result is not Result.APPLIED:
                return result
            if self.grid is None or self.config is not config:
                return Result.STALE
        return Result.UNAVAILABLE if self.grid.resize_error else Result.APPLIED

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

    @property
    def search(self):
        return self.grid.search if self.grid else None

    def _execute(self, command):
        grid, action, arg = self.grid, command.action, command.argument
        if action in _SCALE_ACTIONS:
            state = grid._scale_state.step(*_SCALE_ACTIONS[action])
            if state is None:
                return Result.UNAVAILABLE
            prepared = grid._prepare_change(state, None)
            grid._commit_change(state, None, prepared)
        elif action == Action.FIND:
            from .find_ui import show_find
            show_find(grid.search)
        elif action == Action.HIDE_FIND:
            grid.search.desk.hide()
        elif action in (Action.SET_TERMS,Action.SET_RULES):
            try:
                if action == Action.SET_TERMS:
                    grid.search.desk.configure(arg,[grid.search])
                else:
                    grid.search.set_rules(arg,grid.search.provider)
            except (TypeError, ValueError):
                return Result.INVALID
        elif action == Action.CLEAR_SEARCH:
            grid.search.desk.configure(())
            if grid.search and grid.search.terms:
                grid.search.configure(())
        elif action in (Action.NEXT_MATCH, Action.PREVIOUS_MATCH):
            if not grid.search.desk.step(1 if action == Action.NEXT_MATCH else -1):
                return Result.UNAVAILABLE
        elif action == Action.REVEAL:
            if not grid.search.reveal(arg, focus=True):
                return Result.STALE
        elif action == Action.MENU_CHOICE:
            return grid.search.choose(*arg)
        elif action == Action.COPY:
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
        if self.grid is not grid:
            return Result.STALE
        if grid.resize_error and (action == Action.FAMILY or action in _SCALE_ACTIONS):
            return Result.UNAVAILABLE
        return Result.APPLIED

    def close(self):
        if self.grid is not None:
            self.grid._replace_handle(None, None, Config())

    def _invalidate(self):
        if getattr(self.grid, "search", None):
            self.grid.search.menu = None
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
    _scale_state = ScaleState()
    on_scale_changed = None
    resize_error = None

    @property
    def scales(self):
        return self._scale_state.values

    def action_enabled(self, command):
        if not self._handle or not _command(command):
            return False
        action = command.action
        if action in _SCALE_ACTIONS:
            return self._scale_state.step(*_SCALE_ACTIONS[action]) is not None
        if action == Action.COPY:
            return self.can_copy
        return action != Action.PASTE or not self.resize_error

    def accelerator(self, command):
        if not self._handle:
            return ""
        names = ((SUPER, "Cmd" if sys.platform == "darwin" else "Super"),
                 (CTRL, "Ctrl"), (ALT, "Alt"), (SHIFT, "Shift"))
        # Prefer the host's explicit shortcut over a still-active default.
        for chord, target in (*self._handle.config.mappings, *self._handle.keymap.items()):
            if target == command:
                return "+".join([name for bit, name in names if chord.mods & bit] + [chord.key])
        return ""

    def _prepare_change(self, state, family):
        if (family or state.ticks != self._scale_state.ticks) and hasattr(self, "_prepare_metrics"):
            return self._prepare_metrics(state, family)

    def _commit_change(self, state, family, prepared, *, handoff=False, mappings_changed=False):
        changed = self._scale_state != state
        self._scale_state = state
        owner = self._handle
        if prepared:
            self._apply_metrics(prepared, family)
        elif handoff and hasattr(self, "_schedule_geometry"):
            self._schedule_geometry()
        if self._handle is owner and (changed or mappings_changed or handoff):
            if self.on_scale_changed:
                self.on_scale_changed()
            self.publish()

    def bind_controller(self, pane_id, on_event, config=Config()):
        if not _identifier(pane_id) or not callable(on_event) or not _validate(config):
            raise ValueError("Invalid terminal binding")
        if not self._attached or not self._handle or self._handle.pane_id is not None:
            raise RuntimeError("Terminal is detached or already bound")
        return self._replace_handle(pane_id, on_event, config)

    def _replace_handle(self, pane_id, callback, config):
        handoff = self._handle is not None
        state = ScaleState().bases(config) if callback is not None else self._scale_state.standalone()
        try:
            prepared = self._prepare_change(state, config.family) if self._attached else None
        except Exception as exc:
            raise ValueError("Cannot measure terminal font") from exc
        if self._handle:
            self._handle._invalidate()
            self._handle = None
            self.retire_input()
            self.cancel_context()
            self.dismiss_menu()
        if not self._attached:
            return
        handle = self._handle = Handle(self, pane_id, callback)
        handle._apply_config(config, state, config.family, prepared, handoff=handoff)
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
        search = getattr(self, "search", None)
        extra = ()
        if search and (search.terms or "search" in self._handle._facts):
            extra = (("search", search.summary()),)
        if search and (search.diagnostic or "rule_error" in self._handle._facts):
            extra += (("rule_error", search.diagnostic),)
        return extra + (("focus", self.owns_keyboard()), ("copy_available", self.can_copy),
                ("viewport", self.scroll_state), ("scale", self.scales))

    def publish(self):
        if self._handle and not self._view_changing:
            self._handle.publish()
