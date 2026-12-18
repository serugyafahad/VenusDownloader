"""Per-user state. Never start a previous application's outstanding transfers."""

import sqlite3, json, os, shutil, time, re
from pathlib import Path
from contextlib import closing


def defaults():
    return dict(
        folder=str(Path.home() / "Downloads" / "Venus"),
        protect=True,
        organize=True,
        slots=2,
        limit=4,
        speed=0,
        theme="Midnight",
        accent="#38BDF8",
        welcome=True,
        previews=True,
        blur=True,
    )


def settings(raw):
    c = defaults()
    for k, v in raw.items():
        if k in ("slots", "limit", "speed"):
            if (
                type(v) == int
                and 0 <= v <= {"slots": 5, "limit": 256, "speed": 1000000}[k]
                and (k == "speed" or v)
            ):
                c[k] = v
        elif (
            k in ("trusted", "blocked", "folder", "scanner", "theme", "accent")
            and isinstance(v, str)
            and "\0" not in v
            and (k != "folder" or Path(v).is_absolute())
        ):
            c[k] = v
        elif k in (
            "light",
            "welcome",
            "collapsed",
            "background",
            "clipboard",
            "protect",
            "previews",
            "organize",
            "blur",
        ) and isinstance(v, bool):
            c[k] = v
    return c


def migrate(root):
    dst = root / "state.db"
    src = root.parent / "ClearFetch" / "state.db"
    if dst.exists() or not src.is_file():
        return
    tmp = root / "migration.tmp"
    tmp.unlink(missing_ok=True)
    try:
        with (
            closing(
                sqlite3.connect(
                    src.resolve().as_uri() + "?mode=ro", uri=True, timeout=1
                )
            ) as old,
            closing(sqlite3.connect(tmp)) as new,
        ):
            new.execute("CREATE TABLE store(id text primary key,data text)")
            for key, data in old.execute("select id,data from store"):
                try:
                    j = json.loads(data)
                    if key == "settings":
                        j = settings(j)
                        j.pop("scanner", None)
                        j.update(
                            clipboard=False,
                            background=False,
                            welcome=True,
                            protect=True,
                            theme="Midnight",
                            accent="#38BDF8",
                        )
                        if Path(j["folder"]).name == "ClearFetch":
                            j["folder"] = defaults()["folder"]
                    elif j.get("state") in ("Completed", "Cancelled"):
                        for k in (
                            "url",
                            "headers",
                            "tracks",
                            "second",
                            "source",
                            "thumb",
                        ):
                            j.pop(k, None)
                    else:
                        continue
                    new.execute("insert into store values(?,?)", (key, json.dumps(j)))
                except (TypeError, ValueError, AttributeError):
                    continue
            new.commit()
        tmp.replace(dst)
    except (OSError, sqlite3.Error):
        (root / "recovery.log").write_text(
            "Previous database unreadable. Original left untouched."
        )


def open_store(root):
    root.mkdir(parents=True, exist_ok=True)
    path = root / "state.db"
    try:
        db = sqlite3.connect(path, check_same_thread=False)
        if db.execute("PRAGMA quick_check").fetchone() != ("ok",):
            raise sqlite3.DatabaseError("integrity check failed")
        db.execute("create table if not exists store(id text primary key,data text)")
        rows = db.execute("select id,data from store order by rowid").fetchall()
    except sqlite3.DatabaseError as e:
        if isinstance(e, sqlite3.OperationalError) and "no such column" not in str(e):
            raise
        db.close()
        path.rename(root / ("recovered-" + str(time.time_ns()) + ".db"))
        (root / "recovery.log").write_text(
            "Damaged database preserved. Using fresh settings."
        )
        return open_store(root)
    db.execute("pragma secure_delete=ON")
    jobs = {}
    cfg = defaults()
    for k, d in rows:
        try:
            j = json.loads(d)
            if k == "settings":
                cfg = settings(j)
                continue
            if (
                not re.fullmatch("[a-f0-9]{32}", k)
                or j.get("id") != k
                or not all(
                    n in j
                    for n in ("state", "name", "folder", "signature", "done", "when")
                )
            ):
                raise ValueError()
            if j["state"] == "Completed" and "path" not in j:
                raise ValueError()
            if j["state"] not in (
                "Queued",
                "Paused",
                "Active",
                "Failed",
                "Cancelled",
                "Completed",
            ):
                raise ValueError()
            jobs[k] = j
        except (TypeError, AttributeError, ValueError):
            (root / "recovery.log").write_text(
                "Invalid records skipped and preserved in the original database."
            )
    return db, jobs, cfg
