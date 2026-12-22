package io.github.xinthral.sensorai.client;

import io.github.xinthral.sensorai.SensorAI;
import net.fabricmc.api.ClientModInitializer;

public final class SensorAIClient implements ClientModInitializer {
	@Override
	public void onInitializeClient() {
		SensorAI.LOGGER.info("SensorAI loaded (schema version {})", SensorAI.SCHEMA_VERSION);
	}
}
