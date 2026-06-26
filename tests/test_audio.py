def test_validate_ok(tmp_path):
    from trascrizione.core import audio
    f = tmp_path / "a.mp3"; f.write_bytes(b"x")
    assert audio.validate(str(f))["ok"] is True


def test_validate_bad_ext(tmp_path):
    from trascrizione.core import audio
    f = tmp_path / "a.txt"; f.write_bytes(b"x")
    r = audio.validate(str(f))
    assert r["ok"] is False and "formato" in r["error"].lower()


def test_validate_missing():
    from trascrizione.core import audio
    assert audio.validate("nope.mp3")["ok"] is False
