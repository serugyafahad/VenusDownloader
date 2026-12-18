import sqlite3, threading, time, json, uuid, shutil, os
from concurrent.futures import ThreadPoolExecutor
from guard import *
from processing import digest, convert, run


from streams import Stop, download


def transfer(url, path, cfg, headers, report, stop):
    meta = path.with_suffix(".validator")
    if path.exists() and path.stat().st_size and not meta.exists():
        raise ValueError("Existing partial file has no verified resume validator; preserved without restarting.")
    offset = path.stat().st_size if path.exists() and meta.exists() else 0
    h = dict(headers or {})
    if offset:
        h.update({"Range": f"bytes={offset}-", "If-Range": meta.read_text()})
    with fetch(url, cfg, h) as r:
        check(r)
        if r.headers.get_content_type() in (
            "text/html",
            "application/xhtml+xml",
            "application/json",
        ):
            raise ValueError(
                "The link returned a page instead of a file. Analyze it again."
            )
        total = (
            int(r.getheader("Content-Length"))
            if r.getheader("Content-Length")
            else None
        )
        etag = r.getheader("ETag", "")
        validator = (
            etag
            if etag and not etag.startswith("W/")
            else r.getheader("Last-Modified", "")
        )
        if r.status == 206:
            match = re.fullmatch(
                r"bytes (\d+)-(\d+)/(\d+)", r.getheader("Content-Range", "")
            )
            if (
                not match
                or not offset
                or int(match[1]) != offset
                or int(match[2]) != int(match[3]) - 1
                or int(match[2]) < offset
                or (total is not None and total != int(match[2]) - offset + 1)
                or validator != h["If-Range"]
            ):
                meta.unlink(missing_ok=True)
                raise OSError("The source changed. Partial data preserved; continuation stopped.")
            total = int(match[3])
        else:
            if offset:
                raise ValueError("Server refused safe continuation; partial file preserved.")
            offset = 0
            meta.unlink(missing_ok=True)
            path.unlink(missing_ok=True)
            if validator:
                meta.write_text(validator)
        cap = min(
            cfg.get("limit", 4) * 1024**3,
            offset + shutil.disk_usage(path.parent).free - 32 * 1024**2,
        )
        if total is not None and total > cap:
            raise ValueError("Insufficient storage or configured size limit exceeded.")
        start = time.monotonic()
        done = offset
        speed = cfg.get("speed", 0) * 1024
        with path.open("ab" if offset else "xb") as out:
            while True:
                if stop.is_set():
                    raise Stop()
                chunk = r.read(min(speed or 65536, 65536))
                if not chunk:
                    break
                done += len(chunk)
                if done > cap:
                    raise ValueError("Storage or file limit exceeded.")
                out.write(chunk)
                if speed and stop.wait(
                    max(0, (done - offset) / speed - (time.monotonic() - start))
                ):
                    raise Stop()
                report(
                    done, total, (done - offset) / max(0.01, time.monotonic() - start)
                )
        if not done or (total is not None and done != total):
            raise OSError("Incomplete transfer. Check your connection.")
        meta.unlink(missing_ok=True)


def publish(path, folder, name):
    for i in range(10000):
        dst = folder / (
            name if not i else f"{Path(name).stem} ({i}){Path(name).suffix}"
        )
        try:
            if os.name == "nt":
                path.rename(dst)
            else:
                os.link(path, dst)
                path.unlink()
            return dst
        except FileExistsError:
            continue
    raise ValueError("Choose a folder with fewer duplicate filenames.")


