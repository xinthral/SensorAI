package io.github.xinthral.sensorai.client.mixin;

import io.github.xinthral.sensorai.client.Lockstep;
import net.minecraft.server.MinecraftServer;
import net.minecraft.util.Util;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

@Mixin(MinecraftServer.class)
abstract class MinecraftServerMixin {
	@Shadow
	private long nextTickTimeNanos;

	@Inject(method = "waitUntilNextTick", at = @At("HEAD"), cancellable = true)
	private void sensorai$waitForTurn(CallbackInfo ci) {
		if (Lockstep.waitForTurn(this)) {
			// Otherwise time spent frozen would count as the server falling behind.
			nextTickTimeNanos = Util.getNanos();
			ci.cancel();
		}
	}

	/** Optional work must not depend on how fast this computer is. */
	@Inject(method = "haveTime", at = @At("HEAD"), cancellable = true)
	private void sensorai$alwaysHaveTime(CallbackInfoReturnable<Boolean> cir) {
		if (Lockstep.controls(this)) {
			cir.setReturnValue(true);
		}
	}
}
