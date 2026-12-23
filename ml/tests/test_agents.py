import numpy as np

from sensorai import controls, lessons
from sensorai.agents import Lumberjack, RandomAgent, StickyRandomAgent
from sensorai.evaluation import Score, evaluate, held_out_seeds, race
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


class Recorder(FakeGame):
    """Notes every reset, and lets natural lessons run in the fake world."""

    def __init__(self):
        super().__init__()
        self.requests = []

    def send_reset(self, request):
        self.requests.append(request)
        copy = pb.ResetRequest()
        copy.CopyFrom(request)
        copy.area.trees = 6
        super().send_reset(copy)


def test_new_worlds_are_made_only_when_needed():
    games = [Recorder() for _ in range(2)]
    lesson = lessons.load("natural_trees")
    score = evaluate(games, lesson, Lumberjack(games[0].game), held_out_seeds(60))
    assert score.success == 1
    for game, worlds in zip(games, ([50_000, 50_001], [50_001, 50_002]), strict=True):
        lives = [r for r in game.requests if r.seed < 2_000_000]
        assert len(lives) == 30
        made = [r.world_seed for r in lives if r.kind == pb.ResetRequest.KIND_HARD]
        assert made == worlds


def test_seeds_are_shared_evenly_between_games():
    games = [Recorder() for _ in range(4)]
    evaluate(games, C1, Lumberjack(games[0].game), held_out_seeds(8))
    first = [game.requests[0].seed for game in games]
    assert first == list(held_out_seeds(4))


def test_race_counts_the_quickest_on_each_seed():
    def score(*decisions):
        return Score("c1", 4, 0, None, 0, 0, None, dict(enumerate(decisions)))

    wins = race({"learned": score(10, 30, 20, None), "scripted": score(20, None, 20, None)})
    assert wins == {"learned": 3, "scripted": 1, "tied": 1, "nobody": 1}


def test_scores_note_the_fastest_success():
    game = FakeGame()
    score = evaluate([game], C1, Lumberjack(game.game), held_out_seeds(10))
    assert score.fastest == min(score.by_seed.values()) <= score.decisions
    assert list(score.by_seed) == list(held_out_seeds(10))
