"""The agent's network: senses in, a preference for every control choice and a value estimate out.

    encoder (what is seen now) -> LSTM (memory) -> choices, value

All inputs and outputs start with two dimensions: time, then game.
"""

from typing import NamedTuple

import numpy as np
import torch
from torch import nn

from sensorai import controls
from sensorai.lessons import stages
from sensorai.observations import BODY, COLUMNS, MAX_ADVANCEMENTS, MAX_EFFECTS, ROWS, SLOTS
from sensorai.v0 import sensorai_pb2 as pb

MAX_PARAMETERS = 2**22
MEMORY = 512
TYPE_NUMBERS = 16  # how many learned numbers describe each block, item or entity type
HOTBAR = 9
MAX_TASKS = 32

State = tuple[torch.Tensor, torch.Tensor]


class TableSizes(NamedTuple):
    """How many types the game has. A saved network only fits games with the same ones."""

    vision: int
    items: int
    screens: int

    @classmethod
    def of(cls, game: pb.HelloReply) -> "TableSizes":
        return cls(len(game.vision_types), len(game.item_types), len(game.screen_types))


class ActorCritic(nn.Module):
    """`encoder` turns observations into `encoder.width` numbers. `sizes`: choices per control."""

    def __init__(self, encoder: nn.Module, sizes: np.ndarray, memory: int = MEMORY):
        super().__init__()
        self.encoder = encoder
        self.memory = nn.LSTM(encoder.width, memory)
        self.choices = nn.Linear(memory, int(np.sum(sizes)))
        self.value = nn.Linear(memory, 1)
        for name, weights in self.memory.named_parameters():
            if "weight" in name:
                nn.init.orthogonal_(weights)
            else:
                nn.init.zeros_(weights)
        # Start out close to random play, whatever is seen.
        nn.init.orthogonal_(self.choices.weight, 0.01)
        nn.init.zeros_(self.choices.bias)
        nn.init.orthogonal_(self.value.weight, 1.0)
        nn.init.zeros_(self.value.bias)
        # Where each choice goes in a table with one row per control.
        rows = np.repeat(np.arange(len(sizes)), sizes)
        columns = np.concatenate([np.arange(size) for size in sizes])
        self.table = (len(sizes), int(np.max(sizes)))
        self.register_buffer("places", torch.tensor(rows * self.table[1] + columns), False)

    def begin(self, games: int) -> State:
        """Empty memory."""
        shape = (1, games, self.memory.hidden_size)
        device = self.places.device
        return torch.zeros(shape, device=device), torch.zeros(shape, device=device)

    def forward(
        self,
        observations: dict[str, torch.Tensor],
        masks: torch.Tensor,
        started: torch.Tensor,
        state: State,
    ) -> tuple[torch.Tensor, torch.Tensor, State]:
        """Returns log-probabilities (time, game, control, choice), values and the new memory.

        Memory is cleared for games whose episode has `started` with that observation.
        """
        time, games = started.shape
        flat = {name: x.flatten(0, 1) for name, x in observations.items()}
        encoded = self.encoder(flat).view(time, games, -1)
        # The LSTM runs in one go between the moments where any episode starts.
        cuts = [0, *(started[1:].any(1).nonzero()[:, 0] + 1).tolist(), time]
        remembered = []
        for begin, end in zip(cuts, cuts[1:], strict=False):
            keep = (~started[begin]).float().view(1, games, 1)
            state = (state[0] * keep, state[1] * keep)
            part, state = self.memory(encoded[begin:end], state)
            remembered.append(part)
        x = torch.cat(remembered)
        logits = self._spread(self.choices(x).masked_fill(~masks, -1e9), -1e9)
        return logits.log_softmax(-1), self.value(x)[..., 0], state

    def _spread(self, flat: torch.Tensor, empty: float) -> torch.Tensor:
        """From one long row of choices to one row per control."""
        table = flat.new_full((*flat.shape[:-1], self.table[0] * self.table[1]), empty)
        table[..., self.places] = flat
        return table.view(*flat.shape[:-1], *self.table)

    def parameter_count(self) -> int:
        return sum(p.numel() for p in self.parameters())


class SenseEncoder(nn.Module):
    """Combines everything in `observations.space()`."""

    def __init__(self, tables: TableSizes):
        super().__init__()
        self.types = nn.Embedding(tables.vision, TYPE_NUMBERS)
        self.items = nn.Embedding(tables.items, TYPE_NUMBERS)
        self.screens = nn.Embedding(tables.screens, TYPE_NUMBERS)
        self.tasks = nn.Embedding(MAX_TASKS, TYPE_NUMBERS)
        channels = 2 * TYPE_NUMBERS + 3
        self.vision = nn.Sequential(
            _scaled(nn.Conv2d(channels, 64, 3, padding=1)),
            nn.ReLU(),
            _scaled(nn.Conv2d(64, 96, 3, stride=2, padding=1)),
            nn.ReLU(),
            _scaled(nn.Conv2d(96, 96, 3, stride=2, padding=1)),
            nn.ReLU(),
            nn.Flatten(),
            _scaled(nn.Linear(96 * _quarter(ROWS) * _quarter(COLUMNS), 384)),
            nn.ReLU(),
        )
        self.slots = nn.Sequential(_scaled(nn.Linear(TYPE_NUMBERS + 2, 32)), nn.ReLU())
        self.inventory = nn.Sequential(_scaled(nn.Linear(32 * SLOTS + HOTBAR, 64)), nn.ReLU())
        rest = len(BODY) + MAX_EFFECTS + MAX_ADVANCEMENTS + 3 * TYPE_NUMBERS
        self.rest = nn.Sequential(_scaled(nn.Linear(rest, 128)), nn.ReLU())
        self.width = 384 + 64 + 128

    def forward(self, seen: dict[str, torch.Tensor]) -> torch.Tensor:
        front = self.types(seen["vision_type"]).permute(0, 3, 1, 2)
        back = self.types(seen["vision_back_type"]).permute(0, 3, 1, 2)
        # Most of what matters is near, so spread short distances out.
        near = seen["vision"].sqrt()
        vision = self.vision(torch.cat([front, back, near], 1))

        slots = torch.cat([self.items(seen["item_type"]), seen["item"].transpose(1, 2)], -1)
        held = nn.functional.one_hot(seen["selected_slot"][:, 0].long(), HOTBAR).float()
        inventory = self.inventory(torch.cat([self.slots(slots).flatten(1), held], 1))

        rest = self.rest(
            torch.cat(
                [
                    seen["body"],
                    seen["effects"],
                    seen["advancements"],
                    self.types(seen["crosshair_type"][:, 0]),
                    self.screens(seen["screen"][:, 0]),
                    self.tasks(seen["task"][:, 0]),
                ],
                1,
            )
        )
        return torch.cat([vision, inventory, rest], 1)


def build(tables: TableSizes) -> ActorCritic:
    """The network that plays Minecraft."""
    assert len(stages()) < MAX_TASKS
    network = ActorCritic(SenseEncoder(tables), controls.SIZES)
    if network.parameter_count() > MAX_PARAMETERS:
        raise ValueError(f"{network.parameter_count():,} parameters; at most {MAX_PARAMETERS:,}")
    return network


def _quarter(size: int) -> int:
    """Size after two convolutions that each halve it."""
    return ((size + 1) // 2 + 1) // 2


def _scaled(layer: nn.Module) -> nn.Module:
    nn.init.orthogonal_(layer.weight, 2**0.5)
    nn.init.zeros_(layer.bias)
    return layer
