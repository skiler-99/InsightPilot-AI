"""Synthetic checks for the opt-in reader and bounded full-file calculations."""

import os
from dataclasses import replace
from decimal import Decimal, localcontext
from fractions import Fraction

import pytest

from insightpilot.analytics import local_csv as analysis
from insightpilot.analytics.local_csv import Operation, calculate, distinct_nonempty
from insightpilot.ingestion import IngestionError, load_table
from insightpilot.ingestion import local_csv as csv
from insightpilot.ingestion._common import MAX_CELLS, MAX_FILE, MAX_ROWS
from insightpilot.ingestion.local_csv import Folder, inspect_csv


def fixture(tmp_path, text):
    path = tmp_path / "marker.csv"
    path.write_bytes(text if isinstance(text, bytes) else text.encode())
    return Folder.approve(tmp_path).choices()[path.name]


def test_exact_strings_and_multiline(tmp_path):
    content = '\ufeff Code ,Note,Date\r\n00042,"ação, a ""quote""\r\nnext",2026-01-10 01:23:45\r\nNA,, \r\n\r\n0,"",NA'
    source = fixture(tmp_path, content)
    p = inspect_csv(source)
    assert p.columns == ("Code", "Note", "Date")
    assert p.rows == 4 and p.empty == (1, 3, 1) and p.empty_pct == (25, 75, 25)
    assert p.preview == (
        ("00042", 'ação, a "quote"\r\nnext', "2026-01-10 01:23:45"),
        ("NA", "", " "),
        ("", "", ""),
        ("0", "", "NA"),
    )
    rows = []
    p.visit(rows.append)
    assert rows == [list(row) for row in p.preview]
    assert distinct_nonempty(p, 0) == 3
    assert "marker" not in repr(p) and "00042" not in repr(p)
    assert (tmp_path / source.name).read_bytes() == content.encode()


def test_header_only(tmp_path):
    p = inspect_csv(fixture(tmp_path, "code,price\n"))
    assert p.rows == 0 and not p.preview and p.empty_pct == (None, None)
    assert calculate(p, Operation.COUNT)[0].value == 0
    assert calculate(p, Operation.COUNT, group=0) == ()
    assert calculate(p, Operation.SUM, measure=1)[0].value is None


@pytest.mark.parametrize(
    ("data", "code"),
    [
        (b"", "empty"),
        (b"\xef\xbb\xbf", "header"),
        (b" ,b\n", "header"),
        ("Café,Cafe\u0301\n", "header"),
        ("A, a\n", "header"),
        ("a,b\n1\n", "width"),
        ("a,b\n1,2,3", "width"),
        ("a\nok\nprivate-marker\x00", "malformed"),
        (b"a\nprivate-marker\xff", "encoding"),
        ('a\n"unfinished\ntext', "malformed"),
        ('a,b\n"bad"suffix,1', "malformed"),
        ('a,b\nbare"quote,1', "malformed"),
        ("x" * 257 + "\n", "limit"),
        ("a\n" + "y" * 16385, "limit"),
        ("a\n" + '"' + "a\n" * 33000 + '"', "limit"),
        (",".join(str(i) for i in range(65)), "limit"),
    ],
)
def test_rejected_records_and_cleanup(tmp_path, data, code, caplog):
    source = fixture(tmp_path, data)
    path = tmp_path / source.name
    before = path.read_bytes()
    with pytest.raises(IngestionError) as caught:
        inspect_csv(source)
    assert caught.value.code == code
    assert "marker" not in str(caught.value) + caplog.text
    assert path.read_bytes() == before
    path.rename(tmp_path / "retry.csv")
    assert len(list(tmp_path.iterdir())) == 1


