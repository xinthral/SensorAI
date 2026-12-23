package io.github.xinthral.sensorai.client.mixin;

import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import com.llamalad7.mixinextras.injector.wrapoperation.WrapOperation;
import io.github.xinthral.sensorai.client.EventLog;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.inventory.FurnaceResultSlot;
import net.minecraft.world.item.ItemStack;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;

@Mixin(FurnaceResultSlot.class)
abstract class FurnaceResultSlotMixin {
	@WrapOperation(method = "checkTakeAchievements(Lnet/minecraft/world/item/ItemStack;)V", at = @At(value = "INVOKE",
			target = "Lnet/minecraft/world/item/ItemStack;onCraftedBy(Lnet/minecraft/world/entity/player/Player;I)V"))
	private void sensorai$smelted(ItemStack stack, Player player, int count, Operation<Void> original) {
		if (count > 0) {
			EventLog.smelted(player, stack.getItem(), count);
		}
		original.call(stack, player, count);
	}
}
