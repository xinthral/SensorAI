package io.github.xinthral.sensorai.client;

import com.mojang.blaze3d.platform.InputConstants;
import io.github.xinthral.sensorai.SensorAI;
import io.github.xinthral.sensorai.client.Vision.Seen;
import io.github.xinthral.sensorai.proto.Action;
import io.github.xinthral.sensorai.proto.Crosshair;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.StringJoiner;
import net.fabricmc.fabric.api.client.keymapping.v1.KeyMappingHelper;
import net.fabricmc.fabric.api.client.rendering.v1.hud.HudElementRegistry;
import net.minecraft.client.KeyMapping;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.resources.Identifier;
import net.minecraft.util.Mth;

/**
 * Shows what the agent sees: one dot where each ray crosses the screen, coloured by what it met. A
 * smaller dot inside is what lies behind a see-through surface. F8 turns it on and off.
 *
 * <p>Rays are cast again for every frame, so a dot always matches the picture under it.
 */
final class Overlay {
	private static final int WHITE = 0xFFFFFFFF;
	private static final int BLACK = 0xFF000000;
	private static final int SKY = 0x60FFFFFF;
	private static final int PANEL = 0xA0000000;
	private static final int LINE_HEIGHT = 10;
	private static final int LEGEND_LINES = 10;
	private static final KeyMapping KEY = KeyMappingHelper.registerKeyMapping(
			new KeyMapping("key.sensorai.overlay", InputConstants.KEY_F8, KeyMapping.Category.MISC));
	private static final List<String> NAMES = Types.visionTable();

	private static boolean shown = Boolean.getBoolean("sensorai.overlay");

	private Overlay() {
	}

	static void register() {
		HudElementRegistry.addLast(Identifier.fromNamespaceAndPath(SensorAI.MOD_ID, "overlay"), Overlay::draw);
	}

	static void show(boolean show) {
		shown = show;
	}

	private static void draw(GuiGraphicsExtractor graphics) {
		while (KEY.consumeClick()) {
			shown = !shown;
		}
		Minecraft mc = Minecraft.getInstance();
		if (!shown || mc.level == null || mc.player == null) {
			return;
		}
		Vision vision = new Vision(mc.level, mc.player);
		Seen[] rays = vision.look();
		drawDots(graphics, mc, rays);
		drawPanel(graphics, mc, rays, Sensors.crosshair(mc, vision));
	}

	private static void drawDots(GuiGraphicsExtractor graphics, Minecraft mc, Seen[] rays) {
		double pixelsPerUnit = graphics.guiHeight() / 2.0 / Math.tan(Math.toRadians(mc.options.fov().get() / 2.0));
		int ray = 0;
		for (float up : Vision.ROWS) {
			for (float right : Vision.COLUMNS) {
				Seen seen = rays[ray++];
				int x = (int) Math.floor(graphics.guiWidth() / 2.0 + right * pixelsPerUnit);
				int y = (int) Math.floor(graphics.guiHeight() / 2.0 - up * pixelsPerUnit);
				if (seen.type == 0) {
					graphics.fill(x, y, x + 1, y + 1, SKY);
					continue;
				}
				graphics.fill(x - 2, y - 2, x + 3, y + 3, seen.type == Types.DARK ? WHITE : BLACK);
				graphics.fill(x - 1, y - 1, x + 2, y + 2, color(seen.type));
				if (seen.backType != 0) {
					graphics.fill(x, y, x + 1, y + 1, color(seen.backType));
				}
			}
		}
	}

	private static void drawPanel(GuiGraphicsExtractor graphics, Minecraft mc, Seen[] rays, Crosshair crosshair) {
		List<String> lines = new ArrayList<>();
		lines.add(String.format(Locale.ROOT, "health %.1f  hunger %d  air %d  armor %d", mc.player.getHealth(),
				mc.player.getFoodData().getFoodLevel(), Math.max(0, mc.player.getAirSupply()), mc.player.getArmorValue()));
		lines.add("crosshair: " + name(crosshair.getTypeId()) + (crosshair.getInReach() ? ", in reach" : "")
				+ String.format(Locale.ROOT, ", broken %.0f%%", crosshair.getBreakProgress() * 100));
		lines.add("inputs: " + describe(AgentInput.current()));

		Map<Integer, Integer> counts = new LinkedHashMap<>();
		for (Seen seen : rays) {
			if (seen.type != 0) {
				counts.merge(seen.type, 1, Integer::sum);
			}
			if (seen.backType != 0) {
				counts.merge(seen.backType, 1, Integer::sum);
			}
		}
		List<Map.Entry<Integer, Integer>> legend = counts.entrySet().stream()
				.sorted(Map.Entry.<Integer, Integer>comparingByValue().reversed()).limit(LEGEND_LINES).toList();

		int width = lines.stream().mapToInt(mc.font::width).max().orElse(0);
		graphics.fill(0, 0, width + 6, (lines.size() + legend.size()) * LINE_HEIGHT + 4, PANEL);
		int y = 3;
		for (String line : lines) {
			graphics.text(mc.font, line, 3, y, WHITE);
			y += LINE_HEIGHT;
		}
		for (Map.Entry<Integer, Integer> entry : legend) {
			graphics.fill(3, y, 10, y + 7, WHITE);
			graphics.fill(4, y + 1, 9, y + 6, color(entry.getKey()));
			graphics.text(mc.font, name(entry.getKey()) + " " + entry.getValue(), 14, y, WHITE);
			y += LINE_HEIGHT;
		}
	}

	private static String name(int type) {
		return type == 0 ? "nothing" : NAMES.get(type).replace("minecraft:", "");
	}

	private static String describe(Action action) {
		StringJoiner inputs = new StringJoiner(" ");
		action.getAllFields().forEach((field, value) -> inputs.add(value.equals(true) ? field.getName() : field.getName() + "=" + value));
		return inputs.length() == 0 ? "none" : inputs.toString();
	}

	/** Neighbouring numbers get very different hues. */
	private static int color(int type) {
		if (type == Types.DARK) {
			return BLACK;
		}
		float hue = type * 0.618034f % 1;
		float brightness = type % 3 == 0 ? 0.65f : 1;
		return 0xFF000000 | Mth.hsvToRgb(hue, type % 2 == 0 ? 0.9f : 0.55f, brightness);
	}
}
