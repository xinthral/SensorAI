package io.github.xinthral.sensorai.client;

import io.github.xinthral.sensorai.client.mixin.KeyMappingAccessor;
import io.github.xinthral.sensorai.proto.Action;
import net.minecraft.client.KeyMapping;
import net.minecraft.client.Minecraft;
import net.minecraft.client.Options;
import net.minecraft.client.gui.screens.DeathScreen;
import net.minecraft.client.gui.screens.Screen;

/**
 * Applies the agent's inputs as key states and presses, so the game treats them like a person's.
 * Moving a cursor in screens is WBS 3.5.
 */
final class AgentInput {
	/** {@code Entity.turn} multiplies its arguments by this to get degrees. */
	private static final double DEGREES_PER_TURN_UNIT = 0.15;

	private static final Action NOTHING = Action.getDefaultInstance();
	private static Action current = NOTHING;
	private static boolean attackHeld;
	private static boolean useHeld;
	/** The inventory key was just used to close a screen, so it must not open one too. */
	private static boolean closedScreen;

	private AgentInput() {
	}

	/** The action being carried out, for the overlay. */
	static Action current() {
		return current;
	}

	/** Once per step, before its first tick: turns the camera and handles single presses. */
	static void begin(Minecraft mc, Action action) {
		current = action;
		closedScreen = false;
		Screen screen = mc.gui.screen();
		if (screen != null) {
			// The inventory key also closes screens. Everything else in them needs WBS 3.5.
			if (action.getInventory() && !(screen instanceof DeathScreen)) {
				screen.onClose();
				closedScreen = true;
			}
			return;
		}
		mc.player.turn(action.getMouseX() / DEGREES_PER_TURN_UNIT, action.getMouseY() / DEGREES_PER_TURN_UNIT);
	}

	/**
	 * Before every tick. It sets every key the agent has, and clears the ones it hasn't, so a person
	 * touching the keyboard can't affect the episode.
	 */
	static void hold(Minecraft mc, boolean firstTick) {
		// Like a person's, the agent's keys don't reach the world while a screen is open.
		Action action = mc.gui.screen() == null ? current : NOTHING;
		Options keys = mc.options;
		set(keys.keyUp, action.getMove() == Action.Move.MOVE_FORWARD);
		set(keys.keyDown, action.getMove() == Action.Move.MOVE_BACK);
		set(keys.keyLeft, action.getStrafe() == Action.Strafe.STRAFE_LEFT);
		set(keys.keyRight, action.getStrafe() == Action.Strafe.STRAFE_RIGHT);
		set(keys.keyJump, action.getJump());
		set(keys.keyShift, action.getSneak());
		set(keys.keySprint, action.getSprint());

		// Attack and use act once when pressed, then keep going while held, also into the next step.
		set(keys.keyAttack, action.getAttack(), action.getAttack() && !attackHeld);
		set(keys.keyUse, action.getUse(), action.getUse() && !useHeld);
		attackHeld = action.getAttack();
		useHeld = action.getUse();

		set(keys.keyDrop, false, firstTick && action.getDrop());
		set(keys.keyInventory, false, firstTick && action.getInventory() && !closedScreen);
		for (int i = 0; i < keys.keyHotbarSlots.length; i++) {
			set(keys.keyHotbarSlots[i], false, firstTick && action.getHotbar() == i + 1);
		}
		for (KeyMapping unused : new KeyMapping[] {keys.keySwapOffhand, keys.keyPickItem, keys.keyTogglePerspective,
				keys.keyChat, keys.keyCommand, keys.keyFriends, keys.keyOtherPlayers,
				keys.keyAdvancements, keys.keyQuickActions}) {
			set(unused, false);
		}
	}

	static void release(Minecraft mc) {
		KeyMapping.releaseAll();
		current = NOTHING;
		hold(mc, false);
	}

	private static void set(KeyMapping key, boolean down) {
		set(key, down, false);
	}

	/** Writes the state directly: sneak and sprint may be set to toggle, which setDown would flip. */
	private static void set(KeyMapping key, boolean down, boolean pressed) {
		((KeyMappingAccessor) key).sensorai$setDown(down);
		((KeyMappingAccessor) key).sensorai$setClickCount(pressed ? 1 : 0);
	}
}
