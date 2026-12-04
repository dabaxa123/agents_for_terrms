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


def test_show_groups_flags_by_severity_with_limit(tmp_path, capsys):
    path = tmp_path / "main.db"
    conn = db.connect(path)
    long_quote = "We sell your data. " * 20  # 380 chars
    _seed(conn, "Acme", "acme text", "m1", "4",
          [("RF13", "low", "low quote"), ("RF09", "medium", "medium quote"),
           ("RF01", "high", long_quote), ("RF02", "high", "second high quote")])
    conn.close()

    assert cli.main(["--db", str(path), "show", "Acme", "--limit", "1"]) == 0
    out = capsys.readouterr().out
    lines = out.splitlines()

    assert lines[0].startswith("Acme privacy: REVIEW  score 7")
    assert out.index("HIGH (2)") < out.index("MEDIUM (1)") < out.index("LOW (1)")
    assert "RF01" in out and "second high quote" not in out  # limit 1 per severity
    assert "… 1 more high (--limit 0 shows all)" in out
    shown_quote = out[out.index('"We sell'):out.index("…\"") + 2]
    assert len(" ".join(shown_quote.split())) <= 203  # ~200 chars + quote marks and "…"
