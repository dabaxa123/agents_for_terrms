import os

import pytest

from tosguard import analyzer, llm

llm.load_env_file()


@pytest.mark.live
@pytest.mark.skipif(not os.getenv("LLM_API_KEY"), reason="LLM_API_KEY not set")
def test_live_llm_finds_planted_flags(policy_text):
    with llm.log_tag("live-test"):
        out = analyzer.analyze_text(policy_text, "tos")
    ids = {f["flag_id"] for f in out.flags}
    print(f"\nmodel={out.model} served={out.served_model} verdict={out.verdict} score={out.score} flags={sorted(ids)} dropped={len(out.dropped)}")
    assert out.verdict in {"caution", "review"}  # at least one planted high flag found
    assert {"RF01", "RF05", "RF09"} & ids
