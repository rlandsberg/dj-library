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
             dict(M, catno="TIDY106CD"))
    assert p.path == "Tidy Trax/[TIDY106T2] U Got the Love (1996)/Hyperlogic - U Got The Love (Ulysses 31 Remix)"
    assert not p.flags


def test_unmatched_compilation_goes_to_review():
    p = plan("BK - Music For The People (Original Mix)",
             {"album": "Ultimate Hard House Anthems Volume 2", "label": "Riot! Recordings", "date": "2013"}, None)
    assert p.path.startswith("_Needs review/Riot! Recordings/")