@pytest.mark.parametrize(
    ("constant", "exact", "extra"),
    [
        ("MAX_RECORD", 6, "a,b\n12,34\n0,1,23\n"),
        ("MAX_FIELD", 2, "a,b\n12,34\n123,4\n"),
        ("MAX_ROWS", 1, "a,b\n12,34\n,\n"),
        ("MAX_CELLS", 2, "a,b\n12,34\n,\n"),
        ("MAX_BYTES", 10, "a,b\n12,34\n\n"),
        ("MAX_COLUMNS", 2, "a,b,c\n1,2,3\n"),
    ],
)
def test_at_limit_then_over(tmp_path, monkeypatch, constant, exact, extra):
    monkeypatch.setattr(csv, constant, exact)
    assert inspect_csv(fixture(tmp_path, "a,b\n12,34\n")).rows == 1
    with pytest.raises(IngestionError) as caught:
        inspect_csv(fixture(tmp_path, extra))
    assert caught.value.code == "limit"


def test_large_synthetic_tail(tmp_path):
    assert (MAX_FILE, MAX_ROWS, MAX_CELLS) == (8 * 1024**2, 50_000, 500_000)
    path = tmp_path / "scale.csv"
    with path.open("wb") as f:
        f.write(b"region,value,text\n")
        line = b"North,0.01," + b"x" * 160 + b"\n"
        for _ in range(55_000):
            f.write(line)
        f.write(b"North,123.45,\n")
    assert path.stat().st_size > MAX_FILE
    with pytest.raises(IngestionError) as caught:
        load_table(path)
    assert caught.value.code == "limit"
    p = inspect_csv(Folder.approve(tmp_path).choices()[path.name])
    assert p.rows == 55_001 and p.empty == (0, 0, 1)
    assert len(p.preview) == 10 and len(p.preview[0][2]) == 120
    (result,) = calculate(p, Operation.SUM, group=0, measure=1)
    assert result.value == Decimal("673.45") and result.valid == 55_001
    assert result.label == "North"


def test_exact_group_math_and_invalid_values(tmp_path):
    p = inspect_csv(
        fixture(
            tmp_path,
            "group,v\nNA,0\nNA,+0.1\nNA,0.2\nNA,\nNA,unreadable\n,0\nX,NaN\nX,Inf\nX,1e3\nX, \nX,-\nX,0.1234567890123\nN,-7\nN,8\nN,0\n",
        )
    )
    rows = calculate(p, Operation.COUNT, group=0)
    assert [(r.label, r.value) for r in rows] == [
        ("NA", 5),
        (None, 1),
        ("X", 6),
        ("N", 3),
    ]
    a, b, c, d = calculate(p, Operation.SUM, group=0, measure=1)
    assert (a.value, a.valid, a.empty, a.invalid) == (Decimal("0.3"), 3, 1, 1)
    assert b.value == 0 and c.value is None and c.invalid == 6 and d.value == 1
    assert [r.value for r in calculate(p, Operation.AVERAGE, group=0, measure=1)] == [
        Fraction(1, 10),
        0,
        None,
        Fraction(1, 3),
    ]
    assert calculate(p, Operation.SUM, measure=1)[0].value == Decimal("1.3")


def test_large_exact_precision(tmp_path):
    p = inspect_csv(
        fixture(
            tmp_path,
            "amount\n999999999999999999999999.999999999999\n0.000000000001\n-0.000000000002\n1000000000000000000000000\n",
        )
    )
    with localcontext() as ctx:
        ctx.prec = 6
        (r,) = calculate(p, Operation.SUM, measure=0)
    assert r.value == Decimal("999999999999999999999999.999999999998")
    assert r.invalid == 1


@pytest.mark.parametrize(
    "kwargs",
    [
        dict(operation="SUM"),
        dict(operation=Operation.COUNT, group=-1),
        dict(operation=Operation.COUNT, group=True),
        dict(operation=Operation.COUNT, group="SELECT"),
        dict(operation=Operation.SUM),
        dict(operation=Operation.AVERAGE, measure=2),
        dict(operation=Operation.COUNT, measure=0),
    ],
)
def test_closed_operations(tmp_path, kwargs):
    p = inspect_csv(fixture(tmp_path, "x,y\n1,2\n"))
    with pytest.raises(IngestionError):
        calculate(p, **kwargs)


