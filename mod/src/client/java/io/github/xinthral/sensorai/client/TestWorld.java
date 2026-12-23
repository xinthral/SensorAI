package io.github.xinthral.sensorai.client;

import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerLifecycleEvents;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.screens.AccessibilityOnboardingScreen;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.gui.screens.TitleScreen;
import net.minecraft.server.MinecraftServer;
import net.minecraft.world.level.gamerules.GameRules;
import net.minecraft.world.level.levelgen.FlatLevelSource;

/**
 * For budget tests: {@code -Dsensorai.testWorld=<seed>} opens a new flat world without mobs or
 * weather. Resets start the player in the air, so every episode includes fall damage. Add
 * {@code -Dsensorai.testTerrain=true} for a normal world with everything on instead.
 */
final class TestWorld {
	private static final Long SEED = Long.getLong("sensorai.testWorld");
	private static final boolean TERRAIN = Boolean.getBoolean("sensorai.testTerrain");
	/** Only in the flat world. */
	private static final int DROP_HEIGHT = SEED == null || TERRAIN ? 0 : Integer.getInteger("sensorai.testDrop", 8);
	/** Opens the pause menu once the world is running, as losing window focus would. */
	private static boolean pausePending = Boolean.getBoolean("sensorai.testPause");
	private static boolean created;

	private TestWorld() {
	}

	static void register() {
		if (SEED != null) {
			ServerLifecycleEvents.SERVER_STARTED.register(TestWorld::quiet);
			ClientTickEvents.END_CLIENT_TICK.register(TestWorld::createWhenReady);
			ClientTickEvents.END_CLIENT_TICK.register(TestWorld::pauseWhenReady);
		}
	}

	private static void quiet(MinecraftServer server) {
		if (!isFlat(server)) {
			return;
		}
		GameRules rules = server.overworld().getGameRules();
		rules.set(GameRules.SPAWN_MOBS, false, server);
		rules.set(GameRules.ADVANCE_WEATHER, false, server);
	}

	private static boolean isFlat(MinecraftServer server) {
		return server.overworld().getChunkSource().getGenerator() instanceof FlatLevelSource;
	}

	/** How far above the ground a life without a lesson area or natural start begins. */
	static int dropHeight(MinecraftServer server) {
		return isFlat(server) ? DROP_HEIGHT : 0;
	}

	private static void pauseWhenReady(Minecraft mc) {
		if (pausePending && mc.player != null && mc.gui.screen() == null) {
			pausePending = false;
			mc.pauseGame(false);
		}
	}

	private static void createWhenReady(Minecraft mc) {
		Screen screen = mc.gui.screen();
		boolean atMenu = screen instanceof TitleScreen || screen instanceof AccessibilityOnboardingScreen;
		if (created || !atMenu || mc.gui.overlay() != null) {
			return;
		}
		created = true;
		Worlds.create(mc, SEED, TERRAIN);
	}
}
