package io.github.xinthral.sensorai.client;

import com.mojang.blaze3d.platform.InputConstants;
import java.util.concurrent.locks.LockSupport;
import net.fabricmc.fabric.api.client.keymapping.v1.KeyMappingHelper;
import net.minecraft.client.KeyMapping;
import net.minecraft.client.Minecraft;

/** Decides which frames are drawn during lockstep. F9 in a game's window changes the mode. */
final class Drawing {
	/** The agent never needs the picture, so by default almost nothing is drawn. */
	enum Mode {
		OFF("drawing off"), FAST("watching, full speed"), REAL_TIME("watching, real time");

		private final String label;

		Mode(String label) {
			this.label = label;
		}
	}

	/** Some GPU work is only cleaned up when a frame is submitted, so draw one now and then. */
	private static final long MAINTENANCE_NANOS = 5_000_000_000L;
	private static final long TICK_NANOS = 50_000_000L;
	private static final KeyMapping KEY = KeyMappingHelper.registerKeyMapping(
			new KeyMapping("key.sensorai.watch", InputConstants.KEY_F9, KeyMapping.Category.MISC));

	private final int port;
	private Mode mode = Mode.valueOf(System.getProperty("sensorai.watch", "OFF"));
	private long lastFrameNanos;
	private long nextTickNanos;

	Drawing(int port) {
		this.port = port;
	}

	void updateTitle(Minecraft mc) {
		mc.getWindow().setTitle("SensorAI " + port + " - " + mode.label + " (F9 to change)");
	}

	void checkKey(Minecraft mc) {
		while (KEY.consumeClick()) {
			mode = Mode.values()[(mode.ordinal() + 1) % Mode.values().length];
			updateTitle(mc);
		}
	}

	boolean isWatching() {
		return mode != Mode.OFF;
	}

	/** Watching draws every tick; otherwise a whole step runs in one go. */
	int ticksPerFrame() {
		return mode == Mode.OFF ? 10 : 1;
	}

	/** In real-time mode, waits so that ticks are at least 1/20 second apart. */
	void pace() {
		if (mode != Mode.REAL_TIME) {
			return;
		}
		long now;
		while ((now = System.nanoTime()) < nextTickNanos) {
			LockSupport.parkNanos(nextTickNanos - now);
		}
		nextTickNanos = now + TICK_NANOS;
	}

	boolean shouldDraw() {
		long now = System.nanoTime();
		if (mode == Mode.OFF && now - lastFrameNanos < MAINTENANCE_NANOS) {
			return false;
		}
		lastFrameNanos = now;
		return true;
	}
}
