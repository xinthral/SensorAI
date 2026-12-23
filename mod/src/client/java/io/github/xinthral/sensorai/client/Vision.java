package io.github.xinthral.sensorai.client;

import java.util.ArrayList;
import java.util.List;
import net.minecraft.client.multiplayer.ClientLevel;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.client.renderer.Lightmap;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.tags.FluidTags;
import net.minecraft.world.attribute.EnvironmentAttributes;
import net.minecraft.world.effect.MobEffects;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.EntityTypes;
import net.minecraft.world.level.LightLayer;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.RenderShape;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.chunk.LevelChunk;
import net.minecraft.world.level.chunk.LevelChunkSection;
import net.minecraft.world.level.chunk.status.ChunkStatus;
import net.minecraft.world.level.material.FluidState;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.Vec3;
import net.minecraft.world.phys.shapes.CollisionContext;
import net.minecraft.world.phys.shapes.Shapes;
import net.minecraft.world.phys.shapes.VoxelShape;

/**
 * Casts a grid of rays from the player's eyes and reports only what a person at this screen could
 * make out: nothing behind solid blocks, in the dark, or beyond the fog.
 *
 * <p>One instance is one look. It reads the client's world, so use it on the client thread.
 */
final class Vision {
	static final int WIDTH = 32;
	static final int HEIGHT = 18;
	/** The game's default vertical field of view, on a 16:9 screen. */
	static final int FIELD_OF_VIEW = 70;
	static final double HALF_HEIGHT = Math.tan(Math.toRadians(FIELD_OF_VIEW / 2.0));
	private static final double HALF_WIDTH = HALF_HEIGHT * 16 / 9;
	/** Spacing at the centre relative to even spacing: about 1.6 degrees there, 4 at the sides. */
	private static final double CENTER_SPACING = 0.35;
	/** See {@code HelloReply.vision_columns} and {@code vision_rows}. */
	static final float[] COLUMNS = positions(WIDTH, HALF_WIDTH);
	static final float[] ROWS = positions(HEIGHT, -HALF_HEIGHT);

	/** Surfaces whose lightmap brightness is below this look black: block light 1 is, 2 isn't. */
	private static final float DARK_BELOW = 0.03f;
	/** Block light is drawn stronger than sky light. */
	private static final float BLOCK_LIGHT_FACTOR = 1.4f;
	private static final int FULL_LIGHT = 15;
	private static final double ENTITY_DISTANCE_PER_SIZE = 64;

	/** What one ray met. Type 0 is nothing, such as sky. */
	static final class Seen {
		int type;
		float distance;
		int light;
		int backType;
		float backDistance;
	}

	private record Box(int type, AABB box, float brightness, int light) {
	}

	private final ClientLevel level;
	private final LocalPlayer player;
	private final CollisionContext context;
	private final Vec3 eye;
	private final double range;
	private final FluidState medium;
	private final boolean seesInDark;
	private final float skyFactor;
	private final float[] brightness = new float[FULL_LIGHT + 1];
	private final List<Box> entities = new ArrayList<>();
	private final BlockPos.MutableBlockPos pos = new BlockPos.MutableBlockPos();
	private final BlockPos.MutableBlockPos lightPos = new BlockPos.MutableBlockPos();

	// The chunk the last ray was in; neighbouring rays mostly stay there.
	private LevelChunk chunk;
	private int chunkX = Integer.MIN_VALUE;
	private int chunkZ;

	// The ray being cast.
	private double dx;
	private double dy;
	private double dz;
	private int veil;
	private Hit front;
	private Hit back;

	/** A surface, with what is needed to judge its light later. */
	private record Hit(int type, double distance, BlockState state, long pos, Direction face, Box entity) {
	}

	Vision(ClientLevel level, LocalPlayer player) {
		this.level = level;
		this.player = player;
		this.context = CollisionContext.of(player);
		this.eye = player.getEyePosition();
		BlockPos eyePos = BlockPos.containing(eye);
		FluidState fluid = level.getFluidState(eyePos);
		this.medium = !fluid.isEmpty() && eye.y < eyePos.getY() + fluid.getHeight(level, eyePos) ? fluid : null;
		this.range = range(eyePos);
		this.seesInDark = player.hasEffect(MobEffects.NIGHT_VISION)
				|| player.hasEffect(MobEffects.CONDUIT_POWER) && player.getWaterVision() > 0;
		this.skyFactor = level.environmentAttributes().getValue(EnvironmentAttributes.SKY_LIGHT_FACTOR, eyePos);
		for (int light = 0; light <= FULL_LIGHT; light++) {
			brightness[light] = Lightmap.getBrightness(level.dimensionType(), light);
		}
		collectEntities();
	}

