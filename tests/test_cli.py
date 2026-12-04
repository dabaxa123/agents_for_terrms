from tosguard import cli, db


def _seed(conn, platform: str, text: str, model: str, rubric_version: str, flags: list[tuple[str, str, str]],
          run_index: int | None = None) -> int:
    pid = db.get_or_create_platform(conn, platform, f"{platform.lower()}.com")
    doc_id, _ = db.upsert_document(conn, pid, "privacy", f"https://{platform.lower()}.com/privacy", text)
    rows = [{"flag_id": f, "severity": s, "quote": q, "explanation": f"why {f}", "start_offset": None,
             "end_offset": None} for f, s, q in flags]
    return db.save_analysis(conn, doc_id, rubric_version, model, "review", "summary", rows, score=7.0,
                            run_index=run_index)


def test_import_eval_copies_current_analyses_once(tmp_path, monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "m1")
    src = db.connect(tmp_path / "eval.db")
    _seed(src, "Acme", "acme text", "m1", "4", [("RF02", "high", "q1"), ("RF13", "low", "q2")])
    _seed(src, "Acme", "acme text", "m1", "4", [("RF01", "high", "stability")], run_index=1)  # skipped
    _seed(src, "Other", "other text", "m2", "4", [("RF01", "high", "q")])  # other model: skipped
    _seed(src, "Old", "old text", "m1", "3", [("RF01", "high", "q")])  # other rubric: skipped
    src.close()
    main_db = tmp_path / "main.db"

    for _ in range(2):  # second run must not duplicate anything
        assert cli.main(["--db", str(main_db), "import-eval", "--from", str(tmp_path / "eval.db")]) == 0

    conn = db.connect(main_db)
    assert [r["name"] for r in conn.execute("SELECT name FROM platforms")] == ["Acme"]
    analyses = conn.execute("SELECT * FROM analyses").fetchall()
    assert len(analyses) == 1 and analyses[0]["score"] == 7.0 and analyses[0]["run_index"] is None
    assert [(f["flag_id"], f["quote"]) for f in db.get_flags(conn, analyses[0]["id"])] == [("RF02", "q1"),
                                                                                          ("RF13", "q2")]
    conn.close()
