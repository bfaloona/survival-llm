"""The person's own search (manual=True) widens to any word when the all-words matches come from fewer than three
articles; the AI's search still counts passages. No Ollama, no library: a small index built from text files."""
import os
import sys
import tempfile

TMP = tempfile.mkdtemp()
for var, sub in (("SURVIVAL_LLM_APP_DIR", "app"), ("SURVIVAL_LLM_FILES", "files"), ("SURVIVAL_LLM_LIBRARY", "lib")):
    os.environ[var] = os.path.join(TMP, sub)  # search.py resolves these folders when imported
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from library import myfiles  # noqa: E402

failed = 0


def check(name, ok, detail=""):
    global failed
    print(("PASS " if ok else "FAIL ") + name + (f"  ({detail})" if detail and not ok else ""))
    failed += not ok


folder = os.path.join(TMP, "docs")
os.makedirs(folder)
filler = "Some more words about the topic at hand to make this section long enough. " * 22
brakes = "brakes\n\n" + "\n\n".join(f"# Part {n}\n\nBleeding the brakes: the pedal wont stop sinking until the air is out. {filler}"
                     for n in range(4))  # one article whose several passages hold all three words
files = {"brakes.txt": brakes,
         "first-aid.txt": "Bleeding that does not stop: press hard on the wound and keep pressing.",
         "nosebleed.txt": "A nosebleed is bleeding from the nose. Lean forward to stop it."}
for name, text in files.items():
    with open(os.path.join(folder, name), "w") as f:
        f.write(text)
db_path = os.path.join(TMP, "index.sqlite")
myfiles.sync(folder, db_path)
lib = myfiles.MyFiles.open(db_path)
passages = lib.db.execute("SELECT COUNT(*) FROM passages p JOIN docs d ON d.id=p.doc_id WHERE d.url='brakes.txt'")
check("the brake article has three or more passages", passages.fetchone()[0] >= 3)

titles = lambda results: sorted(r["title"] for r in results)  # noqa: E731
q = "bleeding wont stop"
agent = lib.search(q, limit=25)
check("the AI's search stops at three passages of one article", titles(agent) == ["brakes"], titles(agent))
person = lib.search(q, limit=25, manual=True)
check("the person's search widens to any word", {"first-aid", "nosebleed"} <= set(titles(person)), titles(person))
check("it still lists the all-words article", "brakes" in titles(person), titles(person))
check("one word never widens", titles(lib.search("nosebleed", manual=True)) == ["nosebleed"])

both = myfiles.Combined(lib, None)
check("Combined passes manual on", {"first-aid", "nosebleed"} <= set(titles(both.search(q, limit=25, manual=True))))
check("Combined leaves the AI's search alone", titles(both.search(q, limit=25)) == ["brakes"])

# ---------- the plain-word map (SF-7): only the person's search uses it ----------

from library import search  # noqa: E402

pq = search.plain_query
check("contractions without the apostrophe get it back", pq("bleeding wont stop") == "bleeding won't stop"
      and pq("cant breathe") == "can't breathe" and pq("baby DONT breathe") == "baby don't breathe", pq("cant breathe"))
check("a curly apostrophe counts as a straight one", pq("bleeding won’t stop") == "bleeding won't stop")
check("plain words, phrases before stopwords drop", pq("throwing up") == "vomiting" and pq("kid threw up") == "child vomited"
      and pq("passed out") == "fainting" and pq("kids fever") == "child fever", (pq("kid threw up"), pq("kids fever")))
check("UK spelling becomes US spelling", pq("diarrhoea") == "diarrhea" and pq("paediatric haemorrhage") == "pediatric hemorrhage")
check("a phrase split by a hyphen or extra spaces, and a possessive, still map",
      pq("throwing-up") == pq("throwing  up") == "vomiting" and pq("kid's fever") == pq("kids' fever") == "child fever",
      (pq("throwing-up"), pq("kid's fever"), pq("kids' fever")))
check("whole words only", pq("kidney cantaloupe dontopedalogy") == "kidney cantaloupe dontopedalogy")
check("the map applies once: a second pass changes nothing",
      all(pq(pq(k)) == pq(k) for k, _ in search.PLAIN_WORDS), [k for k, _ in search.PLAIN_WORDS if pq(pq(k)) != pq(k)])
check("a rewritten query keeps searchable words", search.query_words(pq("throwing up")) == ["vomiting"])

for name, text in {"vomiting.txt": "Vomiting in a child: give small sips of water.",
                   "baseball.txt": "Throwing up and in: a pitch that goes up and inside."}.items():
    with open(os.path.join(folder, name), "w") as f:
        f.write(text)
myfiles.sync(folder, db_path)
lib = myfiles.MyFiles.open(db_path)
check("the person's 'throwing up' finds the vomiting page", titles(lib.search("throwing up", manual=True)) == ["vomiting"],
      titles(lib.search("throwing up", manual=True)))
check("the AI's 'throwing up' is unchanged", titles(lib.search("throwing up")) == ["baseball"], titles(lib.search("throwing up")))
both = myfiles.Combined(lib, None)
check("Combined uses the map for the person only", titles(both.search("kid threw up", manual=True)) == ["vomiting"]
      and "vomiting" not in titles(both.search("kid threw up")), titles(both.search("kid threw up", manual=True)))

server = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app", "server.py")).read()
route = next(line for line in server.splitlines() if "= library().search(" in line)
check("the app's search route asks for the manual search", "manual=True" in route, route.strip())

sys.exit(1 if failed else 0)
