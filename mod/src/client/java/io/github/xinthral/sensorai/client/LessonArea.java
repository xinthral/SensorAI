package io.github.xinthral.sensorai.client;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.Registries;
import net.minecraft.data.worldgen.features.TreeFeatures;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.tags.BlockTags;
import net.minecraft.util.RandomSource;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.FenceBlock;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.levelgen.FlatLevelSource;
import net.minecraft.world.level.levelgen.feature.Feature;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;

/**
 * A square of grass inside a fence, with natural oaks at random spots. Building it also undoes
 * everything an earlier episode changed. Server thread only.
 */
final class LessonArea {
	private static final int MIN_SIZE = 8;
	private static final int MAX_SIZE = 64;
	/** Cleared beyond the fence, because leaves and building can reach past it. */
	private static final int MARGIN = 4;
	private static final int CLEAR_HEIGHT = 24;
	private static final int DIRT_DEPTH = 2;
	private static final int TREE_SPACING = 5;
	private static final int FREE_AROUND_START = 4;
	/** A short oak has leaves at head height this far out, which would make the player crawl. */
	private static final int LEAF_REACH = 2;
	private static final int TRIES_PER_TREE = 50;
	/** No drops or neighbour reactions. */
	private static final int QUIETLY = Block.UPDATE_CLIENTS | Block.UPDATE_KNOWN_SHAPE | Block.UPDATE_SUPPRESS_DROPS;

	private final ServerLevel level;
	private final int half;
	private final int treeCount;
	private final RandomSource random;
	private final List<BlockState> layers;
	/** Where the player's feet go. */
	private final BlockPos start;
	final float startYaw;
	/** Logs still standing when last checked. */
	private List<BlockPos> logs = List.of();

	LessonArea(ServerLevel level, int size, int treeCount, long seed) {
		this.level = level;
		this.half = size / 2;
		this.treeCount = treeCount;
		this.random = RandomSource.create(seed);
		this.startYaw = random.nextFloat() * 360 - 180;
		this.layers = ((FlatLevelSource) level.getChunkSource().getGenerator()).settings().getLayers();
		this.start = level.getRespawnData().pos().atY(level.getMinY() + layers.size());
	}

	/** Why this area can't be built, or null. Building replaces blocks, so natural worlds are refused. */
	static String problem(ServerLevel level, int size, int trees) {
		if (!(level.getChunkSource().getGenerator() instanceof FlatLevelSource)) {
			return "A lesson area needs a flat world";
		}
		if (size < MIN_SIZE || size > MAX_SIZE) {
			return "The lesson area must be " + MIN_SIZE + " to " + MAX_SIZE + " blocks wide";
		}
		return trees > size * size / (TREE_SPACING * TREE_SPACING * 2) ? "Too many trees for this lesson area" : null;
	}

	BlockPos start() {
		return start;
	}

	void build() {
		List<Entity> leftovers = new ArrayList<>();
		level.getAllEntities().forEach(entity -> {
			if (!(entity instanceof Player)) {
				leftovers.add(entity);
			}
		});
		leftovers.forEach(Entity::discard);
		clear();
		buildFence();
		plantTrees();
		findLogs();
	}

	/** The log nearest to the player's eyes, or null once none are left. */
	BlockPos nearestLog(Vec3 eye) {
		logs.removeIf(pos -> !level.getBlockState(pos).is(BlockTags.LOGS));
		return logs.stream().min(Comparator.comparingDouble(pos -> distance(pos, eye))).orElse(null);
	}

	static double distance(BlockPos pos, Vec3 eye) {
		return Math.sqrt(new AABB(pos).distanceToSqr(eye));
	}

	private void findLogs() {
		logs = new ArrayList<>();
		for (BlockPos pos : BlockPos.betweenClosed(start.offset(-half - MARGIN, 0, -half - MARGIN), start.offset(half + MARGIN, CLEAR_HEIGHT, half + MARGIN))) {
			if (level.getBlockState(pos).is(BlockTags.LOGS)) {
				logs.add(pos.immutable());
			}
		}
	}

	private void clear() {
		int edge = half + MARGIN;
		int bottom = level.getMinY();
		for (BlockPos pos : BlockPos.betweenClosed(start.getX() - edge, bottom, start.getZ() - edge,
				start.getX() + edge, start.getY() + CLEAR_HEIGHT, start.getZ() + edge)) {
			set(pos, ground(pos.getY() - bottom));
		}
	}

	/** The flat world's own layers, with grass on top whatever they are made of. */
	private BlockState ground(int layer) {
		if (layer >= layers.size()) {
			return Blocks.AIR.defaultBlockState();
		}
		int depth = layers.size() - 1 - layer;
		if (depth == 0) {
			return Blocks.GRASS_BLOCK.defaultBlockState();
		}
		return depth <= DIRT_DEPTH ? Blocks.DIRT.defaultBlockState() : layers.get(layer);
	}

	private void buildFence() {
		int edge = half + 1;
		for (int i = -edge; i <= edge; i++) {
			for (int side : new int[] {-edge, edge}) {
				fence(i, side, edge);
				fence(side, i, edge);
			}
		}
	}

	private void fence(int dx, int dz, int edge) {
		boolean alongX = Math.abs(dz) == edge;
		boolean alongZ = Math.abs(dx) == edge;
		set(start.offset(dx, 0, dz), Blocks.OAK_FENCE.defaultBlockState()
				.setValue(FenceBlock.WEST, alongX && dx > -edge)
				.setValue(FenceBlock.EAST, alongX && dx < edge)
				.setValue(FenceBlock.NORTH, alongZ && dz > -edge)
				.setValue(FenceBlock.SOUTH, alongZ && dz < edge));
	}

	private void plantTrees() {
		Feature oak = level.registryAccess().lookupOrThrow(Registries.FEATURE).getOrThrow(TreeFeatures.OAK).value();
		List<BlockPos> planted = new ArrayList<>();
		for (int tries = 0; planted.size() < treeCount && tries < treeCount * TRIES_PER_TREE; tries++) {
			BlockPos spot = start.offset(random.nextInt(2 * half - 1) - half + 1, 0, random.nextInt(2 * half - 1) - half + 1);
			boolean free = spot.distManhattan(start) >= FREE_AROUND_START && spot.distChessboard(start) > LEAF_REACH
					&& planted.stream().allMatch(other -> other.distManhattan(spot) >= TREE_SPACING);
			if (free && oak.place(level, level.getChunkSource().getGenerator(), random, spot)) {
				planted.add(spot);
			}
		}
	}

	private void set(BlockPos pos, BlockState state) {
		if (level.getBlockState(pos) != state) {
			level.setBlock(pos, state, QUIETLY);
		}
	}
}
