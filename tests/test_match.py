from djlib.inventory import parse
from djlib.match import Catalogue, catno_key, mix_key

ROWS = [
    dict(title="U Got the Love (Sub Junkies remix)", artist="Hyperlogic", catno="TIDY 106T",
         release="U Got the Love", date="1997", rg_type="Single", rg_sec=""),
    dict(title="U Got the Love (Sub Junkies remix)", artist="Hyperlogic", catno="TIDYCD001",
         release="Some Best Of", date="2004", rg_type="Album", rg_sec="Compilation"),
    dict(title="Last Night", artist="Curve Pusher & Disco Dubz", catno="CHEEKY123",
         release="Last Night", date="2016-03-01", rg_type="Single", rg_sec=""),
]


def test_keys():
    assert catno_key("Tidy 106T") == catno_key("TIDY106T") == catno_key("TIDY 0106T")
    assert mix_key("Original Mix") == mix_key("") == "original"
    assert mix_key("Stimulant DJ's Remix") == mix_key("Stimulant DJs remix")


def test_prefers_original_release_and_confirms_catno():
    e = parse("./Wavs/Box/Tidy 106T - Hyperlogic - U Got The Love/"
              "Hyperlogic - U Got The Love (Sub Junkies Remix).wav", 80_000_000)
    m = Catalogue(ROWS).match(e)
    assert m.status == "matched" and m.row["catno"] == "TIDY 106T"


def test_match_without_catno_and_unmatched():
    cat = Catalogue(ROWS)
    e = parse("./Wavs/Cheeky/Releases 2016/Curve Pusher & Disco Dubz - Last Night.wav", 80_000_000)
    assert cat.match(e).status == "matched"
    e = parse("./Wavs/Cheeky/Releases 2016/Nobody - Not In The Catalogue.wav", 80_000_000)
    assert cat.match(e).status == "unmatched"


def test_compilation_only_goes_to_review():
    e = parse("./Wavs/Box/Hyperlogic - U Got The Love (Sub Junkies Remix).wav", 80_000_000)
    m = Catalogue(ROWS[1:2]).match(e)
    assert m.status == "review" and "compilation" in m.reason


def test_label_archive_sets_are_never_the_release():
    archive = dict(title="U Got the Love (Sub Junkies remix)", artist="Hyperlogic", catno="TIDYHDD01",
                   release="Tidy Boys HDD", date="2019", rg_type="Album", rg_sec="", format="Hard Drive",
                   release_id="hdd")
    e = parse("./Wavs/Box/Tidy 106T - Hyperlogic - U Got The Love/"
              "Hyperlogic - U Got The Love (Sub Junkies Remix).wav", 80_000_000)
    only_archive = Catalogue([archive]).match(e)
    assert only_archive.status == "review" and only_archive.row is None
    with_original = Catalogue([archive] + ROWS).match(e)
    assert with_original.status == "matched" and with_original.row["catno"] == "TIDY 106T"
