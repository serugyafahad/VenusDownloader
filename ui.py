import diagnostics as diag
from processing import VIDEO, AUDIO, snapshot
import sys, time, os, shutil, queue, io, subprocess, json, re
from concurrent.futures import ThreadPoolExecutor
from PySide6.QtWidgets import *
from PySide6.QtCore import *
from PySide6.QtGui import *
from PySide6.QtNetwork import QNetworkInformation
from adapters import (
    analyze,
    engine,
    normalize,
    validate,
    clean,
    ext,
    ACTIVE,
    size,
    fetch,
    check,
    SITES,
    Path,
)
from processing import FORMATS, convert, digest
from manager import Manager
from updater import CURRENT_VERSION, check_for_update

NAV = [
    "Home",
    "Active downloads",
    "Queue",
    "My files",
    "History",
    "Media tools",
    "Supported sites",
    "Protection",
    "Diagnostics",
    "Settings",
    "About",
]
ICONS = ["⌂", "↓", "≡", "✓", "◷", "⇄", "◎", "◇", "◉", "⚙", "ⓘ"]


def label(s, kind=""):
    x = QLabel(s)
    x.setObjectName(kind)
    x.setTextFormat(Qt.PlainText)
    x.setWordWrap(True)
    return x


def button(s, fn, kind=""):
    x = QPushButton(s)
    x.clicked.connect(lambda: fn())
    x.setObjectName(kind)
    x.setCursor(Qt.PointingHandCursor)
    x.setToolTip(s)
    return x


def line(s):
    x = QLineEdit()
    x.setPlaceholderText(s)
    x.setClearButtonEnabled(True)
    return x


def combo(items):
    x = QComboBox()
    x.addItems(items)
    x.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
    x.setMinimumContentsLength(6)
    return x


def spin(lo, hi, n, s=""):
    x = QSpinBox()
    x.setRange(lo, hi)
    x.setValue(n)
    x.setSuffix(s)
    return x


def box(parent, *items):
    row = QHBoxLayout()
    parent.addLayout(row)
    for w in items:
        if w is None:
            row.addStretch()
        else:
            row.addWidget(w)
    return row


def panel(parent):
    w = QFrame()
    w.setObjectName("panel")
    parent.addWidget(w)
    v = QVBoxLayout(w)
    v.setContentsMargins(18, 15, 18, 15)
    v.setSpacing(11)
    return v


def preview(url, cfg, dimensions=(128, 76)):
    from PIL import Image, ImageFilter

    with fetch(url, cfg) as r:
        check(r)
        data = r.read(1500001)
    if len(data) > 1500000:
        return
    im = Image.open(io.BytesIO(data), formats=["JPEG", "PNG", "WEBP"])
    if im.width * im.height > 8000000:
        return
    im.thumbnail(dimensions)
    im = im.convert("RGB")
    if cfg.get("blur", True):
        im = im.filter(ImageFilter.GaussianBlur(8))
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


