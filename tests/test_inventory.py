from djlib.inventory import make_key, norm, parse

WAV = 80_000_000


def test_catalogue_folder_and_mix():
    e = parse("./Wavs/Label Box/01 Singles/Tidy 106T - Hyperlogic - U Got The Love/"
              "Hyperlogic - U Got The Love (Sub Junkies Remix).wav", WAV)
    assert (e.kind, e.catno, e.release) == ("track", "Tidy 106T", "Hyperlogic - U Got The Love")
    assert (e.artist, e.title, e.mix) == ("Hyperlogic", "U Got The Love", "Sub Junkies Remix")


def test_year_from_folder_and_no_mix():
    e = parse("./Wavs/Cheeky/Cheeky Tracks Releases 2016 A - K/Curve Pusher & Disco Dubz - Last Night.wav", WAV)
    assert (e.year, e.artist, e.title, e.mix) == ("2016", "Curve Pusher & Disco Dubz", "Last Night", "")


def test_series_prefix_in_filename():
    e = parse("./Wavs/Box/Tidy M - MILKED/M3 - Hyperlogic - U Got The Love (Bulletproofs Sabotage Remix).wav", WAV)
    assert (e.catno, e.artist, e.title) == ("M3", "Hyperlogic", "U Got The Love")


def test_kinds():
    assert parse("./Wavs/A/._Artist - Title.wav", 4096).kind == "sidecar"
    assert parse("./Wavs/A/Live Set - Someone.wav", 700_000_000).kind == "mix"
    assert parse("./Wavs/A/Library Samples/Basslines/Bass One Shot.wav", 200_000).kind == "sample"
    assert parse("./Wavs/A/cover.jpg", 1000).kind == "other"


def test_keys_ignore_punctuation_and_original_mix_wording():
    assert norm("Don_t Cross  The Line") == norm("Don't Cross The Line")
    assert make_key("A & B", "Title", "Original Mix") == make_key("A and B", "Title", "")


def test_leading_number_in_artist_name_is_kept():
    e = parse("./Wavs/Cheeky/Releases 2017/2 Bald Men - Pushin Harder.wav", WAV)
    assert e.artist == "2 Bald Men"
    e = parse("./Wavs/Box/Release/01. Artist - Title (Original Mix).wav", WAV)
    assert e.artist == "Artist"
