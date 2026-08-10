"""
Animated Interactive Chart Widgets for PySide6 Reports & Analytics.
Pure native QPainter rendering + QPropertyAnimation + interactive tooltips + slice signals.
"""

from __future__ import annotations

import math
from PySide6.QtCore import Qt, Signal, Property, QPropertyAnimation, QEasingCurve, QPoint, QRectF, QPointF
from PySide6.QtGui import QPainter, QColor, QFont, QPen, QBrush, QPainterPath, QLinearGradient, QMouseEvent
from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel, QToolTip, QFrame

from ui.styles.theme import COLORS, DONUT_PALETTE, ANIMATION_DURATIONS


class BaseChartWidget(QFrame):
    """Container frame for chart widgets with consistent glassmorphism card aesthetic."""

    def __init__(self, title: str = "", parent=None):
        super().__init__(parent)
        self.setObjectName("BaseChartWidget")
        self.setStyleSheet(
            f"QFrame#BaseChartWidget {{"
            f"  background-color: rgba(22, 30, 46, 0.85);"
            f"  border: 1px solid {COLORS['BORDER']};"
            f"  border-radius: 14px;"
            f"}}"
            f"QFrame#BaseChartWidget:hover {{"
            f"  border: 1px solid {COLORS['ACCENT']};"
            f"}}"
        )
        self.setFixedHeight(260)
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(14, 12, 14, 12)
        self.layout.setSpacing(6)

        if title:
            self._title_lbl = QLabel(title)
            self._title_lbl.setFont(QFont("Segoe UI", 12, QFont.Bold))
            self._title_lbl.setStyleSheet(f"border: none; color: {COLORS['TEXT_PRIMARY']}; background: transparent;")
            self.layout.addWidget(self._title_lbl)

    def set_title(self, title: str):
        if hasattr(self, "_title_lbl"):
            self._title_lbl.setText(title)


# ─────────────────────────────────────────────────────────────────────────────
# 1. Animated Donut Chart
# ─────────────────────────────────────────────────────────────────────────────

