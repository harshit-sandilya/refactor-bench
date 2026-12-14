"""Behavioural tests for the survey statistics package (read-only)."""

import pytest

import responses
import survey_stats

SAMPLE = """respondent,question,score
r1,q_food,5
r2,q_food,4
r3,q_food,2
r1,q_wait,1
r2,q_wait,2
r3,q_wait,
r1,q_staff,4

r2,q_staff,4
r3,q_staff,4
"""


def test_parse_score_strips_whitespace():
    assert responses.parse_score(" 4 ") == 4


def test_parse_score_rejects_out_of_range():
    with pytest.raises(ValueError):
        responses.parse_score("7")


def test_parse_score_rejects_text():
    with pytest.raises(ValueError):
        responses.parse_score("great")


def test_read_answers_skips_header_blank_and_empty_cells():
    answers = responses.read_answers(SAMPLE)
    assert len(answers) == 8
    assert answers[0].respondent == "r1"
    assert answers[0].question == "q_food"
    assert answers[0].value == 5


def test_read_answers_rejects_wrong_column_count():
    with pytest.raises(ValueError):
        responses.read_answers("r1,q1\n")


def test_group_by_question_keeps_order():
    grouped = responses.group_by_question(responses.read_answers(SAMPLE))
    assert grouped == {"q_food": [5, 4, 2], "q_wait": [1, 2], "q_staff": [4, 4, 4]}


def test_mean_score_and_empty():
    assert survey_stats.mean_score([5, 4, 2]) == 3.67
    assert survey_stats.mean_score([]) == 0.0


def test_spread():
    assert survey_stats.spread([4, 4, 4]) == 0.0
    assert survey_stats.spread([1, 5]) == 2.0
    assert survey_stats.spread([3]) == 0.0


def test_distribution_includes_zero_points():
    assert survey_stats.distribution([5, 5, 2]) == {1: 0, 2: 1, 3: 0, 4: 0, 5: 2}


def test_net_agreement():
    assert survey_stats.net_agreement([5, 4, 2]) == 33.3
    assert survey_stats.net_agreement([3, 3]) == 0.0
    assert survey_stats.net_agreement([]) == 0.0


def test_coerce_scores_drops_bad_cells():
    assert survey_stats.coerce_scores(["3", 4, "x", None, 5.0]) == [3, 4, 5]


def test_summarize_fields():
    summary = survey_stats.summarize(SAMPLE)
    food = summary["q_food"]
    assert food.responses == 3
    assert food.mean == 3.67
    assert food.net == 33.3
    assert food.counts[5] == 1


def test_summary_interval_is_clamped():
    summary = survey_stats.summarize(SAMPLE)
    low, high = summary["q_food"].interval
    assert low == 1.94
    assert high == 5
    low, high = summary["q_wait"].interval
    assert low == 1
    assert high == 2.48


def test_single_answer_interval_collapses():
    summary = survey_stats.summarize("r1,q1,4\n")
    assert summary["q1"].interval == (4.0, 4.0)


def test_top_questions_ranking_and_skip():
    assert survey_stats.top_questions(SAMPLE) == ["q_staff", "q_food", "q_wait"]
    assert survey_stats.top_questions(SAMPLE, limit=1) == ["q_staff"]
    assert survey_stats.top_questions(SAMPLE, skip=["q_staff"]) == ["q_food", "q_wait"]


def test_top_questions_default_skip_not_shared():
    survey_stats.top_questions(SAMPLE)
    assert survey_stats.top_questions(SAMPLE, limit=2) == ["q_staff", "q_food"]


def test_report_rows_sorted_by_question():
    lines = survey_stats.report(SAMPLE).splitlines()
    assert [ln.split()[0] for ln in lines] == ["q_food", "q_staff", "q_wait"]
    assert lines[0].startswith("q_food   n=3   mean=3.67")
    assert "net=+33.3" in lines[0]


def test_report_empty_survey():
    assert survey_stats.report("") == ""
