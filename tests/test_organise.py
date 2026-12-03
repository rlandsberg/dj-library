from djlib.organise import choose_catno, clean_stem, plan
from djlib.inventory import split_name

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


def test_same_recording():
    from djlib.organise import same_recording
    # cut-off file name, identical length
    assert same_recording("Fantastic", "Paul King's Twisted T", 547, "Fantastic", "Paul King's Twisted T Remix", 547)
    # spelling differences, identical length
    assert same_recording("Fu'k Da Beatz", "Lee Haslam Remix", 552, "Fu*k Da Beatz", "Lee Haslam Remix", 552)
    assert same_recording("Nuclear Shower", "Benedict Bros Remix", 406, "Nuclear Shower", "Benedict Brothers Remix", 406)
    # a radio edit carrying the original's ID
    assert not same_recording("Black Is Black", "Radio Edit", 218, "Black Is Black", "Original Mix", 430)
    # an unrelated track at a similar length
    assert not same_recording("Into You", "Original Edit", 245, "Eins Zwei Polizei", "Remix", 246)


def test_truncated_file_name_takes_the_confirmed_title_and_mix():
    bp = dict(label="Vicious Circle Recordings", catno="VCRUSB001", release="Odyssey", date="2016",
              source="beatport", title="Fantastic", mix="Paul King's Twisted Tekk Remix",
              artists="Paul King", duration_confirmed=True)
    p = plan("Paul King - Fantastic (Paul King's Twisted T", {}, [bp])
    assert p.title == "Fantastic" and p.mix == "Paul King's Twisted Tekk Remix"


def test_cut_off_mix_name_still_matches():
    from djlib.organise import same_recording
    from djlib.inventory import split_name
    a, t, m, _ = split_name(clean_stem("Ali Wilson & Matt Smallwood - Samba (tenpm R"))
    assert (t, m) == ("Samba", "tenpm R")
    assert same_recording(t, m, 480, "Samba", "Tenpm Remix", 480.4)
    assert same_recording("Base Graffiti Tetra", "Original Mix", 400, "Tetra", "Original Mix", 400)


def test_cut_off_original_mix():
    from djlib.organise import tidy_mix
    assert tidy_mix("Or") == tidy_mix("Origina") == "Original Mix"
    assert tidy_mix("Orbital Remix") == "Orbital Remix"


def test_normalize_label():
    from djlib.organise import normalize_label
    known = {"NineNineNine": 7, "NineNineNine Recordings": 7, "Neonate": 7, "Neonate Recordings": 4,
             "Vicious Circle Recordings": 459}
    assert normalize_label("Armind (Armada)") == "Armind"
    assert normalize_label("Tidy") == normalize_label("Tidy Trax (imprint)") == "Tidy Trax"
    assert normalize_label("TDV") == normalize_label("TdV Records") == "TdV Records"
    assert normalize_label("Neonate Recordings", known) == "Neonate"
    assert normalize_label("Vicious Circle", known) == "Vicious Circle Recordings"
    assert normalize_label("Not On Label (Pants & Corset)") == "Not On Label"


def test_outside_source_beats_old_tags_even_if_later():
    tags = {"album": "Something", "label": "Glamzoo", "cat": "GZ001", "date": "1999"}
    arch = dict(label="Tidy Trax", catno="TIDY141T2", release="Bits and Pieces", date="", source="label archive")
    p = plan("Artemesia - Bits and Pieces (UK Gold Remix)", tags, [arch])
    assert p.label == "Tidy Trax" and p.catno == "TIDY141T2" and p.basis == "label archive"


def test_same_artist_and_invisible_marks():
    from djlib.organise import same_artist
    assert same_artist("Coley & Cobi", "Coley, Cobi")
    assert not same_artist("Coley & Cobi", "Sundance, Moonman")
    assert same_artist("Brainbashers", "Brain Bashers")
    a, t, m, _ = split_name(clean_stem("Coley & Cobi ‎– Sundance"))
    assert (a, t) == ("Coley & Cobi", "Sundance")


def test_archive_only_track_is_its_own_release():
    arch = dict(label="Vicious Circle Recordings", catno="VCRUSB001",
                release="Odyssey - The Complete Paul King Collection (USB)", date="2016", source="musicbrainz")
    p = plan("Overload - Bass Please (Original Mix)", {}, [arch])
    assert p.path == "Vicious Circle Recordings/Bass Please (2016)/Overload - Bass Please (Original Mix)"


def test_label_suffix_in_file_name():
    a, t, m, _ = split_name(clean_stem("THM012 - 12 Inch Thumpers - Don_t Cross The Line (Paul Glazby Remix) - 12 Inch Thumpers"))
    assert (a, t, m) == ("12 Inch Thumpers", "Don't Cross The Line", "Paul Glazby Remix")


def test_archive_beats_old_tags_and_release_names_are_tidied():
    tags = {"album": "Perfect Stranger", "label": "Columbia", "date": "2008"}
    arch = dict(label="Vicious Circle Recordings", catno="", release="Odyssey - The Complete Paul King Collection",
                date="", source="label archive", compilation=True)
    p = plan("Paul King vs Valex - Music Is My Life (Original Mix)", tags, [arch])
    assert p.label == "Vicious Circle Recordings" and p.album == "Music Is My Life"
    from djlib.organise import clean_release
    assert clean_release("Coley & Cobi – Sundance : Kickin' Hard", "Coley & Cobi") == "Sundance / Kickin' Hard"
    assert clean_release("Don_t Cross The Line", "x") == "Don't Cross The Line"