class FeedThumbnail(QLabel):
    def __init__(self, stamp="", watch=None):
        super().__init__()
        self.setObjectName("feedThumb")
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self._source = QPixmap()
        self.stamp = stamp
        self.watch = watch
        self.setCursor(Qt.PointingHandCursor)
        self.setAccessibleName("Watch video on YouTube")
        self.setMinimumHeight(100)
        self.setFixedHeight(160)

    def set_image(self, pix):
        self._source = pix
        self.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        h = max(100, round(self.width() * 9 / 16))
        if self.height() != h:
            self.setFixedHeight(h)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.watch:
            self.watch()
        super().mouseReleaseEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        rect = QRectF(self.rect())
        clip = QPainterPath(); clip.addRoundedRect(rect, 10, 10)
        painter.setClipPath(clip)
        painter.fillRect(rect, QColor("#272727"))
        if not self._source.isNull():
            scaled = self._source.scaled(self.size(), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
            painter.drawPixmap((self.width()-scaled.width())//2, (self.height()-scaled.height())//2, scaled)
        else:
            painter.setPen(QColor("#aaaaaa"))
            painter.drawText(self.rect(), Qt.AlignCenter, "▷")
        if self.stamp:
            painter.setFont(QFont("Arial", 10, QFont.Bold))
            w = painter.fontMetrics().horizontalAdvance(self.stamp) + 12
            r = QRectF(self.width()-w-7, self.height()-27, w, 20)
            painter.setPen(Qt.NoPen); painter.setBrush(QColor(0,0,0,205))
            painter.drawRoundedRect(r, 4, 4)
            painter.setPen(Qt.white); painter.drawText(r, Qt.AlignCenter, self.stamp)
        painter.end()


class Window(QMainWindow):
    def __init__(self, root, manager=None):
        super().__init__()
        self.root = root
        self.m = manager or Manager(root)
        self.last_analysis = ""
        self.history = []
        self.state = "Idle"
        self.c = self.m.cfg
        self.setAcceptDrops(True)
        self.setWindowTitle("Venus")
        self.resize(1070, 740)
        self.setMinimumSize(795, 640)
        self.results = queue.Queue()
        self.pool = ThreadPoolExecutor(3)
        self.rows = []
        self.gen = 0
        self.page = 0
        self.fields = {}
        self.cards = {}
        self.local_media = {}
        self.media_pending = set()
        self.current = None
        center = QWidget()
        self.setCentralWidget(center)
        outer = QHBoxLayout(center)
        outer.setContentsMargins(0, 0, 0, 0)
        self.side = QFrame()
        self.side.setObjectName("side")
        outer.addWidget(self.side)
        bar = QVBoxLayout(self.side)
        bar.setContentsMargins(12, 18, 12, 18)
        bar.setSpacing(5)
        self.brand = button("  VENUS", self.collapse, "brand")
        self.brand.setIcon(QIcon(str(diag.BASE / "assets/venus.png")))
        self.brand.setIconSize(QSize(34, 34))
        self.brand.setToolTip("Collapse or expand navigation")
        bar.addWidget(self.brand)
        bar.addSpacing(10)
        self.buttons = []
        for i, name in enumerate(NAV):
            if i == 7:
                bar.addStretch()
            b = button(ICONS[i] + "    " + name, lambda i=i: self.go(i), "nav")
            b.setCheckable(True)
            b.setAutoExclusive(True)
            bar.addWidget(b)
            self.buttons.append(b)
        self.side.setFixedWidth(174)
        body = QVBoxLayout()
        outer.addLayout(body, 1)
        body.setContentsMargins(20, 18, 24, 16)
        self.heading = label("", "title")
        self.net = label("", "sub")
        self.backbutton = button("←", self.back)
        self.backbutton.setToolTip("Back • Alt+Left")
        self.update_button = button("Update", self.check_updates, "update")
        self.update_button.setToolTip("Check for Venus application updates")
        self.update_button.setAccessibleName("Check for Venus updates")
        box(body, self.backbutton, self.heading, None, self.update_button, self.net)
        self.stack = QStackedWidget()
        body.addWidget(self.stack, 1)
        self.status = label("", "sub")
        self.status.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.detail = button("Details", self.details)
        self.home = self.pagebox()
        self.home_ui()
        body.insertWidget(body.indexOf(self.stack), self.home_header)
        self.transfer = self.pagebox()
        self.transfer.addWidget(label("Select a file to manage it.", "sub"))
        self.tools = self.pagebox()
        self.tools_ui()
        info = self.pagebox()
        for title, desc in [
            (
                "Direct files",
                "HTTP and HTTPS · documents, images, archives, audio, video and packages.",
            ),
            (
                "Public media · experimental",
                "Adapters attempt "
                + ", ".join(SITES)
                + ". Availability depends on each link. Includes public files, HLS and DASH.",
            ),
            (
                "Other websites",
                "Scans static links and media tags without running scripts. Up to 100 links per page. No sign-in, private accounts or DRM.",
            ),
        ]:
            p = panel(info)
            p.addWidget(label(title, "h"))
            p.addWidget(label(desc))
        info.addStretch()
        self.preferences(True)
        self.diagnostics_ui()
        self.preferences(False)
        about = self.pagebox()
        p = panel(about)
        p.addWidget(label(f"Venus   /   {CURRENT_VERSION}", "title"))
        p.addWidget(
            label(
                "Local download manager for authorized public files. No ads, accounts or analytics. Analysis contacts the linked site and may contact its media providers. Pending links are saved locally until completion or cancellation."
            )
        )
        p.addWidget(
            label(
                "FFmpeg   ·   "
                + (diag.tool("ffmpeg") or "Install separately to convert or merge")
            )
        )
        about.addStretch()
        self.transfer_filters = QWidget()
        filters = QHBoxLayout(self.transfer_filters)
        filters.setContentsMargins(0, 0, 0, 0)
        self.transfer_search = line("Search downloads by filename or status…")
        self.transfer_search.setAccessibleName("Search downloads")
        self.media_kind = combo(["All files", "Videos", "Music", "Other files"])
        self.transfer_state = combo(["All statuses", "Active", "Queued", "Paused", "Completed", "Failed", "Cancelled"])
        self.transfer_count = label("", "sub")
        filters.addWidget(self.transfer_search, 1)
        filters.addWidget(self.media_kind)
        filters.addWidget(self.transfer_state)
        filters.addWidget(self.transfer_count)
        self.library_tabs = QWidget()
        tabs = QHBoxLayout(self.library_tabs)
        tabs.setContentsMargins(0, 0, 0, 0)
        self.library_buttons = QButtonGroup(self)
        for title, kind in (("Downloads", "All files"), ("Videos", "Videos"), ("Music", "Music"), ("Other files", "Other files")):
            tab = button(title, lambda kind=kind: self.media_kind.setCurrentText(kind), "media")
            tab.setCheckable(True)
            self.library_buttons.addButton(tab)
            tabs.addWidget(tab)
            if kind == "All files": tab.setChecked(True)
        tabs.addStretch()
        body.addWidget(self.library_tabs)
        body.addWidget(self.transfer_filters)
        self.list = QListWidget()
        self.list.setObjectName("transferList")
        self.list.setSelectionMode(QAbstractItemView.SingleSelection)
        self.list.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.list.setMouseTracking(True)
        self.list.setSpacing(3)
        self.list.setMinimumHeight(120)
        body.addWidget(self.list, 2)
        self.transfer_search.textChanged.connect(lambda _: self.refresh())
        self.transfer_state.currentTextChanged.connect(lambda _: self.refresh())
        self.media_kind.currentTextChanged.connect(lambda _: self.refresh())
        self.media_kind.currentIndexChanged.connect(lambda i: self.library_buttons.buttons()[i].setChecked(True))
        self.list.itemDoubleClicked.connect(lambda _: self.open_selected())
        self.actions = QWidget()
        a = QHBoxLayout(self.actions)
        a.setContentsMargins(0, 0, 0, 0)
        self.ops = {}
        for name in [
            "Finish",
            "Pause",
            "Resume",
            "Cancel",
            "Open",
            "Folder",
            "Copy path",
            "Rename",
            "Delete",
            "Forget",
            "Info",
        ]:
            b = button(name, lambda name=name: self.act(name))
            self.ops[name] = b
            a.addWidget(b)
        a.addStretch()
        self.more = button("⋯", self.more_actions)
        self.more.setToolTip("More file actions")
        a.addWidget(self.more)
        body.addWidget(self.actions)
        self.list.currentRowChanged.connect(self.controls)
        box(body, self.status, self.detail)
        self.setWindowIcon(QIcon(str(diag.BASE / "assets/venus.png")))
        self.tray = None
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray = QSystemTrayIcon(self.windowIcon(), self)
            menu = QMenu(self)
            menu.addAction("Show Venus", self.showNormal)
            menu.addAction("Quit", QApplication.quit)
            self.tray.setContextMenu(menu)
            self.tray.activated.connect(lambda *_: self.showNormal())
            self.tray.show()
        QNetworkInformation.loadDefaultBackend()
        self.theme()
        self.go(0)
        self.say("Ready   ·   Ctrl+L to focus the link field")
        if self.c.get("collapsed"):
            self.c["collapsed"] = False
            self.collapse()
        for key, fn in [
            ("Alt+Left", self.back),
            ("Ctrl+L", self.focus_link),
            ("Ctrl+B", self.batch),
            ("Ctrl+,", lambda: self.go(9)),
            ("Ctrl+D", lambda: self.download.click()),
        ]:
            QShortcut(QKeySequence(key), self, activated=fn)
        self.list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self.context)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(400)
        self.debounce = QTimer(self)
        self.debounce.setSingleShot(True)
        self.debounce.timeout.connect(self.inspect)
        self.url.textChanged.connect(self.changed)
        self.url.returnPressed.connect(self.inspect)
        QApplication.clipboard().dataChanged.connect(self.clipboard)

    def focus_link(self):
        self.go(0)
        self.url.setFocus()
        self.url.selectAll()

    def open_selected(self):
        j = self.job()
        if j and j["state"] == "Completed":
            self.act("Open")

    def more_actions(self):
        if not self.job():
            return
        menu = QMenu(self)
        for name, b in self.ops.items():
            if not b.isHidden():
                menu.addAction(name, lambda checked=False, name=name: self.act(name))
        menu.exec(self.more.mapToGlobal(QPoint(0, self.more.height())))

    def row_menu(self, item):
        self.list.setCurrentItem(item)
        self.controls()
        menu = QMenu(self)
        for name, b in self.ops.items():
            if not b.isHidden():
                menu.addAction(name, lambda checked=False, name=name: self.act(name))
        menu.exec(QCursor.pos())

    def feed_select(self, url):
        self.url.setText(url)
        self.inspect()
        self.stack.widget(0).verticalScrollBar().setValue(0)

    def feed_scroll(self, value):
        bar = self.stack.widget(0).verticalScrollBar()
        if (
            not self.feed_loading
            and not self.feed_end
            and bar.maximum() > 0
            and value >= max(0, bar.maximum() - 600)
        ):
            self.refresh_feed(reset=False)

    def refresh_feed(self, reset=True):
        if self.page != 0:
            return
        if self.feed_loading:
            if reset:
                self.feed_pending_reset = True
            return
        topic = self.feed_category.currentText()
        queries = {
            "For you": "popular videos Uganda",
            "Music": "new music Uganda",
            "Sports": "football highlights",
            "Education": "engineering tutorials",
            "Technology": "technology news",
        }
        query = self.feed_query.text().strip()[:120] or queries[topic]
        query_key = topic + "|" + query
        if reset:
            self.feed_page = 0
            self.feed_seen.clear()
            self.feed_end = False
            self.feed_query_key = query_key
            self.feed_generation += 1
            while self.feed_grid.count():
                item = self.feed_grid.takeAt(0)
                widget = item.widget()
                if widget:
                    widget.deleteLater()
            self.feed_cards = []
            self.reflow_feed()
        elif self.feed_end or query_key != self.feed_query_key:
            return
        self.feed_loading = True
        self.feed_due = time.monotonic() + 300
        self.feed_refresh.setEnabled(False)
        self.feed_status.setText(
            "Refreshing YouTube…" if reset else "Loading more videos…"
        )
        cfg = self.c.copy()
        page = self.feed_page
        page_size = self.feed_page_size
        generation = self.feed_generation
        if page * page_size >= 1000:
            self.feed_loading = False
            self.feed_end = True
            self.feed_refresh.setEnabled(True)
            self.feed_status.setText(
                f"{len(self.feed_seen)} videos · Provider search limit reached"
            )
            return

        def task():
            from guard import EXPLICIT
            validate("https://www.youtube.com/", cfg)
            start_index = page * page_size
            end_index = start_index + page_size
            rows = []
            with engine(cfg) as y:
                y.params.update(
                    extract_flat=True,
                    playliststart=start_index + 1,
                    playlistend=end_index,
                    noplaylist=False,
                )
                result = y.extract_info(
                    "ytsearch" + str(end_index) + ":" + query,
                    download=False,
                ) or {}
                entries = result.get("entries") or []
                for item in entries:
                    if not item:
                        continue
                    vid = str(item.get("id") or "")
                    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", vid):
                        continue
                    title = str(item.get("title") or "Untitled video")
                    channel = str(
                        item.get("channel") or item.get("uploader") or "YouTube"
                    )
                    if cfg.get("protect", True) and (
                        EXPLICIT.search(title + " " + channel)
                        or (item.get("age_limit") or 0) >= 18
                    ):
                        continue
                    rows.append((vid, title, channel, item.get("duration")))
            return rows, len(entries)

        def finish(payload):
            rows, received = payload
            self.feed_loading = False
            self.feed_refresh.setEnabled(True)
            if generation != self.feed_generation:
                return
            added = 0
            for vid, title, channel, duration in rows:
                if vid in self.feed_seen:
                    continue
                self.feed_seen.add(vid)
                added += 1
                url = "https://www.youtube.com/watch?v=" + vid
                tile = QFrame()
                tile.setObjectName("feedCard")
                tile.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
                v = QVBoxLayout(tile)
                v.setContentsMargins(0, 0, 0, 5)
                v.setSpacing(7)
                seconds = (
                    int(duration)
                    if isinstance(duration, (int, float)) and duration >= 0
                    else 0
                )
                stamp = (
                    f"{seconds//3600}:{seconds//60%60:02d}:{seconds%60:02d}"
                    if seconds >= 3600
                    else f"{seconds//60}:{seconds%60:02d}"
                ) if seconds else ""
                thumb = FeedThumbnail(
                    stamp, lambda url=url: QDesktopServices.openUrl(QUrl(url))
                )
                v.addWidget(thumb)
                row = QHBoxLayout()
                row.setSpacing(8)
                v.addLayout(row)
                avatar = label(channel[:1].upper(), "feedAvatar")
                avatar.setAlignment(Qt.AlignCenter)
                avatar.setFixedSize(34, 34)
                avatar.setToolTip("Channel initial")
                row.addWidget(avatar, 0, Qt.AlignTop)
                info = QVBoxLayout()
                info.setSpacing(3)
                row.addLayout(info, 1)
                name = label(title, "feedTitle")
                name.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
                name.setMaximumHeight(44)
                name.setToolTip(title)
                info.addWidget(name)
                creator = label(channel, "sub")
                creator.setMaximumHeight(20)
                creator.setToolTip(channel)
                info.addWidget(creator)
                dl = button(
                    "↓", lambda url=url: self.feed_select(url), "feedAction"
                )
                dl.setToolTip("Download video or audio")
                dl.setFixedSize(30, 30)
                row.addWidget(dl, 0, Qt.AlignTop)
                more = QPushButton("⋮")
                more.setObjectName("feedAction")
                more.setFixedSize(28, 30)
                more.setCursor(Qt.PointingHandCursor)
                more.setToolTip("More actions")
                more.clicked.connect(
                    lambda checked=False, more=more, url=url:
                    self.feed_menu(more, url)
                )
                row.addWidget(more, 0, Qt.AlignTop)
                self.feed_cards.append(tile)
                if cfg.get("previews", True):
                    def image_task(vid=vid):
                        for variant in (
                            "maxresdefault", "hqdefault", "mqdefault"
                        ):
                            try:
                                data = preview(
                                    "https://i.ytimg.com/vi/"
                                    + vid + "/" + variant + ".jpg",
                                    cfg,
                                    (960, 540),
                                )
                                if data:
                                    from PIL import Image
                                    with Image.open(io.BytesIO(data)) as im:
                                        if variant == "maxresdefault" and im.width < 320:
                                            continue
                                    return data
                            except Exception:
                                continue
                        return None

                    def image_done(data, thumb=thumb, generation=generation):
                        if generation != self.feed_generation or not data:
                            return
                        pix = QPixmap()
                        pix.loadFromData(data)
                        if not pix.isNull():
                            thumb.set_image(pix)

                    self.async_call(
                        image_task, image_done, lambda _: None
                    )
            self.feed_page += 1
            self.feed_end = received < page_size
            self.reflow_feed()
            if self.feed_end:
                self.feed_status.setText(
                    f"{len(self.feed_seen)} videos · End of available results"
                )
            else:
                self.feed_status.setText(
                    f"{len(self.feed_seen)} videos · Scroll for more · "
                    "Refreshes every 5 min"
                )
            if self.feed_pending_reset:
                self.feed_pending_reset = False
                QTimer.singleShot(0, lambda: self.refresh_feed(reset=True))
                return
            if received and not added and not self.feed_end:
                QTimer.singleShot(0, lambda: self.feed_scroll(
                    self.stack.widget(0).verticalScrollBar().value()
                ))

        def failed(error):
            self.feed_loading = False
            self.feed_refresh.setEnabled(True)
            if generation != self.feed_generation:
                return
            detail = str(error).splitlines()[0][:180]
            self.feed_status.setText(
                "YouTube feed failed: " + detail
                + (" · Existing results retained" if self.feed_cards else "")
            )
            self.say("YouTube feed failed. " + str(error))
            if self.feed_pending_reset:
                self.feed_pending_reset = False
                QTimer.singleShot(0, lambda: self.refresh_feed(reset=True))

        self.async_call(task, finish, failed)

    def context(self, pos):
        item = self.list.itemAt(pos)
        if not item:
            return
        self.list.setCurrentItem(item)
        menu = QMenu(self)
        for name, b in self.ops.items():
            if not b.isHidden():
                menu.addAction(name, lambda checked=False, name=name: self.act(name))
        menu.exec(self.list.viewport().mapToGlobal(pos))

    def diagnostics_ui(self):
        panelbox = panel(self.pagebox())
        self.report = QPlainTextEdit()
        self.report.setReadOnly(True)
        self.report.setMinimumHeight(200)
        panelbox.addWidget(self.report, 1)

        def test(fn):
            self.report.setPlainText("Checking…")
            self.async_call(
                fn,
                self.report.setPlainText,
                lambda e: self.report.setPlainText(diag.redact(e)),
            )

        def show():
            network = self.net.text()
            cfg = self.c.copy()
            error = next(
                (
                    j["error"]
                    for j in reversed(list(self.m.jobs.values()))
                    if j.get("error")
                ),
                "",
            )
            test(
                lambda: diag.report(cfg, self.root, network, self.last_analysis, error)
            )

        self.run_report = show

        def repair():
            file = QFileDialog.getOpenFileName(
                self,
                "Select the matching Venus portable archive",
                "",
                "ZIP files (*.zip)",
            )[0]
            if file:
                test(lambda: diag.verify(file))

        def reset():
            if (
                QMessageBox.question(
                    self,
                    "Reset preferences",
                    "Restore defaults and keep history? Restart Venus to refresh the settings panels.",
                    QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.No,
                )
                == QMessageBox.Yes
            ):
                from storage import defaults

                self.c.clear()
                self.c.update(defaults())
                self.m.save("settings", self.c)
                self.theme()
                self.say("Defaults restored. Restart Venus to reload settings.")

        box(
            panelbox,
            button("Run diagnostics", show),
            button("Test extractor", lambda: test(diag.extraction_test)),
            button("Test media tools", lambda: test(diag.media_test)),
        )
        box(
            panelbox,
            button("Verify files", lambda: test(diag.verify)),
            button("Repair from ZIP", repair),
            button("Check extractor version", lambda: test(diag.update_check)),
        )
        box(
            panelbox,
            button(
                "Open logs",
                lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.root))),
            ),
            button(
                "Copy report",
                lambda: QApplication.clipboard().setText(self.report.toPlainText()),
            ),
            button("Reset settings", reset),
        )

    def pagebox(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 6, 0, 4)
        v.setSpacing(12)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setWidget(w)
        sc.setFrameShape(QFrame.NoFrame)
        self.stack.addWidget(sc)
        return v

    def dragEnterEvent(self, event):
        if event.mimeData().text().strip().startswith(("https://", "http://")):
            event.acceptProposedAction()

    def dropEvent(self, event):
        self.go(0)
        self.url.setText(event.mimeData().text().strip())
        event.acceptProposedAction()

    def collapse(self):
        small = self.side.width() > 100
        self.side.setFixedWidth(65 if small else 174)
        self.brand.setText("" if small else "  VENUS")
        self.c["collapsed"] = small
        self.m.save("settings", self.c)
        for b, i, n in zip(self.buttons, ICONS, NAV):
            b.setText(i if small else i + "    " + n)

    def back(self):
        if self.history:
            i = self.history.pop()
            self.go(i, False)

    def go(self, i, remember=True):
        if remember and self.page != i:
            self.history.append(self.page)
        self.backbutton.setVisible(bool(self.history))
        self.page = i
        self.buttons[i].setChecked(True)
        self.heading.setText("Home" if i == 0 else "My files" if i == 3 else NAV[i])
        self.stack.setCurrentIndex([0, 1, 1, 1, 1, 2, 3, 4, 5, 6, 7][i])
        self.stack.setMaximumHeight(9999)
        self.stack.setMinimumHeight(0)
        self.stack.setVisible(i == 0 or i > 4)
        self.home_header.setVisible(i == 0)
        self.list.setVisible(0 < i < 5)
        self.transfer_filters.setVisible(0 < i < 5)
        self.transfer_state.setVisible(i == 4)
        self.media_kind.setVisible(i in (3, 4))
        self.actions.hide()
        self.library_tabs.setVisible(i == 3)
        self.current = None
        self.refresh()
        if i == 8:
            self.run_report()

    def check_updates(self):
        self.update_button.setEnabled(False)
        self.update_button.setText("Checking…")
        self.say("Checking the official Venus release channel…")
        self.async_call(
            lambda: check_for_update(self.c.copy()),
            self.update_result,
            self.update_error,
        )

    def update_error(self, error):
        self.update_button.setEnabled(True)
        self.update_button.setText("Update")
        self.say("Update check failed. " + str(error))

    def update_result(self, result):
        self.update_button.setEnabled(True)
        self.update_button.setText("Update")
        if not result["release_available"]:
            self.say("No stable Venus release has been published yet.")
            QMessageBox.information(
                self,
                "No release available",
                "Venus could not find a published stable application release. "
                "Try again later.",
            )
            return
        if not result["available"]:
            self.say(f"Venus {CURRENT_VERSION} is up to date.")
            QMessageBox.information(
                self,
                "Venus is up to date",
                f"You are using Venus {CURRENT_VERSION}. No newer stable release was found.",
            )
            return

        message = (
            f"Venus {result['latest_version']} is available. "
            f"You are currently using {CURRENT_VERSION}.\n\n"
            "The official release page will open in your browser. "
            "Close Venus before running the downloaded installer."
        )
        if result["installer_url"]:
            message += "\n\nThe official Windows installer is available."
        dialog = QMessageBox(self)
        dialog.setWindowTitle("Venus update available")
        dialog.setText(message)
        dialog.setDetailedText(result["notes"] or "No release notes were provided.")
        dialog.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
        dialog.button(QMessageBox.Yes).setText("Open download")
        dialog.button(QMessageBox.No).setText("Later")
        if dialog.exec() == QMessageBox.Yes:
            target = result["installer_url"] or result["release_url"]
            QDesktopServices.openUrl(QUrl(target))
            self.say(f"Opened the official Venus {result['latest_version']} release.")

    def say(self, s):
        self.message = str(s)
        self.status.setText(self.message.split("\n")[0][:120])
        self.detail.setVisible(len(self.message) > 120 or "\n" in self.message)

    def details(self):
        x = QMessageBox(self)
        x.setTextFormat(Qt.PlainText)
        x.setText(self.message.split("\n")[0][:120])
        x.setDetailedText(self.message)
        x.exec()

    def async_call(self, task, done, fail=None):
        def run():
            try:
                self.results.put((done, task()))
            except Exception as e:
                self.results.put(
                    (
                        fail or self.say,
                        str(e)
                        if isinstance(e, ValueError)
                        else "Operation failed. Check connectivity, permissions and available space.\n"
                        + str(e),
                    )
                )

        self.pool.submit(run)

    def home_ui(self):
        self.home_header = QWidget()
        header = QVBoxLayout(self.home_header)
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(8)
        p = header
        self.url = line("Paste a media URL to download")
        self.url.setMaxLength(8192)
        self.url.setAccessibleName("Media link")
        box(
            p,
            self.url,
            button(
                "Paste",
                lambda: self.url.setText(QApplication.clipboard().text().strip()),
            ),
            button("Analyze", self.inspect, "primary"),
            button("Batch", self.batch),
        )
        shortcuts = QHBoxLayout()
        p.addLayout(shortcuts)
        for title, glyph, color, address in (("YouTube", "▶", "#DC2626", "https://www.youtube.com/"), ("TikTok", "♫", "#252932", "https://www.tiktok.com/"), ("Facebook", "f", "#1877F2", "https://www.facebook.com/"), ("Instagram", "◎", "#C13584", "https://www.instagram.com/")):
            tile = QWidget()
            tv = QVBoxLayout(tile)
            tv.setContentsMargins(0, 2, 0, 2)
            tv.setSpacing(4)
            shortcut = button(glyph, lambda address=address: QDesktopServices.openUrl(QUrl(address)))
            shortcut.setFixedSize(44, 44)
            shortcut.setStyleSheet(f"QPushButton {{background:{color};color:white;font:bold 24px Arial;border:0;border-radius:12px}} QPushButton:hover {{border:2px solid white}}")
            shortcut.setAccessibleName(title)
            shortcut.setToolTip("Open official website externally; it may contain ads")
            tv.addWidget(shortcut, 0, Qt.AlignHCenter)
            caption = label(title, "sub")
            caption.setAlignment(Qt.AlignCenter)
            tv.addWidget(caption)
            shortcuts.addWidget(tile)
        shortcuts.addStretch()
        shortcuts.addWidget(button("My files →", lambda: self.go(3)))
        self.site = label("Public video, music and direct links", "sub")
        self.site.setWordWrap(False)
        self.site.setToolTip(self.c["folder"])
        box(p, self.site, None, button("Destination", self.folder))
        self.empty = QFrame()
        self.empty.setObjectName("strip")
        self.empty.setMaximumHeight(0)
        empty = QVBoxLayout(self.empty)
        empty.setContentsMargins(0, 0, 0, 0)
        empty.setSpacing(5)
        empty.addWidget(label("Paste a public media link to choose its download format.", "sub"))
        p.addWidget(self.empty)
        self.allrows = []
        self.filters = {}
        self.busy = QProgressBar()
        self.busy.setRange(0, 0)
        self.busy.hide()
        p.addWidget(self.busy)
        self.mediaTitle = label("", "h")
        self.mediaTitle.hide()
        p.addWidget(self.mediaTitle)
        linebuttons = QHBoxLayout()
        self.filterbar = QWidget()
        self.filterbar.setObjectName("strip")
        self.filterbar.setLayout(linebuttons)
        linebuttons.setContentsMargins(0, 0, 0, 0)
        p.addWidget(self.filterbar)
        self.filterbar.hide()
        for name in ("Video", "Audio", "MP3", "Extras", "Files"):
            btn = button(name, lambda name=name: self.filter(name), "media")
            btn.setCheckable(True)
            self.filters[name] = btn
            linebuttons.addWidget(btn)
        linebuttons.addStretch()
        self.choice = combo([])
        self.choice.setMinimumWidth(200)
        self.choice.setMaxVisibleItems(14)
        self.choice.setPlaceholderText("Available files and formats")
        self.choice.currentIndexChanged.connect(self.selected)
        self.preview = label("")
        self.preview.hide()
        self.meta = label("Select a resource after analysis.", "sub")
        box(p, self.preview, self.choice).setStretch(1, 1)
        p.addWidget(self.meta)
        self.output = combo(["Original"] + FORMATS)
        self.output.setToolTip(
            "Original preserves source streams. All other options are FFmpeg conversions."
        )
        self.rate = combo(["96", "128", "160", "192", "256", "320"])
        self.rate.setCurrentText("192")
        self.delay = spin(0, 10080, 0, " min")
        self.delay.setToolTip("Delay before starting, in minutes")
        self.download = button("↓  Download", self.add, "primary")
        self.download.setEnabled(False)
        self.adv = button("Advanced", self.advanced)
        self.saveLabel = label("Save as")
        self.playlistButton = button("Queue playlist", self.queue_playlist)
        box(
            p,
            self.saveLabel,
            self.output,
            None,
            self.playlistButton,
            self.adv,
            self.download,
        )
        self.rateLabel = label("kbps")
        self.output.currentTextChanged.connect(self.rate_visibility)
        self.extra = QWidget()
        q = QHBoxLayout(self.extra)
        q.setContentsMargins(0, 0, 0, 0)
        self.expected = line("Optional SHA-256")
        for x in (self.rateLabel, self.rate, label("Delay"), self.delay, self.expected):
            q.addWidget(x)
        p.addWidget(self.extra)
        self.extra.hide()
        self.cover = QCheckBox("Embed cover and title in MP3, M4A or MP4")
        self.cover.hide()
        p.addWidget(self.cover)
        self.ready(False)
        self.stats = label("", "h")
        self.stats.hide()
        self.feed_loading = False
        self.feed_due = 0
        self.feed_generation = 0
        self.feed_page = 0
        self.feed_page_size = 12
        self.feed_seen = set()
        self.feed_end = False
        self.feed_query_key = ""
        self.feed_pending_reset = False
        self.feed_category = combo(["For you", "Music", "Sports", "Education", "Technology"])
        self.feed_category.hide()
        self.feed_query = line("Search YouTube")
        self.feed_refresh = button("↻", self.refresh_feed, "feedAction")
        self.feed_refresh.setToolTip("Refresh videos")
        search = box(header, self.feed_query, button("Search", self.search_feed, "feedAction"), self.feed_refresh)
        search.setStretch(0, 1)
        chips = QHBoxLayout(); chips.setSpacing(8); header.addLayout(chips)
        self.feed_chips = QButtonGroup(self); self.feed_chips.setExclusive(True)
        for topic in ("For you", "Music", "Sports", "Education", "Technology"):
            chip = button(topic, lambda topic=topic: self.choose_topic(topic), "feedChip")
            chip.setCheckable(True); self.feed_chips.addButton(chip); chips.addWidget(chip)
            chip.setChecked(topic == "For you")
        chips.addStretch()
        self.feed_status = label("Public YouTube results · No sponsored cards", "sub")
        header.addWidget(self.feed_status)
        self.feed_grid = QGridLayout(); self.feed_grid.setHorizontalSpacing(16); self.feed_grid.setVerticalSpacing(22)
        self.feed_cards = []; self.feed_columns = 0
        self.home.addLayout(self.feed_grid)
        self.home.addStretch()
        self.feed_query.returnPressed.connect(self.search_feed)
        self.stack.widget(0).viewport().installEventFilter(self)
        self.stack.widget(0).verticalScrollBar().valueChanged.connect(self.feed_scroll)

    def choose_topic(self, topic):
        self.feed_query.clear()
        self.feed_category.setCurrentText(topic)
        self.feed_due = 0
        self.refresh_feed(reset=True)

    def search_feed(self):
        self.feed_due = 0
        self.refresh_feed(reset=True)

    def eventFilter(self, obj, event):
        if hasattr(self, "feed_cards") and obj is self.stack.widget(0).viewport() and event.type() == QEvent.Resize:
            QTimer.singleShot(0, self.reflow_feed)
        return super().eventFilter(obj, event)

    def reflow_feed(self):
        width = self.stack.widget(0).viewport().width()
        cols = max(1, min(4, (width + 16) // 310))
        if cols == self.feed_columns and self.feed_grid.count() == len(self.feed_cards): return
        self.feed_columns = cols
        while self.feed_grid.count(): self.feed_grid.takeAt(0)
        for i in range(4): self.feed_grid.setColumnStretch(i, int(i < cols))
        for i, card in enumerate(self.feed_cards): self.feed_grid.addWidget(card, i // cols, i % cols)

    def feed_menu(self, anchor, url):
        menu = QMenu(anchor)
        menu.addAction("Download…", lambda: self.feed_select(url))
        menu.addAction("Watch on YouTube", lambda: QDesktopServices.openUrl(QUrl(url)))
        menu.addAction("Copy video link", lambda: QApplication.clipboard().setText(url))
        menu.exec(anchor.mapToGlobal(QPoint(0, anchor.height())))

    def rate_visibility(self, *a):
        show = self.output.currentText() in ("mp3", "aac", "m4a", "opus", "ogg")
        self.rate.setVisible(show)
        self.rateLabel.setVisible(show)
        if hasattr(self, "cover"):
            self.cover.hide()
            if self.rows and self.choice.currentIndex() >= 0:
                r = self.rows[self.choice.currentIndex()]
                fmt = self.output.currentText()
                if fmt == "Original":
                    fmt = ext(r["name"])
                self.cover.setVisible(
                    bool(
                        not self.extra.isHidden()
                        and r.get("thumb")
                        and fmt in ("mp3", "m4a", "mp4")
                    )
                )

    def ready(self, on):
        self.empty.setVisible(not on)
        for x in (self.choice, self.saveLabel, self.output, self.adv, self.download):
            x.setVisible(on)
        self.playlistButton.setVisible(
            on and any(x.get("playlist") for x in self.allrows)
        )
        if not on:
            self.adv.setText("Advanced")
            self.extra.hide()
            self.cover.hide()
            self.cover.setChecked(False)
            self.download.setEnabled(False)
            self.meta.hide()
        else:
            self.meta.show()

    def queue_playlist(self):
        unique = {}
        for r in self.rows:
            if (
                r.get("tracks")
                and not r.get("live")
                and r["url"].startswith("https://")
            ):
                unique.setdefault(r["source"], r)
        if not unique:
            return self.say("No HTTPS media entries in this selection.")
        if (
            QMessageBox.question(
                self,
                "Queue playlist",
                f"Save the first listed native quality of each of {len(unique)} entries?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            != QMessageBox.Yes
        ):
            return
        count = 0
        for row in unique.values():
            try:
                self.m.enqueue(row, self.delay.value() * 60)
                count += 1
            except ValueError:
                pass
        self.say(f"Queued {count} entries. Skipped {len(unique) - count} duplicates.")

    def advanced(self):
        self.extra.setVisible(not self.extra.isVisible())
        self.rate_visibility()
        self.adv.setText("Less" if self.extra.isVisible() else "Advanced")
        self.stack.setMinimumHeight(0)

    def filter(self, kind):
        self.rows = []
        for k, b in self.filters.items():
            b.setChecked(kind == k)
        self.choice.clear()
        self.rows = [r for r in self.allrows if r.get("kind", "Files") == kind]
        if kind == "MP3":
            self.rows = [r for r in self.allrows if r.get("kind") == "Audio"] or [
                r for r in self.allrows if r.get("kind") == "Video"
            ]
        self.currentFilter = kind
        multi = len({r.get("title") for r in self.rows}) > 1
        self.choice.addItems(
            [
                r["label"]
                + ("   •   " + r["name"] if multi or not r.get("tracks") else "")
                for r in self.rows
            ]
        )
        self.choice.setCurrentIndex(0)
        self.download.setEnabled(bool(self.rows))

    def offer(self, rows):
        self.busy.hide()
        if not rows:
            self.ready(False)
            return
        self.state = "Ready"
        self.allrows = rows
        self.ready(True)
        self.output.setCurrentText("Original")
        kinds = {r.get("kind", "Files") for r in rows}
        if kinds.intersection({"Video", "Audio"}):
            kinds.add("MP3")
        for k, b in self.filters.items():
            b.setVisible(k in kinds)
        self.filterbar.setVisible(len(kinds) > 1)
        for k in ("Video", "Audio", "Files", "Extras"):
            if k in kinds:
                self.filter(k)
                break
        self.say(f"{len(rows)} options found. Choose a format and save.")

    def clipboard(self):
        if self.c.get("clipboard"):
            s = QApplication.clipboard().text().strip()
            if s.startswith(("https://", "http://")):
                self.url.setText(s)

    def changed(self):
        self.ready(False)
        self.state = "Idle"
        self.gen += 1
        self.allrows = []
        self.mediaTitle.hide()
        self.filterbar.hide()
        self.busy.hide()
        self.debounce.stop()
        self.expected.clear()
        self.rows = []
        self.choice.clear()
        self.preview.hide()
        self.download.setEnabled(False)
        self.meta.setText("Select a resource after analysis.")
        try:
            self.site.setText(validate(normalize(self.url.text()), self.c))
            self.debounce.start(750)
        except ValueError:
            self.site.setText("Enter a complete public URL.")

    def inspect(self):
        self.debounce.stop()
        u = self.url.text().strip()
        self.gen += 1
        g = self.gen
        cfg = self.c.copy()
        self.say("Looking for public files and media streams…")
        self.ready(False)
        self.empty.hide()
        self.meta.show()
        self.state = "Analyzing"
        self.busy.show()
        self.download.setEnabled(False)
        self.filterbar.hide()
        self.mediaTitle.hide()
        self.preview.hide()
        self.choice.clear()
        self.rows = []
        self.meta.setText("Analyzing… Large playlists can take longer.")

        def fail(e):
            if g != self.gen:
                return
            self.busy.hide()
            self.state = "Failed"
            self.last_analysis = diag.redact(e)
            self.meta.setText(str(e).splitlines()[0][:120])
            self.say(e)

        self.async_call(
            lambda: analyze(u, cfg),
            lambda rows: (
                self.offer(rows)
                if g == self.gen and rows
                else fail("No downloadable resources.")
            ),
            fail,
        )

    def selected(self, i):
        self.preview.hide()
        if i < 0 or i >= len(self.rows):
            return
        row = self.rows[i]
        from guard import group

        media = row.get("kind") or group(row["name"])
        avail = (
            VIDEO + AUDIO
            if media in ("Video", "Videos")
            else AUDIO
            if media in ("Audio", "Music")
            else ["vtt", "srt", "ass"]
            if ext(row["name"]) in ("vtt", "srt", "ass")
            else []
        )
        self.output.clear()
        self.output.addItems(["Original"] + avail)
        if self.currentFilter == "MP3":
            self.output.setCurrentText("mp3")
        self.rate_visibility()
        self.playlistButton.setVisible(
            bool(row.get("playlist")) and self.currentFilter in ("Video", "Audio")
        )
        self.rate_visibility()
        self.mediaTitle.setText(row.get("title", row["name"]))
        self.mediaTitle.show()
        self.download.setText("●  Record" if row.get("live") else "↓  Download")
        sec = int(row.get("duration") or 0)
        duration = (
            f"{sec // 3600:d}:{(sec // 60) % 60:02d}:{sec % 60:02d}" if sec else ""
        )
        self.meta.setText(
            "   ·   ".join(
                x
                for x in (
                    duration,
                    row.get("creator"),
                    row.get("published"),
                    row.get("broadcast"),
                    row.get("playlist"),
                    (str(row["captions"]) + " subtitle languages")
                    if row.get("captions")
                    else "",
                    size(row["size"])
                    if row["size"] or not row.get("estimate")
                    else "≈ " + size(row["estimate"]),
                    validate(row.get("source") or row["url"], dict(protect=False)),
                    "Audio merged automatically"
                    if len(row.get("tracks", [])) == 2
                    else "",
                )
                if x
            )
        )
        if (
            row.get("thumb")
            and self.c.get("previews", True)
            and not self.c.get("light")
        ):

            def show(data):
                if data and self.rows and self.rows[self.choice.currentIndex()] is row:
                    px = QPixmap()
                    px.loadFromData(data)
                    self.preview.setPixmap(px)
                    self.preview.show()

            self.async_call(
                lambda: preview(row["thumb"], self.c.copy()), show, lambda _: None
            )

    def add(self):
        if not self.rows or self.choice.currentIndex() < 0 or self.state != "Ready":
            return
        r = self.rows[self.choice.currentIndex()].copy()
        fmt = self.output.currentText()
        if fmt != "Original" and not (r.get("tracks") and fmt == r.get("container")):
            if not diag.tool("ffmpeg"):
                return self.say("Install FFmpeg for conversion or select Original.")
            r.update(
                convert=fmt,
                name=Path(r["name"]).stem + "." + fmt,
                bitrate=int(self.rate.currentText()),
            )
        if r.get("second") and not diag.tool("ffmpeg"):
            return self.say(
                "Install FFmpeg to merge tracks, or select a single stream."
            )
        if any(
            (t.get("n") or 0) > self.c["limit"] * 1024**3 for t in r.get("tracks", [])
        ):
            return self.say(
                "This stream exceeds the file limit. Increase it in Settings or choose a smaller format."
            )
        if ext(r["name"]) in ACTIVE or r["url"].startswith("http:"):
            if (
                QMessageBox.question(
                    self,
                    "Confirm download",
                    "Unencrypted link or potentially executable file. Save only if you trust this source. Continue?",
                    QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.No,
                )
                != QMessageBox.Yes
            ):
                return
        r["embed_cover"] = self.cover.isVisible() and self.cover.isChecked()
        r["expected"] = self.expected.text().strip()
        if r["expected"] and (
            len(r["expected"]) != 64
            or not all(c in "0123456789abcdefABCDEF" for c in r["expected"])
        ):
            return self.say("Enter a 64-character SHA-256 hexadecimal digest.")
        try:
            self.m.enqueue(r, self.delay.value() * 60)
            self.say("Queued in " + self.c["folder"])
            self.expected.clear()
            self.refresh()
        except ValueError as e:
            self.say(e)

    def batch(self):
        s, ok = QInputDialog.getMultiLineText(
            self,
            "Batch downloads",
            "One direct HTTPS file per line, up to 50. Pages and risky file types are skipped.",
        )
        if not ok:
            return
        cfg = self.c.copy()
        delay = self.delay.value() * 60

        def task():
            log = []
            count = 0
            for u in s.splitlines()[:50]:
                try:
                    if not u.startswith("https://"):
                        raise ValueError("HTTPS required")
                    rows = analyze(u.strip(), cfg)
                    if (
                        len(rows) != 1
                        or rows[0]["label"] != "Original"
                        or ext(rows[0]["name"]) in ACTIVE
                    ):
                        raise ValueError("Review individually")
                    self.m.enqueue(rows[0], delay)
                    count += 1
                except Exception as e:
                    log.append(str(e))
            return f"Queued {count}. Skipped {len(log)}.\n" + "\n".join(log)

        self.say("Checking batch…")
        self.async_call(task, self.say)

    def tools_ui(self):
        p = panel(self.tools)
        p.addWidget(
            label("Local files only   ·   FFmpeg required for conversion", "sub")
        )
        src = line("Choose a media or caption file")
        extra = line("Optional audio or subtitle file")

        def pick(x):
            path = QFileDialog.getOpenFileName(self, "Choose file")[0]
            if path:
                x.setText(path)

        box(p, src, button("Browse", lambda: pick(src)))
        box(p, extra, button("Add track", lambda: pick(extra)))
        fmt = combo(FORMATS)
        start = spin(0, 864000, 0, " s")
        length = spin(0, 864000, 0, " s")
        br = spin(32, 320, 192, " kbps")
        quality = spin(10, 45, 23)
        box(
            p,
            label("Output"),
            fmt,
            label("Start"),
            start,
            label("Length • 0 to end"),
            length,
        )
        box(p, label("Audio"), br, label("Video CRF • higher is smaller"), quality)
        title = line("Optional title metadata")
        p.addWidget(title)
        sha = line("Expected SHA-256 or leave blank to calculate")
        p.addWidget(sha)

        def operate(hashonly):
            source = src.text()
            expected = sha.text().lower().strip()
            if not Path(source).is_file():
                return self.say("Choose an input file.")
            if hashonly:

                def ready(value):
                    sha.setText(value)
                    self.say(
                        "Checksum matches."
                        if value == expected
                        else "Checksum mismatch."
                        if expected
                        else "SHA-256 calculated."
                    )

                self.async_call(lambda: digest(source), ready)
                return
            dest = QFileDialog.getSaveFileName(
                self,
                "Save new file",
                str(Path(source).with_suffix("")) + "-converted." + fmt.currentText(),
            )[0]
            if not dest:
                return
            if Path(dest).exists():
                return self.say("Select a new filename to keep the original safe.")
            params = (
                source,
                dest,
                extra.text(),
                start.value(),
                length.value(),
                br.value(),
                quality.value(),
                title.text(),
            )
            self.say("Processing local file…")
            self.toolprogress.show()
            self.toolprogress.setRange(0, 0)

            def update(n):
                self.toolprogress.setRange(0, 100)
                self.toolprogress.setValue(n)

            def failed(e):
                self.toolprogress.hide()
                self.say(e)

            self.async_call(
                lambda: convert(
                    *params, progress=lambda n: self.results.put((update, n))
                ),
                lambda _: self.say("Saved " + dest),
                failed,
            )

        self.toolprogress = QProgressBar()
        self.toolprogress.hide()
        p.addWidget(self.toolprogress)

        def frame():
            file = src.text()
            sec = start.value()
            if not Path(file).is_file():
                return self.say("Choose a video file.")
            dst = QFileDialog.getSaveFileName(
                self, "Save frame", str(Path(file).with_suffix(".jpg")), "JPEG (*.jpg)"
            )[0]
            if dst and Path(dst).suffix.lower() == ".jpg" and not Path(dst).exists():
                self.async_call(
                    lambda: snapshot(file, dst, sec), lambda _: self.say("Saved " + dst)
                )
            elif dst:
                self.say("Choose a new JPEG filename.")

        box(
            p,
            button("Save frame", frame),
            button("Verify SHA-256", lambda: operate(True)),
            None,
            button("Convert", lambda: operate(False), "primary"),
        )
        self.tools.addStretch()

    def folder(self):
        dest = QFileDialog.getExistingDirectory(
            self, "Download folder", self.c["folder"]
        )
        if dest:
            self.c["folder"] = dest
            self.foldertext.setText(dest)
            self.site.setToolTip(dest)
            self.m.save("settings", self.c)

    def preferences(self, protection):
        v = self.pagebox()
        p = panel(v)
        fields = {}

        def toggle(key, name, default):
            x = QCheckBox(name)
            x.setChecked(self.c.get(key, default))
            p.addWidget(x)
            fields[key] = x.isChecked

        if protection:
            toggle(
                "protect", "Filter adult, gambling, tracker and suspicious links", True
            )
            toggle("previews", "Load remote preview images during analysis", True)
            toggle("blur", "Blur all previews (privacy mode)", True)
            p.addWidget(
                label(
                    "Best-effort filters. Private networks stay blocked. Enter one domain per line or separate with spaces. Your blocklist takes priority.",
                    "sub",
                )
            )
            for key, name in [
                ("blocked", "Blocked domains"),
                ("trusted", "Trusted domains • skip built-in URL filters"),
            ]:
                p.addWidget(label(name, "h"))
                x = QPlainTextEdit(self.c.get(key, ""))
                x.setFixedHeight(70)
                p.addWidget(x)
                fields[key] = x.toPlainText
            scan = line(
                "Optional scanner executable • must accept file path and exit 0 for clean"
            )
            scan.setText(self.c.get("scanner", ""))
            box(
                p,
                scan,
                button(
                    "Browse",
                    lambda: scan.setText(
                        QFileDialog.getOpenFileName(self, "Choose a trusted scanner")[0]
                    ),
                ),
            )
            fields["scanner"] = scan.text
        else:
            self.foldertext = label(self.c["folder"])
            box(p, self.foldertext, button("Change folder", self.folder))
            toggle("welcome", "Show welcome animation at startup", True)
            toggle("organize", "Organize downloads by file type", True)
            toggle("clipboard", "Automatically analyze copied links while open", False)
            toggle("light", "Lightweight mode • one transfer, no images", False)
            if QSystemTrayIcon.isSystemTrayAvailable():
                toggle("background", "Keep downloading in system tray on close", False)
            for key, name, lo, hi in [
                ("slots", "Concurrent downloads", 1, 5),
                ("speed", "KiB/s per job • 0 unlimited", 0, 1000000),
                ("limit", "Size limit per source in GiB", 1, 256),
            ]:
                x = spin(lo, hi, self.c[key])
                box(p, label(name), None, x)
                fields[key] = x.value
            theme = combo(["System", "Light", "Dark", "Midnight", "AMOLED"])
            theme.setCurrentText(self.c.get("theme", "System"))
            fields["theme"] = theme.currentText
            color = line("#38BDF8")
            color.setText(self.c.get("accent", "#38BDF8"))
            fields["accent"] = color.text
            box(p, label("Theme"), theme, label("Accent"), color)

        def save():
            values = {k: f() for k, f in fields.items()}
            if "accent" in values and not QColor.isValidColorName(values["accent"]):
                return self.say("Enter a valid color, such as #38BDF8.")
            if values.get("scanner") and not (
                Path(values["scanner"]).is_absolute()
                and Path(values["scanner"]).is_file()
            ):
                return self.say("Select an installed scanner executable.")
            self.c.update(values)
            self.m.save("settings", self.c)
            self.theme()
            self.say("Preferences saved. Network changes apply to new requests.")

        box(p, None, button("Save changes", save, "primary"))
        v.addStretch()

    def theme(self):
        t = self.c.get("theme", "System")
        dark = t in ("Dark", "Midnight", "AMOLED") or (
            t == "System" and QApplication.styleHints().colorScheme() == Qt.Dark
        )
        base, bg, fg, sub, edge, hover = (
            ("#0f0f0f", "#181818", "#f1f1f1", "#aaaaaa", "#303030", "#272727")
            if dark
            else ("#ffffff", "#ffffff", "#0f0f0f", "#606060", "#dddddd", "#eeeeee")
        )
        if t == "Midnight":
            base, bg, edge, fg = "#0B1020", "#141E35", "#263654", "#F8FAFC"
        if t == "AMOLED":
            base, bg = "#000000", "#0c0c0c"
        a = QColor(self.c.get("accent", "#38BDF8"))
        ink = "#092035" if a.lightness() > 130 else "white"
        self.setStyleSheet(f"""
        QWidget{{font:14px Arial;color:{fg};background:{base}}}
        QFrame#panel,QFrame#side,QListWidget{{border:1px solid {edge};background:{bg};border-radius:12px}}
        QWidget#strip,QFrame#panel QLabel,QFrame#panel QCheckBox,QLabel{{background:transparent}}
        QLabel#title{{font:bold 25px Arial}} QLabel#h{{font:bold 16px Arial}} QLabel#sub{{color:{sub};font:13px Arial}}
        QPushButton,QLineEdit,QSpinBox,QComboBox,QPlainTextEdit{{border:1px solid {edge};border-radius:6px;padding:5px 9px;background:{bg}}}
        QPushButton:hover,QListWidget::item:selected{{background:{hover}}}
        QPushButton#nav,QPushButton#brand{{text-align:left;border:none;padding:8px;background:{bg}}}
        QPushButton#brand{{font:bold 19px Arial}} QPushButton#nav:hover{{background:{hover}}}
        QPushButton#media:checked,QPushButton#nav:checked,QPushButton#primary,QProgressBar::chunk{{background:{a.name()};color:{ink};font-weight:bold}}
        QPushButton#primary:hover{{background:{a.lighter(112).name()}}}
        QPushButton#update{{border:1px solid {a.name()};color:{a.name()};font-weight:bold;padding:5px 12px}}
        QPushButton#update:hover{{background:{hover}}}
        QPushButton:disabled{{color:{sub};background:{edge}}}
        QLineEdit:focus,QPlainTextEdit:focus{{border:1px solid {a.name()}}}
        QProgressBar{{background:{edge};border:none;border-radius:3px;max-height:5px}}
        QListWidget#transferList{{border:1px solid {edge};border-radius:8px;background:{bg};padding:4px;outline:none}}
        QListWidget#transferList::item{{border-bottom:1px solid {edge};border-radius:5px;padding:3px}}
        QListWidget#transferList::item:hover{{background:{hover}}}
        QListWidget#transferList::item:selected{{background:{hover};border:1px solid {a.name()}}}
        QLabel#transferName{{font:bold 14px Arial;color:{fg};background:transparent}}
        QLabel#transferState{{font:bold 12px Arial;background:transparent}}
        QFrame#feedCard{{background:transparent;border:none}}
        QLabel#feedTitle{{font:bold 14px Arial;color:{fg}}}
        QLabel#feedAvatar{{background:{hover};border-radius:17px;font:bold 15px Arial}}
        QPushButton#feedChip{{background:{hover};border:none;border-radius:8px;padding:7px 13px;font:bold 13px Arial}}
        QPushButton#feedChip:checked{{background:{fg};color:{base}}}
        QPushButton#feedAction{{background:transparent;border:none;border-radius:15px;padding:5px}}
        QPushButton#feedAction:hover{{background:{hover}}}
        QFrame#side{{border:none;border-radius:0;background:{base}}}
        QPushButton#nav,QPushButton#brand{{background:{base}}}
        QPushButton#nav:checked{{background:{hover};color:{fg}}}
        QLabel#feedThumb{{background:{bg};color:{sub};border:none;border-radius:8px;font:24px Arial}}
        QLabel#fileThumb{{background:{base};color:{sub};border:1px solid {edge};border-radius:6px;font:24px Arial}}
        QMenu{{background:{bg};border:1px solid {edge};padding:5px}}
        QMenu::item{{padding:6px 24px 6px 10px;border-radius:4px}}
        QMenu::item:selected{{background:{hover}}}
        QScrollBar:vertical{{background:transparent;width:10px;margin:3px 0}}
        QScrollBar::handle:vertical{{background:{edge};border-radius:4px;min-height:35px}}
        QScrollBar::handle:vertical:hover{{background:{a.name()}}}
        QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{{height:0;border:none}}
        QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical{{background:transparent}}
        QToolTip{{background:{bg};color:{fg}}}
        """)

    @staticmethod
    def file_kind(j):
        suffix = ext(j.get("name", ""))
        return "Videos" if suffix in VIDEO else "Music" if suffix in AUDIO else "Other files"

    def local_details(self, j, thumb, fallback):
        path = Path(j.get("path", ""))
        try:
            st = path.stat()
            if not path.is_file():
                return "File moved or missing"
        except OSError:
            return "File moved or missing"
        key = (str(path), st.st_mtime_ns, st.st_size, bool(self.c.get("blur", True)))
        text = f"{size(st.st_size)} · {path.suffix.lstrip('.').upper()} · {time.strftime('%d %b %Y', time.localtime(st.st_mtime))}"
        if key in self.local_media:
            details, data = self.local_media[key]
            if data and self.c.get("previews", True):
                pix = QPixmap()
                if pix.loadFromData(data):
                    thumb.setPixmap(pix.scaled(110, 70, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            elif thumb.pixmap() and not thumb.pixmap().isNull():
                thumb.setText("▷")
            return text + details
        if self.file_kind(j) not in ("Videos", "Music") or not self.c.get("previews", True):
            return text
        if key in self.media_pending or len(self.media_pending) >= 2:
            return text
        if not thumb.isVisible() or not self.list.viewport().rect().intersects(QRect(thumb.mapTo(self.list.viewport(), QPoint(0, 0)), thumb.size())):
            return text
        self.media_pending.add(key)
        video = self.file_kind(j) == "Videos"
        def task():
            opts = dict(stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=12, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            details = ""
            probe = diag.tool("ffprobe")
            if probe:
                result = subprocess.run([probe, "-v", "error", "-protocol_whitelist", "file", "-show_format", "-show_streams", "-of", "json", str(path.resolve())], **opts)
                if result.returncode == 0:
                    info = json.loads(result.stdout)
                    seconds = max(0, int(float(info.get("format", {}).get("duration") or 0)))
                    if seconds:
                        details += f" · {seconds//60}:{seconds%60:02d}"
                    stream = next((x for x in info.get("streams", []) if x.get("codec_type") == "video" and not x.get("disposition", {}).get("attached_pic")), {})
                    if stream.get("width") and stream.get("height"):
                        details += f" · {stream['width']}×{stream['height']}"
            data = None
            ffmpeg = diag.tool("ffmpeg")
            if video and ffmpeg:
                result = subprocess.run([ffmpeg, "-nostdin", "-v", "error", "-protocol_whitelist", "file,pipe", "-i", str(path.resolve()), "-frames:v", "1", "-vf", "scale=112:72:force_original_aspect_ratio=decrease", "-f", "image2pipe", "-vcodec", "png", "pipe:1"], **opts)
                if result.returncode == 0 and result.stdout:
                    data = result.stdout
                    if key[3]:
                        from PIL import Image, ImageFilter
                        im = Image.open(io.BytesIO(data)).filter(ImageFilter.GaussianBlur(7))
                        buf = io.BytesIO(); im.save(buf, format="PNG"); data = buf.getvalue()
            return details, data
        def done(value):
            self.media_pending.discard(key)
            if len(self.local_media) >= 256:
                self.local_media.pop(next(iter(self.local_media)))
            self.local_media[key] = value
        self.async_call(task, done, lambda _: done(("", None)))
        return text

    def refresh(self):
        while not self.results.empty():
            fn, value = self.results.get()
            fn(value)
        ni = QNetworkInformation.instance()
        reach = ni.reachability().name if ni else "Unknown"
        self.net.setText(
            {
                "Online": "●  Online",
                "Disconnected": "○  Offline",
                "Unknown": "○  Network unknown",
            }.get(reach, reach)
        )
        if reach != "Disconnected":
            self.m.tick()
        if self.page > 4:
            return
        with self.m.lock:
            jobs = [j.copy() for j in self.m.jobs.values()]
        active = [j for j in jobs if j["state"] == "Active"]
        self.stats.setText(
            "Transfers   ·   "
            + str(len(active))
            + " active   ·   "
            + str(sum(j["state"] == "Queued" for j in jobs))
            + " queued   ·   "
            + size(sum(j["rate"] for j in active))
            + "/s"
        )
        if self.page == 0:
            if reach != "Disconnected" and time.monotonic() >= self.feed_due:
                self.refresh_feed()
            return
        states = [
            None,
            ["Active"],
            ["Queued", "Paused", "Failed"],
            ["Completed"],
            None,
        ][self.page]
        jobs = [j for j in reversed(jobs) if not states or j["state"] in states]
        query = self.transfer_search.text().strip().casefold()
        selected_state = self.transfer_state.currentText()
        if self.page in (0, 4) and selected_state != "All statuses":
            jobs = [j for j in jobs if j["state"] == selected_state]
        if self.page in (3, 4) and self.media_kind.currentText() != "All files":
            kind = self.media_kind.currentText()
            jobs = [j for j in jobs if self.file_kind(j) == kind]
        if query:
            jobs = [j for j in jobs if query in " ".join(str(j.get(k, "")) for k in ("name", "state", "phase", "error")).casefold()]
        if self.page == 0:
            jobs = sorted(jobs, key=lambda j: j["state"] != "Active")
        ids = [j["id"] for j in jobs]
        self.transfer_count.setText(f"{len(ids)} items")
        self.list.setVisible(0 < self.page < 5)
        if self.current != ids:
            selected = self.list.currentItem()
            selected_id = selected.data(Qt.UserRole) if selected else None
            scroll_position = self.list.verticalScrollBar().value()
            self.current = ids
            self.list.clear()
            self.cards = {}
            if not jobs:
                item = QListWidgetItem(
                    "   Drop a link here or paste one above to start."
                    if self.page == 0
                    else "   No matching transfers."
                )
                item.setFlags(Qt.NoItemFlags)
                item.setSizeHint(QSize(100, 65))
                self.list.addItem(item)
            for j in jobs:
                item = QListWidgetItem()
                item.setData(Qt.UserRole, j["id"])
                item.setSizeHint(QSize(100, 88))
                self.list.addItem(item)
                w = QWidget()
                w.setStyleSheet("background:transparent")
                w.setAttribute(Qt.WA_TransparentForMouseEvents, False)
                outer = QHBoxLayout(w)
                outer.setContentsMargins(8, 6, 8, 6)
                outer.setSpacing(12)
                thumb = label("♫" if self.file_kind(j) == "Music" else "▷" if self.file_kind(j) == "Videos" else "□", "fileThumb")
                thumb.setAlignment(Qt.AlignCenter)
                thumb.setFixedSize(112, 64)
                outer.addWidget(thumb)
                v = QVBoxLayout()
                outer.addLayout(v, 1)
                v.setContentsMargins(0, 0, 0, 0)
                v.setSpacing(4)
                name = label(j["name"], "transferName")
                name.setMinimumWidth(0)
                name.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
                name.setMaximumHeight(38)
                name.setToolTip(j["name"])
                state = label("", "transferState")
                state.setWordWrap(False)
                state.setAlignment(Qt.AlignRight | Qt.AlignTop)
                header = QHBoxLayout()
                header.setSpacing(10)
                header.addWidget(name, 1)
                header.addWidget(state)
                v.addLayout(header)
                info = label("", "sub")
                info.setMinimumWidth(0)
                info.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
                info.setMaximumHeight(38)
                v.addWidget(info)
                pr = QProgressBar()
                pr.setTextVisible(False)
                pr.setFixedHeight(5)
                v.addWidget(pr)
                v.addStretch()
                menu_button = button("⋮", lambda item=item: self.row_menu(item))
                menu_button.setFixedSize(28, 30)
                menu_button.setToolTip("File actions")
                outer.addWidget(menu_button, 0, Qt.AlignTop)
                w.mousePressEvent = lambda event, item=item: self.list.setCurrentItem(item)
                w.mouseDoubleClickEvent = lambda event, item=item: (self.list.setCurrentItem(item), self.open_selected())
                for child in (thumb, name, state, info, pr):
                    child.setAttribute(Qt.WA_TransparentForMouseEvents)
                self.cards[j["id"]] = (state, info, pr, thumb)
                self.list.setItemWidget(item, w)
            if jobs:
                self.list.setCurrentRow(ids.index(selected_id) if selected_id in ids else 0)
                self.list.verticalScrollBar().setValue(scroll_position)
        for j in jobs:
            s, i, p, thumb = self.cards[j["id"]]
            total = j.get("size")
            rate = j.get("rate", 0)
            n = j["done"]
            live = j["state"] == "Active"
            s.setText(j["phase"] if live else j["state"])
            dark = self.c.get("theme") in ("Dark", "Midnight", "AMOLED") or (self.c.get("theme", "System") == "System" and QApplication.styleHints().colorScheme() == Qt.Dark)
            colors = {"Active": self.c.get("accent", "#38BDF8"), "Completed": "#4ADE80" if dark else "#166534", "Failed": "#FCA5A5" if dark else "#B91C1C", "Paused": "#FCD34D" if dark else "#92400E", "Queued": "#CBD5E1" if dark else "#475569", "Cancelled": "#CBD5E1" if dark else "#475569"}
            color = QColor(colors.get(j["state"], colors["Queued"])).name()
            style = f"color:{color};font-weight:bold;background:transparent"
            if s.styleSheet() != style:
                s.setStyleSheet(style)
            progress_style = f"QProgressBar::chunk {{background:{color};border-radius:2px}}"
            if p.styleSheet() != progress_style:
                p.setStyleSheet(progress_style)
            text = size(n) + " of " + size(total)
            if j["state"] == "Completed":
                text = self.local_details(j, thumb, text)
            if live and rate:
                text += (
                    "   ·   "
                    + size(rate)
                    + "/s"
                    + (
                        f"   ·   {max(0, int((total - n) / rate))} s left"
                        if total
                        else ""
                    )
                )
            if j["state"] == "Queued" and j["when"] > time.time():
                text += "   ·   Starts " + time.strftime(
                    "%d %b %H:%M:%S", time.localtime(j["when"])
                )
            if j.get("error"):
                text += "   ·   " + j["error"].splitlines()[0]
            i.setText(text)
            i.setToolTip(text)
            p.setVisible(j["state"] != "Completed" and (live or n > 0))
            p.setRange(0, 0 if live and not total else 100)
            p.setValue(min(100, int(100 * n / total)) if total else 0)
        self.controls()

    def job(self):
        item = self.list.currentItem()
        return self.m.jobs.get(item.data(Qt.UserRole)) if item else None

    def controls(self, *args):
        j = self.job()
        state = j["state"] if j else ""
        options = {
            "Active": ["Pause", "Cancel"],
            "Queued": ["Pause", "Cancel"],
            "Paused": ["Resume", "Cancel"],
            "Failed": ["Resume", "Cancel"],
            "Completed": ["Open", "Folder", "Copy path", "Rename", "Delete", "Forget"],
            "Cancelled": ["Forget"],
        }.get(state, [])
        if state == "Active" and j.get("live"):
            options = ["Finish", "Cancel"]
        for name, b in self.ops.items():
            b.setVisible(name in options or (name == "Info" and bool(j)))
        self.more.setEnabled(bool(j))

    def act(self, a):
        j = self.job()
        if not j:
            return
        try:
            if a == "Finish":
                j["finish"] = True
                self.say("Finishing the current live segment…")
                return
            if a == "Info":
                self.say(
                    j["name"]
                    + "\n"
                    + j.get("error", "")
                    + "\n"
                    + j.get("path", j["folder"])
                    + "\nSHA-256  "
                    + j.get("sha", "Pending")
                )
                self.details()
                return
            if a in ("Pause", "Resume", "Cancel", "Forget"):
                self.m.action(
                    j,
                    dict(
                        Pause="Paused",
                        Resume="Queued",
                        Cancel="Cancelled",
                        Forget="Forget",
                    )[a],
                )
                self.refresh()
                return
            f = Path(j["path"])
            if not f.is_file():
                return self.say("This file has moved or was deleted.")
            if a == "Copy path":
                QApplication.clipboard().setText(str(f))
            if a == "Folder":
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(f.parent)))
            if a == "Open":
                if (
                    ext(f.name)
                    not in "pdf mp3 wav mp4 mkv webm jpg jpeg png gif txt flac ogg".split()
                ):
                    return self.say(
                        "Open the containing folder to review this file type first."
                    )
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(f)))
            if a == "Rename":
                name, ok = QInputDialog.getText(
                    self, "Rename", "New name without extension", text=f.stem
                )
                if ok and name:
                    dst = f.with_name(clean(name) + f.suffix)
                    if dst.exists():
                        return self.say("That filename already exists.")
                    os.link(f, dst)
                    f.unlink()
                    j.update(path=str(dst), name=dst.name)
                    self.m.save(j["id"], j)
                    self.current = None
            if (
                a == "Delete"
                and QMessageBox.question(
                    self,
                    "Delete file",
                    "Permanently delete this file?",
                    QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.No,
                )
                == QMessageBox.Yes
            ):
                f.unlink()
                self.m.action(j, "Forget")
        except Exception as e:
            self.say("Could not complete file operation.\n" + str(e))

    def closeEvent(self, e):
        if self.tray and self.c.get("background"):
            e.ignore()
            self.hide()
        else:
            e.accept()

    def shutdown(self):
        self.timer.stop()
        self.debounce.stop()
        self.m.close()
        self.pool.shutdown(wait=True, cancel_futures=True)
