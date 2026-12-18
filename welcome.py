from PySide6.QtCore import Qt, QTimer, QRectF, QPointF, QElapsedTimer
from PySide6.QtGui import (
    QPainter,
    QColor,
    QPen,
    QFont,
    QPixmap,
    QRadialGradient,
    QLinearGradient,
    QIcon,
)
from PySide6.QtWidgets import QWidget
import random, math
from diagnostics import BASE


class Welcome(QWidget):
    def __init__(self):
        super().__init__(None, Qt.FramelessWindowHint | Qt.Window)
        self.setWindowTitle("Venus")
        self.setFixedSize(670, 406)
        self.logo = QPixmap(str(BASE / "assets/venus.png"))
        self.setWindowIcon(QIcon(self.logo))
        self.message = "Opening local preferences"
        self.clock = QElapsedTimer()
        self.clock.start()
        self.tick = QTimer(self)
        self.tick.setInterval(33)
        self.tick.timeout.connect(self.update)
        self.tick.start()
        rng = random.Random(7)
        self.stars = [
            (rng.randrange(670), rng.randrange(406), rng.randrange(60, 165))
            for _ in range(81)
        ]

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHints(
            QPainter.Antialiasing
            | QPainter.SmoothPixmapTransform
            | QPainter.TextAntialiasing
        )
        p.fillRect(self.rect(), QColor("#0B1020"))
        for x, y, c, r in [
            (50, 400, "#183452", 290),
            (624, 45, "#281B51", 280),
            (335, 112, "#142653", 155),
        ]:
            g = QRadialGradient(x, y, r)
            g.setColorAt(0, QColor(c))
            g.setColorAt(1, QColor(11, 16, 32, 0))
            p.fillRect(self.rect(), g)
        for x, y, a in self.stars:
            p.setPen(QColor(151, 206, 255, a))
            p.drawPoint(x, y)
        t = self.clock.elapsed() / 1000
        p.save()
        p.translate(335, 120)
        p.rotate(-15)
        for r in (208, 285, 382, 458):
            p.setPen(QPen(QColor(96, 159, 233, 42), 1))
            p.drawEllipse(QPointF(0, 0), r, r * 0.34)
        p.setBrush(QColor("#67E8F9"))
        p.drawEllipse(QPointF(208 * math.cos(t * 0.53), 71 * math.sin(t * 0.53)), 3, 3)
        p.restore()
        p.drawPixmap(251, 32, 168, 168, self.logo)
        for y, sz, color, txt, bold in [
            (203, 34, "#F8FAFC", "V E N U S", True),
            (259, 18, "#67E8F9", "Beyond the noise. Straight to your media.", False),
            (
                286,
                14,
                "#c3d2e5",
                "Your favourite videos and audio. Without the distractions.",
                False,
            ),
            (356, 13, "#a9bdd5", self.message, False),
        ]:
            font = QFont("Arial")
            font.setPixelSize(sz)
            font.setBold(bold)
            p.setFont(font)
            p.setPen(QColor(color))
            p.drawText(QRectF(10, y, 650, sz + 9), Qt.AlignCenter, txt)
        p.fillRect(189, 343, 292, 3, QColor("#253351"))
        g = QLinearGradient(0, 0, 88, 0)
        g.setColorAt(0, QColor("#8B5CF6"))
        g.setColorAt(1, QColor("#67E8F9"))
        p.translate(189 + 102 * (1 - math.cos(3 * t)), 343)
        p.fillRect(0, 0, 88, 3, g)
