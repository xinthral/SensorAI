package io.github.xinthral.sensorai;

import io.github.xinthral.sensorai.proto.SchemaVersion;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class SensorAI {
	public static final String MOD_ID = "sensorai";
	public static final int SCHEMA_VERSION = SchemaVersion.SCHEMA_VERSION_CURRENT_VALUE;
	public static final Logger LOGGER = LoggerFactory.getLogger(MOD_ID);

	private SensorAI() {
	}
}
