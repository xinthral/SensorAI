# Sprints

Each sprint opens with a design Q&A and closes with tests against a budget. Task IDs refer to the [WBS](WBS.md).

## How a sprint runs

1. **Design Q&A.** Settle the open design questions, confirm the scope and agree on the budget. No implementation starts before this is done.
2. **Build.** Complete the sprint's work packages.
3. **Budget test.** Measure every budget line and record the result, including misses.
4. **Close.** If every line passes, tick the work packages in the WBS. For each miss, choose one: fix it now, carry it over as a named task, or change the budget and record why.

A budget is a set of measurable limits: speed, memory, training steps or success rate. It is fixed at the Q&A so it can't drift to match the result. Gates G1–G4 cannot be carried over: the next sprint waits until they pass or the plan changes.

## Sprint plan

Budgets are proposals until that sprint's Q&A confirms them.

| Sprint | Work | Questions for the Q&A | Proposed budget |
|---|---|---|---|
| S1 Foundation | 1.1–1.4 | Which 26.x version? Python tooling? Message layout? | Mod and Python builds pass in CI in ≤ 10 min; a sample message survives a Java–Python round trip unchanged |
| S2 Lockstep and bridge | 2.1, 2.3 | Where to hook the tick loops? What happens on timeout? | 10,000 steps with no client/server tick drift; bridge overhead ≤ 2 ms per step; recovers from a disconnect |
| S3 Speed | 2.2, 2.6, **G1** | How to cut rendering? How many instances? | ≥ 100 decisions/s in total; ≤ 4 GB RAM per instance; 1-hour run without a hang or memory growth |
| S4 Senses and movement | 2.4, 3.1, 3.2, 3.4, 3.7 | Ray count and range? Mouse bins? What does a lesson area look like? | Sensing ≤ 5 ms per step; soft reset ≤ 1 s; still ≥ 100 decisions/s; no hidden blocks in the overlay |
| S5 ML environment | 3.6, 4.1–4.4, 5.1 | Config format? How are tasks defined? | Every exploit test passes; no event or telemetry field in the observation; random baseline recorded for C0 and C1 |
| S6 Trainer | 5.2–5.5 | Network size? Memory length? Which reference environment? | PPO solves both practice tests on 3 of 3 seeds; ≤ 2^22 parameters and ≤ 8 GB GPU memory; ≥ 100 decisions/s including learning; 30-minute trial in the real game |
| S7 First win | 2.5, 6.1, **G2** | When to switch to natural terrain? | C1 gate in 3 of 3 runs within 5M decisions each, C0 still ≥ 90%; scores on natural terrain and times to a log recorded; 20 new worlds in a row |
| S8 GUI control | 3.3, 3.5 | Cursor speed? How are slots represented? | A scripted agent turns logs into a wooden pickaxe in ≥ 95% of 100 starts, using only the action space; reported slots and cursor match the real screen; one training run still passes C0 and C1 |
| S9 Crafting | 6.2, **G3**; 3.8 and 6.3 if needed | Starting inventories? When do we switch to demos? | C2–C4 gates within 20M decisions |
| S10 Iron | 6.4, **G4** | How to chain lessons? How to stage night survival? | C5–C7 gates within 50M decisions; earlier stages stay within 10 points of their gates |
| S11 Full game | 6.5 | Episode length? Which seeds are held out? | Median advancements per life beats the S10 agent on held-out seeds |

At 100 decisions/s, 5M decisions take about 14 hours, 20M about 2.3 days and 50M about 5.8 days of continuous running.

## Sprint log

Copy this for each sprint.

```
### S? Name
Decisions:      question -> answer, and why
Budget agreed:  metric, limit, how it is measured
Results:        metric, limit, measured, pass or miss
Misses:         fix now | carry over as task | change budget, and why
```

### S1 Foundation

**Status:** closed 2026-12-22. All four budget lines passed, with no misses to carry over.

**Decisions**

