from google.protobuf.internal import containers as _containers
from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class SchemaVersion(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    SCHEMA_VERSION_UNKNOWN: _ClassVar[SchemaVersion]
    SCHEMA_VERSION_CURRENT: _ClassVar[SchemaVersion]
SCHEMA_VERSION_UNKNOWN: SchemaVersion
SCHEMA_VERSION_CURRENT: SchemaVersion

class AgentMessage(_message.Message):
    __slots__ = ("hello", "reset", "step")
    HELLO_FIELD_NUMBER: _ClassVar[int]
    RESET_FIELD_NUMBER: _ClassVar[int]
    STEP_FIELD_NUMBER: _ClassVar[int]
    hello: Hello
    reset: ResetRequest
    step: Action
    def __init__(self, hello: _Optional[_Union[Hello, _Mapping]] = ..., reset: _Optional[_Union[ResetRequest, _Mapping]] = ..., step: _Optional[_Union[Action, _Mapping]] = ...) -> None: ...

class ModMessage(_message.Message):
    __slots__ = ("hello", "reset", "step", "error")
    HELLO_FIELD_NUMBER: _ClassVar[int]
    RESET_FIELD_NUMBER: _ClassVar[int]
    STEP_FIELD_NUMBER: _ClassVar[int]
    ERROR_FIELD_NUMBER: _ClassVar[int]
    hello: HelloReply
    reset: ResetReply
    step: StepReply
    error: Error
    def __init__(self, hello: _Optional[_Union[HelloReply, _Mapping]] = ..., reset: _Optional[_Union[ResetReply, _Mapping]] = ..., step: _Optional[_Union[StepReply, _Mapping]] = ..., error: _Optional[_Union[Error, _Mapping]] = ...) -> None: ...

class Error(_message.Message):
    __slots__ = ("message",)
    MESSAGE_FIELD_NUMBER: _ClassVar[int]
    message: str
    def __init__(self, message: _Optional[str] = ...) -> None: ...

class Hello(_message.Message):
    __slots__ = ("schema_version",)
    SCHEMA_VERSION_FIELD_NUMBER: _ClassVar[int]
    schema_version: int
    def __init__(self, schema_version: _Optional[int] = ...) -> None: ...

class HelloReply(_message.Message):
    __slots__ = ("schema_version", "mod_version", "minecraft_version", "vision_types", "item_types", "effect_types", "screen_types", "vision_columns", "vision_rows")
    SCHEMA_VERSION_FIELD_NUMBER: _ClassVar[int]
    MOD_VERSION_FIELD_NUMBER: _ClassVar[int]
    MINECRAFT_VERSION_FIELD_NUMBER: _ClassVar[int]
    VISION_TYPES_FIELD_NUMBER: _ClassVar[int]
    ITEM_TYPES_FIELD_NUMBER: _ClassVar[int]
    EFFECT_TYPES_FIELD_NUMBER: _ClassVar[int]
    SCREEN_TYPES_FIELD_NUMBER: _ClassVar[int]
    VISION_COLUMNS_FIELD_NUMBER: _ClassVar[int]
    VISION_ROWS_FIELD_NUMBER: _ClassVar[int]
    schema_version: int
    mod_version: str
    minecraft_version: str
    vision_types: _containers.RepeatedScalarFieldContainer[str]
    item_types: _containers.RepeatedScalarFieldContainer[str]
    effect_types: _containers.RepeatedScalarFieldContainer[str]
    screen_types: _containers.RepeatedScalarFieldContainer[str]
    vision_columns: _containers.RepeatedScalarFieldContainer[float]
    vision_rows: _containers.RepeatedScalarFieldContainer[float]
    def __init__(self, schema_version: _Optional[int] = ..., mod_version: _Optional[str] = ..., minecraft_version: _Optional[str] = ..., vision_types: _Optional[_Iterable[str]] = ..., item_types: _Optional[_Iterable[str]] = ..., effect_types: _Optional[_Iterable[str]] = ..., screen_types: _Optional[_Iterable[str]] = ..., vision_columns: _Optional[_Iterable[float]] = ..., vision_rows: _Optional[_Iterable[float]] = ...) -> None: ...

class LessonArea(_message.Message):
    __slots__ = ("size", "trees")
    SIZE_FIELD_NUMBER: _ClassVar[int]
    TREES_FIELD_NUMBER: _ClassVar[int]
    size: int
    trees: int
    def __init__(self, size: _Optional[int] = ..., trees: _Optional[int] = ...) -> None: ...

class NaturalStart(_message.Message):
    __slots__ = ("spread", "tree_within")
    SPREAD_FIELD_NUMBER: _ClassVar[int]
    TREE_WITHIN_FIELD_NUMBER: _ClassVar[int]
    spread: int
    tree_within: int
    def __init__(self, spread: _Optional[int] = ..., tree_within: _Optional[int] = ...) -> None: ...

class StartItem(_message.Message):
    __slots__ = ("item", "count")
    ITEM_FIELD_NUMBER: _ClassVar[int]
    COUNT_FIELD_NUMBER: _ClassVar[int]
    item: str
    count: int
    def __init__(self, item: _Optional[str] = ..., count: _Optional[int] = ...) -> None: ...

class ResetRequest(_message.Message):
    __slots__ = ("kind", "seed", "task_id", "area", "start", "world_seed", "items")
    class Kind(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        KIND_UNSPECIFIED: _ClassVar[ResetRequest.Kind]
        KIND_SOFT: _ClassVar[ResetRequest.Kind]
        KIND_HARD: _ClassVar[ResetRequest.Kind]
    KIND_UNSPECIFIED: ResetRequest.Kind
    KIND_SOFT: ResetRequest.Kind
    KIND_HARD: ResetRequest.Kind
    KIND_FIELD_NUMBER: _ClassVar[int]
    SEED_FIELD_NUMBER: _ClassVar[int]
    TASK_ID_FIELD_NUMBER: _ClassVar[int]
    AREA_FIELD_NUMBER: _ClassVar[int]
    START_FIELD_NUMBER: _ClassVar[int]
    WORLD_SEED_FIELD_NUMBER: _ClassVar[int]
    ITEMS_FIELD_NUMBER: _ClassVar[int]
    kind: ResetRequest.Kind
    seed: int
    task_id: int
    area: LessonArea
    start: NaturalStart
    world_seed: int
    items: _containers.RepeatedCompositeFieldContainer[StartItem]
    def __init__(self, kind: _Optional[_Union[ResetRequest.Kind, str]] = ..., seed: _Optional[int] = ..., task_id: _Optional[int] = ..., area: _Optional[_Union[LessonArea, _Mapping]] = ..., start: _Optional[_Union[NaturalStart, _Mapping]] = ..., world_seed: _Optional[int] = ..., items: _Optional[_Iterable[_Union[StartItem, _Mapping]]] = ...) -> None: ...

class ResetReply(_message.Message):
    __slots__ = ("observation", "telemetry", "advancements")
    OBSERVATION_FIELD_NUMBER: _ClassVar[int]
    TELEMETRY_FIELD_NUMBER: _ClassVar[int]
    ADVANCEMENTS_FIELD_NUMBER: _ClassVar[int]
    observation: Observation
    telemetry: Telemetry
    advancements: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, observation: _Optional[_Union[Observation, _Mapping]] = ..., telemetry: _Optional[_Union[Telemetry, _Mapping]] = ..., advancements: _Optional[_Iterable[str]] = ...) -> None: ...

class StepReply(_message.Message):
    __slots__ = ("observation", "events", "telemetry", "dead", "queue_nanos", "game_nanos", "sense_nanos")
    OBSERVATION_FIELD_NUMBER: _ClassVar[int]
    EVENTS_FIELD_NUMBER: _ClassVar[int]
    TELEMETRY_FIELD_NUMBER: _ClassVar[int]
    DEAD_FIELD_NUMBER: _ClassVar[int]
    QUEUE_NANOS_FIELD_NUMBER: _ClassVar[int]
    GAME_NANOS_FIELD_NUMBER: _ClassVar[int]
    SENSE_NANOS_FIELD_NUMBER: _ClassVar[int]
    observation: Observation
    events: _containers.RepeatedCompositeFieldContainer[Event]
    telemetry: Telemetry
    dead: bool
    queue_nanos: int
    game_nanos: int
    sense_nanos: int
    def __init__(self, observation: _Optional[_Union[Observation, _Mapping]] = ..., events: _Optional[_Iterable[_Union[Event, _Mapping]]] = ..., telemetry: _Optional[_Union[Telemetry, _Mapping]] = ..., dead: _Optional[bool] = ..., queue_nanos: _Optional[int] = ..., game_nanos: _Optional[int] = ..., sense_nanos: _Optional[int] = ...) -> None: ...

class Observation(_message.Message):
    __slots__ = ("vision", "crosshair", "body", "inventory", "gui", "context")
    VISION_FIELD_NUMBER: _ClassVar[int]
    CROSSHAIR_FIELD_NUMBER: _ClassVar[int]
    BODY_FIELD_NUMBER: _ClassVar[int]
    INVENTORY_FIELD_NUMBER: _ClassVar[int]
    GUI_FIELD_NUMBER: _ClassVar[int]
    CONTEXT_FIELD_NUMBER: _ClassVar[int]
    vision: Vision
    crosshair: Crosshair
    body: Body
    inventory: Inventory
    gui: Gui
    context: Context
    def __init__(self, vision: _Optional[_Union[Vision, _Mapping]] = ..., crosshair: _Optional[_Union[Crosshair, _Mapping]] = ..., body: _Optional[_Union[Body, _Mapping]] = ..., inventory: _Optional[_Union[Inventory, _Mapping]] = ..., gui: _Optional[_Union[Gui, _Mapping]] = ..., context: _Optional[_Union[Context, _Mapping]] = ...) -> None: ...

class Vision(_message.Message):
    __slots__ = ("width", "height", "type_id", "distance", "light", "back_type_id", "back_distance")
    WIDTH_FIELD_NUMBER: _ClassVar[int]
    HEIGHT_FIELD_NUMBER: _ClassVar[int]
    TYPE_ID_FIELD_NUMBER: _ClassVar[int]
    DISTANCE_FIELD_NUMBER: _ClassVar[int]
    LIGHT_FIELD_NUMBER: _ClassVar[int]
    BACK_TYPE_ID_FIELD_NUMBER: _ClassVar[int]
    BACK_DISTANCE_FIELD_NUMBER: _ClassVar[int]
    width: int
    height: int
    type_id: bytes
    distance: bytes
    light: bytes
    back_type_id: bytes
    back_distance: bytes
    def __init__(self, width: _Optional[int] = ..., height: _Optional[int] = ..., type_id: _Optional[bytes] = ..., distance: _Optional[bytes] = ..., light: _Optional[bytes] = ..., back_type_id: _Optional[bytes] = ..., back_distance: _Optional[bytes] = ...) -> None: ...

class Crosshair(_message.Message):
    __slots__ = ("type_id", "in_reach", "break_progress")
    TYPE_ID_FIELD_NUMBER: _ClassVar[int]
    IN_REACH_FIELD_NUMBER: _ClassVar[int]
    BREAK_PROGRESS_FIELD_NUMBER: _ClassVar[int]
    type_id: int
    in_reach: bool
    break_progress: float
    def __init__(self, type_id: _Optional[int] = ..., in_reach: _Optional[bool] = ..., break_progress: _Optional[float] = ...) -> None: ...

class Body(_message.Message):
    __slots__ = ("health", "hunger", "air", "armor", "velocity_forward", "velocity_right", "velocity_up", "pitch", "on_ground", "in_water", "effects")
    HEALTH_FIELD_NUMBER: _ClassVar[int]
    HUNGER_FIELD_NUMBER: _ClassVar[int]
    AIR_FIELD_NUMBER: _ClassVar[int]
    ARMOR_FIELD_NUMBER: _ClassVar[int]
    VELOCITY_FORWARD_FIELD_NUMBER: _ClassVar[int]
    VELOCITY_RIGHT_FIELD_NUMBER: _ClassVar[int]
    VELOCITY_UP_FIELD_NUMBER: _ClassVar[int]
    PITCH_FIELD_NUMBER: _ClassVar[int]
    ON_GROUND_FIELD_NUMBER: _ClassVar[int]
    IN_WATER_FIELD_NUMBER: _ClassVar[int]
    EFFECTS_FIELD_NUMBER: _ClassVar[int]
    health: float
    hunger: int
    air: int
    armor: int
    velocity_forward: float
    velocity_right: float
    velocity_up: float
    pitch: float
    on_ground: bool
    in_water: bool
    effects: _containers.RepeatedCompositeFieldContainer[StatusEffect]
    def __init__(self, health: _Optional[float] = ..., hunger: _Optional[int] = ..., air: _Optional[int] = ..., armor: _Optional[int] = ..., velocity_forward: _Optional[float] = ..., velocity_right: _Optional[float] = ..., velocity_up: _Optional[float] = ..., pitch: _Optional[float] = ..., on_ground: _Optional[bool] = ..., in_water: _Optional[bool] = ..., effects: _Optional[_Iterable[_Union[StatusEffect, _Mapping]]] = ...) -> None: ...

class StatusEffect(_message.Message):
    __slots__ = ("type_id", "amplifier", "ticks_left")
    TYPE_ID_FIELD_NUMBER: _ClassVar[int]
    AMPLIFIER_FIELD_NUMBER: _ClassVar[int]
    TICKS_LEFT_FIELD_NUMBER: _ClassVar[int]
    type_id: int
    amplifier: int
    ticks_left: int
    def __init__(self, type_id: _Optional[int] = ..., amplifier: _Optional[int] = ..., ticks_left: _Optional[int] = ...) -> None: ...

class Slots(_message.Message):
    __slots__ = ("item_id", "count", "durability")
    ITEM_ID_FIELD_NUMBER: _ClassVar[int]
    COUNT_FIELD_NUMBER: _ClassVar[int]
    DURABILITY_FIELD_NUMBER: _ClassVar[int]
    item_id: bytes
    count: bytes
    durability: bytes
    def __init__(self, item_id: _Optional[bytes] = ..., count: _Optional[bytes] = ..., durability: _Optional[bytes] = ...) -> None: ...

class Inventory(_message.Message):
    __slots__ = ("slots", "selected_hotbar")
    SLOTS_FIELD_NUMBER: _ClassVar[int]
    SELECTED_HOTBAR_FIELD_NUMBER: _ClassVar[int]
    slots: Slots
    selected_hotbar: int
    def __init__(self, slots: _Optional[_Union[Slots, _Mapping]] = ..., selected_hotbar: _Optional[int] = ...) -> None: ...

class Gui(_message.Message):
    __slots__ = ("screen_type", "cursor_x", "cursor_y", "hovered_slot", "slots", "slot_x", "slot_y", "carried")
    SCREEN_TYPE_FIELD_NUMBER: _ClassVar[int]
    CURSOR_X_FIELD_NUMBER: _ClassVar[int]
    CURSOR_Y_FIELD_NUMBER: _ClassVar[int]
    HOVERED_SLOT_FIELD_NUMBER: _ClassVar[int]
    SLOTS_FIELD_NUMBER: _ClassVar[int]
    SLOT_X_FIELD_NUMBER: _ClassVar[int]
    SLOT_Y_FIELD_NUMBER: _ClassVar[int]
    CARRIED_FIELD_NUMBER: _ClassVar[int]
    screen_type: int
    cursor_x: float
    cursor_y: float
    hovered_slot: int
    slots: Slots
    slot_x: bytes
    slot_y: bytes
    carried: Slots
    def __init__(self, screen_type: _Optional[int] = ..., cursor_x: _Optional[float] = ..., cursor_y: _Optional[float] = ..., hovered_slot: _Optional[int] = ..., slots: _Optional[_Union[Slots, _Mapping]] = ..., slot_x: _Optional[bytes] = ..., slot_y: _Optional[bytes] = ..., carried: _Optional[_Union[Slots, _Mapping]] = ...) -> None: ...

class Context(_message.Message):
    __slots__ = ("task_id", "unlocked_advancements", "time_of_day")
    TASK_ID_FIELD_NUMBER: _ClassVar[int]
    UNLOCKED_ADVANCEMENTS_FIELD_NUMBER: _ClassVar[int]
    TIME_OF_DAY_FIELD_NUMBER: _ClassVar[int]
    task_id: int
    unlocked_advancements: _containers.RepeatedScalarFieldContainer[int]
    time_of_day: int
    def __init__(self, task_id: _Optional[int] = ..., unlocked_advancements: _Optional[_Iterable[int]] = ..., time_of_day: _Optional[int] = ...) -> None: ...

class Action(_message.Message):
    __slots__ = ("move", "strafe", "jump", "sneak", "sprint", "attack", "use", "drop", "hotbar", "inventory", "mouse_x", "mouse_y")
    class Move(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        MOVE_NONE: _ClassVar[Action.Move]
        MOVE_FORWARD: _ClassVar[Action.Move]
        MOVE_BACK: _ClassVar[Action.Move]
    MOVE_NONE: Action.Move
    MOVE_FORWARD: Action.Move
    MOVE_BACK: Action.Move
    class Strafe(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        STRAFE_NONE: _ClassVar[Action.Strafe]
        STRAFE_LEFT: _ClassVar[Action.Strafe]
        STRAFE_RIGHT: _ClassVar[Action.Strafe]
    STRAFE_NONE: Action.Strafe
    STRAFE_LEFT: Action.Strafe
    STRAFE_RIGHT: Action.Strafe
    MOVE_FIELD_NUMBER: _ClassVar[int]
    STRAFE_FIELD_NUMBER: _ClassVar[int]
    JUMP_FIELD_NUMBER: _ClassVar[int]
    SNEAK_FIELD_NUMBER: _ClassVar[int]
    SPRINT_FIELD_NUMBER: _ClassVar[int]
    ATTACK_FIELD_NUMBER: _ClassVar[int]
    USE_FIELD_NUMBER: _ClassVar[int]
    DROP_FIELD_NUMBER: _ClassVar[int]
    HOTBAR_FIELD_NUMBER: _ClassVar[int]
    INVENTORY_FIELD_NUMBER: _ClassVar[int]
    MOUSE_X_FIELD_NUMBER: _ClassVar[int]
    MOUSE_Y_FIELD_NUMBER: _ClassVar[int]
    move: Action.Move
    strafe: Action.Strafe
    jump: bool
    sneak: bool
    sprint: bool
    attack: bool
    use: bool
    drop: bool
    hotbar: int
    inventory: bool
    mouse_x: float
    mouse_y: float
    def __init__(self, move: _Optional[_Union[Action.Move, str]] = ..., strafe: _Optional[_Union[Action.Strafe, str]] = ..., jump: _Optional[bool] = ..., sneak: _Optional[bool] = ..., sprint: _Optional[bool] = ..., attack: _Optional[bool] = ..., use: _Optional[bool] = ..., drop: _Optional[bool] = ..., hotbar: _Optional[int] = ..., inventory: _Optional[bool] = ..., mouse_x: _Optional[float] = ..., mouse_y: _Optional[float] = ...) -> None: ...

class Event(_message.Message):
    __slots__ = ("tick", "block_broken", "block_placed", "item_picked_up", "item_crafted", "item_smelted", "item_moved", "damage_taken", "food_eaten", "entity_killed", "advancement_unlocked", "screen_opened", "screen_closed", "death")
    TICK_FIELD_NUMBER: _ClassVar[int]
    BLOCK_BROKEN_FIELD_NUMBER: _ClassVar[int]
    BLOCK_PLACED_FIELD_NUMBER: _ClassVar[int]
    ITEM_PICKED_UP_FIELD_NUMBER: _ClassVar[int]
    ITEM_CRAFTED_FIELD_NUMBER: _ClassVar[int]
    ITEM_SMELTED_FIELD_NUMBER: _ClassVar[int]
    ITEM_MOVED_FIELD_NUMBER: _ClassVar[int]
    DAMAGE_TAKEN_FIELD_NUMBER: _ClassVar[int]
    FOOD_EATEN_FIELD_NUMBER: _ClassVar[int]
    ENTITY_KILLED_FIELD_NUMBER: _ClassVar[int]
    ADVANCEMENT_UNLOCKED_FIELD_NUMBER: _ClassVar[int]
    SCREEN_OPENED_FIELD_NUMBER: _ClassVar[int]
    SCREEN_CLOSED_FIELD_NUMBER: _ClassVar[int]
    DEATH_FIELD_NUMBER: _ClassVar[int]
    tick: int
    block_broken: BlockEvent
    block_placed: BlockEvent
    item_picked_up: ItemEvent
    item_crafted: ItemEvent
    item_smelted: ItemEvent
    item_moved: ItemMoved
    damage_taken: DamageTaken
    food_eaten: ItemEvent
    entity_killed: EntityKilled
    advancement_unlocked: AdvancementUnlocked
    screen_opened: ScreenEvent
    screen_closed: ScreenEvent
    death: Death
    def __init__(self, tick: _Optional[int] = ..., block_broken: _Optional[_Union[BlockEvent, _Mapping]] = ..., block_placed: _Optional[_Union[BlockEvent, _Mapping]] = ..., item_picked_up: _Optional[_Union[ItemEvent, _Mapping]] = ..., item_crafted: _Optional[_Union[ItemEvent, _Mapping]] = ..., item_smelted: _Optional[_Union[ItemEvent, _Mapping]] = ..., item_moved: _Optional[_Union[ItemMoved, _Mapping]] = ..., damage_taken: _Optional[_Union[DamageTaken, _Mapping]] = ..., food_eaten: _Optional[_Union[ItemEvent, _Mapping]] = ..., entity_killed: _Optional[_Union[EntityKilled, _Mapping]] = ..., advancement_unlocked: _Optional[_Union[AdvancementUnlocked, _Mapping]] = ..., screen_opened: _Optional[_Union[ScreenEvent, _Mapping]] = ..., screen_closed: _Optional[_Union[ScreenEvent, _Mapping]] = ..., death: _Optional[_Union[Death, _Mapping]] = ...) -> None: ...

class BlockEvent(_message.Message):
    __slots__ = ("block",)
    BLOCK_FIELD_NUMBER: _ClassVar[int]
    block: str
    def __init__(self, block: _Optional[str] = ...) -> None: ...

class ItemEvent(_message.Message):
    __slots__ = ("item", "count")
    ITEM_FIELD_NUMBER: _ClassVar[int]
    COUNT_FIELD_NUMBER: _ClassVar[int]
    item: str
    count: int
    def __init__(self, item: _Optional[str] = ..., count: _Optional[int] = ...) -> None: ...

class ItemMoved(_message.Message):
    __slots__ = ("item", "from_slot", "to_slot")
    ITEM_FIELD_NUMBER: _ClassVar[int]
    FROM_SLOT_FIELD_NUMBER: _ClassVar[int]
    TO_SLOT_FIELD_NUMBER: _ClassVar[int]
    item: str
    from_slot: int
    to_slot: int
    def __init__(self, item: _Optional[str] = ..., from_slot: _Optional[int] = ..., to_slot: _Optional[int] = ...) -> None: ...

class DamageTaken(_message.Message):
    __slots__ = ("amount", "source")
    AMOUNT_FIELD_NUMBER: _ClassVar[int]
    SOURCE_FIELD_NUMBER: _ClassVar[int]
    amount: float
    source: str
    def __init__(self, amount: _Optional[float] = ..., source: _Optional[str] = ...) -> None: ...

class EntityKilled(_message.Message):
    __slots__ = ("entity",)
    ENTITY_FIELD_NUMBER: _ClassVar[int]
    entity: str
    def __init__(self, entity: _Optional[str] = ...) -> None: ...

class AdvancementUnlocked(_message.Message):
    __slots__ = ("advancement", "depth")
    ADVANCEMENT_FIELD_NUMBER: _ClassVar[int]
    DEPTH_FIELD_NUMBER: _ClassVar[int]
    advancement: str
    depth: int
    def __init__(self, advancement: _Optional[str] = ..., depth: _Optional[int] = ...) -> None: ...

class ScreenEvent(_message.Message):
    __slots__ = ("screen",)
    SCREEN_FIELD_NUMBER: _ClassVar[int]
    screen: str
    def __init__(self, screen: _Optional[str] = ...) -> None: ...

class Death(_message.Message):
    __slots__ = ("cause",)
    CAUSE_FIELD_NUMBER: _ClassVar[int]
    cause: str
    def __init__(self, cause: _Optional[str] = ...) -> None: ...

class Telemetry(_message.Message):
    __slots__ = ("target_distance", "target_angle", "world_time", "x", "y", "z", "seed", "client_tick", "server_tick")
    TARGET_DISTANCE_FIELD_NUMBER: _ClassVar[int]
    TARGET_ANGLE_FIELD_NUMBER: _ClassVar[int]
    WORLD_TIME_FIELD_NUMBER: _ClassVar[int]
    X_FIELD_NUMBER: _ClassVar[int]
    Y_FIELD_NUMBER: _ClassVar[int]
    Z_FIELD_NUMBER: _ClassVar[int]
    SEED_FIELD_NUMBER: _ClassVar[int]
    CLIENT_TICK_FIELD_NUMBER: _ClassVar[int]
    SERVER_TICK_FIELD_NUMBER: _ClassVar[int]
    target_distance: float
    target_angle: float
    world_time: int
    x: float
    y: float
    z: float
    seed: int
    client_tick: int
    server_tick: int
    def __init__(self, target_distance: _Optional[float] = ..., target_angle: _Optional[float] = ..., world_time: _Optional[int] = ..., x: _Optional[float] = ..., y: _Optional[float] = ..., z: _Optional[float] = ..., seed: _Optional[int] = ..., client_tick: _Optional[int] = ..., server_tick: _Optional[int] = ...) -> None: ...
