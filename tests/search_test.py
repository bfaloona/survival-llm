"""Checks for library search (library/search.py and library/myfiles.py) on a tiny index made in a temporary folder.

These checks exist mainly to record how search behaves today, as a baseline: a change to search that changes a
result fails a check here, so the change is a choice and not an accident.

The index is written by the same code that builds a real library (build_library.py's open_db and SourceWriter) and
the person's files index (myfiles.open_db and _write), so it has the real tables and the real FTS5 tokenizer.
It covers what a search box query can and can't do: plain words only, with no phrases, operators, prefixes or
column filters, since query_words() keeps only the words. Checks marked "limit:" pin down what search can't do
today, so a change that fixes one fails here on purpose and its check can be turned around.

Usage: .venv/bin/python tests/search_test.py"""
import os
import sys
import tempfile

TMP = tempfile.mkdtemp(prefix="search-test-")
LIB = os.path.join(TMP, "library")
# Set before the imports: search.py picks its library folder at import, and build_library.py its output folder.
os.environ.update(SURVIVAL_LLM_APP_DIR=os.path.join(TMP, "settings"), SURVIVAL_LLM_LIBRARY=LIB, LIBRARY_OUT=LIB)
sys.argv = sys.argv[:1]  # build_library.py reads its options from the command line at import
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.makedirs(os.path.join(LIB, "text"))
from library import build_library, myfiles, search  # noqa: E402

FAILS = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  -> {detail}"))
    if not ok:
        FAILS.append(name)


LONG = ("Keep the casualty warm and still. " * 60).strip()  # about 2,000 characters: more than one passage

SOURCES = [
    ("ready-gov", "Ready.gov", "emergency", [
        ("Carbon monoxide", "Never run a generator inside a garage. Carbon monoxide gas kills without warning."),
        ("Store water", "Store water for drinking in clean containers. Plan one gallon a day for each person."),
        ("Café kitchens after a flood", "Throw out food that touched flood water."),
        ("Cold weather", "Hypothermia starts with shivering.\n\n" + LONG + "\n\nHypothermia is an emergency."),
    ]),
    ("wikihow", "wikiHow", "howto", [
        ("How to treat a burn", "Cool burns under cool running water for 20 minutes. Vitamin C does not help."),
        ("Generator basics", "A portable generator needs fuel and an outdoor spot."),
        ("Store water at home", "Store water for drinking in clean containers. Plan one gallon a day for each adult."),
        ("Tourniquets", "Apply pressure above the wound."),
        ("Bandages", "Wrap the arm firmly. A tourniquet is the last resort."),
        ("Fixing a radio", "Check the battery. Same words on two pages."),
        ("Fixing a radio (model B)", "Check the battery. Same words on two pages."),
        ("Garage storage", "Shelves keep a garage tidy. A generator needs space."),
        ("Garage fumes", "Fumes from a generator build up in a closed garage."),
        ("Garage power", "Put the generator well outside the garage."),
    ]),
    ("wikipedia", "Wikipedia", "encyclopedia", [
        ("Burn (injury)", "A burn is an injury to the skin. First-aid for burns starts with cool water."),
        ("Ötzi", "A frozen mummy found in the Alps. 東京 is the name of a city."),
    ]),
    ("medlineplus", "MedlinePlus", "medical", [
        ("Burns", "Minor burns heal in a week or two."),
    ]),
]

db = build_library.open_db()
for key, label, topic, docs in SOURCES:
    source_id = db.execute("INSERT INTO sources(key, label, topic, origin, done) VALUES(?,?,?,'',1)",
                           (key, label, topic)).lastrowid
    writer = build_library.SourceWriter(db, source_id, key, label)
    for title, text in docs:
        writer.add(title, "", text)
    writer.close()
    db.execute("UPDATE sources SET docs=? WHERE id=?", (writer.docs, source_id))
db.close()

lib = search.Library()


def titles(query, **kw):
    return [r["title"] for r in lib.search(query, **kw)]


# ---------- what a query keeps and what it matches ----------

check("stopwords, one-letter words and case drop out; at most 12 words",
      search.query_words("How do I treat a BURN") == ["treat", "burn"]
      and search.query_words("vitamin c") == ["vitamin"]
      and len(search.query_words(" ".join(f"word{i}" for i in range(20)))) == 12)
check("only stopwords, or nothing at all, searches nothing", titles("how to") == titles("") == titles("   ") == [])
check("word endings match (Porter stemming)", titles("burns") == titles("burning") == titles("burn") != []
      and "Café kitchens after a flood" in titles("flooding"), (titles("burns"), titles("burning")))
check("accents don't matter, in the query or the text",
      titles("cafe flood") == titles("café flood") == ["Café kitchens after a flood"] and titles("otzi") == ["Ötzi"])
check("word order, numbers and hyphens: monoxide carbon, 20 minutes, first-aid",
      titles("monoxide carbon") == ["Carbon monoxide"] and titles("20 minutes") == ["How to treat a burn"]
      and titles("first-aid") == titles("first aid") == ["Burn (injury)"])
check("a run of Chinese or Japanese characters is one word", titles("東京") == ["Ötzi"])

# ---------- search syntax: none, since query_words keeps only the words ----------

