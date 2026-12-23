package io.github.xinthral.sensorai.client.mixin;

import com.llamalad7.mixinextras.sugar.Local;
import io.github.xinthral.sensorai.client.EventLog;
import net.minecraft.world.entity.item.ItemEntity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.Item;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(ItemEntity.class)
abstract class ItemEntityMixin {
	/** What didn't fit in the inventory is still in the stack, so it isn't counted. */
	@Inject(method = "playerTouch", at = @At(value = "INVOKE",
			target = "Lnet/minecraft/world/entity/player/Player;take(Lnet/minecraft/world/entity/Entity;I)V"))
	private void sensorai$pickedUp(Player player, CallbackInfo ci, @Local Item item, @Local int count) {
		EventLog.pickedUp(player, item, count - ((ItemEntity) (Object) this).getItem().getCount());
	}
}