| Question | Answer | Why |
|---|---|---|
| Minecraft version | 26.4.1 | Newest release; Fabric API, Sodium, Lithium and FerriteCore have stable builds for it |
| Fabric versions | Loader 0.20.1, Fabric API 0.170.1+26.4.1, Loom 1.20.2 | Latest releases on 2026-12-22; confirmed to build and launch together |
| Python tooling | uv with a lockfile, Python 3.12 | Reproducible training runs |
| Message layout | Packed arrays, one per property | 576 rays per step; loads almost directly into NumPy |
| Block, item and entity types | Numbers, with a number-to-name table sent once at connection | Keeps each step small |
| CI | GitHub Actions; Ruff and pytest for Python | Repo is hosted on GitHub |
| Java package | `io.github.xinthral.sensorai` | Matches the repo owner |

Packed arrays are little-endian and row by row from the top left. Vision uses `uint16` type, `float32` distance and `uint8` light.

**Budget agreed**

| # | Metric | Limit | How it is measured | Result |
|---|---|---|---|---|
| 1 | Mod and Python builds in CI | Both pass, ≤ 10 min | GitHub Actions run time | **Pass:** 1 min 7 s; mod 63 s, Python 11 s ([run](https://github.com/xinthral/SensorAI/actions/runs/51135121983)) |
| 2 | Java → Python → Java round trip | Sample message unchanged | Automated test comparing every field | **Pass:** every field equal, locally and in CI (`roundTripTest`) |
| 3 | Game launches with the empty mod | Mod listed as loaded, no crash | Client launch log | **Pass:** reached the title screen with `sensorai 0.1.0` loaded, exited cleanly (`launch-test.ps1`) |
| 4 | Fresh clone builds | One documented command per project | Clone to an empty folder, run each command | **Pass:** both commands succeeded (`fresh-clone.ps1`); Gradle and uv download caches were already warm |

### S2 Lockstep and bridge

**Status:** design Q&A done 2026-12-22; closed 2026-12-22. All five budget lines passed, with no misses to carry over.

**Decisions**

| Question | Answer | Why |
|---|---|---|
| Branch flow | Sprint branch → `development`; → `testing` when the budget passes; → `production` at gates G1–G4 | Claude opens pull requests, the owner merges them |
| Tick order | Strict turns: client, then server, then the client applies the results | Most repeatable and easiest to debug |
| Python stops responding | After 30 seconds, release inputs, drop the connection, stay frozen until Python reconnects and resets | Nothing happens to the agent while the trainer is down |
| Tick speed | No 20-per-second wait in lockstep | Lockstep replaces it, and 10,000 steps would otherwise take 33 minutes |
| Connection | The mod listens on localhost port 5555, configurable; lockstep is off until Python first connects | The game stays playable with the mod installed |

**Budget agreed**

| # | Metric | Limit | How it is measured | Result |
|---|---|---|---|---|
| 1 | Tick drift | Client and server tick counts match exactly over 10,000 steps | The game's own tick counters, checked every step | **Pass:** 0 bad steps; 42,020 ticks each |
| 2 | Bridge overhead | ≤ 2 ms per step, median | Python's round-trip time minus the time the mod spent running the game, with a full-size vision payload | **Pass:** 0.35 ms median, 0.47 ms at the 99th percentile |
| 3 | Recovery | A new episode completes after Python is killed | Kill the process mid-episode, reconnect, reset, step | **Pass:** new episode ran 100 steps; the world stayed frozen in between |
| 4 | Repeatability | Same seed and actions give the same position and health | Two separate game launches on a flat world | **Pass:** 500 steps identical, including fall damage, even though one game was paused before its agent connected |
| 5 | Speed | ≥ 25 decisions/s on one instance with normal rendering | Wall-clock time over the 10,000 steps | **Pass:** 178.8 decisions/s |

Measured with `sprint2-budget.ps1` on an RTX 3080 PC. A step takes about 3.4 ms to run its four ticks and 1.2 ms waiting for a frame to draw. The 30-second silence rule was also tested, shortened to 5 seconds.

**Problems found and fixed**

| Problem | Fix |
|---|---|
| Switching lockstep on could hang the server in its normal wait | The clock override starts only once the server reaches the gate |
| A game paused before the agent connected lost one server tick | Ticking starts the frame after lockstep switches on, once the pause has cleared |
| An episode could start before the terrain arrived, leaving the player hanging in the air | Reset waits for the terrain, then places the player again |

**Limits to remember**

- The speed is without real sensing, which arrives in S4, and in an empty flat world. It does not replace gate G1.
- Repeatability is proven only on a flat world without mobs.
- Movement and camera inputs work. Attack, use, items and menus are still to come (3.4, 3.5).
- An agent dying mid-episode is handled but not yet tested in a real game. Add this to the S4 budget.
- The trainer must not go silent for over 30 seconds mid-episode, for example during a long PPO update. Raise `sensorai.timeoutSeconds` if needed.

### S3 Speed

**Status:** closed 2026-12-22. All four budget lines passed, including gate G1.

**Decisions**

| Question | Answer | Why |
|---|---|---|
| Test world | Normal terrain with mobs | The most honest number for gate G1 |
| Drawing | Off during training, with a watch mode for any one game | The agent never needs the picture |
| World distance | 8 chunks loaded, 6 simulated; the agent can see at most 128 blocks | Enough to spot landmarks, much lighter than 16 and 12 |
| Number of games | Measure 1, 2, 4, 6 and 8, then leave about two cores for training | The CPU has 8 cores, and each game keeps about one busy |
| Lithium mod | Keep only if at least 10% faster and still repeatable | Avoids a dependency without a clear gain |

**Budget agreed**

| # | Metric | Limit | How it is measured | Result |
|---|---|---|---|---|
| 1 | Speed (gate G1) | ≥ 100 decisions/s in total | All games together, normal world with mobs | **Pass:** 204 decisions/s on average over 1 hour with 4 games; 90 in the slowest half-minute |
| 2 | Memory | ≤ 4 GB RAM per game | Largest working set during the 1-hour run | **Pass:** 2.31 GB |
| 3 | Stability | 1 hour without a hang or growing memory | Memory trend after warm-up, every reply on time | **Pass:** 735,724 steps and 2,128 deaths, no drift; peak memory 2.28 GB in the middle third, 2.31 GB in the last; slowest reply 0.7 s |
| 4 | Still correct | Sprint 2 drift and repeatability checks pass | `sprint2-budget.ps1` with drawing off | **Pass:** no drift over 10,000 steps; 500 steps identical across two launches |

Lines 1–3 were measured with `sprint3-budget.ps1 soak`, using random movement.

**Number of games: 4.** That gives about 90% of the top speed and leaves CPU for training. Short runs on new terrain, from `sprint3-budget.ps1 sweep`:

| Games | Decisions/s in total | CPU |
|---|---|---|
| 1 | 79 | 15% |
| 2 | 117 | 23% |
| **4** | **162** | **44%** |
| 6 | 182 | 53% |
| 8 | 177 | 70% |

**Limits to remember**

- Vision is still blank and the agent only moves at random. Re-measure G1 in S4, once sensing adds its cost.
- Memory still rose slightly at the end of the hour (2.28 to 2.31 GB). Watch it during multi-day training.
- Repeatability is still proven only on a flat world without mobs.
- Lithium was not tested and is not used. The gate passed without it.
- The F9 key was not pressed in a test. Both watching speeds were tested through the `sensorai.watch` setting: 4.9 steps/s in real time (5 expected) and 82 at full speed.
- The 30-second silence limit is easy to hit when several games wait on each other. Decide in S4 or S5 whether to raise it.

### S4 Senses and movement

**Status:** closed 2026-12-22. All six budget lines passed.

**Decisions**

| Question | Answer | Why |
|---|---|---|
| Vision rays | 32×18, packed closer near the crosshair and wider at the edges | Better aim at no extra cost |
| See-through blocks | Each ray reports the first surface and the first solid thing behind it | A player sees through water, glass and gaps in leaves |
| Darkness | Below a brightness limit, a ray reports "dark" with no type or distance | Fair to a human player, and gives torches a purpose |
| Turning | 11 choices per axis: 0, ±1, ±3, ±8, ±20 and ±45 degrees per decision | Fine enough to aim at a block, few enough to learn quickly |
| First lesson area | Flat, fenced grass with trees at random spots; natural terrain once the agent does well | Easy to learn and quick to reset |
| Silence limit | 5 minutes instead of 30 seconds | Room for long training updates; the world stays frozen anyway |
| Debug overlay | One coloured dot per ray on the game view, plus a panel with body readings and inputs | Makes hidden-block leaks easy to spot |

The see-through and darkness decisions change the message format, so the schema version goes up. The spec and schema are updated together during the build.

**Budget agreed**

| # | Metric | Limit | How it is measured | Result |
|---|---|---|---|---|
| 1 | Sensing time | ≤ 5 ms per step, median | Timed inside the mod, on normal terrain | **Pass:** 0.88 ms; 2.45 ms at the 99th percentile |
| 2 | Soft reset | ≤ 1 s, median | Python's wait for the first observation, in the lesson area | **Pass:** 27 ms; slowest of 60 was 144 ms. Nothing carried over, and the same seed always gave the same view |
| 3 | Speed (gate G1 again) | ≥ 100 decisions/s in total | Four games with sensing on, normal terrain with mobs | **Pass:** 157 decisions/s over 5 minutes |
| 4 | Human-fair vision | No hidden block or entity is ever reported | Automated test, plus a look at the overlay | **Pass:** 55,296 rays in 120 natural views matched the game's own ray casting; all closed-room checks passed |
| 5 | Controls | A scripted agent chops a tree | Only the agent's own controls, in the lesson area | **Pass:** 20 of 20 lessons, 33 steps (median) |
| 6 | Still correct | A clean new episode follows a mid-episode death; Sprint 2 checks pass | Death test in a real game, plus `sprint2-budget.ps1` | **Pass:** 191 deaths, nothing carried over, no drift; all Sprint 2 checks passed |

Measured with `sprint4-budget.ps1`, `launch-test.ps1` and `sprint2-budget.ps1`. The random agent in line 3 also digs, uses and drops items, which the Sprint 3 one didn't.

**Problems found and fixed**

| Problem | Fix |
|---|---|
| A mob waiting at spawn could hit the player before the agent's first decision | The player can't be hurt until the first observation is sent |
| A new life could pick up loot left at spawn | Every reset removes loose items and experience |
| The inventory key closed a screen and reopened it in the same step | Closing a screen uses up the key press |
| The lesson ground was sandstone, the test world's own top layer | The lesson area lays its own grass and dirt |

**Limits to remember**

- Line 3 ran for 5 minutes, not an hour. Memory with sensing on hasn't been measured over a long run.
- In natural worlds, a soft reset doesn't undo digging or remove mobs. That needs the hard reset (2.5).
- Entities are met at their hitbox, so a corner of one can be seen slightly before its body is.
- The agent can't tell which item a dropped item is, or see block states such as a crop's age.
- Only the open screen's type is reported, and nothing in it can be used until S8.
- The F8 key was not pressed in a test. The overlay was checked by switching it on from code.
- Repeatability is still proven only on flat worlds without mobs.

### S5 ML environment

**Status:** closed 2026-12-22. All six budget lines passed.

**Decisions**

| Question | Answer | Why |
|---|---|---|
| Config | One TOML file per lesson: area, success rule, time limit and reward values | Tuning needs no code, and runs are easy to compare |
| First target (C0) | A tree trunk: within reach, with the crosshair on a log | Leads straight into chopping |
| Time limit | 300 decisions, 1 game-minute | About nine times what the scripted agent needs |
| Hints for C1 | Getting closer to the nearest trunk, turning towards it, and mining progress | Moving away takes the reward back, so loops earn nothing |
| Moving to the next lesson | Only after a separate test of 100 episodes on held-out seeds | Stricter than trusting training scores |
| Random agent | Two: a new action every decision, and one that keeps each choice for a random while. The better score counts | The first alone almost never mines a log, so beating it proves little |
| Hard reset (2.5) | Moved from S11 to S7 | First needed when lessons move to natural terrain |

How often to run the separate test is a setting. Start with every 250,000 decisions: the test takes at most 30,000, so it costs about a tenth of the time.

**Budget agreed**

| # | Metric | Limit | How it is measured | Result |
|---|---|---|---|---|
| 1 | Reward exploits | Every known one has a passing test | Unit tests of the reward engine | **Pass:** 12 tests, in `test_rewards.py` and `test_environment.py` |
| 2 | Fair input | No event or telemetry can reach the agent's input | Automated test of the environment's observation | **Pass:** made-up events and telemetry changed nothing the agent sees |
| 3 | Correct events | Breaking, picking up, damage and death each reported exactly once | Scripted run in a real game | **Pass:** in two launches. Placing, dropping and screens too |
| 4 | Speed | ≥ 100 decisions/s in total | Four games through the learning environment, normal terrain with mobs | **Pass:** 185 decisions/s over 1 hour; 68 in the slowest half-minute |
| 5 | Baselines | Random and scripted scores recorded for C0 and C1 | 100 episodes each | **Pass:** see below |
| 6 | Long run | 1 hour, ≤ 4 GB per game, no hang or growing memory | As in S3, with sensing and the learning environment on | **Pass:** 666,540 steps, 2,122 deaths, no drift; at most 2.43 GB, and 2.34 GB in the last third |

Measured with `sprint5-budget.ps1` and `check-ml.ps1`. The Sprint 2 and Sprint 4 lesson checks and the hidden-block test also still pass.

**Scores to beat**, on held-out seeds, saved in [`baselines.json`](../ml/baselines.json):

| Agent | C0: walk to a tree | C1: chop a tree |
|---|---|---|
| Random, new action every decision | 45% | 0% |
| Random, keeps each choice for a while | 40% | 0% |
| Scripted lumberjack | 90%, 9 decisions (median) | 99%, 41 decisions (median) |

**Problems found and fixed**

| Problem | Fix |
|---|---|
| The game refused to start: a setting's name had slipped into the list of mixins | Corrected the list. The Sprint 5 test now stops at once if a game fails to start |
| The lumberjack scored 61% on C0, because it stopped to chop leaves while attacking was switched off | It walks on, and heads for the foot of the trunk |

**Worth knowing**

- **Dying unlocks an advancement.** In a 4-minute run with random agents, all 77 unlocks came from the hit that killed the player. None was rewarded.
- **"5× the random agent" adds nothing for C1**, since both random agents score 0%. The 80% gate decides.

**Limits to remember**

- One round in the 1-hour run took 9.3 seconds instead of the usual fraction of a second. The cause is unknown; it stayed well within the 5-minute limit.
- The scripted agent only just reaches C0's 90% gate. If training stalls just below it, check whether some of those lessons are harder than intended.
- Crafting events were first seen in a real game in S8. Smelting events haven't been yet; they need the furnace (S10).
- Rewards, hints and time limits are first guesses. Nothing has been trained with them.

### S6 Trainer

**Status:** closed 2026-12-23. All four budget lines passed.

**Decisions**

| Question | Answer | Why |
|---|---|---|
| Network size | About 4 million parameters, at most 2^22 (4,194,304) | Room for the crafting lessons, still light for the RTX 3080 |
| Memory | An LSTM trained on stretches of 215 decisions (43 seconds) | Covers a tree chop, about 40 decisions, several times over |
| Practice tests | First CartPole with its speeds hidden, then the fake tree world from S5 | The first proves the learning code and its memory; the second the full network and lesson rules |
| Watching the agent | One command plays a saved agent live in the game on a chosen seed, with the vision dots if wanted | No drawing cost during training and no video files |
| Test play | Random choices as in training, from a fixed random seed | Avoids endless loops, and scores what was trained |
| Checkpoints | Every 10 minutes, keeping the last 5, the best, and one per separate test | At most 10 minutes lost in a crash |

**Budget agreed**

| # | Metric | Limit | How it is measured | Result |
|---|---|---|---|---|
| 1 | Learns | CartPole with hidden speeds solved, and the C0 and C1 gates passed in the fake tree world | 3 of 3 random seeds each | **Pass:** CartPole on 3 of 3, within 221,184 decisions. Fake trees on 3 of 3, within 275,200: C0 100% each, C1 100%, 88% and 100% |
| 2 | Fits | ≤ 4,194,304 parameters; ≤ 8 GB GPU memory | Counted, and peak memory while training | **Pass:** 4,079,045 parameters; 0.60 GB with four real games, 2.03 GB with 16 fake ones |
| 3 | Speed | ≥ 100 decisions/s in total, including learning | Four real games training together | **Pass:** 269 decisions/s over 31 minutes |
| 4 | Real-game trial | 30 minutes of C0 without a crash or invalid numbers; logs and checkpoints saved | Four real games. Passing the lesson is S7's job | **Pass:** 502,240 decisions, 15,832 episodes, no crash |

Exact resuming and replays that match the test were offered as budget lines and not chosen. Both features are still built (5.4, 5.5), but they don't hold up the sprint.

Measured with `sprint6-budget.ps1`. The practice tests ran on the final code. The trial ran before the last two fixes below; afterwards, a short run of the final code in four real games also trained, stopped and continued correctly.

**A head start on Sprint 7:** in the trial, the agent already passed C0 in real Minecraft, with 100% on the separate test after 251,120 decisions (about 16 minutes). It then scored 0% on C1. That was with the old mining hint.

**Problems found and fixed**

| Problem | Fix |
|---|---|
| Learning to chop depended on luck: stopping early took the mining reward back, so beginners learned that mining is worth nothing | The mining hint pays for getting further than ever before in that life, and keeps it. It can't be farmed, and all three seeds then learned to chop |
| With no reward to follow in C1, the agent's choices grew more random and it unlearned how to aim | Smaller exploration bonus (0.003 → 0.001) and larger mining hint (0.2 → 0.5) |
| The "best" checkpoint was replaced by one that scored 0% on the next lesson | Passing a lesson now counts as the starting point for the next |
| The fake world was too slow to train in | Each trunk is drawn as one piece: three times faster |

The mining hint now differs from the S5 decision that moving away always takes a hint's reward back. Approaching and aiming still work that way.

**Limits to remember**

- The new mining hint is proven only in the fake world, which has no leaves, jumping or terrain.
- Three seeds is a small sample. Seed 1 passed C1 with 88%, close to the 80% gate.
- Two runs with the same seed don't match exactly, because the graphics card adds up numbers in varying order.
- Outside Windows, `pyproject.toml` installs PyTorch without graphics card support.

### S7 First win

**Status:** done 2026-12-23. The budget is met and gate G2 is passed.

**Decisions**

| Question | Answer | Why |
|---|---|---|
| Natural terrain | After gate G2: test the winning agent there and record the score. Training there becomes its own lesson later | One hard thing at a time |
| Patience | Stop and change something after 1 million decisions (about 1 hour) without progress on chopping | About five times what the fake world needed |
| Number of runs | 3 of 3, each from nothing with its own random seed | Shows that training works reliably, not just once |
| After a change | The count starts again: all three wins must use the same setup | Otherwise the result mixes setups |
| Fresh worlds | A new world every 20 lives or so, with each life in between starting at a different spot | Variety without waiting for a world every time |
| PC time | The owner gives the go-ahead before each training run | Each one keeps the PC busy for up to several hours |

**Budget agreed**

| # | Metric | Limit | How it is measured | Result |
|---|---|---|---|---|
| 1 | First win (gate G2) | C1 passed with ≥ 80% in 3 of 3 runs, each within 5 million decisions | Separate test: 100 episodes on held-out seeds, in real Minecraft | **Pass:** 100%, 100% and 100%, each after 502,240 decisions |
| 2 | Still walks to trees | ≥ 90% on C0 for each of the three final agents | Separate test after the run | **Pass:** 100%, 100% and 100% |
| 3 | Natural terrain | Scores recorded, no pass mark | All three final agents, both random agents and the lumberjack, 100 episodes each | **Recorded:** trained agents 20%, 35% and 27%; lumberjack 90%; random 0% |
| 4 | Time to a wood log | Recorded, no pass mark | See below | **Recorded:** see the tables below |
| 5 | New worlds | 20 in a row without a crash; ≤ 4 GB and no steady growth | One game | **Pass:** 2.51 GB at most, levels off |

Line 4 records three things:

- **Within an episode:** fastest and median game time from the start to a log, over the 100 test episodes.
- **Learning:** decisions and hours until each run collects its very first log.
- **Race:** the trained, scripted and random agents play the same 100 test seeds. For each seed, the fewest decisions wins.

How long a new world takes, and training speed, were offered as budget lines and not chosen. Both are still reported: a new world takes 7.1 s to load (median; slowest 17.8 s), the next life in the same world 0.73 s, and training ran at about 190 to 375 decisions/s.

**Training runs**

| Run | Seed | First log | Passed C1 after | C1 test | C0 test |
|---|---|---|---|---|---|
| `g2-run1` | 1 | 276,920 decisions, 0.29 h | 502,240 decisions, 0.50 h | 100%; fastest 4.2 s, median 7.2 s | 100% |
| `g2-run2` | 2 | 304,440 decisions, 0.33 h | 502,240 decisions, 0.51 h | 100%; fastest 4.2 s, median 6.0 s | 100% |
| `g2-run3` | 3 | 311,320 decisions, 0.34 h | 502,240 decisions, 0.52 h | 100%; fastest 4.2 s, median 5.8 s | 100% |

The separate test comes every 250,000 decisions and each lesson needs its own, so about 500,000 is the least any run can take.

**Low video settings:** from run 2 on, games start with the lowest video settings. With four games this used about 5.4 GB of memory instead of 6.3 GB, and about 80 MB less on the graphics card. Speed and start-up time stayed the same. The agent's observations were identical in 10 test episodes of 15 random decisions each, so the learning setup hasn't changed and run 1 still counts.

**Scores and race**

Every agent played the same 100 starts in each place. Times are game time from the start to a log, counting only successful episodes. "Won" is on how many starts the agent was the fastest; ties count for each agent in them.

| Agent | Flat: success | Fastest | Median | Won | Natural: success | Fastest | Median | Won | Deaths |
|---|---|---|---|---|---|---|---|---|---|
| `g2-run1` | 100% | 4.2 s | 7.2 s | 16 | 20% | 4.8 s | 11.5 s | 3 | 4 |
| `g2-run2` | 100% | 4.2 s | 6.2 s | 29 | 35% | 3.8 s | 5.6 s | 14 | 12 |
| `g2-run3` | 100% | 4.2 s | 5.6 s | 57 | 27% | 3.6 s | 6.8 s | 12 | 11 |
| Lumberjack | 99% | 4.4 s | 8.6 s | 7 | 90% | 3.8 s | 8.6 s | 68 | 2 |
| Random | 0% | – | – | 0 | 0% | – | – | 0 | 3 |
| Sticky random | 0% | – | – | 0 | 0% | – | – | 0 | 4 |

- **On the flat area**, the trained agents are faster than the scripted one.
- **In the wild**, they do far worse than the script, on terrain they never trained on. At least one of them succeeded on 47 of the 100 starts, but all three on only 7. Deaths happen only here.

Measured with `sprint7-budget.ps1`; the scores are in `ml/wild_scores.json`.

**Limits to remember**

- "Reliably chops a tree" holds for the flat practice area with oaks. Natural terrain needs its own lesson.
- The 100 natural starts come from only 5 worlds, because 20 lives share each one. Per world, a trained agent succeeded on 0 to 12 of the 20 starts, so another set of worlds could give quite different scores.
- Why the agents fail or die in the wild hasn't been looked into.

### S8 GUI control

**Status:** done 2026-12-23. Every budget line passes.

**Decisions**

| Question | Answer | Why |
|---|---|---|
| Cursor movement | 11 choices per direction, as for turning the camera, measured in slots: none, a nudge, a third of a slot, 1, 3 or 6 slots each way | Most slots are 2–3 decisions away, and the controls stay the same size |
| Seeing slots | A list. Each slot gives its item, count, wear and distance from the cursor, and the same small network part reads every slot | Works for any screen, and fits within the 2^22 parameter limit |
| Recipe book | Not used for now; the agent places items in the grid itself. It is a fallback if Sprint 9 gets stuck | Less to build and see. People use the book too, so it would still be fair |
| Recording human play (3.8) | Only if crafting stalls in Sprint 9 | The first lessons were learned without demos |
| Screens | Inventory and crafting table. Furnace and chest follow in Sprint 10 | All that C2 to C4 need |

**Budget agreed**

| # | Metric | Limit | How it is measured | Result |
|---|---|---|---|---|
| 1 | Crafting | ≥ 95% of 100 different starts | A scripted player starts with logs, makes planks, sticks and a table, places and opens it, and crafts a wooden pickaxe. It uses only the agent's controls and senses | **Pass:** 100 of 100; median 42 decisions, fastest 41 |
| 2 | Only what a person sees | Slots, items and cursor match the real screen in every check; nothing is reported while no screen is open | Compared with the game's own screen during the crafting test | **Pass:** 0 wrong in 6,355 pictures with 31,240 items, and nothing reported in 2,941 moments without a screen |
| 3 | First lessons still learnable | One training run passes C0 and C1 | From nothing, with the changed senses. The owner gives the go-ahead first | **Pass:** both 100% in the separate tests, after 502,240 decisions |

Speed with screens open, and reaching any slot within 4 decisions, were offered as budget lines and not chosen. Both are still reported:

- **Speed:** 246 decisions/s from 4 games, resets included, with a screen open 88% of the time.
- **Reaching a slot:** 3 decisions at most and 2 in the median, from the middle of the screen or from any other slot.

**Training run `s8-check`** (seed 1, 0.55 hours):

- **Chopping:** 100% of 100 test starts; fastest 3.8 s, median 5.6 s of game time.
- **Walking:** 100% of 100 test starts.
- **First log:** after 301,000 decisions, 0.35 hours.
- **Deaths:** none, in training or tests.

This is in line with the three Sprint 7 runs, so the new senses and controls did no visible harm. It is only one run.

Measured with `sprint8-budget.ps1`. The comparison also covers a player who clicks at random. Four reporting errors put in on purpose were all caught.

**Found along the way:** the first full test scored 98%. In the two failed starts, a short oak two blocks away diagonally had a leaf at head height over the player. That made the player crawl, and from there every block placed in front would have landed on the player. Lesson areas now keep trees further from the start. This changes a few of the C0 and C1 starts, so scores from before and after aren't on exactly the same 100 starts.

**Limits to remember**

- The script shows that crafting is possible with these controls, not that the agent can learn it. That is Sprint 9.
- Sprint 7's trained agents don't load in the new network, which has an extra part for screens.
- Only the inventory and the crafting table were tested. Furnaces and chests follow in Sprint 10.
