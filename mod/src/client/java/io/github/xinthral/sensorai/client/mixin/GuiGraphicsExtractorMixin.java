package io.github.xinthral.sensorai.client.mixin;

import io.github.xinthral.sensorai.client.ScreenCheck;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(GuiGraphicsExtractor.class)
abstract class GuiGraphicsExtractorMixin {
	/** Every item picture passes here. Only used by tests. */
	@Inject(method = "item(Lnet/minecraft/world/entity/LivingEntity;Lnet/minecraft/world/level/Level;Lnet/minecraft/world/item/ItemStack;III)V", at = @At("HEAD"))
	private void sensorai$drawn(LivingEntity owner, Level level, ItemStack stack, int x, int y, int seed, CallbackInfo ci) {
		if (!stack.isEmpty()) {
			ScreenCheck.item(stack, x, y);
		}
	}
}