	Seen[] look() {
		double yaw = Math.toRadians(player.getYRot());
		double pitch = Math.toRadians(player.getXRot());
		double sinYaw = Math.sin(yaw);
		double cosYaw = Math.cos(yaw);
		double sinPitch = Math.sin(pitch);
		double cosPitch = Math.cos(pitch);
		Seen[] seen = new Seen[WIDTH * HEIGHT];
		int ray = 0;
		for (float up : ROWS) {
			// Forward plus "up" times the view's up direction, as (horizontal, vertical).
			double horizontal = cosPitch + up * sinPitch;
			double vertical = -sinPitch + up * cosPitch;
			for (float right : COLUMNS) {
				seen[ray++] = cast(-sinYaw * horizontal - cosYaw * right, vertical, cosYaw * horizontal - sinYaw * right);
			}
		}
		return seen;
	}

	/** Straight ahead. */
	Seen lookAhead() {
		Vec3 view = player.getViewVector(1);
		return cast(view.x, view.y, view.z);
	}

	/** Whether a block's own surface is too dark to recognize, seen from this side. */
	boolean isDark(BlockState state, BlockPos at, Direction face) {
		return isDark(new Hit(0, 0, state, at.asLong(), face, null));
	}

	boolean isDark(Entity entity) {
		Box box = box(entity);
		return !seesInDark && box.brightness < DARK_BELOW;
	}

	/** False for blocks that are never drawn, such as barriers. */
	static boolean isDrawn(BlockState state) {
		return state.getRenderShape() != RenderShape.INVISIBLE || state.is(Blocks.END_PORTAL) || state.is(Blocks.END_GATEWAY);
	}

	private static float[] positions(int count, double edge) {
		float[] positions = new float[count];
		for (int i = 0; i < count; i++) {
			double even = (2 * i + 1.0) / count - 1;
			positions[i] = (float) (edge * even * (CENTER_SPACING + (1 - CENTER_SPACING) * even * even));
		}
		return positions;
	}

	/** Where fog hides everything, using the game's own fog distances. */
	private double range(BlockPos eyePos) {
		double range = Math.min(Lockstep.VIEW_DISTANCE * 16,
				level.environmentAttributes().getValue(EnvironmentAttributes.FOG_END_DISTANCE, eyePos));
		if (player.hasEffect(MobEffects.DARKNESS)) {
			range = Math.min(range, 15);
		}
		if (player.hasEffect(MobEffects.BLINDNESS)) {
			range = Math.min(range, 5);
		}
		if (level.getBlockState(eyePos).is(Blocks.POWDER_SNOW)) {
			range = Math.min(range, 2);
		}
		if (medium != null && medium.is(FluidTags.LAVA)) {
			range = Math.min(range, player.hasEffect(MobEffects.FIRE_RESISTANCE) ? 5 : 1);
		} else if (medium != null) {
			range = Math.min(range, Math.max(0.25, player.getWaterVision())
					* level.environmentAttributes().getValue(EnvironmentAttributes.WATER_FOG_END_DISTANCE, eyePos));
		}
		return range;
	}

	private void collectEntities() {
		for (Entity entity : level.entitiesForRendering()) {
			if (entity == player || entity.isInvisibleTo(player) || entity.isSpectator()
					|| entity.getType() == EntityTypes.MARKER || entity.getType() == EntityTypes.INTERACTION) {
				continue;
			}
			double limit = Math.min(range, entity.getBoundingBox().getSize() * ENTITY_DISTANCE_PER_SIZE);
			if (entity.getBoundingBox().distanceToSqr(eye) < limit * limit) {
				entities.add(box(entity));
			}
		}
	}

	private Box box(Entity entity) {
		BlockPos at = BlockPos.containing(entity.getEyePosition());
		int block = entity.isOnFire() ? FULL_LIGHT : level.getBrightness(LightLayer.BLOCK, at);
		int sky = level.getBrightness(LightLayer.SKY, at);
		return new Box(Types.of(entity), entity.getBoundingBox(), brightness(block, sky), light(block, sky));
	}

