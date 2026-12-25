package io.github.xinthral.sensorai.client;

import java.util.ArrayList;
import java.util.List;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.inventory.AbstractContainerMenu;
import net.minecraft.world.inventory.ContainerInput;
import net.minecraft.world.inventory.Slot;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;

/** Works out which items a click moved between slots, by comparing the slots before and after. */
public final class ItemMoves {
	private static final int NONE = -1;
	/** The slot the carried items were taken from. */
	private static int origin = NONE;

	private ItemMoves() {
	}

	public static void around(AbstractContainerMenu menu, int clicked, ContainerInput input, Player player, Runnable click) {
		if (!(player instanceof ServerPlayer)) {
			click.run();
			return;
		}
		List<ItemStack> before = new ArrayList<>();
		menu.slots.forEach(slot -> before.add(slot.getItem().copy()));
		ItemStack carriedBefore = menu.getCarried().copy();
		if (carriedBefore.isEmpty()) {
			origin = NONE;
		}
		click.run();

		for (int i = 0; i < before.size(); i++) {
			Slot slot = menu.slots.get(i);
			ItemStack now = slot.getItem();
			// Slots that only show a result fill up by themselves.
			if (now.isEmpty() || amount(now, now.getItem()) <= amount(before.get(i), now.getItem()) || !slot.mayPlace(now)) {
				continue;
			}
			int from = input == ContainerInput.QUICK_MOVE ? clicked
					: carriedBefore.is(now.getItem()) ? origin : takenFrom(menu, before, now.getItem());
			if (from != NONE && from != i) {
				EventLog.moved(player, now.getItem(), from, i);
			}
		}
		ItemStack carried = menu.getCarried();
		if (!carried.isEmpty() && !carriedBefore.is(carried.getItem())) {
			origin = clicked;
		}
	}

	private static int takenFrom(AbstractContainerMenu menu, List<ItemStack> before, Item item) {
		for (int i = 0; i < before.size(); i++) {
			if (amount(menu.slots.get(i).getItem(), item) < amount(before.get(i), item)) {
				return i;
			}
		}
		return NONE;
	}

	private static int amount(ItemStack stack, Item item) {
		return stack.is(item) ? stack.getCount() : 0;
	}
}
