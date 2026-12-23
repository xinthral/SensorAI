import pytest

from sensorai import lessons

VALID = """
title = "Test"
max_decisions = 100
[rewards]
death = -5.0
health_lost = -0.05
time = -0.001
"""


def test_every_lesson_file_is_valid():
    assert [x.name for x in lessons.stages()][:2] == ["c0_find_tree", "c1_chop_tree"]
    assert lessons.load("free_play").task_id == 0


def test_a_lesson_becomes_a_reset_request():
    request = lessons.load("c1_chop_tree").reset_request(seed=7)
    assert (request.seed, request.task_id, request.area.size, request.area.trees) == (7, 2, 24, 6)
    assert not lessons.load("free_play").reset_request(1).HasField("area")


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (("max_decisions = 100", "max_decisions = 3000"), "half the death penalty"),
        (("max_decisions", "surprise = 1\nmax_decisions"), "unknown setting surprise"),
        (("time = -0.001", "time = -0.001\nbonus = 1"), "unknown setting bonus"),
        (("max_decisions", 'disabled = ["fly"]\nmax_decisions'), "no control is called 'fly'"),
        (("death = -5.0", "death = 5.0"), "must not be positive"),
        (("time = -0.001", "time = -0.001\nfirst = { 'mined x' = 1 }"), "'mined x' is not"),
        (("max_decisions", "stage = 0\nmax_decisions"), "needs a gate"),
    ],
)
def test_mistakes_are_refused(change, message):
    lessons.parse("test", VALID)
    with pytest.raises(ValueError, match=message):
        lessons.parse("test", VALID.replace(*change))


def test_lives_share_natural_worlds():
    lesson = lessons.load("natural_trees")
    assert lesson.task_id == lessons.load("c1_chop_tree").task_id
    assert lesson.reset_request(5).start.tree_within == 16
    worlds = [lesson.world_of(seed) for seed in range(1_000_000, 1_000_100)]
    assert len(set(worlds)) == 5 and worlds == sorted(worlds)
    assert lessons.load("c1_chop_tree").world_of(7) is None


def test_a_lesson_can_start_with_items():
    request = lessons.load("craft_pickaxe").reset_request(1)
    assert {x.item: x.count for x in request.items}["minecraft:oak_log"] == 4
    with pytest.raises(ValueError, match="1 to 64"):
        lessons.parse("test", VALID + '[items]\n"minecraft:dirt" = 65\n')
