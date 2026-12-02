from vs import settings


def test_bad_values_fall_back_to_defaults(tmp_path):
    parsed = settings.parse({"mode": "sideways", "audio": "mix", "width": "99999", "height": "720", "theme_mode": "light", "accent": "nope", "geometry": 5})
    assert parsed.mode == "stack" and parsed.audio == "mix"
    assert (parsed.width, parsed.height) == ("1920", "720")
    assert parsed.theme_mode == "Light" and parsed.accent == "Butter" and parsed.geometry == ""


def test_round_trip(tmp_path):
    path = tmp_path / "VideoStacker" / "settings.json"
    original = settings.Settings(mode="stitch", resolution="custom", width="1280", height="720", accent="Sky")
    settings.save(original, path)
    assert settings.load(path) == original
    path.write_text("{not json", encoding="utf-8")
    assert settings.load(path) == settings.Settings()
