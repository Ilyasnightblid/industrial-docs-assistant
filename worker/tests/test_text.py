from worker_service.text import code_tokens, with_code_tokens


def test_equipment_codes_become_single_tokens():
    assert code_tokens("Pompe P-204 et chariot CH-01") == ["p204", "ch01"]


def test_text_without_code_is_unchanged():
    assert with_code_tokens("aucun code ici") == "aucun code ici"


def test_token_is_appended_after_the_original_text():
    assert with_code_tokens("joint de la P-204 ?") == "joint de la P-204 ? p204"
