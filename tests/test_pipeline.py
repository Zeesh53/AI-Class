"""Offline checks of news filtering, lesson validation and the learning agent."""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
import main

now = time.gmtime()
old = time.gmtime(time.time() - 86400)
class Feed:
    entries = [{"title": "New", "link": "https://a.com/1", "published_parsed": now, "summary": "<b>x</b>"},
               {"title": "Old", "link": "https://a.com/2", "published_parsed": old}]
main.feedparser.parse = lambda url: Feed
items = main.news()
assert [i["title"] for i in items] == ["New"]

sample = json.loads((main.ROOT / "app" / "sample_lesson.json").read_text())
fake = {**sample, "source_ids": [0]}
main.os.environ["GEMINI_API_KEY"] = "test"
main.models = lambda key: ["fake"]
main.http_json = lambda *a, **k: {"candidates": [{"content": {"parts": [{"text": json.dumps(fake)}]}}]}
assert main.write_lesson(items, "question", [])["sources"] == ["https://a.com/1"]
try:
    main.check({**sample, "source_ids": [99]}, items)
    raise SystemExit("bad source accepted")
except AssertionError:
    pass
assert main.pick_style([]) in main.STYLES
print("PASS pipeline")
