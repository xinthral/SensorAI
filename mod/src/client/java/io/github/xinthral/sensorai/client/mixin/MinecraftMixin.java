package io.github.xinthral.sensorai.client.mixin;

import com.llamalad7.mixinextras.injector.ModifyExpressionValue;
import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import com.llamalad7.mixinextras.injector.wrapoperation.WrapOperation;
import io.github.xinthral.sensorai.client.Lockstep;
import io.github.xinthral.sensorai.client.SensorAIClient;
import net.minecraft.client.Minecraft;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(Minecraft.class)
abstract class MinecraftMixin {
	@ModifyExpressionValue(method = "runTick", at = @At(value = "INVOKE",
			target = "Lnet/minecraft/client/DeltaTracker$Timer;advanceGameTime(J)I"))
	private int sensorai$chooseTicks(int normalTicks) {
		Lockstep lockstep = SensorAIClient.lockstep();
		return lockstep == null ? normalTicks : lockstep.ticksForFrame((Minecraft) (Object) this, normalTicks);
	}

	@WrapOperation(method = "runTick", at = @At(value = "INVOKE",
			target = "Lnet/minecraft/client/Minecraft;tick()V"))
	private void sensorai$tickInTurns(Minecraft self, Operation<Void> tick) {
		Lockstep lockstep = SensorAIClient.lockstep();
		if (lockstep == null) {
			tick.call(self);
		} else {
			lockstep.tick(self, () -> tick.call(self));
		}
	}

	/** A paused client would stop ticking while the server's turn still counts. */
	@ModifyExpressionValue(method = "runTick", at = @At(value = "INVOKE",
			target = "Lnet/minecraft/client/gui/Gui;isPausing()Z"))
	private boolean sensorai$neverPause(boolean pausing) {
		return pausing && !Lockstep.isActive();
	}

	@Inject(method = "pauseIfInactive", at = @At("HEAD"), cancellable = true)
	private void sensorai$runInBackground(CallbackInfo ci) {
		if (Lockstep.isActive()) {
			ci.cancel();
		}
	}
}
