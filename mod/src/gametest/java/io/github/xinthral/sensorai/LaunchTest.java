package io.github.xinthral.sensorai;

import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.loader.api.FabricLoader;

/** Reaches the title screen with the mod loaded, then lets the game close. */
public final class LaunchTest implements FabricClientGameTest {
	@Override
	public void runTest(ClientGameTestContext context) {
		if (!FabricLoader.getInstance().isModLoaded(SensorAI.MOD_ID)) {
			throw new AssertionError("SensorAI is not loaded");
		}
		context.waitTicks(20);
		SensorAI.LOGGER.info("Launch test passed");
	}
}
