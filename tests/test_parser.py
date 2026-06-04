from tennis_bot.parser import parse_match_request


def test_basic_request():
    result = parse_match_request("Tennis Sat 9am Tempelhof, need 3 more")
    assert result["day"] == "sat"
    assert result["time"] == "9am"
    assert result["spots_needed"] == 3


def test_no_spots_mentioned():
    result = parse_match_request("Anyone for tennis Sunday 7pm?")
    assert result["day"] == "sun"
    assert result["time"] == "7pm"
    assert result["spots_needed"] is None


def test_location_now_extracted():
    # Module 2 closed this gap: the venue is now extracted. We lock that in, so a
    # regression back to None fails the build. (Was test_location_not_yet_extracted.)
    result = parse_match_request("Tennis Sat 9am Tempelhof, need 3 more")
    assert result["location"] == "Tempelhof"
    assert result["court_fee"] is None
    assert result["headcount"] is None
