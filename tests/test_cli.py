from datetime import timedelta

from sitegen import manifest as mf
from sitegen.cli import cmd_build, cmd_messages, cmd_prune, cmd_suppress, cmd_verify
from sitegen.messages import read_rows, write_rows, FIELDS


def _slug(cfg, sr):
    return mf.load(cfg.manifest_path)["leads"][sr]["slug"]


def test_build_messages_verify(cfg, capsys):
    assert cmd_build(cfg) == 0
    assert (cfg.docs / ".nojekyll").exists() and (cfg.docs / "assets" / "agency-logo.jpg").exists()
    assert len(list(cfg.docs.glob("*/index.html"))) == 3   # fixture: 3 valid leads, 2 rejects
    assert (cfg.out / "rejects.csv").read_text("utf-8").count("\n") == 3
    assert cmd_messages(cfg, "hinglish") == 0
    rows = read_rows(cfg.messages_path)
    assert [r["sr_no"] for r in rows if r["wa_link"]] == ["2", "1"]   # 4.8*log10(1501) > 5*log10(31)
    assert cmd_verify(cfg) == 0, capsys.readouterr().out


def test_build_only(cfg):
    cmd_build(cfg, only=["1"])
    assert len([p for p in cfg.docs.glob("*/index.html") if p.parent.name != "assets"]) == 1


def test_suppress_blocks_rebuild(cfg):
    cmd_build(cfg)
    cmd_messages(cfg, "en")
    slug = _slug(cfg, "2")
    assert cmd_suppress(cfg, "2") == 0
    assert not (cfg.docs / slug).exists()
    cmd_build(cfg)
    assert not (cfg.docs / slug).exists()
    row = next(r for r in read_rows(cfg.messages_path) if r["sr_no"] == "2")
    assert row["status"] == "stop" and row["wa_link"] == ""
    assert cmd_verify(cfg) == 0


def test_prune(cfg):
    t0 = mf.now_utc() - timedelta(days=30)
    cmd_build(cfg, now=t0)
    cmd_messages(cfg, "en")
    rows = read_rows(cfg.messages_path)
    for r in rows:
        if r["sr_no"] == "1":
            r.update(status="sent", sent_at="2026-11-01")
    write_rows(cfg.messages_path, rows, FIELDS)
    now = mf.now_utc()
    cmd_prune(cfg, 14, now=now)
    m = mf.load(cfg.manifest_path)["leads"]
    assert m["1"]["page"] and m["1"]["status"] == "sent"            # sent: kept
    assert m["2"]["status"] == "pruned" and not (cfg.docs / m["2"]["slug"]).exists()
    # declined recently -> kept until N days pass
    rows = read_rows(cfg.messages_path)
    for r in rows:
        if r["sr_no"] == "1":
            r["status"] = "declined"
    write_rows(cfg.messages_path, rows, FIELDS)
    cmd_prune(cfg, 14, now=now)
    assert mf.load(cfg.manifest_path)["leads"]["1"]["page"]
    cmd_prune(cfg, 14, now=now + timedelta(days=15))
    assert mf.load(cfg.manifest_path)["leads"]["1"]["status"] == "pruned"
    cmd_build(cfg)                                                   # pruned not rebuilt
    assert not (cfg.docs / m["2"]["slug"]).exists()
    assert cmd_verify(cfg) == 0


def test_build_refuses_reused_sr_no(cfg, tmp_path, capsys):
    cmd_build(cfg)
    src = cfg.leads_csv.read_text("utf-8").replace("Anand Tuition Classes", "Totally New Academy")
    newcsv = tmp_path / "new.csv"
    newcsv.write_text(src, "utf-8")
    cfg.leads_csv = newcsv
    assert cmd_build(cfg) == 2
    assert "Sr 1: was 'Anand Tuition Classes'" in capsys.readouterr().out
    assert cmd_build(cfg, accept_renames=True) == 0