	private Seen cast(double x, double y, double z) {
		double length = Math.sqrt(x * x + y * y + z * z);
		dx = x / length;
		dy = y / length;
		dz = z / length;
		veil = 0;
		front = null;
		back = null;
		castThroughBlocks();
		castAtEntities();

		Seen seen = new Seen();
		if (front != null) {
			seen.light = light(front);
			boolean dark = isDark(front);
			seen.type = dark ? Types.DARK : front.type;
			seen.distance = dark ? 0 : (float) front.distance;
		}
		if (back != null) {
			boolean dark = isDark(back);
			seen.backType = dark ? Types.DARK : back.type;
			seen.backDistance = dark ? 0 : (float) back.distance;
		}
		return seen;
	}

	/** Visits every block the ray passes, in order, until something solid or the end of sight. */
	private void castThroughBlocks() {
		int x = (int) Math.floor(eye.x);
		int y = (int) Math.floor(eye.y);
		int z = (int) Math.floor(eye.z);
		int stepX = dx > 0 ? 1 : -1;
		int stepY = dy > 0 ? 1 : -1;
		int stepZ = dz > 0 ? 1 : -1;
		double perX = dx == 0 ? Double.POSITIVE_INFINITY : Math.abs(1 / dx);
		double perY = dy == 0 ? Double.POSITIVE_INFINITY : Math.abs(1 / dy);
		double perZ = dz == 0 ? Double.POSITIVE_INFINITY : Math.abs(1 / dz);
		double nextX = dx == 0 ? Double.POSITIVE_INFINITY : (dx > 0 ? x + 1 - eye.x : eye.x - x) * perX;
		double nextY = dy == 0 ? Double.POSITIVE_INFINITY : (dy > 0 ? y + 1 - eye.y : eye.y - y) * perY;
		double nextZ = dz == 0 ? Double.POSITIVE_INFINITY : (dz > 0 ? z + 1 - eye.z : eye.z - z) * perZ;
		Direction faceX = dx > 0 ? Direction.WEST : Direction.EAST;
		Direction faceY = dy > 0 ? Direction.DOWN : Direction.UP;
		Direction faceZ = dz > 0 ? Direction.NORTH : Direction.SOUTH;
		Direction face = Direction.getApproximateNearest(-dx, -dy, -dz);
		int minY = level.getMinY();
		int maxY = level.getMaxY();
		boolean inMedium = medium != null;
		double entered = 0;

		while (entered < range) {
			if (y < minY && dy <= 0 || y > maxY && dy >= 0) {
				return;
			}
			double leaves = Math.min(nextX, Math.min(nextY, nextZ));
			if (y >= minY && y <= maxY) {
				LevelChunk here = chunk(x >> 4, z >> 4);
				if (here == null) {
					return; // not loaded, so not drawn either
				}
				LevelChunkSection section = here.getSection(here.getSectionIndex(y));
				BlockState state = section.hasOnlyAir() ? null : section.getBlockState(x & 15, y & 15, z & 15);
				if (state == null || state.isAir()) {
					inMedium = false;
				} else {
					FluidState fluid = state.getFluidState();
					inMedium = inMedium && fluid.createLegacyBlock().getBlock() == medium.createLegacyBlock().getBlock();
					if (visit(state, inMedium ? null : fluid, x, y, z, entered, leaves, face)) {
						return;
					}
				}
			}
			entered = leaves;
			if (nextX <= nextY && nextX <= nextZ) {
				x += stepX;
				nextX += perX;
				face = faceX;
			} else if (nextY <= nextZ) {
				y += stepY;
				nextY += perY;
				face = faceY;
			} else {
				z += stepZ;
				nextZ += perZ;
				face = faceZ;
			}
		}
	}

	private LevelChunk chunk(int x, int z) {
		if (x != chunkX || z != chunkZ) {
			chunk = level.getChunkSource().getChunk(x, z, ChunkStatus.FULL, false);
			chunkX = x;
			chunkZ = z;
		}
		return chunk;
	}

	/** Checks one block and any fluid in it. True once the ray can't continue. */
	private boolean visit(BlockState state, FluidState fluid, int x, int y, int z, double entered, double leaves, Direction face) {
		pos.set(x, y, z);
		Hit fluidHit = fluid == null || fluid.isEmpty() ? null : hitFluid(fluid, y, entered, leaves, face);
		Hit blockHit = isDrawn(state) ? hitBlock(state, entered, leaves, face) : null;
		if (fluidHit != null && blockHit != null && blockHit.distance < fluidHit.distance) {
			return pass(blockHit) || pass(fluidHit);
		}
		return fluidHit != null && pass(fluidHit) || blockHit != null && pass(blockHit);
	}

