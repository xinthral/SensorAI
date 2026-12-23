package io.github.xinthral.sensorai.client.mixin;

import com.llamalad7.mixinextras.injector.wrapmethod.WrapMethod;
import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import io.github.xinthral.sensorai.client.EventLog;
import net.minecraft.advancements.AdvancementHolder;
import net.minecraft.server.PlayerAdvancements;
import net.minecraft.server.level.ServerPlayer;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;

@Mixin(PlayerAdvancements.class)
abstract class PlayerAdvancementsMixin {
	@Shadow
	private ServerPlayer player;

	@WrapMethod(method = "award")
	private boolean sensorai$unlocked(AdvancementHolder advancement, String criterion, Operation<Boolean> original) {
		PlayerAdvancements self = (PlayerAdvancements) (Object) this;
		boolean before = self.getOrStartProgress(advancement).isDone();
		boolean changed = original.call(advancement, criterion);
		if (!before && self.getOrStartProgress(advancement).isDone()) {
			EventLog.unlocked(player, advancement);
		}
		return changed;
	}
}
