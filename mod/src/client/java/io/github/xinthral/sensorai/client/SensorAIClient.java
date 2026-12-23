package io.github.xinthral.sensorai.client;

import io.github.xinthral.sensorai.Bridge;
import io.github.xinthral.sensorai.SensorAI;
import io.github.xinthral.sensorai.proto.HelloReply;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import net.fabricmc.api.ClientModInitializer;
import net.fabricmc.loader.api.FabricLoader;
import net.minecraft.SharedConstants;

public final class SensorAIClient implements ClientModInitializer {
	private static final int PORT = Integer.getInteger("sensorai.port", 5555);
	private static Lockstep lockstep;

	/** Null if the port was taken; the game then plays normally. */
	public static Lockstep lockstep() {
		return lockstep;
	}

	@Override
	public void onInitializeClient() {
		SensorAI.LOGGER.info("SensorAI loaded (schema version {})", SensorAI.SCHEMA_VERSION);
		TestWorld.register();
		Overlay.register();
		EventLog.register();
		try {
			lockstep = new Lockstep(new Bridge(PORT, SensorAIClient::hello));
			// Lets scripts stop exactly this game.
			Path pidFile = FabricLoader.getInstance().getGameDir().resolve("sensorai.pid");
			Files.writeString(pidFile, Long.toString(ProcessHandle.current().pid()));
			SensorAI.LOGGER.info("Listening for an agent on localhost:{}", PORT);
		} catch (IOException e) {
			SensorAI.LOGGER.error("Could not listen on port {}; agent control is off", PORT, e);
		}
	}

	private static HelloReply hello() {
		String modVersion = FabricLoader.getInstance().getModContainer(SensorAI.MOD_ID).orElseThrow()
				.getMetadata().getVersion().getFriendlyString();
		HelloReply.Builder reply = HelloReply.newBuilder()
				.setSchemaVersion(SensorAI.SCHEMA_VERSION)
				.setModVersion(modVersion)
				.setMinecraftVersion(SharedConstants.getCurrentVersion().name())
				.addAllVisionTypes(Types.visionTable())
				.addAllItemTypes(Types.itemTable())
				.addAllEffectTypes(Types.effectTable())
				.addAllScreenTypes(Types.screenTable());
		for (float column : Vision.COLUMNS) {
			reply.addVisionColumns(column);
		}
		for (float row : Vision.ROWS) {
			reply.addVisionRows(row);
		}
		return reply.build();
	}
}