def test_caps_reject_instead_of_partial_results(tmp_path, monkeypatch):
    data = "x\n" + "".join(f"{n}\n" for n in range(120))
    assert (
        len(calculate(inspect_csv(fixture(tmp_path, data)), Operation.COUNT, group=0))
        == 120
    )
    p = inspect_csv(fixture(tmp_path, data + "more\n"))
    with pytest.raises(IngestionError, match="120"):
        calculate(p, Operation.COUNT, group=0)
    assert calculate(p, Operation.COUNT)[0].value == 121
    monkeypatch.setattr(analysis, "MAX_DISTINCT", 120)
    with pytest.raises(IngestionError, match="budget"):
        distinct_nonempty(p, 0)
    with pytest.raises(IngestionError, match="256"):
        calculate(
            inspect_csv(fixture(tmp_path, "x\n" + "x" * 257)), Operation.COUNT, group=0
        )


def test_direct_regular_files_only(tmp_path):
    root = tmp_path / "chosen"
    root.mkdir()
    (root / "sub.csv").mkdir()
    (root / "sub.csv" / "nested.csv").write_text("x\n")
    (root / "other.txt").write_text("x\n")
    (root / ".private.csv").write_text("x\n")
    (tmp_path / "outside.csv").write_text("x\n")
    (root / "A.CSV").write_text("a\n1")
    (root / "hard.csv").hardlink_to(tmp_path / "outside.csv")
    if os.name == "posix":
        os.mkfifo(root / "blocked.csv")
        (root / "link.csv").symlink_to(tmp_path / "outside.csv")
        (tmp_path / "linkdir").symlink_to(root, target_is_directory=True)
        with pytest.raises(IngestionError):
            Folder.approve(tmp_path / "linkdir")
    folder = Folder.approve(root)
    assert list(folder.choices()) == ["A.CSV"]
    source = folder.choices()["A.CSV"]
    for name in (
        "../outside.csv",
        "..\\outside.csv",
        "/absolute.csv",
        "a.csv:stream",
        "//remote/f.csv",
        "https://x/y.csv",
        ".private.csv",
        str(tmp_path / "outside.csv"),
    ):
        with pytest.raises(IngestionError):
            inspect_csv(replace(source, name=name))
    for path in (
        "//remote/share",
        "https://example.org/files",
        root / "..",
        root / "A.CSV",
    ):
        with pytest.raises(IngestionError):
            Folder.approve(path)


def test_folder_and_file_replaced(tmp_path):
    root = tmp_path / "chosen"
    root.mkdir()
    source = fixture(root, "x\n1\n")
    p = inspect_csv(source)
    original = root / source.name
    alternate = root / "next.csv"
    alternate.write_text("x\n2\n")
    alternate.replace(original)
    with pytest.raises(IngestionError):
        p.verify()
    with pytest.raises(IngestionError):
        calculate(p, Operation.COUNT)
    root.rename(tmp_path / "moved")
    root.mkdir()
    with pytest.raises(IngestionError):
        source.folder.choices()


def test_digest_and_cleanup(tmp_path):
    p = inspect_csv(fixture(tmp_path, "x\n2\n"))
    path = tmp_path / p.source.name
    path.write_bytes(b"x\n3\n")
    # Simulate unchanged attributes on a coarse timestamp filesystem.
    stale = replace(p, source=Folder.approve(tmp_path).choices()[path.name])
    with pytest.raises(IngestionError, match="changed"):
        stale.verify()
    with pytest.raises(IngestionError, match="changed"):
        calculate(stale, Operation.SUM, measure=0)

    def exhausted(row):
        raise MemoryError

    with pytest.raises(IngestionError, match="memory"):
        stale.visit(exhausted)
    path.rename(tmp_path / "moved.csv")
