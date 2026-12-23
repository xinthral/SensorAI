package io.github.xinthral.sensorai.client;

import io.github.xinthral.sensorai.SensorAI;
import io.github.xinthral.sensorai.client.Vision.Seen;
import io.github.xinthral.sensorai.proto.Crosshair;
import java.util.HashSet;
import java.util.List;
import java.util.Random;
import java.util.Set;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.screens.worldselection.WorldCreationUiState;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.Registries;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.level.ClipContext;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.levelgen.presets.WorldPresets;
import net.minecraft.world.phys.HitResult;
import net.minecraft.world.phys.Vec3;
import org.joml.Quaterniond;
import org.joml.Vector3d;

/** Proves in the real game that the agent never sees more than a player would. */
public final class VisionTest implements FabricClientGameTest {
	private static final List<String> NAMES = Types.visionTable();
	private static final int VIEWS = 120;

	@Override
	public void runTest(ClientGameTestContext context) {
		try (TestSingleplayerContext world = context.worldBuilder().create()) {
			new Room(context, world).run();
		}
		try (TestSingleplayerContext world = context.worldBuilder().setUseConsistentSettings(false)
				.adjustSettings(VisionTest::naturalWorld).create()) {
			checkNaturalTerrain(context, world);
		}
	}

	private static void naturalWorld(WorldCreationUiState settings) {
		settings.setSeed("4242");
		settings.setGameMode(WorldCreationUiState.SelectedGameMode.CREATIVE);
		settings.setWorldType(new WorldCreationUiState.WorldTypeEntry(settings.getSettings().worldgenLoadContext()
				.lookupOrThrow(Registries.WORLD_PRESET).getOrThrow(WorldPresets.NORMAL)));
	}

	/** A closed stone room with valuable things right outside its walls. */
	private record Room(ClientGameTestContext context, TestSingleplayerContext world) {
		private static final String DIAMOND = "minecraft:diamond_block";

		void run() {
			// Room: inside from -2 to 2, at height 100. Diamonds everywhere around it.
			run("gamemode creative @a", "time set noon", "gamerule minecraft:spawn_mobs false",
					"fill -5 97 -5 5 107 5 " + DIAMOND, "fill -3 99 -3 3 105 3 stone", "fill -2 100 -2 2 104 2 air",
					"tp @a 0.5 100 0.5 0 0");
			check("an unlit room is black", Set.of("sensorai:dark"));
			checkCrosshair("sensorai:dark");

			run("setblock 0 104 0 glowstone");
			check("walls hide what is behind them", Set.of("minecraft:stone", "minecraft:glowstone"));
			checkCrosshair("minecraft:stone");

			run("summon pig 0.5 100 2.0 {NoAI:1b,Silent:1b}", "summon cow 0.5 100 4.6 {NoAI:1b,NoGravity:1b,Silent:1b}");
			check("a visible animal is seen, one behind the wall is not",
					Set.of("minecraft:stone", "minecraft:glowstone", "entity:minecraft:pig"));
			run("effect give @e[type=pig] invisibility infinite");
			check("an invisible animal is not seen", Set.of("minecraft:stone", "minecraft:glowstone"));
			run("kill @e[type=!player]");
			context.waitTicks(25); // for the bodies to disappear
			run("kill @e[type=item]", "kill @e[type=experience_orb]");

			run("fill -2 100 3 2 104 3 glass", "fill -5 97 5 5 107 5 sea_lantern", "fill -2 100 4 2 104 4 air");
			check("glass shows what is behind it", Set.of("minecraft:stone", "minecraft:glowstone", "minecraft:glass", "minecraft:sea_lantern", DIAMOND));
			checkBehind("minecraft:glass", "minecraft:sea_lantern", true);
			run("fill -2 100 3 2 104 3 oak_leaves[persistent=true]");
			checkBehind("minecraft:oak_leaves", "minecraft:sea_lantern", true);
			run("fill -2 100 4 2 104 4 oak_leaves[persistent=true]");
			checkBehind("minecraft:oak_leaves", "minecraft:sea_lantern", false);
			run("fill -2 100 3 2 104 3 oak_door", "fill -2 100 4 2 104 4 air");
			checkBehind("minecraft:oak_door", "minecraft:sea_lantern", false);

			run("fill -2 100 3 2 104 3 stone", "fill -2 100 -2 2 100 2 water", "tp @a 0.5 102 0.5 0 60");
			checkBehind("minecraft:water", "minecraft:stone", true);
			showLessonArea();
		}

