package io.github.xinthral.sensorai.client;

import io.github.xinthral.sensorai.SensorAI;
import java.io.IOException;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.screens.TitleScreen;
import net.minecraft.client.multiplayer.ClientLevel;
import net.minecraft.server.MinecraftServer;
import net.minecraft.world.level.GameType;
import net.minecraft.world.level.LevelSettings;
import net.minecraft.world.level.WorldDataConfiguration;
import net.minecraft.world.level.levelgen.WorldOptions;
import net.minecraft.world.level.levelgen.presets.WorldPresets;
import net.minecraft.world.level.storage.LevelResource;
import net.minecraft.world.level.storage.LevelStorageSource;

/** Creates worlds and replaces them. Client thread only. */
final class Worlds {
	/** Only worlds with this name are ever deleted. */
	private static final String PREFIX = "sensorai-test-";

	private Worlds() {
	}

	/** Opens a new survival world. The player joins some frames later. */
	static void create(Minecraft mc, long seed, boolean natural) {
		mc.createWorldOpenFlows().createFreshLevel(
				PREFIX + System.currentTimeMillis(),
				new LevelSettings("SensorAI test", GameType.SURVIVAL, LevelSettings.DifficultySettings.DEFAULT,
						true, WorldDataConfiguration.DEFAULT),
				new WorldOptions(seed, natural, false),
				natural ? WorldPresets::createNormalWorldDimensions : WorldPresets::createTestWorldDimensions,
				new TitleScreen());
	}

	/** Why this world can't be replaced, or null. */
	static String problem(MinecraftServer server) {
		return name(server).startsWith(PREFIX) ? null
				: "Only worlds made by SensorAI can be replaced; this one might be someone's own";
	}

	/** Closes and deletes the open world, then opens a new natural one. */
	static void replace(Minecraft mc, long seed) {
		String old = name(mc.getSingleplayerServer());
		mc.disconnectFromWorld(ClientLevel.DEFAULT_QUIT_MESSAGE);
		try (LevelStorageSource.LevelStorageAccess access = mc.getLevelSource().createAccess(old)) {
			access.deleteLevel();
		} catch (IOException e) {
			SensorAI.LOGGER.warn("Could not delete the old world {}", old, e);
		}
		create(mc, seed, true);
	}

	private static String name(MinecraftServer server) {
		return server.getWorldPath(LevelResource.ROOT).toAbsolutePath().normalize().getFileName().toString();
	}
}
