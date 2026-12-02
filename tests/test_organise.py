from djlib.organise import choose_catno, clean_stem, plan

M = dict(label="Tidy Trax", release="U Got the Love", date="1996", release_artist="Hyperlogic",
         source="musicbrainz")


def test_vinyl_number_from_file_beats_cd_or_promo_issue():
    assert choose_catno("TIDY 106T2", "TIDY106CD") == "TIDY106T2"
    assert choose_catno("TIDY 235T", "Tidy235TPR") == "TIDY235T"
    assert choose_catno("", "Tidy235TPR;TIDY235T") == "TIDY235T"
    assert choose_catno("VCRHHA 008", "193;VCR193") == "VCR193"


def test_archive_or_unrelated_file_number_is_ignored():
    assert choose_catno("TIDYBOYSHD 171", "TIDY171T") == "TIDY171T"
    assert choose_catno("KIT007DC", "UNTIDY050") == "UNTIDY050"


def test_clean_stem():
    assert clean_stem("F17 - Signum - Just Do It (Trap Two Remix)") == "Signum - Just Do It (Trap Two Remix)"
    assert clean_stem("Hyper Deejays - Don_t Stop Movin (Remix) (2)") == "Hyper Deejays - Don't Stop Movin (Remix)"
    assert clean_stem("Lisa Lashes - What Can You Do For Me_ (BK Tough Dub)") == "Lisa Lashes - What Can You Do For Me? (BK Tough Dub)"


def test_matched_track_path():
    p = plan("Hyperlogic - U Got The Love (Ulysses 31 Remix)", {"cat": "TIDY 106T2", "date": "1996"},
             [dict(M, catno="TIDY106CD")])
    assert p.path == "Tidy Trax/[TIDY106T2] U Got the Love (1996)/Hyperlogic - U Got The Love (Ulysses 31 Remix)"
    assert not p.flags


def test_original_beats_compilation_from_any_source():
    tags = {"album": "Producer Showcase, Vol. 1: Adam M", "label": "Hard Dance Coalition", "date": "2015"}
    found = dict(label="Flashpoint Records", catno="FPR038", release="A-Class", date="2009-03-01", source="discogs")
    p = plan("Adam M - A-Class (Original Mix) 2", tags, [found])
    assert p.path == "Flashpoint Records/[FPR038] A-Class (2009)/Adam M - A-Class (Original Mix)"


def test_first_appearance_on_compilation_is_accepted():
    bp = dict(label="Tidy", catno="TIDYHHB004", release="Hard House Bible 4", date="2024-03-01", source="beatport")
    p = plan("Sol Ray, Captain Tinrib - Attack Of The 50ft DJ (Extended Mix)", {}, [bp])
    assert not p.flags and p.catno == "TIDYHHB004" and p.first_on_compilation


def test_distributor_label_and_missing_catno_filled_from_other_sources():
    tags = {"album": "It's Time", "label": "Glamzoo", "date": "2016", "cat": ""}
    bp = dict(label="Tidy Trax", catno="TIDY269T", release="It's Time", date="2016-07-25", source="beatport")
    p = plan("Tidy DJs - It's Time (Original Mix)", tags, [bp])
    assert (p.label, p.catno, p.date) == ("Tidy Trax", "TIDY269T", "2016-07-25")


def test_only_no_evidence_goes_to_review():
    p = plan("Somebody - Something", {}, [])
    assert p.flags and p.path.startswith("_Needs review/")


def test_feat_moves_from_title_to_artist_and_extended_is_the_original():
    found = dict(label="Garuda", catno="GARUDA035D", release="Concrete Angel", date="2012-02-13",
                 source="discogs", duration_confirmed=True, mix="Original Mix")
    tags = {"label": "Gareth Emery", "cat": "ARDI 3627", "album": "Concrete Angel", "date": "2012"}
    p = plan("Gareth Emery, Christina Novelli - Concrete Angel feat. Christina Novelli (Extended Mix)",
             tags, [found])
    assert p.path == ("Garuda/[GARUDA035D] Concrete Angel (2012)/"
                      "Gareth Emery feat. Christina Novelli - Concrete Angel (Original Mix)")


def test_extended_mix_kept_when_that_is_the_release_name():
    bp = dict(label="Vicious Circle Recordings", catno="VCR391", release="Room Service",
              date="2025-03-14", source="beatport")
    p = plan("Alex Calver, G.W.R. - Room Service (Extended Mix)", {}, [bp])
    assert p.mix == "Extended Mix"