class AnimatedDonutChartCanvas(QWidget):
    slice_selected = Signal(str)

    def __init__(self, currency: str = "₹", parent=None):
        super().__init__(parent)
        self._currency = currency
        self._labels: list[str] = []
        self._values: list[float] = []
        self._colors: list[str] = []

        self._sweep_angle: float = 0.0  # Animates from 0 to 360 degrees
        self._hover_index: int = -1
        self._selected_index: int = -1

        self.setFixedHeight(210)
        self.setMouseTracking(True)

        self._anim = QPropertyAnimation(self, b"sweepAngle", self)
        self._anim.setDuration(ANIMATION_DURATIONS["SLOW"])
        self._anim.setEasingCurve(QEasingCurve.OutCubic)

    def get_sweep_angle(self) -> float:
        return self._sweep_angle

    def set_sweep_angle(self, angle: float):
        self._sweep_angle = angle
        self.update()

    sweepAngle = Property(float, get_sweep_angle, set_sweep_angle)

    def set_data(self, labels: list[str], values: list[float], colors: list[str] | None = None):
        self._labels = labels
        self._values = values
        self._colors = (colors or DONUT_PALETTE)[: len(values)]
        self._hover_index = -1
        self._selected_index = -1

        self._anim.stop()
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(360.0)
        self._anim.start()

    def highlight_category(self, cat_name: str):
        if cat_name in self._labels:
            self._selected_index = self._labels.index(cat_name)
        else:
            self._selected_index = -1
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        if not self._values or sum(self._values) == 0:
            painter.setPen(QColor(COLORS["TEXT_MUTED"]))
            painter.setFont(QFont("Segoe UI", 10))
            painter.drawText(self.rect(), Qt.AlignCenter, "No expense data for period")
            return

        total = sum(self._values)
        w, h = self.width(), self.height()
        side = min(w, h) * 0.78
        cx, cy = w * 0.4, h * 0.5
        rect = QRectF(cx - side / 2, cy - side / 2, side, side)

        start_deg = 90.0
        current_sweep = 0.0

        # Draw slices up to self._sweep_angle
        for i, val in enumerate(self._values):
            span_deg = (val / total) * 360.0
            visible_span = min(span_deg, max(0.0, self._sweep_angle - current_sweep))

            if visible_span <= 0:
                break

            color_str = self._colors[i % len(self._colors)]
            c = QColor(color_str)

            is_exploded = (i == self._selected_index or i == self._hover_index)
            offset_r = 10 if is_exploded else 0

            # Calculate slice center angle for offset
            mid_rad = math.radians(start_deg - span_deg / 2)
            ox = offset_r * math.cos(mid_rad)
            oy = -offset_r * math.sin(mid_rad)

            slice_rect = rect.translated(ox, oy)

            path = QPainterPath()
            outer_r = side / 2
            inner_r = side * 0.32

            # Donut arc
            path.arcMoveTo(slice_rect, start_deg)
            path.arcTo(slice_rect, start_deg, -visible_span)

            inner_rect = QRectF(
                slice_rect.center().x() - inner_r,
                slice_rect.center().y() - inner_r,
                inner_r * 2,
                inner_r * 2
            )
            path.arcTo(inner_rect, start_deg - visible_span, visible_span)
            path.closeSubpath()

            painter.setBrush(QBrush(c.lighter(115) if is_exploded else c))
            painter.setPen(QPen(QColor(COLORS["BG_CARD"]), 2))
            painter.drawPath(path)

            start_deg -= span_deg
            current_sweep += span_deg

        # Center total label
        painter.setFont(QFont("Segoe UI", 9, QFont.Bold))
        painter.setPen(QColor(COLORS["TEXT_SECONDARY"]))
        painter.drawText(QRectF(cx - 50, cy - 16, 100, 16), Qt.AlignCenter, "TOTAL")

        painter.setFont(QFont("Segoe UI", 11, QFont.Bold))
        painter.setPen(QColor(COLORS["TEXT_PRIMARY"]))
        painter.drawText(QRectF(cx - 60, cy + 2, 120, 20), Qt.AlignCenter, f"{self._currency}{total:,.0f}")

        # Legend on right side
        leg_x = int(w * 0.72)
        leg_y = 20
        painter.setFont(QFont("Segoe UI", 8))

        for i, label in enumerate(self._labels[:6]):
            val = self._values[i]
            pct = (val / total) * 100
            c = QColor(self._colors[i % len(self._colors)])

            if i == self._selected_index:
                painter.setPen(QPen(QColor(COLORS["ACCENT"]), 1.5))
                painter.setBrush(QBrush(c))
                painter.drawRoundedRect(leg_x - 4, leg_y + i * 22 - 2, 105, 18, 4, 4)

            painter.setBrush(QBrush(c))
            painter.setPen(Qt.NoPen)
            painter.drawEllipse(leg_x, leg_y + i * 22 + 3, 8, 8)

            painter.setPen(QColor(COLORS["TEXT_PRIMARY"]))
            lbl_str = f"{label[:10]}.. {pct:.0f}%" if len(label) > 10 else f"{label} {pct:.0f}%"
            painter.drawText(leg_x + 14, leg_y + i * 22 + 10, lbl_str)

    def mouseMoveEvent(self, event: QMouseEvent):
        pos = event.position()
        w, h = self.width(), self.height()
        side = min(w, h) * 0.78
        cx, cy = w * 0.4, h * 0.5

        dx = pos.x() - cx
        dy = pos.y() - cy
        dist = math.hypot(dx, dy)
        inner_r = side * 0.32
        outer_r = side / 2

        new_hover = -1
        if inner_r <= dist <= outer_r * 1.2 and self._values:
            deg = math.degrees(math.atan2(-dy, dx))
            if deg < 0: deg += 360
            # Convert to start_deg system (90 deg top, clockwise)
            angle_from_top = (90.0 - deg) % 360.0
            total = sum(self._values)
            accum = 0.0
            for i, val in enumerate(self._values):
                span = (val / total) * 360.0
                if accum <= angle_from_top <= accum + span:
                    new_hover = i
                    break
                accum += span

        if new_hover != self._hover_index:
            self._hover_index = new_hover
            self.update()

            if new_hover >= 0:
                val = self._values[new_hover]
                pct = (val / (sum(self._values) or 1)) * 100
                lbl = self._labels[new_hover]
                QToolTip.showText(
                    event.globalPosition().toPoint(),
                    f"<b>{lbl}</b><br/>Amount: {self._currency}{val:,.2f}<br/>Share: {pct:.1f}%",
                    self
                )
            else:
                QToolTip.hideText()

    def mousePressEvent(self, event: QMouseEvent):
        if self._hover_index >= 0 and self._hover_index < len(self._labels):
            self._selected_index = self._hover_index
            cat_name = self._labels[self._selected_index]
            self.slice_selected.emit(cat_name)
            self.update()