class Manager:
    def __init__(self, root):
        from storage import open_store

        self.db, self.jobs, self.cfg = open_store(root)
        self.lock = threading.RLock()
        self.pool = ThreadPoolExecutor(5)
        self.running = {}
        self.closing = False
        for j in self.jobs.values():
            if j["state"] == "Active":
                j.update(state="Queued", rate=0, phase="Recovered", when=0)
                j.pop("requested", None)
                j.pop("finish", None)
                self.save(j["id"], j)

    def save(self, key, j):
        with self.lock, self.db:
            self.db.execute(
                "insert or replace into store values(?,?)", (key, json.dumps(j))
            )

    def enqueue(self, row, delay=0):
        with self.lock:
            if self.closing:
                raise ValueError("Venus is closing. No new download was queued.")
            key = uuid.uuid4().hex
            signature = (
                __import__("hashlib")
                .sha256(
                    (
                        (row.get("source") or row["url"])
                        + str([t["fid"] for t in row.get("tracks", [])])
                        + "|"
                        + row["name"]
                        + str(row.get("second", ""))
                        + row.get("convert", "")
                    ).encode()
                )
                .hexdigest()
            )
            if any(
                x["signature"] == signature
                and x["state"] != "Cancelled"
                and (x["state"] != "Completed" or Path(x["path"]).exists())
                for x in self.jobs.values()
            ):
                raise ValueError(
                    "Already in your queue or completed files. Remove its history entry to download again."
                )
            name = clean(row["name"])
            folder = Path(self.cfg["folder"]).resolve()
            if self.cfg.get("organize"):
                folder /= group(name)
            j = dict(
                row,
                id=key,
                signature=signature,
                folder=str(folder),
                state="Queued",
                when=time.time() + delay,
                done=0,
                error="",
                attempt=0,
            )
            j["name"] = name
            self.jobs[key] = j
            self.save(key, j)
            return j

    def tick(self):
        with self.lock:
            if self.closing:
                return
            for j in self.jobs.values():
                if len(self.running) >= (
                    1 if self.cfg.get("light") else self.cfg["slots"]
                ):
                    break
                if (
                    j["state"] == "Queued"
                    and j["when"] <= time.time()
                    and j["id"] not in self.running
                ):
                    event = self.running[j["id"]] = threading.Event()
                    j.update(state="Active", error="", rate=0, phase="Connecting")
                    self.save(j["id"], j)
                    self.pool.submit(self.work, j, event, self.cfg.copy())

    def action(self, j, state):
        with self.lock:
            key = j["id"]
            allowed = {
                "Paused": ("Active", "Queued"),
                "Queued": ("Active", "Failed", "Paused"),
                "Cancelled": ("Active", "Queued", "Paused", "Failed"),
                "Forget": ("Completed", "Cancelled"),
            }
            if j["state"] not in allowed.get(state, ()):
                return
            if key in self.running:
                j["requested"] = state
                self.running[key].set()
                return
            if state == "Forget":
                if j["state"] not in ("Cancelled", "Completed"):
                    return
                with self.db:
                    self.db.execute("delete from store where id=?", (key,))
                self.jobs.pop(key)
                return
            if j["state"] == "Completed":
                return
            j.update(state=state, when=0, attempt=0)
            if state == "Cancelled":
                self.cleanup(j)
            self.save(key, j)

    def cleanup(self, j):
        stage = Path(j["folder"]) / (".cf-" + j["id"])
        if (
            not stage.is_symlink()
            and stage.resolve().parent == Path(j["folder"]).resolve()
        ):
            shutil.rmtree(stage, ignore_errors=True)
        for k in (
            "url",
            "second",
            "headers",
            "second_headers",
            "thumb",
            "tracks",
            "source",
        ):
            j.pop(k, None)

    def work(self, j, stop, cfg):
        key = j["id"]
        state = "Failed"
        j.pop("finish", None)

        def report(n, total, rate):
            j.update(done=n, size=total, rate=rate)

        try:
            folder = Path(j["folder"])
            folder.mkdir(parents=True, exist_ok=True)
            if folder.is_symlink() or folder.resolve() != folder:
                raise ValueError("Choose a regular destination folder.")
            stage = folder / (".cf-" + key)
            stage.mkdir(mode=0o700, exist_ok=True)
            if stage.is_symlink() or stage.resolve() != stage:
                raise ValueError("Unsafe staging folder.")
            if any(p.is_symlink() for p in stage.rglob("*")):
                raise ValueError("Unsafe symbolic link in staging folder.")
            path = stage / "source.part"
            j["phase"] = "Downloading"
            if j.get("tracks"):
                path = download(j, stage, cfg, report, stop)
            else:
                transfer(j["url"], path, cfg, j.get("headers"), report, stop)
            if j.get("second"):
                j["phase"] = "Audio"
                other = stage / "audio.part"
                transfer(j["second"], other, cfg, j.get("second_headers"), report, stop)
                j["phase"] = "Merging"
                out = stage / "joined.mkv"
                out.unlink(missing_ok=True)
                convert(path, out, other, merge=True, stop=stop)
                path = out
            if j.get("convert") and not (j.get("tracks") and j["convert"] == j.get("container")):
                j["phase"] = "Converting"
                out = stage / ("output." + j["convert"])
                out.unlink(missing_ok=True)
                convert(path, out, rate=j.get("bitrate", 192), stop=stop)
                path = out
            if j.get("embed_cover"):
                j["phase"] = "Embedding artwork"
                from processing import embed_cover

                path = embed_cover(path, stage, j, cfg)
            j["phase"] = "Checking"
            j["rate"] = 0
            if cfg.get("scanner"):
                run([cfg["scanner"], str(path)])
            if not path.is_file() or path.stat().st_size == 0:
                raise ValueError("No output file was produced.")
            if group(j["name"]) in ("Videos", "Music"):
                from processing import probe

                probe(
                    path,
                    "audio" if group(j["name"]) == "Music" else "video",
                    len(j.get("tracks", [])) == 2 and group(j["name"]) == "Videos",
                )
            sha = digest(path)
            if j.get("expected") and j["expected"].lower() != sha:
                raise ValueError("Checksum mismatch. File was not released.")
            with self.lock:
                if stop.is_set():
                    raise Stop()
                dst = publish(path, folder, j["name"])
                j.update(
                    path=str(dst),
                    sha=sha,
                    done=dst.stat().st_size,
                    size=dst.stat().st_size,
                )
                state = "Completed"
        except Stop:
            pass
        except Exception as e:
            if isinstance(e, PermissionError):
                j["error"] = (
                    "Permission denied. Choose a writable folder or check the scanner."
                )
            elif isinstance(e, ssl.SSLError):
                j["error"] = (
                    "Certificate or TLS check failed. Check the address and your clock."
                )
            elif isinstance(e, (OSError, http.HTTPException)):
                j["error"] = (
                    "Network or storage problem. Check your connection and free space.\n"
                    + str(e)
                )
                j["attempt"] += 1
                if j["attempt"] <= 3 and not getattr(e, "errno", None) in (
                    13,
                    20,
                    28,
                    17,
                    22,
                ):
                    state = "Queued"
                    j["when"] = time.time() + min(120, 3 * 2 ** min(6, j["attempt"]))
            else:
                j["error"] = str(e) or type(e).__name__
        finally:
            with self.lock:
                requested = j.pop("requested", None)
                if state != "Completed" and requested:
                    state = requested
                j.update(state=state, rate=0)
                if j.get("error"):
                    from diagnostics import redact

                    j["error"] = redact(j.get("error", "Transfer failed."))
                if state in ("Completed", "Cancelled"):
                    self.cleanup(j)
                self.save(key, j)
                self.running.pop(key)

    def close(self):
        with self.lock:
            if self.closing:
                return
            self.closing = True
            for key in list(self.running):
                self.action(self.jobs[key], "Queued")
        self.pool.shutdown(wait=True)
        self.db.close()
