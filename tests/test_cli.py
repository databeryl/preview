from datetime import timedelta

from sitegen import manifest as mf
from sitegen.cli import cmd_build, cmd_messages, cmd_prune, cmd_suppress, cmd_verify
from sitegen.messages import FIELDS, read_rows, write_rows
from tests.conftest import fixture_csv

C = fixture_csv("coaching")


def _m(cfg, d="coaching"):
    return mf.load(cfg.manifest(d))["leads"]


def test_build_messages_verify(cfg, coaching):
    assert cmd_build(cfg, coaching, C) == 0
    assert (cfg.docs / ".nojekyll").exists()
    assert any((cfg.docs / "assets" / "core").glob("agency-logo-*.jpg"))
    assert any((cfg.docs / "assets" / "coaching").glob("theme-*.css"))
    assert len([p for p in cfg.docs.glob("*/index.html")]) == 3          # 3 valid leads, 2 rejects
    assert len(read_rows(cfg.rejects("coaching"))) == 2
    assert cmd_messages(cfg, coaching, C, "hinglish") == 0
    rows = read_rows(cfg.sheet("coaching"))
    assert [r["sr_no"] for r in rows if r["wa_link"]] == ["2", "1"]      # 4.8*log10(1501) > 5*log10(31)
    assert cmd_verify(cfg, coaching) == 0


def test_build_only(cfg, coaching):
    cmd_build(cfg, coaching, C, only=["1"])
    assert len(list(cfg.docs.glob("*/index.html"))) == 1


def test_suppress_blocks_rebuild(cfg, coaching):
    cmd_build(cfg, coaching, C)
    cmd_messages(cfg, coaching, C, "en")
    slug = _m(cfg)["2"]["slug"]
    assert cmd_suppress(cfg, coaching, "2") == 0
    assert not (cfg.docs / slug).exists()
    cmd_build(cfg, coaching, C)
    assert not (cfg.docs / slug).exists()
    row = next(r for r in read_rows(cfg.sheet("coaching")) if r["sr_no"] == "2")
    assert row["status"] == "stop" and row["wa_link"] == ""
    assert cmd_verify(cfg, coaching) == 0


def test_prune(cfg, coaching):
    t0 = mf.now_utc() - timedelta(days=30)
    cmd_build(cfg, coaching, C, now=t0)
    cmd_messages(cfg, coaching, C, "en")
    rows = read_rows(cfg.sheet("coaching"))
    for r in rows:
        if r["sr_no"] == "1":
            r.update(status="sent", sent_at="2026-11-01")
    write_rows(cfg.sheet("coaching"), rows, FIELDS)
    now = mf.now_utc()
    cmd_prune(cfg, coaching, 14, now=now)
    m = _m(cfg)
    assert m["1"]["page"] and m["1"]["status"] == "sent"                  # sent pages are never pruned
    assert m["2"]["status"] == "pruned" and not (cfg.docs / m["2"]["slug"]).exists()
    rows = read_rows(cfg.sheet("coaching"))
    for r in rows:
        if r["sr_no"] == "1":
            r["status"] = "declined"
    write_rows(cfg.sheet("coaching"), rows, FIELDS)
    cmd_prune(cfg, coaching, 14, now=now)
    assert _m(cfg)["1"]["page"]
    cmd_prune(cfg, coaching, 14, now=now + timedelta(days=15))
    assert _m(cfg)["1"]["status"] == "pruned"
    cmd_build(cfg, coaching, C)                                           # pruned pages are not rebuilt
    assert not (cfg.docs / m["2"]["slug"]).exists()
    assert cmd_verify(cfg, coaching) == 0


def test_build_refuses_reused_sr_no(cfg, coaching, tmp_path, capsys):
    cmd_build(cfg, coaching, C)
    newcsv = tmp_path / "new.csv"
    newcsv.write_text(C.read_text("utf-8").replace("Anand Tuition Classes", "Totally New Academy"), "utf-8")
    assert cmd_build(cfg, coaching, newcsv) == 2
    assert "Sr 1: was 'Anand Tuition Classes'" in capsys.readouterr().out
    assert cmd_build(cfg, coaching, newcsv, accept_renames=True) == 0


def test_wrong_domain_warning(cfg, coaching, capsys):
    cmd_build(cfg, coaching, fixture_csv("food"))
    out = capsys.readouterr().out
    assert "looks like food, not coaching" in out
