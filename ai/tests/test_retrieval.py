from ai_service.calibrate import best_threshold
from ai_service.evaluate import is_hit, p95
from ai_service.search import reciprocal_rank_fusion


def test_rrf_favours_items_found_by_both_searches():
    assert reciprocal_rank_fusion([["a", "b"], ["b", "c"]]) == ["b", "a", "c"]


def test_threshold_separates_the_two_groups():
    threshold, accuracy = best_threshold([0.6, 0.7], [0.3, 0.4])
    assert threshold == 0.5 and accuracy == 1.0


def test_hit_needs_the_document_and_the_page():
    question = {"expected_document": "a.pdf", "expected_page": 2}
    passage = {"filename": "a.pdf", "page_start": 1, "page_end": 1}
    assert not is_hit(question, [passage])
    assert is_hit(question, [{**passage, "page_end": 2}])


def test_p95():
    assert p95(list(range(1, 101))) == 95
