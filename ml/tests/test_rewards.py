"""Every known way to cheat the rewards has a test here."""

import pytest

from sensorai import lessons
from sensorai.fake import DROP_ID, GRASS_ID, LOG_ID, VISION_TYPES
from sensorai.rewards import RewardEngine
from sensorai.v0 import sensorai_pb2 as pb

LOG = "minecraft:oak_log"
C1 = lessons.load("c1_chop_tree")
FREE = lessons.load("free_play")
ALL = [lessons.load(path.stem) for path in lessons.FOLDER.glob("*.toml")]

BROKEN = {"block_broken": pb.BlockEvent(block=LOG)}
PLACED = {"block_placed": pb.BlockEvent(block=LOG)}
PICKED_UP = {"item_picked_up": pb.ItemEvent(item=LOG, count=1)}
DEATH = {"death": pb.Death(cause="minecraft:mob_attack")}


def unlock(name="minecraft:adventure/root", depth=0):
    return {"advancement_unlocked": pb.AdvancementUnlocked(advancement=name, depth=depth)}


def engine(lesson, hint_scale=1.0, **state):
    result = RewardEngine(lesson, VISION_TYPES)
    start = step(**state)
    result.reset(
        pb.ResetReply(observation=start.observation, telemetry=start.telemetry), hint_scale
    )
    return result


def step(*events, dead=False, distance=None, angle=0.0, looking_at=0, progress=0.0):
    """A reply; give an event a tick of its own with (tick, event)."""
    timed = [e if isinstance(e, tuple) else (1, e) for e in events]
    telemetry = pb.Telemetry()
    if distance is not None:
        telemetry.target_distance, telemetry.target_angle = distance, angle
    crosshair = pb.Crosshair(type_id=looking_at, break_progress=progress)
    return pb.StepReply(
        events=[pb.Event(tick=tick, **e) for tick, e in timed],
        dead=dead,
        telemetry=telemetry,
        observation=pb.Observation(crosshair=crosshair),
    )


def total(parts):
    return sum(parts.values())


# ---- Exploits ----


def test_mining_the_same_log_again_pays_nothing():
    rewards = engine(C1)
    assert rewards.step(step(BROKEN))["first"] == 0.5
    assert "first" not in rewards.step(step(PLACED))
    assert "first" not in rewards.step(step(BROKEN))


def test_dropping_and_picking_up_pays_once():
    rewards = engine(FREE)
    assert rewards.step(step(PICKED_UP, PICKED_UP))["first"] == 1
    assert "first" not in rewards.step(step(PICKED_UP))


def test_unlocking_by_dying_pays_nothing():
    parts = engine(FREE).step(step(unlock(), DEATH, dead=True))
    assert "advancement" not in parts
    assert parts["death"] == -5


def test_unlocks_before_the_death_tick_still_count():
    parts = engine(FREE).step(step((1, unlock()), (3, DEATH), (4, unlock("late")), dead=True))
    assert parts["advancement"] == 10


@pytest.mark.parametrize("lesson", ALL, ids=lambda x: x.name)
def test_dying_early_is_worse_than_doing_nothing_to_the_end(lesson):
    rewards = engine(lesson)
    waiting = sum(total(rewards.step(step())) for _ in range(lesson.max_decisions))
    dying = total(engine(lesson).step(step(DEATH, dead=True)))
    assert dying <= 2 * waiting < 0


@pytest.mark.parametrize("round_trips", [1, 20])
def test_walking_to_the_tree_and_back_pays_nothing(round_trips):
    rewards = engine(C1, distance=20, angle=180)
    earned = 0.0
    for _ in range(round_trips):
        for distance, angle in [(15, 90), (5, 0), (1, 0), (5, 90), (20, 180)]:
            earned += total(rewards.step(step(distance=distance, angle=angle)))
    assert earned < 0


def test_starting_to_mine_over_and_over_pays_only_the_first_time():
    rewards = engine(C1, looking_at=LOG_ID)
    earned = []
    for progress in [0.3, 0.6, 0.9, 0] * 10:
        earned.append(rewards.step(step(looking_at=LOG_ID, progress=progress))["mining"])
    assert sum(earned) == pytest.approx(0.9 * C1.rewards.hints.mining)
    assert sum(earned[3:]) == 0


def test_mining_without_finishing_is_worth_less_than_the_lesson():
    rewards = C1.rewards
    assert rewards.hints.mining < rewards.success


def test_mining_a_log_by_hand_pays_a_little_each_decision():
    assert C1.rewards.hints.mining * 4 / 60 <= 0.05


def test_mining_something_else_pays_nothing():
    rewards = engine(C1, looking_at=GRASS_ID)
    for kind in (GRASS_ID, DROP_ID):
        assert rewards.step(step(looking_at=kind, progress=0.9))["mining"] == 0


def test_staying_close_pays_nothing():
    rewards = engine(C1, distance=2)
    assert rewards.step(step(distance=2))["approach"] < 0


def test_hints_are_taken_back_on_death():
    rewards = engine(C1, distance=20)
    near = rewards.step(step(distance=2))["approach"]
    assert rewards.step(step(DEATH, dead=True, distance=2))["approach"] < -near


def test_healing_pays_nothing():
    hurt = {"damage_taken": pb.DamageTaken(amount=4, source="minecraft:fall")}
    rewards = engine(FREE)
    assert rewards.step(step(hurt))["health"] == pytest.approx(-0.2)
    assert total(rewards.step(step({"food_eaten": pb.ItemEvent(item="minecraft:apple")}))) < 0


# Hiding forever is tested in test_environment.py, since the environment ends the episode.


# ---- Normal behaviour ----


def test_deeper_advancements_are_worth_more():
    rewards = engine(FREE)
    assert rewards.step(step(unlock("a", 0)))["advancement"] == 10
    assert rewards.step(step(unlock("b", 5)))["advancement"] == 15
    assert "advancement" not in rewards.step(step(unlock("a", 0)))


def test_a_new_life_earns_again():
    rewards = engine(C1)
    rewards.step(step(BROKEN))
    rewards.reset(pb.ResetReply())
    assert rewards.step(step(BROKEN))["first"] == 0.5


def test_walking_and_turning_towards_the_tree_pays_a_little():
    rewards = engine(C1, distance=10, angle=45)
    parts = rewards.step(step(distance=9, angle=0))
    assert 0 < parts["approach"] <= 0.05
    assert 0 < parts["aim"] <= 0.05


def test_faded_hints_pay_nothing():
    rewards = engine(C1, hint_scale=0, distance=10)
    assert set(rewards.step(step(distance=1))) == {"time"}
