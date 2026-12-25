package io.github.xinthral.sensorai.client;

import io.github.xinthral.sensorai.proto.AdvancementUnlocked;
import io.github.xinthral.sensorai.proto.BlockEvent;
import io.github.xinthral.sensorai.proto.DamageTaken;
import io.github.xinthral.sensorai.proto.Death;
import io.github.xinthral.sensorai.proto.EntityKilled;
import io.github.xinthral.sensorai.proto.Event;
import io.github.xinthral.sensorai.proto.ItemEvent;
import io.github.xinthral.sensorai.proto.ItemMoved;
import io.github.xinthral.sensorai.proto.ScreenEvent;
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;
import net.fabricmc.fabric.api.entity.event.v1.ServerEntityCombatEvents;
import net.fabricmc.fabric.api.event.player.PlayerBlockBreakEvents;
import net.minecraft.advancements.AdvancementHolder;
import net.minecraft.advancements.AdvancementNode;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.Item;
import net.minecraft.world.level.block.Block;

/**
 * Collects what happens during a step, for rewards and metrics only. It keeps nothing outside an
 * episode. Hooks on the server thread and the client thread both write here, never at once in
 * lockstep; the lock is for the moments around it.
 */
public final class EventLog {
	private static final List<String> SCREENS = Types.screenTable();
	private static final List<Event> events = new ArrayList<>();
	private static boolean recording;
	private static long tickBase;
	private static int screen;

	private EventLog() {
	}

	static void register() {
		PlayerBlockBreakEvents.AFTER.register((level, player, pos, state, blockEntity) -> {
			if (player instanceof ServerPlayer server) {
				add(server, event -> event.setBlockBroken(block(state.getBlock())));
			}
		});
		ServerEntityCombatEvents.AFTER_KILLED_OTHER_ENTITY.register((level, killer, killed, source) -> {
			if (killer instanceof ServerPlayer server) {
				String type = BuiltInRegistries.ENTITY_TYPE.getKey(killed.getType()).toString();
				add(server, event -> event.setEntityKilled(EntityKilled.newBuilder().setEntity(type)));
			}
		});
	}

	/** Starts an episode's log. Ticks are counted from {@code base}, as in the telemetry. */
	static synchronized void start(long base) {
		events.clear();
		tickBase = base;
		screen = 0;
		recording = true;
	}

	static synchronized void stop() {
		events.clear();
		recording = false;
	}

	static synchronized List<Event> take() {
		List<Event> taken = List.copyOf(events);
		events.clear();
		return taken;
	}

	/** Client thread, after each tick. */
	static synchronized void checkScreen(Screen current, long tick) {
		int type = Types.of(current);
		if (type == screen || !recording) {
			return;
		}
		if (screen != 0) {
			events.add(Event.newBuilder().setTick(tick).setScreenClosed(ScreenEvent.newBuilder().setScreen(SCREENS.get(screen))).build());
		}
		if (type != 0) {
			events.add(Event.newBuilder().setTick(tick).setScreenOpened(ScreenEvent.newBuilder().setScreen(SCREENS.get(type))).build());
		}
		screen = type;
	}

	public static void placed(Player player, Block block) {
		add(player, event -> event.setBlockPlaced(block(block)));
	}

	public static void pickedUp(Player player, Item item, int count) {
		add(player, event -> event.setItemPickedUp(item(item, count)));
	}

	public static void crafted(Player player, Item item, int count) {
		add(player, event -> event.setItemCrafted(item(item, count)));
	}

	/** Slots are numbered as the open screen numbers them. */
	public static void moved(Player player, Item item, int from, int to) {
		add(player, event -> event.setItemMoved(ItemMoved.newBuilder()
				.setItem(BuiltInRegistries.ITEM.getKey(item).toString()).setFromSlot(from).setToSlot(to)));
	}

	public static void smelted(Player player, Item item, int count) {
		add(player, event -> event.setItemSmelted(item(item, count)));
	}

	public static void ate(Player player, Item item) {
		add(player, event -> event.setFoodEaten(item(item, 1)));
	}

	public static void hurt(Player player, DamageSource source, float healthLost) {
		add(player, event -> event.setDamageTaken(DamageTaken.newBuilder().setAmount(healthLost).setSource(name(source))));
	}

	public static void died(Player player, DamageSource source) {
		add(player, event -> event.setDeath(Death.newBuilder().setCause(name(source))));
	}

	/** Hidden advancements, which only unlock recipes, are left out. */
	public static void unlocked(ServerPlayer player, AdvancementHolder advancement) {
		if (advancement.value().display().isEmpty()) {
			return;
		}
		int depth = 0;
		AdvancementNode node = player.level().getServer().getAdvancements().tree().get(advancement);
		while (node != null && node.parent() != null) {
			node = node.parent();
			depth++;
		}
		AdvancementUnlocked unlocked = AdvancementUnlocked.newBuilder().setAdvancement(advancement.id().toString()).setDepth(depth).build();
		add(player, event -> event.setAdvancementUnlocked(unlocked));
	}

	private static synchronized void add(Player player, Consumer<Event.Builder> fill) {
		if (recording && player instanceof ServerPlayer server) {
			Event.Builder event = Event.newBuilder().setTick(server.level().getServer().getTickCount() - tickBase);
			fill.accept(event);
			events.add(event.build());
		}
	}

	private static BlockEvent block(Block block) {
		return BlockEvent.newBuilder().setBlock(BuiltInRegistries.BLOCK.getKey(block).toString()).build();
	}

	private static ItemEvent item(Item item, int count) {
		return ItemEvent.newBuilder().setItem(BuiltInRegistries.ITEM.getKey(item).toString()).setCount(count).build();
	}

	private static String name(DamageSource source) {
		return source.typeHolder().getRegisteredName();
	}
}
