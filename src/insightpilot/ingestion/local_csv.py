"""Read one explicitly approved CSV at a time. Never create a table or a file."""

import csv
import hashlib
import io
import os
import stat
from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

from ._common import IngestionError, headers
from ._loader import _local_path

MAX_BYTES = 128 * 1024**2
MAX_ROWS = 1_250_000
MAX_COLUMNS = 64
MAX_CELLS = 25_000_000
MAX_RECORD = 65_536
MAX_FIELD = 16_384
MAX_HEADER = 256
MAX_ENTRIES = 2_000
MAX_FILES = 250
PREVIEW_ROWS = 10
PREVIEW_COLUMNS = 12
PREVIEW_CHARS = 120


def _changed():
    return IngestionError(
        "stale", "The file or folder changed. Reload a stable export."
    )


def _unavailable():
    return IngestionError(
        "path", "Choose a readable local folder or a direct CSV file."
    )


def _plain(info: os.stat_result) -> bool:
    return not getattr(info, "st_file_attributes", 0) & (
        stat.FILE_ATTRIBUTE_REPARSE_POINT | stat.FILE_ATTRIBUTE_OFFLINE
    )


def _directory(path: Path) -> tuple[int, int]:
    if ".." in path.parts or path != _local_path(path):
        raise _unavailable()
    for part in (*reversed(path.parents), path):
        info = part.lstat()
        if not _plain(info) or not stat.S_ISDIR(info.st_mode):
            raise _unavailable()
    return info.st_dev, info.st_ino


def _basename(name: str) -> bool:
    return (
        type(name) is str
        and len(name) <= 255
        and not name.startswith(".")
        and not any(c in name for c in ("/", "\\", ":"))
        and name.isprintable()
        and Path(name).suffix.casefold() == ".csv"
        and (os.name != "nt" or not os.path.isreserved(name))
    )


def _stamp(info: os.stat_result) -> tuple[int, ...]:
    if not stat.S_ISREG(info.st_mode) or not _plain(info) or info.st_nlink != 1:
        raise _unavailable()
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


@dataclass(frozen=True, repr=False)
class Folder:
    """Bind the launch-time directory identity, including across UI reruns."""

    path: Path
    identity: tuple[int, int]

    @classmethod
    def approve(cls, directory: str | Path) -> "Folder":
        try:
            if ".." in Path(directory).parts:
                raise _unavailable()
            path = _local_path(directory)
            return cls(path, _directory(path))
        except (OSError, TypeError, ValueError):
            raise _unavailable() from None

    def check(self):
        if _directory(self.path) != self.identity:
            raise _changed()

    def choices(self) -> dict[str, "LocalFile"]:
        """Server-built allowlist. Skip unreadable entries and reject huge listings."""
        entries = {}
        try:
            self.check()
            with os.scandir(self.path) as listing:
                for n, item in enumerate(listing, 1):
                    if n > MAX_ENTRIES:
                        raise IngestionError(
                            "limit", "Use a smaller dedicated CSV folder."
                        )
                    if not _basename(item.name):
                        continue
                    try:
                        stamp = _stamp((self.path / item.name).lstat())
                    except (OSError, IngestionError):
                        continue
                    if len(entries) >= MAX_FILES:
                        raise IngestionError(
                            "limit", "Use a folder with at most 250 CSV files."
                        )
                    entries[item.name] = LocalFile(self, item.name, stamp)
            self.check()
        except OSError:
            raise _unavailable() from None
        return dict(sorted(entries.items(), key=lambda pair: pair[0].casefold()))


@dataclass(frozen=True, repr=False)
class LocalFile:
    folder: Folder
    name: str
    stamp: tuple[int, ...]

    @property
    def size(self) -> int:
        return self.stamp[2]

    def _check(self, fd: int | None = None):
        self.folder.check()
        if not _basename(self.name):
            raise _unavailable()
        path = self.folder.path / self.name
        if _stamp(path.lstat()) != self.stamp or path.resolve(
            strict=True
        ).parent != self.folder.path.resolve(strict=True):
            raise _changed()
        # Windows may report different ctime values for lstat and fstat.
        # Compare ctime path-to-path only. Require device, ID, size and mtime on both.
        if fd is not None and _stamp(os.fstat(fd))[:4] != self.stamp[:4]:
            raise _changed()

    @contextmanager
    def open(self):
        """Verify the actual opened handle before any bytes reach the parser."""
        try:
            self._check()
            size = self.size
            if not size:
                raise IngestionError(
                    "empty", "Provide a nonempty CSV with column headers."
                )
            if size > MAX_BYTES:
                raise IngestionError("limit", "Choose a CSV up to 128 MiB.")
            flags = os.O_RDONLY | getattr(os, "O_BINARY", 0)
            if os.name == "posix":
                directory = os.open(
                    self.folder.path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
                )
                try:
                    info = os.fstat(directory)
                    if (info.st_dev, info.st_ino) != self.folder.identity:
                        raise _changed()
                    fd = os.open(
                        self.name,
                        flags | os.O_NOFOLLOW | os.O_NONBLOCK,
                        dir_fd=directory,
                    )
                finally:
                    os.close(directory)
            else:
                fd = os.open(self.folder.path / self.name, flags)
            with os.fdopen(fd, "rb") as stream:
                self._check(stream.fileno())
                yield stream
                self._check(stream.fileno())
        except OSError:
            raise _unavailable() from None
        except MemoryError:
            raise IngestionError(
                "limit", "Insufficient memory. Try a smaller CSV."
            ) from None


