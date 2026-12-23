import numpy as np

from sensorai import controls, lessons
from sensorai.agents import Lumberjack, RandomAgent, StickyRandomAgent
from sensorai.evaluation import evaluate, held_out_seeds
from sensorai.fake import FakeGame
from sensorai.v0 import sensorai_pb2 as pb

C1 = lessons.load("c1_chop_tree")


def masks(*disabled):
    return np.stack([controls.allowed(pb.Observation(), disabled)] * 2)


def test_random_agent_uses_every_allowed_choice_and_no_other():
    agent, mask = RandomAgent(0), masks("inventory", "hotbar")
    actions = np.concatenate([agent.act({}, mask, np.zeros(2, bool)) for _ in range(500)])
    used = [set(column.tolist()) for column in actions.T]
    expected = [set(range(size)) for size in controls.SIZES]
    for name in ("inventory", "hotbar"):
        expected[list(controls.GROUPS).index(name)] = {0}
    assert used == expected


def test_sticky_agent_keeps_most_choices_until_a_new_episode():
    agent, mask = StickyRandomAgent(0), masks()
    before = agent.act({}, mask, np.ones(2, bool))
    kept = 0
    for _ in range(200):
        after = agent.act({}, mask, np.zeros(2, bool))
        kept += (after == before).mean() / 200
        before = after
    assert 0.9 < kept < 0.97
    fresh = agent.act({}, mask, np.array([True, False]))
    assert (fresh[0] == before[0]).mean() < (fresh[1] == before[1]).mean()


def test_evaluation_counts_every_seed_once():
    games = [FakeGame() for _ in range(3)]
    score = evaluate(games, C1, Lumberjack(games[0].game), held_out_seeds(10))
    assert (score.episodes, score.success, score.deaths) == (10, 1.0, 0)
    alone = evaluate(games[:1], C1, Lumberjack(games[0].game), held_out_seeds(10))
    assert alone == score
