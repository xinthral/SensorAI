package io.github.xinthral.sensorai.client;

import io.github.xinthral.sensorai.proto.ResetRequest;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import net.minecraft.advancements.AdvancementHolder;
import net.minecraft.advancements.AdvancementProgress;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.clock.WorldClocks;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.ExperienceOrb;
import net.minecraft.world.entity.item.ItemEntity;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.GameType;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.phys.Vec3;

/** A soft reset: a fresh player and, if asked for, a rebuilt lesson area. Server thread only. */
final class EpisodeReset {
	private static final long MORNING = 1000;
	/** Longer than any reset; ended by {@link #finish}. */
	private static final int SAFE_TICKS = 100;

	private final ServerLevel level;
	private final LessonArea area;

	EpisodeReset(ServerLevel level, ResetRequest request) {
		this.level = level;
		this.area = request.hasArea()
				? new LessonArea(level, request.getArea().getSize(), request.getArea().getTrees(), request.getSeed())
				: null;
	}

	/** Why this request can't be carried out, or null. */
	static String problem(ServerLevel level, ResetRequest request) {
		if (request.getKind() == ResetRequest.Kind.KIND_HARD) {
			return "Hard resets are not available yet";
		}
		return request.hasArea() ? LessonArea.problem(level, request.getArea().getSize(), request.getArea().getTrees()) : null;
	}

	/** Lessons always start on a clear morning. Without an area, the world is left as it is. */
	void restoreWorld() {
		if (area != null) {
			area.build();
			level.resetWeatherCycle();
			level.clockManager().setTotalTicks(level.registryAccess().getOrThrow(WorldClocks.OVERWORLD), MORNING);
		}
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
		player.getEnderChestInventory().clearContent();
		player.setExperienceLevels(0);
		player.setExperiencePoints(0);

		BlockPos start = area != null ? area.start()
				: level.getHeightmapPos(Heightmap.Types.MOTION_BLOCKING_NO_LEAVES, level.getRespawnData().pos())
						.above(TestWorld.DROP_HEIGHT);
		player.teleportTo(level, start.getX() + 0.5, start.getY(), start.getZ() + 0.5, Set.of(),
				area != null ? area.startYaw : 0, 0, true);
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
