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
from datetime import datetime, timedelta
start = datetime(2027, 1, 4, 7, tzinfo=main.IST)
for d in range(4):
    day = start + timedelta(days=d)
    assert {main.length_for(day), main.length_for(day.replace(hour=19))} == {"short", "long"}
assert main.length_for(start) != main.length_for(start + timedelta(days=1))
sunday = datetime(2027, 1, 10, 19, tzinfo=main.IST)
week = [{"id": f"2027010{d}-0700", "title": "t", "script": ["s"], "sources": ["https://a.com/1"]} for d in range(5, 9)]
assert len(main.weekly_items(week, sunday)) == 4
assert not main.weekly_items(week, sunday - timedelta(days=1))
assert not main.weekly_items([{**week[0], "id": "20270110-1800", "kind": "weekly"}] + week, sunday)
print("PASS pipeline")
