package io.github.xinthral.sensorai.client;

import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.gui.screens.inventory.AbstractContainerScreen;
import net.minecraft.client.gui.screens.inventory.InventoryScreen;
import net.minecraft.core.Holder;
import net.minecraft.core.Registry;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.world.effect.MobEffect;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.inventory.AbstractContainerMenu;
import net.minecraft.world.inventory.MenuType;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.block.Block;

/** Numbers for blocks, items and so on, and the tables that turn them back into names. */
final class Types {
	static final int DARK = 1;
	private static final int FIRST_BLOCK = 2;
	private static final int FIRST_ENTITY = FIRST_BLOCK + BuiltInRegistries.BLOCK.size();
	private static final int INVENTORY_SCREEN = 1;
	private static final int FIRST_MENU = 2;

	private Types() {
	}

	static int of(Block block) {
		return FIRST_BLOCK + BuiltInRegistries.BLOCK.getId(block);
	}

	static int of(Entity entity) {
		return FIRST_ENTITY + BuiltInRegistries.ENTITY_TYPE.getId(entity.getType());
	}

	static int of(ItemStack stack) {
		return stack.isEmpty() ? 0 : BuiltInRegistries.ITEM.getId(stack.getItem());
	}

	static int of(Holder<MobEffect> effect) {
		return 1 + BuiltInRegistries.MOB_EFFECT.getId(effect.value());
	}

	/** 0 when no screen is open. The last entry stands for every screen without a container. */
	static int of(Screen screen) {
		if (screen == null) {
			return 0;
		}
		if (screen instanceof InventoryScreen) {
			return INVENTORY_SCREEN;
		}
		return screen instanceof AbstractContainerScreen<?> container ? menuType(container.getMenu())
				: FIRST_MENU + BuiltInRegistries.MENU.size();
	}

	private static int menuType(AbstractContainerMenu menu) {
		Optional<MenuType<?>> type = BuiltInRegistries.MENU.stream().filter(t -> isType(menu, t)).findFirst();
		return FIRST_MENU + type.map(BuiltInRegistries.MENU::getId).orElse(BuiltInRegistries.MENU.size());
	}

	/** Menus without a type, such as a horse's, throw instead of returning null. */
	private static boolean isType(AbstractContainerMenu menu, MenuType<?> type) {
		try {
			return menu.getType() == type;
		} catch (UnsupportedOperationException e) {
			return false;
		}
	}

	static List<String> visionTable() {
		List<String> table = new ArrayList<>(List.of("", "sensorai:dark"));
		addNames(table, "", BuiltInRegistries.BLOCK);
		addNames(table, "entity:", BuiltInRegistries.ENTITY_TYPE);
		return table;
	}

	static List<String> itemTable() {
		List<String> table = new ArrayList<>();
		addNames(table, "", BuiltInRegistries.ITEM);
		table.set(0, ""); // air
		return table;
	}

	static List<String> effectTable() {
		List<String> table = new ArrayList<>(List.of(""));
		addNames(table, "", BuiltInRegistries.MOB_EFFECT);
		return table;
	}

	static List<String> screenTable() {
		List<String> table = new ArrayList<>(List.of("", "minecraft:inventory"));
		addNames(table, "", BuiltInRegistries.MENU);
		table.add("sensorai:other");
		return table;
	}

	private static <T> void addNames(List<String> table, String prefix, Registry<T> registry) {
		for (int id = 0; id < registry.size(); id++) {
			table.add(prefix + registry.getKey(registry.byId(id)));
		}
	}
}
