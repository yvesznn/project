"""Tab pegangan (edge handle) yang menempel di sisi layar untuk membuka Quick Note."""

from __future__ import annotations

from PySide6.QtCore import QPoint, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QMouseEvent, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QApplication, QWidget

from .theme import ThemePalette, get_palette


class EdgeHandle(QWidget):
    """Pegangan ramping di tepi kanan/kiri layar; klik untuk buka, seret untuk pindah vertikal."""

    clicked = Signal()
    vertical_ratio_changed = Signal(float)

    def __init__(self, side: str = "right", theme: str = "dark", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._side = side
        self._palette: ThemePalette = get_palette(theme)
        self._hovered = False
        self._badge_count = 0
        self._vertical_ratio = 0.42
        self._dragging = False
        self._press_global = QPoint()
        self._press_window_y = 0

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("Klik untuk buka Quick Note\nSeret naik/turun untuk atur posisi")
        self.setFixedSize(28, 108)

    def set_appearance(self, side: str, theme: str, vertical_ratio: float | None = None) -> None:
        self._side = side if side in ("right", "left") else "right"
        self._palette = get_palette(theme)
        if vertical_ratio is not None:
            self._vertical_ratio = max(0.10, min(0.90, vertical_ratio))
        self.reposition()
        self.update()

    def set_badge_count(self, count: int) -> None:
        self._badge_count = max(0, count)
        self.update()

    def _screen_geometry(self):
        screen = QApplication.primaryScreen()
        if screen is None:
            return None
        return screen.availableGeometry()

    def reposition(self) -> None:
        geo = self._screen_geometry()
        if geo is None:
            return
        w = 34 if self._hovered else 26
        self.setFixedSize(w, 108)
        x = geo.right() - w + 1 if self._side == "right" else geo.left()
        usable_h = max(1, geo.height() - self.height())
        y = geo.top() + int(usable_h * self._vertical_ratio)
        y = max(geo.top() + 8, min(geo.bottom() - self.height() - 8, y))
        self.move(x, y)

    def enterEvent(self, event) -> None:  # type: ignore[override]
        self._hovered = True
        self.reposition()
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # type: ignore[override]
        self._hovered = False
        self.reposition()
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = False
            self._press_global = event.globalPosition().toPoint()
            self._press_window_y = self.y()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if event.buttons() & Qt.MouseButton.LeftButton:
            cur = event.globalPosition().toPoint()
            dy = cur.y() - self._press_global.y()
            if abs(dy) > 6:
                self._dragging = True
            if self._dragging:
                geo = self._screen_geometry()
                if geo is not None:
                    new_y = max(geo.top() + 8, min(geo.bottom() - self.height() - 8, self._press_window_y + dy))
                    self.move(self.x(), new_y)
                    usable_h = max(1, geo.height() - self.height())
                    self._vertical_ratio = max(0.10, min(0.90, (new_y - geo.top()) / usable_h))
                event.accept()
                return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            if self._dragging:
                self._dragging = False
                self.vertical_ratio_changed.emit(self._vertical_ratio)
            else:
                self.clicked.emit()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def paintEvent(self, event) -> None:  # type: ignore[override]
        p = self._palette
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        rect = QRectF(0.5, 1.5, self.width() - 1.0, self.height() - 3.0)
        radius = 12.0
        path = QPainterPath()
        if self._side == "right":
            # Sisi kiri membulat, sisi kanan rata menempel tepi layar
            path.moveTo(rect.right(), rect.top())
            path.lineTo(rect.left() + radius, rect.top())
            path.quadTo(rect.left(), rect.top(), rect.left(), rect.top() + radius)
            path.lineTo(rect.left(), rect.bottom() - radius)
            path.quadTo(rect.left(), rect.bottom(), rect.left() + radius, rect.bottom())
            path.lineTo(rect.right(), rect.bottom())
            path.closeSubpath()
        else:
            path.moveTo(rect.left(), rect.top())
            path.lineTo(rect.right() - radius, rect.top())
            path.quadTo(rect.right(), rect.top(), rect.right(), rect.top() + radius)
            path.lineTo(rect.right(), rect.bottom() - radius)
            path.quadTo(rect.right(), rect.bottom(), rect.right() - radius, rect.bottom())
            path.lineTo(rect.left(), rect.bottom())
            path.closeSubpath()

        fill = QColor(p.handle_hover if self._hovered else p.handle_bg)
        fill.setAlpha(242)
        painter.fillPath(path, fill)

        border_pen = QPen(QColor(p.accent if self._hovered else p.border_strong), 1.3)
        painter.setPen(border_pen)
        painter.drawPath(path)

        # Garis aksen kecil di sisi dalam sebagai penanda Quick Note
        cx = self.width() / 2.0 + (-1.0 if self._side == "right" else 1.0)
        accent_color = QColor(p.accent)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(accent_color)
        painter.drawRoundedRect(QRectF(cx - 2.0, 26, 4.0, 18), 2.0, 2.0)

        # Ikon 3 garis mini mewakili catatan
        line_pen = QPen(QColor(p.handle_text), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        painter.setPen(line_pen)
        half = 5.5
        for idx, y in enumerate((55, 63, 71)):
            w_scale = 1.0 if idx < 2 else 0.65
            painter.drawLine(QPoint(int(cx - half), y), QPoint(int(cx - half + 2 * half * w_scale), y))

        # Panah kecil penunjuk arah buka
        arrow_y = 87
        painter.setPen(QPen(QColor(p.accent if self._hovered else p.text_muted), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        if self._side == "right":
            painter.drawLine(int(cx + 2), arrow_y - 4, int(cx - 3), arrow_y)
            painter.drawLine(int(cx - 3), arrow_y, int(cx + 2), arrow_y + 4)
        else:
            painter.drawLine(int(cx - 2), arrow_y - 4, int(cx + 3), arrow_y)
            painter.drawLine(int(cx + 3), arrow_y, int(cx - 2), arrow_y + 4)

        # Badge jumlah pengingat aktif
        if self._badge_count > 0:
            badge_r = 5.5
            bx = cx
            by = 12.5
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(p.warning))
            painter.drawEllipse(QRectF(bx - badge_r, by - badge_r, badge_r * 2, badge_r * 2))