		private void showLessonArea() {
			world.getServer().runOnServer(server -> {
				LessonArea area = new LessonArea(server.overworld(), 24, 6, 1);
				area.build();
				BlockPos start = area.start();
				server.getPlayerList().getPlayers().getFirst().teleportTo(server.overworld(), start.getX() + 0.5, start.getY(),
						start.getZ() + 0.5, Set.of(), area.startYaw, 0, true);
			});
			context.waitTicks(40);
			Set<String> seen = new HashSet<>();
			for (int yaw = -180; yaw < 180; yaw += 60) {
				turn(yaw, 10);
				for (Seen ray : look()) {
					seen.add(NAMES.get(ray.type));
				}
			}
			require(seen.containsAll(Set.of("minecraft:grass_block", "minecraft:oak_log", "minecraft:oak_leaves", "minecraft:oak_fence")),
					"the lesson area shows " + seen);
			context.takeScreenshot("lesson-area");
			SensorAI.LOGGER.info("OK: the lesson area has grass, trees and a fence");
		}

		private void run(String... commands) {
			for (String command : commands) {
				world.getServer().runCommand(command);
			}
			context.waitTicks(6);
		}

		/** Looks all around. Everything seen must be expected, and everything expected must be seen. */
		private void check(String what, Set<String> expected) {
			Set<String> seen = new HashSet<>();
			for (int yaw = -180; yaw < 180; yaw += 60) {
				for (int pitch = -80; pitch <= 80; pitch += 40) {
					turn(yaw, pitch);
					for (Seen ray : look()) {
						seen.add(NAMES.get(ray.type));
						if (ray.backType != 0) {
							seen.add(NAMES.get(ray.backType));
						}
					}
				}
			}
			turn(0, 0);
			require(seen.equals(expected), what + ": expected " + expected + ", saw " + seen);
			SensorAI.LOGGER.info("OK: {}", what);
		}

		private void checkBehind(String front, String back, boolean visible) {
			boolean found = false;
			for (Seen ray : look()) {
				found |= NAMES.get(ray.type).equals(front) && NAMES.get(ray.backType).equals(back);
			}
			require(found == visible, back + " behind " + front + (visible ? " should be seen" : " should be hidden"));
			SensorAI.LOGGER.info("OK: {} behind {} is {}", back, front, visible ? "seen" : "hidden");
		}

		private void checkCrosshair(String expected) {
			Crosshair crosshair = context.computeOnClient(mc -> Sensors.crosshair(mc, new Vision(mc.level, mc.player)));
			require(NAMES.get(crosshair.getTypeId()).equals(expected), "crosshair on " + NAMES.get(crosshair.getTypeId()));
		}

		private void turn(float yaw, float pitch) {
			context.runOnClient(mc -> {
				mc.player.setYRot(yaw);
				mc.player.setXRot(pitch);
			});
		}

		private Seen[] look() {
			return context.computeOnClient(mc -> new Vision(mc.level, mc.player).look());
		}
	}

	/**
	 * Looks around in a normal world, above and below ground, and checks every ray against the
	 * game's own ray casting, which shares no code with {@link Vision}.
	 */
	private static void checkNaturalTerrain(ClientGameTestContext context, TestSingleplayerContext world) {
		world.getServer().runCommand("time set noon");
		world.getServer().runCommand("gamemode spectator @a");
		world.getServer().runCommand("effect give @a night_vision infinite"); // darkness must not hide mistakes
		Random random = new Random(7);
		int[] rays = new int[3];
		long nanos = 0;
		int views = 0;
		while (views < VIEWS) {
			if (views % 12 == 0) {
				moveSomewhere(world, random, views % 24 == 0);
				context.waitTicks(40);
				if (views == 0) {
					context.waitTicks(60);
				}
			}
			float yaw = random.nextFloat() * 360;
			float pitch = random.nextFloat() * 120 - 60;
			nanos += context.computeOnClient(mc -> {
				mc.player.setYRot(yaw);
				mc.player.setXRot(pitch);
				long started = System.nanoTime();
				Seen[] seen = new Vision(mc.level, mc.player).look();
				long took = System.nanoTime() - started;
				compare(mc, seen, rays);
				return took;
			});
			views++;
		}
		require(rays[1] > 5000 && rays[2] > 100, "too little seen to prove anything: " + rays[1] + " surfaces, " + rays[2] + " behind");
		SensorAI.LOGGER.info("OK: {} rays match the game's ray casting; {} hit something, {} also saw behind it; {} ms per look",
				rays[0], rays[1], rays[2], nanos / views / 10_000 / 100.0);

		world.getServer().runCommand("effect clear @a");
		world.getServer().runCommand("gamemode creative @a");
		moveSomewhere(world, random, true);
		context.waitTicks(60);
		context.runOnClient(mc -> {
			mc.player.setXRot(20);
			Overlay.show(true);
		});
		context.waitTicks(5);
		context.takeScreenshot("overlay-day");
		world.getServer().runCommand("time set midnight");
		context.waitTicks(5);
		context.takeScreenshot("overlay-night");
		context.runOnClient(mc -> Overlay.show(false));
	}

