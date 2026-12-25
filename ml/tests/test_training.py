"""Fast checks of the learning code. scripts/practice.py checks that it really learns."""

import json

import numpy as np
import pytest
import torch

from sensorai import lessons, training
from sensorai.evaluation import Score, evaluate, held_out_seeds
from sensorai.fake import FakeGame
from sensorai.network import MAX_PARAMETERS, TableSizes, build
from sensorai.ppo import Batch, Settings, choose, picked
from sensorai.training import KEEP, Config, Trainer, load_agent

SMALL = Settings(stretch=16, stretches=2, epochs=1, minibatches=2)
SCORES = {"c1_chop_tree": 0.0}


@pytest.fixture(autouse=True)
def few_threads():
    torch.set_num_threads(2)


def trainer(folder, **config):
    games = [FakeGame() for _ in range(2)]
    given = Config(ppo=SMALL, test_episodes=2, **config)
    return Trainer(games, folder, given, SCORES, device="cpu")


def weights(which: Trainer) -> torch.Tensor:
    return torch.cat([p.detach().flatten() for p in which.learner.network.parameters()])


# ---- Network ----


def test_network_for_the_real_game_fits():
    # A few more types than Minecraft 26.4.1 has.
    assert build(TableSizes(1500, 1800, 40)).parameter_count() <= MAX_PARAMETERS


def test_whole_stretches_give_the_same_as_one_moment_at_a_time(tmp_path):
    """Also across the start of a new episode, where memory must be cleared."""
    learner = trainer(tmp_path).learner
    batch = learner.collect()
    batch.started[7, 0] = batch.started[11, 1] = True
    network, state = learner.network, batch.memories[0]
    with torch.no_grad():
        whole, values, _ = network(
            {k: x[:16] for k, x in batch.observations.items()},
            batch.masks[:16],
            batch.started[:16],
            state,
        )
        for t in range(16):
            one, value, state = network(
                {k: x[t : t + 1] for k, x in batch.observations.items()},
                batch.masks[t : t + 1],
                batch.started[t : t + 1],
                state,
            )
            torch.testing.assert_close(one[0], whole[t], atol=1e-4, rtol=1e-4)
            torch.testing.assert_close(value[0], values[t], atol=1e-4, rtol=1e-4)


def test_only_allowed_choices_are_made(tmp_path):
    learner = trainer(tmp_path).learner
    batch = learner.collect()
    disabled = [5, 6, 7, 8, 9]  # attack, use, drop, hotbar and inventory in C0
    assert not batch.actions[..., disabled].any()


# ---- Learning ----


def test_choices_follow_their_probabilities():
    log_probs = torch.tensor([[0.1, 0.2, 0.7]]).log()
    noise = torch.rand((20_000, 1, 3), generator=torch.Generator().manual_seed(0))
    drawn = choose(log_probs.expand(20_000, 1, 3), noise)[:, 0]
    shares = torch.bincount(drawn, minlength=3) / 20_000
    torch.testing.assert_close(shares, torch.tensor([0.1, 0.2, 0.7]), atol=0.01, rtol=0)
    actions = torch.tensor([[2]])
    assert picked(log_probs[None], actions).item() == pytest.approx(np.log(0.7), abs=1e-5)


def test_credit_stops_at_the_end_of_an_episode(tmp_path):
    learner = trainer(tmp_path).learner
    zeros = torch.zeros(3, 1)
    batch = Batch(
        *({}, None, None, None, None),
        values=zeros,
        rewards=torch.tensor([[0.0], [1.0], [5.0]]),
        done=torch.tensor([[False], [True], [False]]),
        memories=[],
        next_values=torch.tensor([10.0]),
    )
    discount, trace = SMALL.discount, SMALL.trace
    expected = [[discount * trace], [1.0], [5 + discount * 10]]
    torch.testing.assert_close(learner._advantages(batch), torch.tensor(expected))


# ---- Runs ----


def test_a_run_learns_logs_tests_and_saves(tmp_path):
    run = trainer(tmp_path, decisions_between_tests=128)
    before = weights(run)
    run.run(decisions=256)
    assert run.decisions == 256
    assert not torch.equal(before, weights(run))
    names = {path.stem for path in (tmp_path / "checkpoints").iterdir()}
    assert names == {"best", "test_128", "test_256", "step_000000000256"}
    described = json.loads((tmp_path / "config.json").read_text())
    assert described["config"]["ppo"]["stretch"] == 16
    assert described["parameters"] <= MAX_PARAMETERS
    assert list(tmp_path.glob("events.out.tfevents*"))


def test_best_is_the_agent_that_got_furthest(tmp_path, monkeypatch):
    run = trainer(tmp_path)
    c0, c1 = (x.name for x in run.curriculum.lessons[:2])
    results = iter([(c0, 0.5), (c0, 0.4), (c0, 1.0), (c1, 0.0), (c1, 0.1)])

    def fake_test(*_):
        lesson, success = next(results)
        return Score(lesson, 100, success, 1, 0, 0)

    monkeypatch.setattr(training, "evaluate", fake_test)
    kept = []
    for run.decisions in range(1, 6):
        run.test()
        path = tmp_path / "checkpoints" / "best.pt"
        kept.append(torch.load(path, weights_only=True)["decisions"])
    assert kept == [1, 1, 3, 3, 5]


def test_first_successes_are_noted_and_survive_a_restart(tmp_path):
    run = trainer(tmp_path)
    while "c0_find_tree" not in run.firsts:
        run.step()
    noted = dict(run.firsts)
    assert noted["c0_find_tree"]["decisions"] <= run.decisions
    assert 0 < noted["c0_find_tree"]["hours"] <= run.hours
    run.step()
    run.save()
    assert run.firsts == trainer(tmp_path).firsts == noted


def test_only_the_last_checkpoints_stay(tmp_path):
    run = trainer(tmp_path)
    for run.decisions in range(1, KEEP + 4):
        run.save()
    kept = sorted(int(p.stem[5:]) for p in (tmp_path / "checkpoints").iterdir())
    assert kept == list(range(4, KEEP + 4))


def test_a_stopped_run_continues_where_it_was(tmp_path):
    first = trainer(tmp_path)
    first.run(decisions=128)
    copies = [trainer(tmp_path, seed=0) for _ in range(2)]
    for copy in copies:
        assert copy.decisions == 128
        assert torch.equal(weights(copy), weights(first))
        assert copy.curriculum.state_dict() != trainer(tmp_path / "new").curriculum.state_dict()
        copy.step()
    # Both go on the same way, so everything that matters was saved.
    assert torch.equal(weights(copies[0]), weights(copies[1]))
    with pytest.raises(ValueError, match="other settings"):
        trainer(tmp_path, seed=5)


def test_a_saved_agent_repeats_its_test(tmp_path):
    run = trainer(tmp_path)
    run.step()
    path = run.save("best")
    game = FakeGame()
    scores = []
    for games in ([game], [FakeGame() for _ in range(3)]):
        agent, _ = load_agent(path, game.game, "cpu")
        lesson = lessons.load("c0_find_tree")
        scores.append(evaluate(games, lesson, agent, held_out_seeds(4)))
    assert scores[0].success == scores[1].success
    assert scores[0].reward == pytest.approx(scores[1].reward)


def test_a_checkpoint_from_another_version_is_refused(tmp_path):
    path = trainer(tmp_path).save()
    other = FakeGame()
    other.game.item_types.append("minecraft:new_item")
    with pytest.raises(ValueError, match="other item types"):
        load_agent(path, other.game, "cpu")
