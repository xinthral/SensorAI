package io.github.xinthral.sensorai.client;

import io.github.xinthral.sensorai.client.mixin.ContainerScreenAccessor;
import io.github.xinthral.sensorai.client.mixin.MinecraftAccessor;
import io.github.xinthral.sensorai.client.mixin.MouseHandlerAccessor;
import io.github.xinthral.sensorai.proto.Action;
import net.minecraft.client.InputType;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.components.AbstractButton;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.gui.screens.inventory.AbstractContainerScreen;
import net.minecraft.client.input.MouseButtonEvent;
import net.minecraft.client.input.MouseButtonInfo;

/**
 * The agent's mouse cursor in inventory screens. Positions are in slots from the middle of the
 * screen, so they mean the same in a window of any size.
 */
final class Cursor {
	/** Width and height of a slot, in the game's screen pixels. */
	static final double SLOT = 18;
	/** How far the cursor can leave the inventory's picture. Clicking there drops the carried item. */
	private static final double MARGIN = 1.5;
	private static final int LEFT = 1;
	private static final int RIGHT = 3;
	private static final int SHIFT = 1;
	/** The game's limit is 250 ms on the clock. Counting ticks makes it independent of speed. */
	private static final int DOUBLE_CLICK_TICKS = 5;

	private static Screen screen;
	private static double x;
	private static double y;
	private static int lastButton;
	private static long lastClickTick;

	private Cursor() {
	}

	static boolean canUse(Screen screen) {
		return screen instanceof AbstractContainerScreen<?>;
	}

	static double x() {
		return x;
	}

	static double y() {
		return y;
	}

	/** Puts the game's cursor where the agent's is: in the middle whenever a screen opens. */
	static void follow(Minecraft mc) {
		Screen current = mc.gui.screen();
		if (current != screen) {
			screen = current;
			x = 0;
			y = 0;
			lastButton = 0;
		}
		if (!canUse(current)) {
			return;
		}
		mc.setLastInputType(InputType.MOUSE); // otherwise the game ignores where the cursor is
		MouseHandlerAccessor mouse = (MouseHandlerAccessor) mc.mouseHandler;
		mouse.sensorai$setX(pixelX(current) * mc.getWindow().getScreenWidth() / mc.getWindow().getGuiScaledWidth());
		mouse.sensorai$setY(pixelY(current) * mc.getWindow().getScreenHeight() / mc.getWindow().getGuiScaledHeight());
	}

	/** Moves, then clicks. Each click is one full press and release. */
	static void act(Minecraft mc, Action action) {
		follow(mc);
		ContainerScreenAccessor picture = (ContainerScreenAccessor) screen;
		x = limit(x + action.getMouseX(), picture.sensorai$imageWidth());
		y = limit(y + action.getMouseY(), picture.sensorai$imageHeight());
		follow(mc);
		if (action.getAttack()) {
			click(mc, LEFT, action.getSneak());
		}
		if (action.getUse() && mc.gui.screen() == screen) {
			click(mc, RIGHT, action.getSneak());
		}
	}

	private static void click(Minecraft mc, int button, boolean shift) {
		AbstractContainerScreen<?> container = (AbstractContainerScreen<?>) screen;
		MouseButtonEvent event = new MouseButtonEvent(pixelX(screen), pixelY(screen), new MouseButtonInfo(button, shift ? SHIFT : 0));
		if (container.getChildAt(event.x(), event.y()).orElse(null) instanceof AbstractButton) {
			return; // the recipe book's button; the agent crafts by hand
		}
		long tick = ((MinecraftAccessor) mc).sensorai$clientTickCount();
		boolean doubleClick = button == lastButton && tick - lastClickTick < DOUBLE_CLICK_TICKS;
		lastButton = button;
		lastClickTick = tick;
		container.mouseClicked(event, doubleClick);
		if (mc.gui.screen() == screen) {
			container.mouseReleased(event);
		}
	}

	private static double limit(double position, int pictureSize) {
		double furthest = pictureSize / 2.0 / SLOT + MARGIN;
		return Math.clamp(position, -furthest, furthest);
	}

	private static double pixelX(Screen screen) {
		return screen.width / 2.0 + x * SLOT;
	}

	private static double pixelY(Screen screen) {
		return screen.height / 2.0 + y * SLOT;
	}
}
