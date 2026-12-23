# Scripts

Saved commands, kept here so nobody has to paste long ones into PowerShell. Run them from the repo root:

```
powershell -ExecutionPolicy Bypass -File .claude\scripts\check-ml.ps1
```

| Script | What it does |
|---|---|
| `check-ml.ps1` | Lints and tests the Python project |
| `check-mod.ps1` | Builds the mod and runs the Java–Python round trip |
| `launch-test.ps1` | Opens the game, checks that the mod loads and that vision never shows hidden blocks, closes it |
| `sprint2-budget.ps1 [-Steps 10000]` | Opens two games and runs the Sprint 2 budget test |
| `sprint3-budget.ps1 sweep` or `soak` | Speed with 1 to 8 games, or a long run (60 minutes by default) |
| `sprint4-budget.ps1 lesson` or `speed` | Resets and a scripted tree chopper, or four games with sensing on |
| `sprint5-budget.ps1 events`, `baselines` or `soak` | Event reports, scores to beat, or a long run (60 minutes by default) |
| `sprint6-budget.ps1 practice` or `trial` | The trainer's practice tests, or 30 minutes of training in four real games |
| `sprint7-budget.ps1 worlds`, `run` or `scores` | 20 new worlds in a row, one long training run, or races and scores on natural terrain |
| `sprint8-budget.ps1 craft` or `run` | A scripted player turns logs into a wooden pickaxe, or one long training run |
| `keep-awake.ps1` | Keeps the PC from sleeping while training or a budget test runs, then ends by itself |
| `fresh-clone.ps1 <new folder>` | Clones the committed state and builds both projects |

`common.ps1` holds shared setup and isn't run directly.
