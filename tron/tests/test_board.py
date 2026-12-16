import datetime as dt
import json
import subprocess

import board
import pytest

BOARD = """---

kanban-plugin: board

---

## To Do

- [ ] Restart the buybox tests #work
- [ ] Voucher: QA and fix issues #work @{2026-12-10}
- [ ] گزارش هفتگی #work


## In Progress

- [ ] [[Weekly update]]
- [ ] Voucher: write the note


## Done

**Complete**
- [ ] Review the release note
- [x] Old one (done 2026-12-01)




%% kanban:settings
```
{"kanban-plugin":"board","list-collapse":[false,true,false],"lane-width":300}
```
%%"""
NOTE = "My own text\n\n- a point\n"


def git(p, *a):
    return subprocess.run(["git", "-C", str(p), *a], check=True, capture_output=True, text=True).stdout


@pytest.fixture
def repo(tmp_path, monkeypatch):
    origin, r = tmp_path / "o.git", tmp_path / "r"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
    subprocess.run(["git", "clone", "-q", str(origin), str(r)], check=True, capture_output=True)
    for k, v in (("user.email", "t@example.com"), ("user.name", "t"), ("commit.gpgsign", "false")):
        git(r, "config", k, v)
    (r / "02-tasks/kanban-cards").mkdir(parents=True)
    (r / "02-tasks/KANBAN.md").write_text(BOARD)
    (r / "02-tasks/kanban-cards/Weekly update.md").write_text(NOTE)
    git(r, "checkout", "-q", "-B", "main"); git(r, "add", "-A")
    subprocess.run(["git", "-C", str(r), "commit", "-qm", "start", "--date", "2026-12-01T10:00:00"], check=True,
                   env={**__import__("os").environ, "GIT_COMMITTER_DATE": "2026-12-01T10:00:00"})
    git(r, "push", "-q", "-u", "origin", "main")
    monkeypatch.setenv("KANBAN_REPO", str(r))
    monkeypatch.setattr(board, "CFG", {"board": "02-tasks/KANBAN.md", "notes": "02-tasks/kanban-cards"})
    monkeypatch.setattr(board, "today", lambda: dt.date(2026, 12, 16))
    return r


def text(r):
    return (r / "02-tasks/KANBAN.md").read_text()


def note(r, name):
    return (r / f"02-tasks/kanban-cards/{name}.md").read_text()


def test_round_trip_keeps_the_board_as_it_is(repo):
    assert board.Board.parse(BOARD).render() == BOARD


def test_set_puts_fields_in_the_note_and_links_the_card(repo):
    board.main(["set", "buybox", "--size", "m?", "--status", "waiting: data", "--due", "2026-12-20", "--next", "Ask \"Sara\"",
                "--why", "Prove it", "--todo", "Plan", "--link", "KEY-1"])
    assert "- [ ] [[Restart the buybox tests]] #work\n" in text(repo)
    n = note(repo, "Restart the buybox tests")
    assert board.read_fields(n) == {"size": "M?", "status": "waiting: data", "due": "2026-12-20", "next": 'Ask "Sara"'}
    assert "## Why\n\nProve it" in n and "- [ ] Plan" in n and "- KEY-1" in n
    s = json.loads(text(repo).split("```")[1])
    assert [k["metadataKey"] for k in s["metadata-keys"]] == ["size", "status", "due", "next"]
    assert s["lane-width"] == 300 and s["list-collapse"] == [False, True, False]
    assert git(repo, "status", "--porcelain") == "" and git(repo, "rev-parse", "main") == git(repo, "rev-parse", "origin/main")


def test_the_users_note_text_survives(repo):
    board.main(["set", "weekly update", "--size", "S"])
    board.main(["done", "weekly update"])
    assert NOTE.strip() in note(repo, "Weekly update")


def test_a_new_card_never_overwrites_an_existing_note(repo):
    board.main(["add", "Weekly: update", "--desc", "new"])
    board.main(["remove", "[[Weekly update]]"])
    assert "My own text" in note(repo, "Weekly update")


def test_old_commands_still_work(repo):
    board.main(["add", "New task", "--tag", "personal", "--due", "2026-12-30"])
    assert "- [ ] New task #personal @{2026-12-30}" in text(repo)
    board.main(["start", "buybox"]); board.main(["done", "buybox"])
    assert "- [x] Restart the buybox tests #work (done 2026-12-16)" in text(repo)
    board.main(["move", "buybox", "todo"])
    assert "- [ ] Restart the buybox tests #work\n" in text(repo)
    board.main(["describe", "buybox", "--desc", "more"])
    assert "more" in note(repo, "Restart the buybox tests")