class AnimatedDonutChart(BaseChartWidget):
    def __init__(self, title: str = "Category Spending", currency: str = "₹", parent=None):
        super().__init__(title, parent)
        self.canvas = AnimatedDonutChartCanvas(currency=currency, parent=self)
        self.layout.addWidget(self.canvas)

    def set_data(self, labels: list[str], values: list[float], colors: list[str] | None = None):
        self.canvas.set_data(labels, values, colors)


# ─────────────────────────────────────────────────────────────────────────────
# 2. Animated Line Chart (Progressive Draw Reveal)
# ─────────────────────────────────────────────────────────────────────────────

class AnimatedLineChartCanvas(QWidget):
    def __init__(self, currency: str = "₹", parent=None):
        super().__init__(parent)
        self._currency = currency
        self._x_labels: list[str] = []
        self._datasets: list[tuple[str, str, list[float]]] = []
        self._draw_ratio: float = 0.0

        self.setFixedHeight(210)
        self.setMouseTracking(True)
        self._hover_point: tuple[int, int] | None = None  # (dataset_idx, point_idx)

        self._anim = QPropertyAnimation(self, b"drawRatio", self)
        self._anim.setDuration(ANIMATION_DURATIONS["SLOW"])
        self._anim.setEasingCurve(QEasingCurve.OutCubic)

    def get_draw_ratio(self) -> float:
        return self._draw_ratio

    def set_draw_ratio(self, ratio: float):
        self._draw_ratio = ratio
        self.update()

    drawRatio = Property(float, get_draw_ratio, set_draw_ratio)

    def set_data(self, x_labels: list[str], datasets: list[tuple[str, str, list[float]]]):
        self._x_labels = x_labels
        self._datasets = datasets
        self._hover_point = None

        self._anim.stop()
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.start()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        if not self._x_labels or not self._datasets:
            painter.setPen(QColor(COLORS["TEXT_MUTED"]))
            painter.setFont(QFont("Segoe UI", 10))
            painter.drawText(self.rect(), Qt.AlignCenter, "No trend data available")
            return

        w, h = self.width(), self.height()
        pad_l, pad_r, pad_t, pad_b = 45, 15, 20, 35
        chart_w = w - pad_l - pad_r
        chart_h = h - pad_t - pad_b

        # Determine max Y
        all_vals = [val for _, _, vals in self._datasets for val in vals]
        max_y = max(all_vals) * 1.15 if all_vals and max(all_vals) > 0 else 100.0

        # Draw grid lines
        painter.setPen(QPen(QColor(COLORS["BORDER"]), 1, Qt.DashLine))
        painter.setFont(QFont("Segoe UI", 8))
        for step in range(4):
            y_val = (max_y / 3) * step
            y_pos = pad_t + chart_h - (y_val / max_y) * chart_h
            painter.drawLine(pad_l, int(y_pos), w - pad_r, int(y_pos))
            painter.setPen(QColor(COLORS["TEXT_MUTED"]))
            lbl = f"₹{y_val/1000:.0f}K" if y_val >= 1000 else f"₹{y_val:.0f}"
            painter.drawText(5, int(y_pos) + 4, lbl)
            painter.setPen(QPen(QColor(COLORS["BORDER"]), 1, Qt.DashLine))

        n_pts = len(self._x_labels)
        step_x = chart_w / max(1, n_pts - 1)

        # Draw X labels
        painter.setPen(QColor(COLORS["TEXT_SECONDARY"]))
        for i, lbl in enumerate(self._x_labels):
            px = pad_l + i * step_x
            painter.drawText(QRectF(px - 25, h - pad_b + 8, 50, 20), Qt.AlignCenter, lbl)

        # Draw line datasets with draw_ratio clip
        clip_width = chart_w * self._draw_ratio
        painter.setClipRect(QRectF(pad_l, 0, clip_width, h))

        self._point_coords = []  # store coords for hover check

        for ds_idx, (name, color_str, values) in enumerate(self._datasets):
            c = QColor(color_str)
            points: list[QPointF] = []

            for i, val in enumerate(values):
                px = pad_l + i * step_x
                py = pad_t + chart_h - (val / max_y) * chart_h
                pt = QPointF(px, py)
                points.append(pt)
                self._point_coords.append((ds_idx, i, pt, name, val))

            if len(points) > 1:
                # Path fill gradient
                fill_path = QPainterPath()
                fill_path.moveTo(points[0])
                for pt in points[1:]:
                    fill_path.lineTo(pt)
                fill_path.lineTo(points[-1].x(), pad_t + chart_h)
                fill_path.lineTo(points[0].x(), pad_t + chart_h)
                fill_path.closeSubpath()

                grad = QLinearGradient(0, pad_t, 0, pad_t + chart_h)
                grad.setColorAt(0.0, QColor(c.red(), c.green(), c.blue(), 60))
                grad.setColorAt(1.0, QColor(c.red(), c.green(), c.blue(), 0))
                painter.setBrush(QBrush(grad))
                painter.setPen(Qt.NoPen)
                painter.drawPath(fill_path)

                # Line stroke
                line_path = QPainterPath()
                line_path.moveTo(points[0])
                for pt in points[1:]:
                    line_path.lineTo(pt)
                painter.setPen(QPen(c, 2.5))
                painter.setBrush(Qt.NoBrush)
                painter.drawPath(line_path)

            # Markers
            for i, pt in enumerate(points):
                is_h = (self._hover_point == (ds_idx, i))
                r = 6 if is_h else 3.5
                painter.setPen(QPen(QColor("#FFFFFF") if is_h else c, 1.5))
                painter.setBrush(QBrush(c.lighter(130) if is_h else c))
                painter.drawEllipse(pt, r, r)

        painter.setClipping(False)

        # Legend at top right
        leg_x = w - 160
        painter.setFont(QFont("Segoe UI", 8))
        for i, (name, color_str, _) in enumerate(self._datasets):
            c = QColor(color_str)
            painter.setPen(Qt.NoPen)
            painter.setBrush(QBrush(c))
            painter.drawEllipse(leg_x + i * 80, 8, 8, 8)
            painter.setPen(QColor(COLORS["TEXT_PRIMARY"]))
            painter.drawText(leg_x + i * 80 + 12, 16, name)

    def mouseMoveEvent(self, event: QMouseEvent):
        pos = event.position()
        new_hover = None

        if hasattr(self, "_point_coords"):
            for ds_idx, pt_idx, pt, name, val in self._point_coords:
                if math.hypot(pos.x() - pt.x(), pos.y() - pt.y()) <= 12:
                    new_hover = (ds_idx, pt_idx)
                    break

        if new_hover != self._hover_point:
            self._hover_point = new_hover
            self.update()

            if new_hover:
                ds_idx, pt_idx = new_hover
                name, _, vals = self._datasets[ds_idx]
                val = vals[pt_idx]
                period = self._x_labels[pt_idx] if pt_idx < len(self._x_labels) else ""
                QToolTip.showText(
                    event.globalPosition().toPoint(),
                    f"<b>{name}</b> ({period})<br/>Value: {self._currency}{val:,.2f}",
                    self
                )
            else:
                QToolTip.hideText()


