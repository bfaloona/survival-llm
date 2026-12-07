"""Checks Library.read, which gives the model an article's text from a passage onward within a size limit: whole
passages while they fit, the start of the next one in the room left, next_id at the passage that did not fit whole,
and the same ids through Combined for the person's own files. No Ollama and no real library: a tiny library is built
in a temporary folder.

Usage: .venv/bin/python tests/read_budget_test.py"""
import os
import sqlite3
import sys
import tempfile

TMP = tempfile.mkdtemp(prefix="read-budget-")
# library.search picks its folders at import; point them at the temporary folder, never the real profile
os.environ["SURVIVAL_LLM_APP_DIR"] = os.path.join(TMP, "app")
os.environ["SURVIVAL_LLM_LIBRARY"] = os.path.join(TMP, "library")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from library import search  # noqa: E402
from library.myfiles import ID_OFFSET, SCHEMA, Combined, MyFiles  # noqa: E402

FAILS = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  -> {detail}"))
    if not ok:
        FAILS.append(name)


# One article of three passages, then a second article, so a read can be seen to stop at the article's end.
FIRST = "## After a Flood\n\n" + "Throw out food that touched floodwater unless it is in a sealed metal can. " * 13
SECOND = "## Salvaging All-Metal Cans\n\n" + "".join(
    f"Step {i}: remove the label, wash the can, then sanitize it in a bleach solution.\n" for i in range(1, 15))
THIRD = "## Relabel\n\n" + "Mark each can with its contents and the expiry date in permanent ink. " * 10
OTHER = "## Another article\n\nThis text belongs to a different article and must never appear in a read of the first."
PASSAGES = [FIRST, SECOND, THIRD]


def build(db, data_for_file):
    """Write the two articles into db (library schema); data_for_file stores the text and returns its file id."""
    text = (FIRST + "\n\n" + SECOND + "\n\n" + THIRD).encode()
    other = OTHER.encode()
    file_id = data_for_file(text + b"\n\n" + other)
    db.execute("INSERT INTO sources(id, key, label, topic, docs, done) VALUES(1, 'test', 'Test source', 'howto', 2, 1)")
    db.execute("INSERT INTO docs(id, source_id, title, url, file_id, offset, length) VALUES(1, 1, 'Flood food', '', ?, 0, ?)",
               (file_id, len(text)))
    db.execute("INSERT INTO docs(id, source_id, title, url, file_id, offset, length) VALUES(2, 1, 'Other', '', ?, ?, ?)",
               (file_id, len(text) + 2, len(other)))
    offset = 0
    for i, passage in enumerate(PASSAGES, 1):
        size = len(passage.encode())
        db.execute("INSERT INTO passages(id, doc_id, offset, length) VALUES(?, 1, ?, ?)", (i, offset, size))
        offset += size + 2
    db.execute("INSERT INTO passages(id, doc_id, offset, length) VALUES(4, 2, ?, ?)", (len(text) + 2, len(other)))
    db.commit()


# The library: an index plus a text file on disk, as build_library.py writes them.
lib_dir = os.environ["SURVIVAL_LLM_LIBRARY"]
os.makedirs(os.path.join(lib_dir, "text"))
lib_db = sqlite3.connect(os.path.join(lib_dir, "index.sqlite"))
lib_db.executescript("""
    CREATE TABLE sources(id INTEGER PRIMARY KEY, key TEXT, label TEXT, topic TEXT, docs INT, done INT, license TEXT);
    CREATE TABLE files(id INTEGER PRIMARY KEY, path TEXT);
    CREATE TABLE docs(id INTEGER PRIMARY KEY, source_id INT, title TEXT, url TEXT, file_id INT, offset INT, length INT);
    CREATE TABLE passages(id INTEGER PRIMARY KEY, doc_id INT, offset INT, length INT);
""")


def to_disk(data):
    with open(os.path.join(lib_dir, "text", "shard-0.txt"), "wb") as f:
        f.write(data)
    lib_db.execute("INSERT INTO files(id, path) VALUES(1, 'shard-0.txt')")
    return 1


build(lib_db, to_disk)
lib_db.close()
search.use_folder(lib_dir)
lib = search.Library()

