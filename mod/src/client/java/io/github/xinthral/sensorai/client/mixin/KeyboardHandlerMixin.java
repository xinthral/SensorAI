package io.github.xinthral.sensorai.client.mixin;

import io.github.xinthral.sensorai.client.Lockstep;
import net.minecraft.client.KeyboardHandler;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(KeyboardHandler.class)
abstract class KeyboardHandlerMixin {
	/** Only the agent uses inventory screens. */
	@Inject(method = {"keyPress", "charTyped"}, at = @At("HEAD"), cancellable = true)
	private void sensorai$ignoreRealKeys(CallbackInfo ci) {
		if (Lockstep.controlsScreen()) {
			ci.cancel();
		}
	}
}
