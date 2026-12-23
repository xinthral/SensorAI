import inspect

import numpy as np
import pytest
from google.protobuf.descriptor import FieldDescriptor
from gymnasium.utils.env_checker import check_env

from sensorai import lessons, observations
from sensorai.agents import Lumberjack, RandomAgent
from sensorai.controls import NOTHING, choices
from sensorai.environment import Assignment, Episode, SensorAIEnv, SensorAIVectorEnv
from sensorai.fake import FakeGame
from sensorai.v0 import sensorai_pb2 as pb

C0, C1 = lessons.load("c0_find_tree"), lessons.load("c1_chop_tree")
FREE = lessons.load("free_play")
FORWARD = choices(move=1)


def same(first: dict, second: dict) -> bool:
    return first.keys() == second.keys() and all((first[k] == second[k]).all() for k in first)


# ---- Fair input: nothing hidden may reach the policy ----


def test_events_and_telemetry_never_change_what_the_policy_sees():
    game = FakeGame()
    plain, loaded = (Episode(list(game.game.vision_types)) for _ in range(2))
    reset = game.reset(plain.begin(Assignment(C1, 3)))
    loaded.begin(Assignment(C1, 3))
    other_reset = pb.ResetReply(observation=reset.observation, telemetry=noise(1))
    first, info = plain.began(reset)
    second, other_info = loaded.began(other_reset)
    assert same(first, second)
    assert (info["action_mask"] == other_info["action_mask"]).all()
    for i in range(20):
        reply = game.step(plain.request(FORWARD))
        other = pb.StepReply(
            observation=reply.observation,
            telemetry=noise(i),
            events=[
                pb.Event(tick=i, block_broken=pb.BlockEvent(block="minecraft:diamond_ore")),
                pb.Event(tick=i, screen_opened=pb.ScreenEvent(screen="minecraft:inventory")),
                pb.Event(tick=i, damage_taken=pb.DamageTaken(amount=i, source="minecraft:fall")),
            ],
            queue_nanos=i,
            game_nanos=i,
            sense_nanos=i,
        )
        a, b = plain.advance(reply), loaded.advance(other)
        assert same(a.observation, b.observation)
        assert (a.info["action_mask"] == b.info["action_mask"]).all()


def noise(i: int) -> pb.Telemetry:
    return pb.Telemetry(target_distance=i, target_angle=i, x=i, y=-i, z=i, seed=i, world_time=i)


def test_only_the_observation_message_is_turned_into_input():
    assert list(inspect.signature(observations.encode).parameters) == ["observation"]
    assert not {"Event", "Telemetry"} & contained(pb.Observation.DESCRIPTOR)


def contained(message) -> set[str]:
    """Names of all messages inside this one."""
    names = set()
    for field in message.fields:
        if field.type == FieldDescriptor.TYPE_MESSAGE:
            names |= {field.message_type.name} | contained(field.message_type)
    return names


# ---- Episodes ----


def test_follows_gymnasium_rules():
    check_env(SensorAIEnv(FakeGame(), C1), skip_render_check=True)


def test_same_seed_same_start():
    env = SensorAIEnv(FakeGame(), C1)
    first, other, again = (env.reset(seed=seed)[0] for seed in (1, 2, 1))
    assert same(first, again)
    assert not same(first, other)


@pytest.mark.parametrize("lesson", [C0, C1], ids=lambda x: x.name)
def test_lumberjack_succeeds(lesson):
    game = FakeGame()
    env, agent = SensorAIEnv(game, lesson), Lumberjack(game.game)
    for seed in range(5):
        seen, _ = env.reset(seed=seed)
        done = False
        while not done:
            seen, _, terminated, truncated, info = env.step(agent.choose(seen))
            done = terminated or truncated
        episode = info["episode"]
        assert terminated and episode["success"], seed
        assert episode["reward"] == pytest.approx(sum(episode["reward_parts"].values()))
        assert episode["reward"] > 0.5


def test_time_limit_is_a_truncation():
    env = SensorAIEnv(FakeGame(), C1)
    env.reset(seed=1)
    ends = [env.step(NOTHING)[2:4] for _ in range(C1.max_decisions)]
    assert ends[-1] == (False, True)
    assert not any(a or b for a, b in ends[:-1])


def test_death_ends_the_episode_without_success():
    game = FakeGame()
    env = SensorAIEnv(game, C1)
    env.reset(seed=1)
    game.strike(100)
    _, reward, terminated, truncated, info = env.step(NOTHING)
    assert terminated and not truncated
    assert reward < -5
    assert info["episode"]["death"] == "minecraft:generic"
    assert not info["episode"]["success"]


def test_hiding_ends_the_episode_early():
    env = SensorAIEnv(FakeGame(), FREE)
    env.reset(seed=1)
    for _ in range(FREE.max_decisions):
        *_, terminated, truncated, info = env.step(NOTHING)
        if terminated or truncated:
            break
    assert truncated and not terminated
    assert info["episode"]["decisions"] == FREE.max_idle_decisions


def test_disabled_controls_do_nothing():
    game = FakeGame()
    env = SensorAIEnv(game, C0)
    env.reset(seed=1)
    sent = env._episode.request(choices(attack=1, use=1, drop=1, hotbar=5, inventory=1, move=1))
    assert sent == pb.Action(move=1)


# ---- Several games ----


def test_games_stepped_together_match_games_stepped_alone():
    seeds = iter([1, 2, 3, *range(10, 1000)])
    lesson = C0
    together = SensorAIVectorEnv(
        [FakeGame() for _ in range(3)], lambda game: Assignment(lesson, next(seeds))
    )
    alone = [SensorAIEnv(FakeGame(), lesson) for _ in range(3)]
    observed, infos = together.reset()
    assert together.observation_space.contains(observed)
    singles = [env.reset(seed=i + 1)[0] for i, env in enumerate(alone)]
    agent = RandomAgent(0)
    live = np.ones(3, bool)
    for _ in range(lesson.max_decisions):
        for i in np.flatnonzero(live):
            assert same({k: v[i] for k, v in observed.items()}, singles[i])
        actions = agent.act(observed, infos["action_mask"], ~live)
        observed, rewards, terminated, truncated, infos = together.step(actions)
        for i in np.flatnonzero(live):
            seen, reward, *ended, info = alone[i].step(actions[i])
            assert rewards[i] == pytest.approx(reward, abs=1e-6)
            assert [terminated[i], truncated[i]] == ended
            singles[i] = seen
            if any(ended):
                live[i] = False
                assert same(infos["final_obs"][i], seen)
                assert infos["final_info"][i]["episode"] == info["episode"]
    assert not live.any()
