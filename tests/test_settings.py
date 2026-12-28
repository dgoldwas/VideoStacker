import json

from vs import settings


def test_bad_values_fall_back_to_defaults(tmp_path):
    parsed = settings.parse({"mode": "sideways", "audio": "mix", "width": "99999", "height": "720", "theme_mode": "light", "accent": "nope"})
    assert parsed.mode == "stack" and parsed.audio == "mix"
    assert (parsed.width, parsed.height) == ("1920", "720")
    assert parsed.theme_mode == "Light" and parsed.accent == "Butter"


def test_round_trip(tmp_path):
    path = tmp_path / "VideoStacker" / "settings.json"
    original = settings.Settings(mode="stitch", resolution="custom", width="1280", height="720", accent="Sky")
    settings.save(original, path)
    assert settings.load(path) == original
    path.write_text("{not json", encoding="utf-8")
    assert settings.load(path) == settings.Settings()


def test_saving_leaves_window_places_and_unknown_values_alone(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"windows": {"main": {"x": 1}}, "later": 7, "accent": "Rose"}), encoding="utf-8")
    settings.save(settings.Settings(accent="Mint"), path)
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["windows"] == {"main": {"x": 1}} and saved["later"] == 7 and saved["accent"] == "Mint"