check('limit: "quotes" make no phrase, and OR, AND, NOT are stopwords',
      search.query_words('"carbon monoxide"') == ["carbon", "monoxide"]
      and search.query_words("burn OR NOT AND water") == ["burn", "water"])
check("limit: no prefix search or column filter",
      titles("gen*") == [] and search.query_words("title:burn") == ["title", "burn"])
check("limit: a one-letter word can't be searched (vitamin c, x-ray)",
      titles("vitamin c") == titles("vitamin") and search.query_words("x-ray") == ["ray"])
check("limit: one Chinese or Japanese character finds nothing", titles("東") == [])
broke = []
for q in ['"', 'a"b', "''", "burn ''", "__", "burn; DROP TABLE fts", "(burn", "burn:", "^burn", "{burn}",
          "NEAR(burn water)", "burn\\", "\x00burn", "burn -water"]:
    try:
        lib.search(q)
    except Exception as e:  # an error here reaches the person as a broken search
        broke.append((q, repr(e)))
check("quotes, brackets and other FTS5 syntax characters don't raise", not broke, broke)

# ---------- all words first, then any word ----------

check("three or more hits with every word: none with just one",
      set(titles("generator garage")) == {"Carbon monoxide", "Garage storage", "Garage fumes", "Garage power"},
      titles("generator garage"))
check("fewer than three: any word counts, best matches still first",
      titles("generator fuel")[0] == "Generator basics" and "Carbon monoxide" in titles("generator fuel"),
      titles("generator fuel"))

# ---------- ranking and results ----------

check("a word in the title outranks the same word in the body", titles("tourniquet") == ["Tourniquets", "Bandages"])
store = titles("store water drinking containers gallon")
check("an official source outranks wikiHow for the same text", store[:2] == ["Store water", "Store water at home"],
      store)
check("one result per article, and the same text under two titles shows once",
      titles("casualty warm hypothermia") == ["Cold weather"] and len(titles("battery same words pages")) == 1)
check("limit and topic filter the results", len(lib.search("garage", limit=2)) == 2
      and titles("burn", topic="medical") == ["Burns"] and titles("burn", topic="any") == titles("burn")
      and titles("burn", topic="cooking") == [])
hit = lib.search("carbon monoxide")[0]
check("a result has id, title, source, official and a snippet with the words",
      set(hit) == {"id", "title", "source", "official", "snippet"} and hit["official"] is True
      and "carbon monoxide" in hit["snippet"].lower(), hit)

# ---------- the person's files with the library ----------

mine_path = os.path.join(TMP, "settings", "my-files.sqlite")
mdb = myfiles.open_db(mine_path)
for name, title, text in [
        ("plan.txt", "Family plan", "Meet at the generator shed if the garage floods."),
        ("one.txt", "Notes one", "Generator garage checklist one."),
        ("two.txt", "Notes two", "Generator garage checklist two."),
        ("three.txt", "Notes three", "Generator garage checklist three."),
        ("weak.txt", "Shopping", "Buy a tourniquet and a garage door seal."),
        ("stem.txt", "Kitchen notes", "Burns from the stove: cool water.")]:
    doc_id, _ = myfiles._write(mdb, name, title, text)
    mdb.execute("INSERT INTO items(name, status, doc_id) VALUES(?, 'ready', ?)", (name, doc_id))
mdb.execute("UPDATE sources SET docs=(SELECT COUNT(*) FROM docs) WHERE key=?", (myfiles.KEY,))
mdb.close()
mine = myfiles.MyFiles.open(mine_path)
both = myfiles.Combined(lib, mine)


mixed = both.search("generator garage", limit=20)
names = [r["title"] for r in mixed]
check("own files with most of the words come first, three at most, the rest after the library",
      [r["source"] for r in mixed[:4]].count("Your files") == 3 and mixed[-1]["source"] == "Your files", names)
weak = both.search("tourniquet wound pressure arm resort", limit=20)
check("own files with few of the words go after the library",
      bool(weak) and weak[-1]["title"] == "Shopping" and weak[0]["source"] != "Your files", [r["title"] for r in weak])
check("own file ids are offset, and each id reads from its own index",
      all((r["id"] >= myfiles.ID_OFFSET) == (r["source"] == "Your files") for r in mixed)
      and both.read(mixed[0]["id"])["source"] == "Your files"
      and both.read(lib.search("carbon monoxide")[0]["id"])["title"] == "Carbon monoxide")
check("a topic doesn't filter the person's files",
      "Kitchen notes" in [r["title"] for r in both.search("burns", topic="medical")])
stem = [r["title"] for r in both.search("burning")]
check("limit: a word-ending match in own files counts as weak (matched compares the first five letters)",
      stem[-1] == "Kitchen notes" and stem[0] != "Kitchen notes", stem)
check("either part may be missing",
      [r["title"] for r in myfiles.Combined(lib, None).search("burn")] == titles("burn")
      and {r["source"] for r in myfiles.Combined(None, mine).search("generator")} == {"Your files"})

print(f"\n{'FAILED: ' + ', '.join(FAILS) if FAILS else 'all search checks passed'}")
sys.exit(1 if FAILS else 0)
