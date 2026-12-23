package io.github.xinthral.sensorai.client;

import io.github.xinthral.sensorai.client.mixin.KeyMappingAccessor;
import io.github.xinthral.sensorai.proto.Action;
import net.minecraft.client.KeyMapping;
import net.minecraft.client.Minecraft;
import net.minecraft.client.Options;

/** Applies movement and camera inputs. The remaining inputs arrive with WBS 3.4 and 3.5. */
final class AgentInput {
	/** {@code Entity.turn} multiplies its arguments by this to get degrees. */
	private static final double DEGREES_PER_TURN_UNIT = 0.15;

	private AgentInput() {
	}

	static void turn(Minecraft mc, Action action) {
		mc.player.turn(action.getMouseX() / DEGREES_PER_TURN_UNIT, action.getMouseY() / DEGREES_PER_TURN_UNIT);
	}

	/** Set before every tick, so a person touching the keyboard can't affect the episode. */
	static void hold(Minecraft mc, Action action) {
		Options keys = mc.options;
		set(keys.keyUp, action.getMove() == Action.Move.MOVE_FORWARD);
		set(keys.keyDown, action.getMove() == Action.Move.MOVE_BACK);
		set(keys.keyLeft, action.getStrafe() == Action.Strafe.STRAFE_LEFT);
		set(keys.keyRight, action.getStrafe() == Action.Strafe.STRAFE_RIGHT);
		set(keys.keyJump, action.getJump());
		set(keys.keyShift, action.getSneak());
		set(keys.keySprint, action.getSprint());
	}

	static void release(Minecraft mc) {
		KeyMapping.releaseAll();
		hold(mc, Action.getDefaultInstance());
	}

	/** Writes the state directly: sneak and sprint may be set to toggle, which setDown would flip. */
	private static void set(KeyMapping key, boolean down) {
		((KeyMappingAccessor) key).sensorai$setDown(down);
	}
}
