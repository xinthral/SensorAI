package io.github.xinthral.sensorai.client.mixin;

import io.github.xinthral.sensorai.client.Lockstep;
import net.minecraft.client.MouseHandler;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(MouseHandler.class)
abstract class MouseHandlerMixin {
	/** Only the agent turns the camera. */
	@Inject(method = "turnPlayer", at = @At("HEAD"), cancellable = true)
	private void sensorai$ignoreRealMouse(double mousea, CallbackInfo ci) {
		if (Lockstep.isActive()) {
			ci.cancel();
		}
	}

	/** Only the agent moves the cursor and clicks in inventory screens. */
	@Inject(method = {"onButton", "onMove", "onScroll", "handleAccumulatedMovement"}, at = @At("HEAD"), cancellable = true)
	private void sensorai$ignoreRealCursor(CallbackInfo ci) {
		if (Lockstep.controlsScreen()) {
			ci.cancel();
		}
	}
}
