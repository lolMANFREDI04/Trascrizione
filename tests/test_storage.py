def test_settings_roundtrip(data_dir):
    from trascrizione.core import storage
    assert storage.get_settings()["theme"] == "dark"
    storage.update_settings({"theme": "light"})
    assert storage.get_settings()["theme"] == "light"
    # patch parziale non azzera le altre chiavi
    assert storage.get_settings()["default_language"] == "auto"


def test_prompts_crud(data_dir):
    from trascrizione.core import storage
    p = storage.save_prompt("asr", "Medico", "Termini: paziente, anamnesi")
    assert p["id"] and p["kind"] == "asr"
    assert len(storage.list_prompts("asr")) == 1

    storage.save_prompt("asr", "Medico", "Aggiornato", id=p["id"])
    assert storage.list_prompts("asr")[0]["text"] == "Aggiornato"

    storage.delete_prompt(p["id"])
    assert storage.list_prompts("asr") == []


def test_prompt_kinds_separati(data_dir):
    from trascrizione.core import storage
    storage.save_prompt("asr", "A", "x")
    storage.save_prompt("rework", "B", "y")
    assert len(storage.list_prompts("asr")) == 1
    assert len(storage.list_prompts("rework")) == 1


def test_slug_collision(data_dir):
    from trascrizione.core import storage
    a = storage.save_prompt("asr", "Stesso Nome", "1")
    b = storage.save_prompt("asr", "Stesso Nome", "2")
    assert a["id"] != b["id"]