	private Hit hitFluid(FluidState fluid, int y, double entered, double leaves, Direction face) {
		double surface = y + fluid.getHeight(level, pos);
		double distance = entered;
		if (eye.y + dy * entered > surface) {
			distance = dy < 0 ? (surface - eye.y) / dy : Double.POSITIVE_INFINITY;
			face = Direction.UP;
		}
		BlockState drawn = fluid.createLegacyBlock();
		return distance < Math.min(leaves, range) ? hit(drawn, distance, face) : null;
	}

	private Hit hitBlock(BlockState state, double entered, double leaves, Direction face) {
		if (state.isSolidRender()) {
			return hit(state, entered, face);
		}
		VoxelShape shape = state.getShape(level, pos, context);
		if (shape == Shapes.block()) {
			return hit(state, entered, face);
		}
		BlockHitResult result = shape.clip(eye, eye.add(dx * (leaves + 0.01), dy * (leaves + 0.01), dz * (leaves + 0.01)), pos);
		if (result == null) {
			return null;
		}
		double distance = result.getLocation().distanceTo(eye);
		return distance < range ? hit(state, distance, result.getDirection()) : null;
	}

	private Hit hit(BlockState state, double distance, Direction face) {
		return new Hit(Types.of(state.getBlock()), distance, state, pos.asLong(), face, null);
	}

	private boolean pass(Hit hit) {
		int opacity = SeeThrough.opacity(hit.state.getBlock());
		boolean blocked = veil + opacity >= SeeThrough.OPAQUE;
		if (front == null) {
			front = hit;
		} else if (blocked) {
			back = hit;
		}
		veil += opacity;
		return blocked;
	}

	private void castAtEntities() {
		double limit = back != null ? back.distance : front != null && veil >= SeeThrough.OPAQUE ? front.distance : range;
		Box nearest = null;
		for (int i = 0; i < entities.size(); i++) {
			Box candidate = entities.get(i);
			double distance = distanceTo(candidate.box);
			if (distance < limit) {
				limit = distance;
				nearest = candidate;
			}
		}
		if (nearest == null) {
			return;
		}
		Hit hit = new Hit(nearest.type, limit, null, 0, null, nearest);
		if (front == null || limit < front.distance) {
			front = hit;
			back = null;
		} else {
			back = hit;
		}
	}

	/** Infinite if the ray misses the box or starts inside it. */
	private double distanceTo(AABB box) {
		double x1 = (box.minX - eye.x) / dx;
		double x2 = (box.maxX - eye.x) / dx;
		double y1 = (box.minY - eye.y) / dy;
		double y2 = (box.maxY - eye.y) / dy;
		double z1 = (box.minZ - eye.z) / dz;
		double z2 = (box.maxZ - eye.z) / dz;
		double enter = Math.max(Math.min(x1, x2), Math.max(Math.min(y1, y2), Math.min(z1, z2)));
		double exit = Math.min(Math.max(x1, x2), Math.min(Math.max(y1, y2), Math.max(z1, z2)));
		return enter > 0 && enter <= exit ? enter : Double.POSITIVE_INFINITY;
	}

	private boolean isDark(Hit hit) {
		if (seesInDark) {
			return false;
		}
		return (hit.entity != null ? hit.entity.brightness : brightness(blockLight(hit), skyLight(hit))) < DARK_BELOW;
	}

	private int light(Hit hit) {
		return hit.entity != null ? hit.entity.light : light(blockLight(hit), skyLight(hit));
	}

	private int blockLight(Hit hit) {
		return Math.max(hit.state.getLightEmission(), brightest(LightLayer.BLOCK, hit));
	}

	private int skyLight(Hit hit) {
		return brightest(LightLayer.SKY, hit);
	}

	/** Solid blocks are lit from the side facing the viewer, others also from within. */
	private int brightest(LightLayer layer, Hit hit) {
		lightPos.set(hit.pos);
		int inside = level.getBrightness(layer, lightPos);
		return Math.max(inside, level.getBrightness(layer, lightPos.move(hit.face)));
	}

	private float brightness(int block, int sky) {
		return Math.max(brightness[block] * BLOCK_LIGHT_FACTOR, brightness[sky] * skyFactor);
	}

	private int light(int block, int sky) {
		return Math.max(block, Math.max(0, sky - level.getSkyDarken()));
	}
}
