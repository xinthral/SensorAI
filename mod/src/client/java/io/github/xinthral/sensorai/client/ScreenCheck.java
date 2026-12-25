package io.github.xinthral.sensorai.client;

import io.github.xinthral.sensorai.SensorAI;
import io.github.xinthral.sensorai.proto.Gui;
import io.github.xinthral.sensorai.proto.Slots;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.components.inventory.SlotGroup;
import net.minecraft.client.gui.components.inventory.SlotWidget;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.world.item.ItemStack;

/**
 * For tests, with {@code sensorai.checkScreens} and a watched game: compares what the agent was told
 * about a screen with the items the game then really draws. Results go to the log.
 */
public final class ScreenCheck {
	private static final boolean ON = Boolean.getBoolean("sensorai.checkScreens");
	private static final double HALF_ITEM = 8;
	private static final double CLOSE = 0.01;

	private static Gui told;
	private static List<Drawn> drawn;
	private static long pictures;
	private static long withoutScreen;
	private static long items;
	private static long wrong;

	/** An item's picture, by its middle. */
	private record Drawn(ItemStack stack, double x, double y) {
	}

	private ScreenCheck() {
	}

	/** What the agent was just told; it holds until the next tick. */
	static void expect(Gui gui) {
		if (!ON) {
			return;
		}
		told = gui;
		if (Minecraft.getInstance().gui.screen() == null) {
			withoutScreen++;
			if (!gui.equals(Gui.getDefaultInstance())) {
				fail("something was reported while no screen was open");
			}
		}
	}

	static void outdated() {
		told = null;
	}

	/** The screen is about to be drawn. */
	public static void begin() {
		drawn = ON && told != null ? new ArrayList<>() : null;
	}

	public static void item(ItemStack stack, int x, int y) {
		if (drawn != null) {
			drawn.add(new Drawn(stack.copy(), x + HALF_ITEM, y + HALF_ITEM));
		}
	}

	public static void end(Screen screen, GuiGraphicsExtractor graphics) {
		if (drawn == null || !Cursor.canUse(screen)) {
			drawn = null;
			return;
		}
		pictures++;
		items += drawn.size();
		String problem = compare(screen, graphics);
		if (problem != null) {
			fail(problem);
		}
		drawn = null;
	}

	static void report() {
		if (ON) {
			SensorAI.LOGGER.info("Screen check: {} pictures, {} items, {} without a screen, {} wrong", pictures, items, withoutScreen, wrong);
		}
	}

	private static void fail(String problem) {
		wrong++;
		SensorAI.LOGGER.error("Screen check failed: {}", problem);
	}

	private static String compare(Screen screen, GuiGraphicsExtractor graphics) {
		if (told.getScreenType() != Types.of(screen)) {
			return "another screen was reported";
		}
		double middleX = screen.width / 2.0;
		double middleY = screen.height / 2.0;
		double cursorX = middleX + told.getCursorX() * Cursor.SLOT;
		double cursorY = middleY + told.getCursorY() * Cursor.SLOT;
		// The game rounds the cursor down to whole pixels for drawing.
		if (Math.abs(graphics.mouseX() + 0.5 - cursorX) > 0.51 || Math.abs(graphics.mouseY() + 0.5 - cursorY) > 0.51) {
			return "the cursor is at " + graphics.mouseX() + ", " + graphics.mouseY() + ", not " + cursorX + ", " + cursorY;
		}

		// Every slot the game shows, where it shows it.
		int hovered = -1;
		FloatView x = new FloatView(told.getSlotX());
		FloatView y = new FloatView(told.getSlotY());
		int count = x.size();
		Set<Integer> matched = new HashSet<>();
		for (Object child : screen.children()) {
			if (!(child instanceof SlotGroup group)) {
				continue;
			}
			for (SlotWidget widget : group.children()) {
				if (!widget.slot().isActive()) {
					continue;
				}
				double[] place = {widget.getX() + widget.getWidth() / 2.0, widget.getY() + widget.getHeight() / 2.0};
				int slot = find(x, y, count, (place[0] - middleX) / Cursor.SLOT, (place[1] - middleY) / Cursor.SLOT);
				if (slot < 0 || !matched.add(slot)) {
					return "the slot at " + place[0] + ", " + place[1] + " was not reported";
				}
				if (widget.isHovered()) {
					hovered = slot;
				}
			}
		}
		if (matched.size() != count) {
			return count + " slots were reported, but " + matched.size() + " are shown";
		}
		if (hovered != (told.hasHoveredSlot() ? told.getHoveredSlot() : -1)) {
			return "slot " + hovered + " is highlighted";
		}

		// Every item drawn, and no others.
		Set<Integer> filled = new HashSet<>();
		boolean carried = false;
		for (Drawn item : drawn) {
			int slot = find(x, y, count, (item.x - middleX) / Cursor.SLOT, (item.y - middleY) / Cursor.SLOT);
			boolean atCursor = item.x == graphics.mouseX() && item.y == graphics.mouseY();
			if (slot >= 0 && !filled.contains(slot) && same(told.getSlots(), slot, item.stack)) {
				filled.add(slot);
			} else if (atCursor && !carried && told.hasCarried() && same(told.getCarried(), 0, item.stack)) {
				carried = true;
			} else {
				return item.stack + " is drawn at " + item.x + ", " + item.y + " but was not reported";
			}
		}
		for (int slot = 0; slot < count; slot++) {
			if (itemId(told.getSlots(), slot) != 0 && !filled.contains(slot)) {
				return "slot " + slot + " was reported with an item that isn't drawn";
			}
		}
		return told.hasCarried() && itemId(told.getCarried(), 0) != 0 && !carried ? "a carried item was reported but isn't drawn" : null;
	}

	private static int find(FloatView x, FloatView y, int count, double wantedX, double wantedY) {
		for (int slot = 0; slot < count; slot++) {
			if (Math.abs(x.get(slot) - wantedX) < CLOSE && Math.abs(y.get(slot) - wantedY) < CLOSE) {
				return slot;
			}
		}
		return -1;
	}

	private static boolean same(Slots slots, int slot, ItemStack stack) {
		float wear = stack.isDamageableItem() ? 1 - (float) stack.getDamageValue() / stack.getMaxDamage() : 1;
		return itemId(slots, slot) == Types.of(stack) && Byte.toUnsignedInt(slots.getCount().byteAt(slot)) == stack.getCount()
				&& Math.abs(new FloatView(slots.getDurability()).get(slot) - wear) < CLOSE;
	}

	private static int itemId(Slots slots, int slot) {
		return Short.toUnsignedInt(ByteBuffer.wrap(slots.getItemId().toByteArray()).order(ByteOrder.LITTLE_ENDIAN).getShort(slot * 2));
	}

	private record FloatView(ByteBuffer bytes) {
		FloatView(com.google.protobuf.ByteString packed) {
			this(ByteBuffer.wrap(packed.toByteArray()).order(ByteOrder.LITTLE_ENDIAN));
		}

		int size() {
			return bytes.capacity() / 4;
		}

		float get(int index) {
			return bytes.getFloat(index * 4);
		}
	}
}
