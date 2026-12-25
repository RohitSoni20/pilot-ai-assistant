from pilot.assistant import Assistant


def test_memory_survives_restart_and_uses_caller_timestamp(tmp_path):
    first = Assistant(tmp_path)
    session = first.start_session("manager-1", "acme", "2041-03-04T05:06:07Z")
    saved = first.chat("manager-1", "acme", session, "Remember that Dana prefers a one-page summary.", "2041-03-04T05:07:00Z")
    assert saved.input_tokens <= 8000
    other = first.start_session("manager-1", "acme", "2041-03-04T06:00:00Z")
    restarted = Assistant(tmp_path)
    reply = restarted.chat("manager-1", "acme", other, "What does Dana prefer?", "2041-03-04T06:01:00Z")
    assert "one-page summary" in reply.text
    with restarted._connect() as db:
        row = db.execute("SELECT valid_from_ts FROM facts").fetchone()
        assert row["valid_from_ts"] == "2041-03-04T05:07:00Z"


def test_context_budget_is_capped(tmp_path):
    assistant = Assistant(tmp_path, {"max_input_tokens": 8000})
    session = assistant.start_session("manager-1", "acme", "2040-01-01T00:00:00Z")
    reply = assistant.chat("manager-1", "acme", session, "plan " * 100000, "2040-01-01T00:00:01Z")
    assert reply.input_tokens <= 8000