size1, size2 = len(FIRST.encode()), len(SECOND.encode())
check("the test passages are the sizes the cases assume", 900 < size1 < 1100 and 1000 < size2 < 1300, (size1, size2))


def read(passage_id, limit):
    doc = lib.read(passage_id, max_chars=limit)
    return doc["text"], doc["next_id"]


got = read(1, 100_000)
check("a large limit returns the whole article and nothing to continue", got == ("\n\n".join(PASSAGES), None), got)
got = read(1, 200)
check("a first passage over the limit is still returned whole", got == (FIRST, 2), got)
got = read(1, size1 + 2 + size2)
check("passages that fit exactly, blank lines counted, are returned whole", got == (FIRST + "\n\n" + SECOND, 3), got)
got = read(2, 100_000)
check("a read can start in the middle of an article", got == (SECOND + "\n\n" + THIRD, None), got)

budget = size1 + 2 + 600
text, next_id = read(1, budget)
check("a cut passage ends with a mark the model can see", text.endswith(search.CUT_MARK), text[-40:])
tail = text[len(FIRST) + 2:].removesuffix(search.CUT_MARK)
check("the room left holds the start of the next passage, cut at a line end, and that passage stays next",
      text.startswith(FIRST + "\n\n") and "Step 1:" in tail and SECOND.startswith(tail) and SECOND[len(tail)] == "\n"
      and next_id == 2, (tail[-80:], next_id))

# THIRD is a heading and one long paragraph, the commonest shape: its only line breaks are under the heading.
text3, next_id = read(2, size2 + 2 + 600)
tail = text3[len(SECOND) + 2:].removesuffix(search.CUT_MARK)
check("a passage with no line break in the room is cut at a space, not left out",
      text3.endswith(search.CUT_MARK) and len(tail) > 500 and THIRD.startswith(tail) and THIRD[len(tail)] == " ",
      text3[len(SECOND):][-80:])
check("a cut in the article's last passage still names it as next", next_id == 3, next_id)
got = read(3, 100_000)
check("reading on from a cut passage gives it whole, then nothing to continue", got == (THIRD, None), got)

spans = ((1, size1, size1 + size2 + 50), (2, size2, size2 + len(THIRD.encode()) + 50))
over = [(start, b) for start, low, high in spans for b in range(low, high, 7) if len(read(start, b)[0].encode()) > b]
check("once the first passage fits, a read never goes over the limit", not over, over[:5])

got = read(1, size1 + 2 + search.MIN_EXCERPT - 1)
check("too little room adds nothing, and the next passage stays next", got == (FIRST, 2), got)

raw = ("Boil water for one minute before you drink it. " * 8 + "\n\n## Storage\n\nKeep it covered.").encode()
# Room that ends just past the heading, so the cut lands on it.
cut = search._excerpt(raw, raw.index(b"## Storage") + len("## Storage") + 1)
check("a cut start never ends on a heading", cut and not cut.rstrip().split("\n")[-1].startswith("#"), cut[-60:])

raw = ("沸騰した水を一分間冷まし、清潔な容器に入れて保存してください。" * 20).encode()
cut = search._excerpt(raw, 500)
check("a cut in Chinese or Japanese text keeps whole characters, within its room in bytes",
      cut and "�" not in cut and len(cut.encode()) <= 500, (cut[-20:], len(cut.encode())))
cut = search._excerpt(b"Step 1 " + raw, 500)
check("an early space does not stop a cut in text with no later spaces", len(cut.encode()) > 400, len(cut.encode()))

# The person's own files: the same text in their index, reached through Combined with ids offset by ID_OFFSET.
MINE = os.path.join(TMP, "mine.sqlite")
mine_db = sqlite3.connect(MINE)
mine_db.executescript(SCHEMA)


def to_blob(data):
    mine_db.execute("INSERT INTO files(id, path, data) VALUES(1, 'flood.txt', ?)", (data,))
    return 1


build(mine_db, to_blob)
mine_db.close()
both = Combined(lib, MyFiles(MINE))
doc = both.read(ID_OFFSET + 1, max_chars=budget)
check("their files read the same, with next_id carrying the offset",
      doc and (doc["text"], doc["next_id"]) == (text, ID_OFFSET + 2), doc and doc["next_id"])

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
sys.exit(1 if FAILS else 0)