def test_moving_logs_and_done_clears_the_next_step(repo):
    board.main(["set", "buybox", "--status", "blocked", "--next", "x"])
    board.main(["start", "buybox"])
    board.main(["done", "buybox"])
    n = note(repo, "Restart the buybox tests")
    assert "- 2026-12-16: moved to In Progress" in n and "- 2026-12-16: moved to Done" in n
    assert board.read_fields(n) == {"status": "Done 2026-12-16"}


def test_due_lives_in_one_place(repo):
    board.main(["set", "QA and fix", "--due", "2026-12-22"])
    assert "@{" not in text(repo)


def test_ambiguous_or_bad_input_changes_nothing(repo):
    for a in (["done", "voucher"], ["set", "buybox", "--size", "XL"], ["set", "buybox", "--due", "Thursday"], ["done", "nope"]):
        with pytest.raises(SystemExit) as e:
            board.main(a)
        assert e.value.code not in (0, None)
    assert text(repo) == BOARD


def test_local_obsidian_edits_are_committed_first(repo):
    (repo / "02-tasks/KANBAN.md").write_text(BOARD.replace("Restart", "Restart all"))
    (repo / "other.txt").write_text("not mine")
    board.main(["start", "buybox"])
    assert "sync local edits" in git(repo, "log", "--format=%s")
    assert "Restart all the buybox" in text(repo) and "?? other.txt" in git(repo, "status", "--porcelain")


def test_a_pull_conflict_stops_and_keeps_the_local_board(repo, tmp_path):
    other = tmp_path / "x"
    subprocess.run(["git", "clone", "-q", str(tmp_path / "o.git"), str(other)], check=True)
    git(other, "config", "user.email", "t@example.com"); git(other, "config", "user.name", "t")
    (other / "02-tasks/KANBAN.md").write_text(BOARD.replace("Restart the", "Remote"))
    git(other, "commit", "-qam", "remote"); git(other, "push", "-q")
    mine = BOARD.replace("Restart the", "Local")
    (repo / "02-tasks/KANBAN.md").write_text(mine)
    with pytest.raises(SystemExit) as e:
        board.main(["start", "Local buybox"])
    assert "conflict" in str(e.value.code) and text(repo) == mine and not (repo / ".git/rebase-merge").exists()


def test_show_and_check_never_touch_git_or_files(repo, capsys):
    (repo / "02-tasks/KANBAN.md").write_text(BOARD + "\n")
    before = git(repo, "rev-parse", "HEAD")
    board.main(["show"]); board.main(["check", "--json"])
    assert git(repo, "rev-parse", "HEAD") == before and text(repo) == BOARD + "\n"


def test_check_finds_overdue_stuck_and_untidy_cards(repo, capsys):
    board.main(["check", "--json"])
    c = json.loads(capsys.readouterr().out)
    assert [x["card"] for x in c["overdue"]] == ["Voucher: QA and fix issues"]
    assert {x["card"]: x["days"] for x in c["stuck"]} == {"Weekly update": 15, "Voucher: write the note": 15}
    assert c["unticked_in_done"] == ["Review the release note"]
    assert "گزارش هفتگی" in c["no_size"] and "Old one" not in c["no_size"]


def test_fill_only_adds_what_is_missing_and_can_be_previewed(repo, tmp_path, capsys):
    board.main(["set", "buybox", "--size", "L"])
    f = tmp_path / "f.json"
    f.write_text(json.dumps([{"card": "buybox", "size": "S?", "status": "not started"}, {"card": "گزارش", "size": "S?", "todo": ["الف"]}]))
    before = text(repo)
    board.main(["fill", "--file", str(f), "--dry-run"])
    assert text(repo) == before and "kept size L" in capsys.readouterr().out
    n = len(git(repo, "log", "--format=%h").split())
    board.main(["fill", "--file", str(f)])
    assert board.read_fields(note(repo, "Restart the buybox tests")) == {"size": "L", "status": "not started"}
    assert "- [ ] الف" in note(repo, "گزارش هفتگی")
    assert len(git(repo, "log", "--format=%h").split()) == n + 1


def test_fill_with_one_bad_card_writes_nothing(repo, tmp_path):
    f = tmp_path / "f.json"
    f.write_text(json.dumps([{"card": "buybox", "size": "S"}, {"card": "nope", "size": "S"}]))
    with pytest.raises(SystemExit):
        board.main(["fill", "--file", str(f)])
    assert text(repo) == BOARD and not (repo / "02-tasks/kanban-cards/Restart the buybox tests.md").exists()
