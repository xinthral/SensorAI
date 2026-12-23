package io.github.xinthral.sensorai.client;

import com.google.protobuf.ByteString;
import io.github.xinthral.sensorai.proto.Body;
import io.github.xinthral.sensorai.proto.Observation;
import io.github.xinthral.sensorai.proto.Vision;
import net.minecraft.client.Minecraft;
import net.minecraft.client.player.LocalPlayer;

/** Reads what the player can perceive. Only basic body state so far; the rest is WBS 3.1 to 3.3. */
final class Sensors {
	private static final int WIDTH = 32;
	private static final int HEIGHT = 18;
	/** Sends "saw nothing" for every ray, so speed tests carry a full-size message. */
	private static final boolean BLANK_VISION = Boolean.getBoolean("sensorai.blankVision");

	private Sensors() {
	}

	static Observation observe(Minecraft mc) {
		LocalPlayer player = mc.player;
		Observation.Builder observation = Observation.newBuilder().setBody(Body.newBuilder()
				.setHealth(player.getHealth())
				.setHunger(player.getFoodData().getFoodLevel())
				.setAir(Math.max(0, player.getAirSupply()))
				.setArmor(player.getArmorValue())
				.setPitch(player.getXRot())
				.setOnGround(player.onGround())
				.setInWater(player.isInWater()));
		if (BLANK_VISION) {
			int rays = WIDTH * HEIGHT;
			observation.setVision(Vision.newBuilder()
					.setWidth(WIDTH)
					.setHeight(HEIGHT)
					.setTypeId(ByteString.copyFrom(new byte[rays * 2]))
					.setDistance(ByteString.copyFrom(new byte[rays * 4]))
					.setLight(ByteString.copyFrom(new byte[rays])));
		}
		return observation.build();
	}
}
