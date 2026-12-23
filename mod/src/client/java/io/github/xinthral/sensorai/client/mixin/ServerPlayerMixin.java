package io.github.xinthral.sensorai.client.mixin;

import io.github.xinthral.sensorai.client.EventLog;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.damagesource.DamageSource;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(ServerPlayer.class)
abstract class ServerPlayerMixin {
	@Inject(method = "die", at = @At("HEAD"))
	private void sensorai$died(DamageSource source, CallbackInfo ci) {
		EventLog.died((ServerPlayer) (Object) this, source);
	}
}
