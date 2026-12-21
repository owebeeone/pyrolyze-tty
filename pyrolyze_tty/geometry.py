"""Pane scale ticks, measured cell geometry and resize scheduling."""
from dataclasses import dataclass, replace
from typing import NamedTuple

from .core import PADDING, ResizeMode


class Scales(NamedTuple):
    scale: float
    font_scale: float


def valid_scales(scale, font_scale):
    # Range checks reject NaN and infinities before rounding. bool is not a scale.
    return (type(scale) in (int, float) and 0.7 <= scale <= 1.5
            and type(font_scale) in (int, float) and 5 <= font_scale <= 15)


@dataclass(frozen=True)
class ScaleState:
    layout: int = 20
    font: int = 20
    layout_override: int | None = None
    font_override: int | None = None

    def bases(self, config):
        return replace(self, layout=round(config.scale * 20), font=round(config.font_scale * 2))

    def standalone(self):
        layout, font = self.ticks
        return ScaleState(layout_override=layout if layout != 20 else None,
                          font_override=font if font != 20 else None)

    @property
    def ticks(self):
        return self.layout_override or self.layout, self.font_override or self.font

    @property
    def values(self):
        layout, font = self.ticks
        return Scales(layout / 20, font / 2)

    def step(self, axis, delta):
        """Return None when this command is disabled."""
        layout, font = self.ticks
        current, minimum = (layout, 14) if axis == "layout" else (font, 10)
        if not minimum <= current + delta <= 30:
            return None
        updated = replace(self, **{axis + "_override": current + delta if delta else None})
        return updated if updated != self else None


@dataclass(frozen=True)
class Metrics:
    padding: int
    spacing: int
    font_pixels: int
    cw: int
    ch: int
    baseline: int

    @classmethod
    def measure(cls, state, measure_font, *, pixels=None):
        layout, font = state.ticks
        # Each tick is 1/20 of the default. Round pixels half up.
        padding = (PADDING * layout + 10) // 20
        spacing = (4 * layout + 10) // 20
        if pixels is None:
            pixels = (17 * font + 10) // 20
        native, width, height, ascent = measure_font(pixels)
        if width < 1 or height < 1:
            raise ValueError("Cannot measure terminal font")
        return cls(padding, spacing, pixels, width, height + spacing, ascent + spacing // 2), native


class NativeGeometry:
    """Native view owns the timer, including across controller replacement."""

    _pending = None
    _revision = 0
    on_resize = None

    @property
    def cw(self):
        return self.metrics.cw

    @property
    def ch(self):
        return self.metrics.ch

    @property
    def padding(self):
        return self.metrics.padding

    def _init_geometry(self, family):
        self._family = family
        metrics, font = self._prepare_metrics(self._scale_state, family)
        self.metrics = metrics
        self._install_font(font)
        cols, rows = self._child_size = self.terminal.size
        self._pixel_size = self.cw, self.ch
        self.terminal.resize(cols, rows, self.cw, self.ch)
        self._bounds = cols * self.cw + 2 * self.padding, rows * self.ch + 2 * self.padding

    def _prepare_metrics(self, state, family):
        return Metrics.measure(state, lambda pixels: self._measure_font(family or self._family, pixels))

    def set_font_family(self, family):
        candidate = self._prepare_metrics(self._scale_state, family)
        self._apply_metrics(candidate, family)

    def _apply_metrics(self, candidate, family):
        if family:
            self._family = family
        self.metrics, native = candidate
        self._install_font(native)
        self.apply_size(redraw=True)

    def request_resize(self, width, height):
        if not self._attached:
            return
        self._bounds = width, height
        if self._pending is None or self.resize_mode is ResizeMode.PAUSE:
            self._schedule_geometry()

    def _schedule_geometry(self):
        self._invalidate_geometry()
        self._schedule_resize(self.resize_mode.delay, self._revision)

    def _invalidate_geometry(self):
        self._revision += 1
        self._cancel_resize()

    def _flush_resize(self, revision):
        if self._attached and revision == self._revision and self._pending is not None:
            self.apply_size()

    def apply_size(self, *, redraw=False):
        if not self._attached:
            return
        self._invalidate_geometry()
        changed = self.resize_grid(*self._latest_bounds(), self.grid_resized)
        if self._attached and (changed or redraw):
            self.refresh()

    def _latest_bounds(self):
        return self._bounds

    def grid_resized(self, cols, rows):
        if self.on_resize and self.on_resize(cols, rows) is False:
            raise OSError("Child rejected the new grid size")
