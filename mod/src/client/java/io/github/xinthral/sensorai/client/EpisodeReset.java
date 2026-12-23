package io.github.xinthral.sensorai.client;

import io.github.xinthral.sensorai.proto.ResetRequest;
import io.github.xinthral.sensorai.proto.StartItem;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import net.minecraft.advancements.AdvancementHolder;
import net.minecraft.advancements.AdvancementProgress;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.Identifier;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.util.RandomSource;
import net.minecraft.world.clock.WorldClocks;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.ExperienceOrb;
import net.minecraft.world.entity.item.ItemEntity;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.GameType;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.phys.Vec3;

/** A soft reset: a fresh player and, if asked for, a rebuilt lesson area. Server thread only. */
final class EpisodeReset {
	private static final long MORNING = 1000;
	/** The hotbar and the three rows above it. */
	private static final int MAIN_SLOTS = 36;
	/** Keeps the choice of slots independent of the trees. */
	private static final long ITEM_SALT = 0x5EED_17E5L;
	/** Longer than any reset; ended by {@link #finish}. */
	private static final int SAFE_TICKS = 100;

	private final ServerLevel level;
	private final ResetRequest request;
	final LessonArea area;
	private NaturalStart start;

	EpisodeReset(ServerLevel level, ResetRequest request) {
		this.level = level;
		this.request = request;
		this.area = request.hasArea()
				? new LessonArea(level, request.getArea().getSize(), request.getArea().getTrees(), request.getSeed())
				: null;
	}

	/** Why this request can't be carried out, or null. */
	static String problem(ServerLevel level, ResetRequest request) {
		if (request.getItemsCount() > MAIN_SLOTS) {
			return "At most " + MAIN_SLOTS + " kinds of items fit in the inventory";
		}
		for (StartItem item : request.getItemsList()) {
			Item type = item(item);
			if (type == null || item.getCount() < 1 || item.getCount() > type.getDefaultMaxStackSize()) {
				return "Can't start with " + item.getCount() + " of " + item.getItem();
			}
		}
		if (request.hasArea() && request.hasStart()) {
			return "Ask for a lesson area or a natural start, not both";
		}
		return request.hasArea() ? LessonArea.problem(level, request.getArea().getSize(), request.getArea().getTrees()) : null;
	}

	/**
	 * Lessons always start on a clear morning. Without an area or natural start, the world is left
	 * as it is. Returns what went wrong, or null.
	 */
	String restoreWorld() {
		if (area != null) {
			area.build();
		}
		if (request.hasStart()) {
			start = NaturalStart.find(level, request);
			if (start == null) {
				return "This world has no suitable spot to start at near its spawn";
			}
		}
		if (area != null || start != null) {
			level.resetWeatherCycle();
			level.clockManager().setTotalTicks(level.registryAccess().getOrThrow(WorldClocks.OVERWORLD), MORNING);
		}
		return null;
	}

	void restorePlayer(ServerPlayer player) {
		removeLoot();
		player.stopRiding();
		player.closeContainer();
		player.setGameMode(GameType.SURVIVAL);
		player.inventoryMenu.setCarried(ItemStack.EMPTY);
		player.inventoryMenu.getCraftSlots().clearContent();
		player.getInventory().clearContent();
		player.getInventory().setSelectedSlot(0);
		giveItems(player);
		player.getEnderChestInventory().clearContent();
		player.setExperienceLevels(0);
		player.setExperiencePoints(0);

		BlockPos spot = area != null ? area.start() : start != null ? start.spot : spawn();
		float yaw = area != null ? area.startYaw : start != null ? start.yaw : 0;
		player.teleportTo(level, spot.getX() + 0.5, spot.getY(), spot.getZ() + 0.5, Set.of(), yaw, 0, true);
		player.setDeltaMovement(Vec3.ZERO);
		player.resetFallDistance();
		player.clearFire();
		player.setTicksFrozen(0);
		player.removeAllEffects();
		player.setAirSupply(player.getMaxAirSupply());
		player.setHealth(player.getMaxHealth());
		player.getFoodData().setFoodLevel(20);
		player.getFoodData().setSaturation(5);
		revokeAdvancements(player);
		player.setInvulnerableTime(SAFE_TICKS); // a mob at spawn could hit before the first decision
	}

	/** One stack of each, in slots the seed picks. */
	private void giveItems(ServerPlayer player) {
		RandomSource random = RandomSource.create(request.getSeed() ^ ITEM_SALT);
		for (StartItem item : request.getItemsList()) {
			int slot;
			do {
				slot = random.nextInt(MAIN_SLOTS);
			} while (!player.getInventory().getItem(slot).isEmpty());
			player.getInventory().setItem(slot, new ItemStack(item(item), item.getCount()));
		}
	}

	/** Null if there is no such item. */
	private static Item item(StartItem item) {
		Identifier id = Identifier.tryParse(item.getItem());
		return id == null || !BuiltInRegistries.ITEM.containsKey(id) ? null : BuiltInRegistries.ITEM.getValue(id);
	}

	private BlockPos spawn() {
		return level.getHeightmapPos(Heightmap.Types.MOTION_BLOCKING_NO_LEAVES, level.getRespawnData().pos())
				.above(TestWorld.dropHeight(level.getServer()));
	}

	void finish(ServerPlayer player) {
		player.setInvulnerableTime(0);
	}

	/** Otherwise a new life could collect what an earlier one, or a mob it fought, left at spawn. */
	private void removeLoot() {
		List<Entity> loot = new ArrayList<>();
		level.getAllEntities().forEach(entity -> {
			if (entity instanceof ItemEntity || entity instanceof ExperienceOrb) {
				loot.add(entity);
			}
		});
		loot.forEach(Entity::discard);
	}

	private void revokeAdvancements(ServerPlayer player) {
		for (AdvancementHolder advancement : level.getServer().getAdvancements().getAllAdvancements()) {
			AdvancementProgress progress = player.getAdvancements().getOrStartProgress(advancement);
			if (progress.hasProgress()) {
				List<String> done = new ArrayList<>();
				progress.getCompletedCriteria().forEach(done::add);
				done.forEach(criterion -> player.getAdvancements().revoke(advancement, criterion));
			}
		}
	}
}
