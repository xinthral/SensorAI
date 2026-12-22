package io.github.xinthral.sensorai.client.mixin;

import com.mojang.blaze3d.platform.FramerateLimitTracker;
import io.github.xinthral.sensorai.client.Lockstep;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

@Mixin(FramerateLimitTracker.class)
abstract class FramerateLimitTrackerMixin {
	private static final int UNLIMITED = 260;

	/** Each step draws one frame, so any frame limit, including the idle one, would slow training. */
	@Inject(method = "getFramerateLimit", at = @At("HEAD"), cancellable = true)
	private void sensorai$unlimited(CallbackInfoReturnable<Integer> cir) {
		if (Lockstep.isActive()) {
			cir.setReturnValue(UNLIMITED);
		}
	}
}
