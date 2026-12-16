import datetime as dt

import pytest
import roadmap as rm

H = ["Year", "Quarter", "Spike", "Title", "Objective (1406)", "Key Result", "Description", "KPIs and Targets",
     "Experiment Design", "Needs Design", "Frontend Changes", "AI Dev", "Size (S/M/L/XL)", "Priority", "Product PIC",
     "Tech PIC", "Status", "Depends On", "Progress %", "Final Deadline"]


def row(title="A", **k):
    base = {"Year": "1406", "Quarter": "Q1", "Spike": "S1", "Objective (1406)": "o", "Key Result": "k",
            "Description": "d", "KPIs and Targets": "t", "Experiment Design": "e", "Needs Design": "No",
            "Frontend Changes": "No", "AI Dev": "No", "Size (S/M/L/XL)": "M", "Priority": "P1", "Product PIC": "Mina",
            "Tech PIC": "Sara", "Status": "1- New", "Title": title}
    base.update(k)
    return [base.get(h, "") for h in H]


def kinds(rows, today=dt.date(2026, 12, 16)):
    return {(f["kind"], f["title"]) for f in rm.check(rm.parse([H, *rows]), today)}


def test_jalali_conversion_and_calendar_match_the_sheet():
    assert rm.to_gregorian(1405, 10, 1) == dt.date(2026, 12, 22)
    c = rm.calendar(1405, 4)
    assert c["spike1"] == (dt.date(2026, 12, 22), dt.date(2027, 1, 30))
    assert c["rest"] == (dt.date(2027, 1, 31), dt.date(2027, 2, 9))
    assert c["spike2"] == (dt.date(2027, 2, 10), dt.date(2027, 3, 20))
    assert rm.calendar(1406, 1)["spike2"] == (dt.date(2027, 5, 10), dt.date(2027, 6, 21))


def test_deadline_is_the_last_date_in_the_cell():
    assert rm.deadline("1 Aban\n29 Bahman", 1405) == dt.date(2027, 2, 18)
    assert rm.deadline("soon", 1405) is None


def test_clean_row_has_no_findings_and_short_rows_are_padded():
    assert kinds([row()]) == set()
    assert rm.parse([H, ["1406", "Q1", "", "Short"]])[0]["size"] == ""


def test_missing_field_bad_size_and_overdue():
    got = kinds([row("A", Description=""), row("B", **{"Size (S/M/L/XL)": "Huge"}),
                 row("C", Year="1405", Quarter="Q3", **{"Final Deadline": "30 Mehr", "Progress %": "40%"}),
                 row("D", Year="1405", Quarter="Q3", **{"Final Deadline": "30 Mehr", "Progress %": "100%"})])
    assert {("missing", "A"), ("size", "B"), ("overdue", "C")} <= got and ("overdue", "D") not in got


def test_every_person_in_a_shared_cell_carries_the_load():
    rows = [row(f"P{i}", **{"Size (S/M/L/XL)": "XL", "Tech PIC": "Omid, Sara", "Product PIC": ""}) for i in range(3)]
    over = [f for f in rm.check(rm.parse([H, *rows]), dt.date(2026, 12, 16)) if f["kind"] == "overload"]
    assert {f["title"] for f in over} == {"Omid 1406 Q1", "Sara 1406 Q1"}


def test_dependencies_cycle_late_and_unknown():
    got = kinds([row("A", **{"Depends On": "B"}), row("B", **{"Depends On": "A"}),
                 row("C", **{"Depends On": "D"}), row("D", Quarter="Q3"), row("E", **{"Depends On": "Nothing like it"})])
    assert ("cycle", "A") in got and ("late-dependency", "C") in got and ("unknown-dependency", "E") in got


def test_edit_gives_cell_old_and_new_and_refuses_doubt():
    v = [H, row("A"), row("B")]
    assert rm.edit(v, "B", "Status", "5- Research") == {"range": "Projects!Q3", "title": "B", "field": "Status",
                                                         "old": "1- New", "new": "5- Research"}
    with pytest.raises(ValueError, match="2 rows"):
        rm.edit([H, row("A"), row("A")], "A", "Status", "x")
    with pytest.raises(ValueError, match="changed"):
        rm.edit(v, "B", "Status", "x", expect="9- Done")


def test_diff_reports_changed_added_and_removed_rows():
    d = rm.diff([H, row("A"), row("B")], [H, row("A", Status="9- Done"), row("C")])
    assert ("A", "Status", "1- New", "9- Done") in d["changed"] and d["added"] == ["C"] and d["removed"] == ["B"]


def test_spike_that_names_another_quarter_is_flagged_as_shifted():
    got = kinds([row("A", Year="1405", Quarter="Q2", Spike="Q4 S2", Status="17- Completed"),
                 row("B", Quarter="Q1-Q2", Spike="Q1 S2 to Q2 S1")])
    assert ("shifted", "A") in got and ("shifted", "B") not in got
    got = kinds([row("C", Spike="S1 to Q2 S1"), row("D", Year="1405", Quarter="Q1", Spike="1406 Q1 S2")])
    assert ("shifted", "C") not in got and ("shifted", "D") in got


def test_snapshot_is_read_from_the_session_transcript(isolated):
    import json
    t = isolated / "s.jsonl"
    use = {"message": {"content": [{"type": "tool_use", "id": "t1", "name": "mcp__x__get_values",
                                    "input": {"spreadsheetId": "SID", "range": "Projects!A1:C3"}}]}}
    res = {"message": {"content": [{"type": "tool_result", "tool_use_id": "t1", "content": [
        {"type": "text", "text": json.dumps({"range": "Projects!A1:C3", "values": [["Title"], ["A"]]})}]}]}}
    t.write_text(json.dumps(use) + "\n" + json.dumps(res) + "\n")
    assert rm.from_transcripts("SID", [t]) == [["Title"], ["A"]]
    assert rm.from_transcripts("OTHER", [t]) is None
