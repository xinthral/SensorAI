package io.github.xinthral.sensorai.client;

import io.github.xinthral.sensorai.proto.ResetRequest;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.tags.BlockTags;
import net.minecraft.util.RandomSource;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.levelgen.Heightmap;

/** Picks where a life in a natural world begins. Server thread only; loads terrain as needed. */
final class NaturalStart {
	private static final int TRIES = 60;
	/** Tries this far out before looking further away. */
	private static final int TRIES_PER_RING = 15;
	private static final int TREE_HEIGHT = 16;

	final BlockPos spot;
	final float yaw;

	private NaturalStart(BlockPos spot, float yaw) {
		this.spot = spot;
		this.yaw = yaw;
	}

	/** The same world and seed always give the same spot. Null if no suitable one was found. */
	static NaturalStart find(ServerLevel level, ResetRequest request) {
		RandomSource random = RandomSource.create(request.getSeed());
		int spread = Math.max(1, request.getStart().getSpread());
		int treeWithin = request.getStart().getTreeWithin();
		BlockPos center = level.getRespawnData().pos();
		for (int i = 0; i < TRIES; i++) {
			int reach = spread * (1 + i / TRIES_PER_RING);
			BlockPos column = center.offset(random.nextInt(2 * reach + 1) - reach, 0, random.nextInt(2 * reach + 1) - reach);
			float yaw = random.nextFloat() * 360 - 180;
			BlockPos spot = surface(level, column);
			if (isDryGround(level, spot) && (treeWithin == 0 || hasTree(level, spot, treeWithin))) {
				return new NaturalStart(spot, yaw);
			}
		}
		return null;
	}

	private static BlockPos surface(ServerLevel level, BlockPos column) {
		level.getChunk(column); // heights are only known once the chunk is complete
		return level.getHeightmapPos(Heightmap.Types.MOTION_BLOCKING_NO_LEAVES, column);
	}

	private static boolean isDryGround(ServerLevel level, BlockPos spot) {
		BlockState ground = level.getBlockState(spot.below());
		return level.getFluidState(spot.below()).isEmpty() && level.getFluidState(spot).isEmpty()
				&& ground.isCollisionShapeFullBlock(level, spot.below()) && !ground.is(BlockTags.LOGS)
				&& level.getBlockState(spot).getCollisionShape(level, spot).isEmpty()
				&& level.getBlockState(spot.above()).getCollisionShape(level, spot.above()).isEmpty();
	}

	private static boolean hasTree(ServerLevel level, BlockPos spot, int within) {
		for (int dx = -within; dx <= within; dx++) {
			for (int dz = -within; dz <= within; dz++) {
				BlockPos column = spot.offset(dx, 0, dz);
				level.getChunk(column);
				BlockPos top = level.getHeightmapPos(Heightmap.Types.MOTION_BLOCKING, column).below();
				for (int down = 0; down < TREE_HEIGHT && isTree(level.getBlockState(top.below(down))); down++) {
					if (level.getBlockState(top.below(down)).is(BlockTags.LOGS)) {
						return true;
					}
				}
			}
		}
		return false;
	}

	private static boolean isTree(BlockState state) {
		return state.is(BlockTags.LOGS) || state.is(BlockTags.LEAVES);
	}
}
