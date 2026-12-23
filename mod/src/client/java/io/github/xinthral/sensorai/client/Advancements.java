package io.github.xinthral.sensorai.client;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import net.minecraft.advancements.AdvancementHolder;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerPlayer;

/**
 * The advancements a player can see in the menu, without the hidden ones that unlock recipes. Read
 * from the server while it is parked; unlocking one is announced on screen, so it is fair to report.
 */
final class Advancements {
	private MinecraftServer server;
	private List<AdvancementHolder> visible = List.of();

	/** Entry 0 stands for nothing. */
	List<String> table(MinecraftServer current) {
		load(current);
		List<String> table = new ArrayList<>(List.of(""));
		visible.forEach(advancement -> table.add(advancement.id().toString()));
		return table;
	}

	List<Integer> unlocked(ServerPlayer player) {
		load(player.level().getServer());
		List<Integer> unlocked = new ArrayList<>();
		for (int i = 0; i < visible.size(); i++) {
			if (player.getAdvancements().getOrStartProgress(visible.get(i)).isDone()) {
				unlocked.add(i + 1);
			}
		}
		return unlocked;
	}

	private void load(MinecraftServer current) {
		if (server != current) {
			server = current;
			visible = current.getAdvancements().getAllAdvancements().stream()
					.filter(advancement -> advancement.value().display().isPresent())
					.sorted(Comparator.comparing(advancement -> advancement.id().toString()))
					.toList();
		}
	}
}