	private static void moveSomewhere(TestSingleplayerContext world, Random random, boolean surface) {
		world.getServer().runOnServer(server -> {
			ServerPlayer player = server.getPlayerList().getPlayers().getFirst();
			int x = random.nextInt(600) - 300;
			int z = random.nextInt(600) - 300;
			server.overworld().getChunk(x >> 4, z >> 4);
			int top = server.overworld().getHeight(net.minecraft.world.level.levelgen.Heightmap.Types.MOTION_BLOCKING, x, z);
			int y = top;
			if (!surface) {
				// The nearest hollow space below, if there is one.
				for (y = top - 10; y > -55; y--) {
					if (server.overworld().getBlockState(new BlockPos(x, y, z)).isAir()) {
						break;
					}
				}
				y = Math.max(y - 1, -54);
			}
			player.teleportTo(server.overworld(), x + 0.5, y, z + 0.5, Set.of(), 0, 0, true);
		});
	}

	private static void compare(Minecraft mc, Seen[] seen, int[] rays) {
		Vec3 eye = mc.player.getEyePosition();
		boolean submerged = !mc.level.getFluidState(BlockPos.containing(eye)).isEmpty();
		if (mc.level.getBlockState(BlockPos.containing(eye)).isSolidRender()) {
			return;
		}
		int i = 0;
		for (float up : Vision.ROWS) {
			for (float right : Vision.COLUMNS) {
				Seen ray = seen[i++];
				rays[0]++;
				Vec3 direction = direction(mc, right, up);
				if (NAMES.get(ray.type).startsWith("entity:")) {
					requireClear(mc, eye, direction, ray.distance);
					continue;
				}
				if (ray.type != 0 && !submerged) {
					rays[1]++;
					HitResult hit = mc.level.clip(new ClipContext(eye, eye.add(direction.scale(ray.distance + 2)),
							ClipContext.Block.OUTLINE, ClipContext.Fluid.ANY, mc.player));
					double expected = hit.getLocation().distanceTo(eye);
					require(Math.abs(expected - ray.distance) < 0.02, "at " + eye + " towards " + direction + ": saw "
							+ NAMES.get(ray.type) + " at " + ray.distance + ", the game says " + expected);
				}
				requireClear(mc, eye, direction, ray.distance);
				if (ray.backType != 0) {
					rays[2]++;
					requireClear(mc, eye, direction, ray.backDistance);
				}
			}
		}
	}

	/** Walks towards what was seen in tiny steps; none may be inside a solid block. */
	private static void requireClear(Minecraft mc, Vec3 eye, Vec3 direction, double distance) {
		for (double at = 0; at < distance - 0.03; at += 0.02) {
			BlockState state = mc.level.getBlockState(BlockPos.containing(eye.add(direction.scale(at))));
			require(!state.isSolidRender(), "saw through " + state + " from " + eye + " towards " + direction);
		}
	}

	/** Worked out with quaternions: the game's own view vector is only accurate to 0.005 degrees. */
	private static Vec3 direction(Minecraft mc, float right, float up) {
		Vector3d direction = new Quaterniond()
				.rotateY(-Math.toRadians(mc.player.getYRot()))
				.rotateX(Math.toRadians(mc.player.getXRot()))
				.transform(new Vector3d(-right, up, 1).normalize());
		return new Vec3(direction.x, direction.y, direction.z);
	}

	private static void require(boolean ok, String message) {
		if (!ok) {
			throw new AssertionError(message);
		}
	}
}
