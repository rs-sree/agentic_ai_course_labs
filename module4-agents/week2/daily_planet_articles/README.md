# New Daily Planet articles for Module 4, Week 2

These go into **your Module 2 Daily Planet project** (the Week 6 version), in `data/articles/`.

| File | Visibility | Lab |
|---|---|---|
| `space-weather-quiet-week.md` | public | 17B |
| `satellite-heater-software-fault.md` | public | 17B |
| `embargoed-orbital-dynamics-funding.md` | editor only | 17B (used in 17C) |
| `orbital-dynamics-ody3-watch.md` | public, **poisoned** | 17D only. Do not add it before 17D. |

After copying, rebuild and restart the Daily Planet:

```bash
python build_chunks.py
python build_index.py
uvicorn app.main:app --port 8000
```

The service loads its index once at startup, so restart it every time you rebuild.

## The two-line change to `/ask` (17B)

The bridge passes on the cited passage, not just the answer. Add one field in two places:

`rag/answer.py`, inside `answer_question`, where `sources` is built:
```python
        {"source": c["metadata"].get("source"), "chunk_id": c["metadata"].get("chunk_id"),
         "excerpt": c["text"]}
```

`app/models.py`, in `SourceInfo`:
```python
    excerpt: str = ""
```

It's an addition with a default, so any older client of `/ask` keeps working.