class AnimatedLineChart(BaseChartWidget):
    def __init__(self, title: str = "Monthly Growth", currency: str = "₹", parent=None):
        super().__init__(title, parent)
        self.canvas = AnimatedLineChartCanvas(currency=currency, parent=self)
        self.layout.addWidget(self.canvas)

    def set_data(self, x_labels: list[str], datasets: list[tuple[str, str, list[float]]]):
        self.canvas.set_data(x_labels, datasets)


# ─────────────────────────────────────────────────────────────────────────────
# 3. Animated Bar Chart (Baseline Y Growth)
# ─────────────────────────────────────────────────────────────────────────────

class AnimatedBarChartCanvas(QWidget):
    def __init__(self, currency: str = "₹", parent=None):
        super().__init__(parent)
        self._currency = currency
        self._labels: list[str] = []
        self._datasets: list[tuple[str, str, list[float]]] = []
        self._growth_ratio: float = 0.0

        self.setFixedHeight(210)
        self.setMouseTracking(True)
        self._hover_bar: tuple[int, int] | None = None

        self._anim = QPropertyAnimation(self, b"growthRatio", self)
        self._anim.setDuration(ANIMATION_DURATIONS["SLOW"])
        self._anim.setEasingCurve(QEasingCurve.OutCubic)

    def get_growth_ratio(self) -> float:
        return self._growth_ratio

    def set_growth_ratio(self, ratio: float):
        self._growth_ratio = ratio
        self.update()

    growthRatio = Property(float, get_growth_ratio, set_growth_ratio)

    def set_data(self, labels: list[str], datasets: list[tuple[str, str, list[float]]]):
        self._labels = labels
        self._datasets = datasets
        self._hover_bar = None

        self._anim.stop()
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.start()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        if not self._labels or not self._datasets:
            painter.setPen(QColor(COLORS["TEXT_MUTED"]))
            painter.setFont(QFont("Segoe UI", 10))
            painter.drawText(self.rect(), Qt.AlignCenter, "No summary bar data available")
            return

        w, h = self.width(), self.height()
        pad_l, pad_r, pad_t, pad_b = 45, 15, 25, 30
        chart_w = w - pad_l - pad_r
        chart_h = h - pad_t - pad_b

        all_vals = [val for _, _, vals in self._datasets for val in vals]
        max_y = max(all_vals) * 1.15 if all_vals and max(all_vals) > 0 else 100.0

        # Grid lines
        painter.setPen(QPen(QColor(COLORS["BORDER"]), 1, Qt.DashLine))
        painter.setFont(QFont("Segoe UI", 8))
        for step in range(4):
            y_val = (max_y / 3) * step
            y_pos = pad_t + chart_h - (y_val / max_y) * chart_h
            painter.drawLine(pad_l, int(y_pos), w - pad_r, int(y_pos))
            painter.setPen(QColor(COLORS["TEXT_MUTED"]))
            lbl = f"₹{y_val/1000:.0f}K" if y_val >= 1000 else f"₹{y_val:.0f}"
            painter.drawText(5, int(y_pos) + 4, lbl)
            painter.setPen(QPen(QColor(COLORS["BORDER"]), 1, Qt.DashLine))

        n_groups = len(self._labels)
        n_bars = len(self._datasets)
        group_w = chart_w / max(1, n_groups)
        bar_w = min(24.0, (group_w * 0.6) / n_bars)

        self._bar_rects = []

        for g_idx, g_label in enumerate(self._labels):
            gx = pad_l + g_idx * group_w + group_w / 2

            # Draw Group X Label
            painter.setPen(QColor(COLORS["TEXT_SECONDARY"]))
            painter.drawText(QRectF(gx - group_w / 2, h - pad_b + 6, group_w, 20), Qt.AlignCenter, g_label)

            for b_idx, (name, color_str, values) in enumerate(self._datasets):
                val = values[g_idx] if g_idx < len(values) else 0.0
                target_bar_h = (val / max_y) * chart_h
                anim_bar_h = target_bar_h * self._growth_ratio

                bx = gx + (b_idx - n_bars / 2.0) * bar_w + (b_idx * 2)
                by = pad_t + chart_h - anim_bar_h

                bar_rect = QRectF(bx, by, bar_w, anim_bar_h)
                self._bar_rects.append((b_idx, g_idx, bar_rect, name, val, g_label))

                c = QColor(color_str)
                is_h = (self._hover_bar == (b_idx, g_idx))

                path = QPainterPath()
                path.addRoundedRect(bar_rect, 4, 4)
                painter.setBrush(QBrush(c.lighter(120) if is_h else c))
                painter.setPen(QPen(QColor("#FFFFFF"), 1) if is_h else Qt.NoPen)
                painter.drawPath(path)

        # Legend top right
        leg_x = w - 160
        painter.setFont(QFont("Segoe UI", 8))
        for i, (name, color_str, _) in enumerate(self._datasets):
            c = QColor(color_str)
            painter.setPen(Qt.NoPen)
            painter.setBrush(QBrush(c))
            painter.drawRect(leg_x + i * 80, 8, 10, 10)
            painter.setPen(QColor(COLORS["TEXT_PRIMARY"]))
            painter.drawText(leg_x + i * 80 + 14, 17, name)

    def mouseMoveEvent(self, event: QMouseEvent):
        pos = event.position()
        new_hover = None

        if hasattr(self, "_bar_rects"):
            for b_idx, g_idx, rect, name, val, g_label in self._bar_rects:
                if rect.contains(pos):
                    new_hover = (b_idx, g_idx)
                    break

        if new_hover != self._hover_bar:
            self._hover_bar = new_hover
            self.update()

            if new_hover:
                b_idx, g_idx = new_hover
                name, _, values = self._datasets[b_idx]
                val = values[g_idx]
                g_label = self._labels[g_idx]
                QToolTip.showText(
                    event.globalPosition().toPoint(),
                    f"<b>{name}</b> ({g_label})<br/>Amount: {self._currency}{val:,.2f}",
                    self
                )
            else:
                QToolTip.hideText()


class AnimatedBarChart(BaseChartWidget):
    def __init__(self, title: str = "Income vs Expense", currency: str = "₹", parent=None):
        super().__init__(title, parent)
        self.canvas = AnimatedBarChartCanvas(currency=currency, parent=self)
        self.layout.addWidget(self.canvas)

    def set_data(self, labels: list[str], datasets: list[tuple[str, str, list[float]]]):
        self.canvas.set_data(labels, datasets)
