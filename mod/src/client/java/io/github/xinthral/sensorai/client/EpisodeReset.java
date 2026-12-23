package io.github.xinthral.sensorai.client;

import java.util.Set;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.phys.Vec3;

/** Returns the player to spawn in good health. Inventory, lessons and advancements are WBS 2.4. */
final class EpisodeReset {
	private EpisodeReset() {
	}

	/** Server thread. */
	static void restore(ServerPlayer player) {
		ServerLevel level = player.level().getServer().overworld();
		BlockPos spawn = level.getHeightmapPos(Heightmap.Types.MOTION_BLOCKING_NO_LEAVES, level.getRespawnData().pos());
		int y = spawn.getY() + TestWorld.DROP_HEIGHT;
		player.teleportTo(level, spawn.getX() + 0.5, y, spawn.getZ() + 0.5, Set.of(), 0, 0, true);
		player.setDeltaMovement(Vec3.ZERO);
		player.resetFallDistance();
		player.clearFire();
		player.removeAllEffects();
		player.setAirSupply(player.getMaxAirSupply());
		player.setHealth(player.getMaxHealth());
		player.getFoodData().setFoodLevel(20);
		player.getFoodData().setSaturation(5);
	}
}
