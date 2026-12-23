import json

import pytest

from sensorai.curriculum import DECISIONS_BETWEEN_TESTS, RECENT, Curriculum
from sensorai.evaluation import HELD_OUT, Score

C0, C1 = "c0_find_tree", "c1_chop_tree"


def score(lesson, success):
    return Score(lesson, 100, success, 50, 0, 0)


def play(curriculum, lesson, success_rate):
    for i in range(RECENT):
        curriculum.record({"lesson": lesson, "success": i < success_rate * RECENT})


def test_training_results_alone_never_advance():
    curriculum = Curriculum({C1: 0.0})
    play(curriculum, C0, 1.0)
    assert curriculum.current.name == C0


def test_a_passed_test_advances():
    curriculum = Curriculum({C1: 0.0})
    assert not curriculum.tested(score(C0, 0.89), 1)
    assert curriculum.current.name == C0
    assert curriculum.tested(score(C0, 0.9), 2)
    assert curriculum.current.name == C1
    assert curriculum.tested(score(C1, 0.8), 3)
    assert curriculum.finished == (len(curriculum.lessons) == 2)
    with pytest.raises(ValueError):
        curriculum.tested(score("other", 1), 4)


def test_beating_the_random_agent_is_needed_too():
    curriculum = Curriculum({C1: 0.18})
    curriculum.tested(score(C0, 1), 1)
    assert not curriculum.tested(score(C1, 0.85), 2)
    assert curriculum.tested(score(C1, 0.9), 3)
    with pytest.raises(ValueError):
        Curriculum({})


def test_tests_are_due_at_intervals():
    curriculum = Curriculum({C1: 0.0})
    assert not curriculum.test_due(DECISIONS_BETWEEN_TESTS - 1)
    assert curriculum.test_due(DECISIONS_BETWEEN_TESTS)
    curriculum.tested(score(C0, 0), DECISIONS_BETWEEN_TESTS)
    assert not curriculum.test_due(DECISIONS_BETWEEN_TESTS + 1)


def test_earlier_lessons_are_repeated_and_held_out_seeds_are_not_used():
    curriculum = Curriculum({C1: 0.0})
    assert {curriculum.assign().lesson.name for _ in range(100)} == {C0}
    curriculum.tested(score(C0, 1), 1)
    episodes = [curriculum.assign() for _ in range(2000)]
    assert 0.15 < sum(e.lesson.name == C0 for e in episodes) / 2000 < 0.25
    assert all(0 <= e.seed < HELD_OUT for e in episodes)


@pytest.mark.parametrize(("rate", "scale"), [(0.3, 1), (0.5, 1), (0.7, 0.5), (0.9, 0), (1, 0)])
def test_hints_fade_as_success_rises(rate, scale):
    curriculum = Curriculum({C1: 0.0})
    assert curriculum.hint_scale(curriculum.current) == 1
    play(curriculum, C0, rate)
    assert curriculum.hint_scale(curriculum.current) == pytest.approx(scale)


def test_resuming_continues_the_same_way():
    first = Curriculum({C1: 0.0})
    first.tested(score(C0, 1), 5)
    play(first, C0, 0.6)
    second = Curriculum({C1: 0.0}, seed=9)
    second.load_state_dict(json.loads(json.dumps(first.state_dict())))
    assert [first.assign() for _ in range(20)] == [second.assign() for _ in range(20)]
    assert second.test_due(10) == first.test_due(10)