class _BoundedReader(io.RawIOBase):
    """Hash exactly the bytes parsed. Fail if the input grows during a scan."""

    def __init__(self, stream, size):
        self.stream = stream
        self.remaining = size
        self.digest = hashlib.sha256()

    def readable(self):
        return True

    def readinto(self, buffer):
        count = self.stream.readinto(buffer)
        self.remaining -= count
        if self.remaining < 0 or (not count and self.remaining):
            raise _changed()
        self.digest.update(memoryview(buffer)[:count])
        return count


class _Lines:
    """Limit each logical record, including all of its quoted physical lines."""

    def __init__(self, text):
        self.text = text
        self.remaining = MAX_RECORD
        self.quoted = False

    def __iter__(self):
        return self

    def __next__(self):
        line = self.text.readline(self.remaining + 1)
        if not line:
            raise StopIteration
        self.remaining -= len(line)
        if self.remaining < 0:
            raise IngestionError("limit", "Shorten CSV records to 65,536 characters.")
        if "\x00" in line:
            raise IngestionError("malformed", "Remove NUL characters from the CSV.")
        # csv.reader(strict=True) still accepts a bare quote in an unquoted field.
        if '"' in line:
            i = 0
            while (i := line.find('"', i)) >= 0:
                if self.quoted and line.startswith('""', i):
                    i += 2
                    continue
                if not self.quoted and i and line[i - 1] != ",":
                    raise csv.Error("bare quote")
                self.quoted = not self.quoted
                i += 1
        return line


@dataclass(frozen=True, slots=True)
class Profile:
    source: LocalFile = field(repr=False)
    digest: bytes = field(repr=False)
    columns: tuple[str, ...] = field(repr=False)
    rows: int
    empty: tuple[int, ...]
    preview: tuple[tuple[str, ...], ...] = field(repr=False)

    @property
    def empty_pct(self) -> tuple[float | None, ...]:
        return tuple(
            100 * count / self.rows if self.rows else None for count in self.empty
        )

    def verify(self):
        """Detect in-place edits even with restored size and timestamps."""
        with self.source.open() as stream:
            digest = hashlib.sha256()
            remaining = self.source.size
            while block := stream.read(128 * 1024):
                remaining -= len(block)
                if remaining < 0:
                    raise _changed()
                digest.update(block)
            if remaining or digest.digest() != self.digest:
                raise _changed()

    def visit(self, consume: Callable[[list[str]], None]):
        """Reduce rows locally. Publish results only after a successful return."""
        _scan(self.source, consume, self)


def inspect_csv(source: LocalFile) -> Profile:
    return _scan(source, None, None)


def _scan(source: LocalFile, consume, previous: Profile | None) -> Profile:
    with source.open() as stream:
        raw = _BoundedReader(stream, source.size)
        try:
            with io.TextIOWrapper(
                io.BufferedReader(raw), encoding="utf-8-sig", newline=""
            ) as text:
                lines = _Lines(text)
                reader = csv.reader(lines, strict=True)
                header = next(reader, [])
                if len(header) > MAX_COLUMNS or any(
                    len(h) > MAX_HEADER for h in header
                ):
                    raise IngestionError(
                        "limit", "Use up to 64 columns with names up to 256 characters."
                    )
                names = tuple(headers(header))
                if previous and names != previous.columns:
                    raise _changed()
                width = len(names)
                empty = [0] * width
                preview = []
                rows = 0
                limit = min(MAX_ROWS, MAX_CELLS // width)
                lines.remaining = MAX_RECORD
                for rows, row in enumerate(reader, 1):
                    lines.remaining = MAX_RECORD
                    if rows > limit:
                        raise IngestionError(
                            "limit", "Split the CSV to fit the row and cell limits."
                        )
                    if not row:
                        row = [""] * width
                    if len(row) != width:
                        raise IngestionError(
                            "width", f"Check field count near line {reader.line_num}."
                        )
                    if max(map(len, row)) > MAX_FIELD:
                        raise IngestionError(
                            "limit", "Shorten fields to 16,384 characters."
                        )
                    if consume is not None:
                        consume(row)
                    else:
                        if "" in row:
                            for i, value in enumerate(row):
                                if not value:
                                    empty[i] += 1
                        if rows <= PREVIEW_ROWS:
                            preview.append(
                                tuple(
                                    v
                                    if len(v) <= PREVIEW_CHARS
                                    else v[: PREVIEW_CHARS - 1] + "…"
                                    for v in row[:PREVIEW_COLUMNS]
                                )
                            )
        except UnicodeDecodeError:
            raise IngestionError(
                "encoding", "Re-export as UTF-8 with or without BOM."
            ) from None
        except csv.Error:
            raise IngestionError(
                "malformed", "Check CSV quoting and field lengths."
            ) from None
        if previous:
            if raw.digest.digest() != previous.digest or rows != previous.rows:
                raise _changed()
            return previous
        return Profile(
            source, raw.digest.digest(), names, rows, tuple(empty), tuple(preview)
        )
