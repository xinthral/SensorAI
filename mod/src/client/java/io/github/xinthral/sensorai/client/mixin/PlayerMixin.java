package io.github.xinthral.sensorai.client.mixin;

import com.llamalad7.mixinextras.injector.wrapmethod.WrapMethod;
import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import io.github.xinthral.sensorai.client.EventLog;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.entity.player.Player;
import org.spongepowered.asm.mixin.Mixin;

@Mixin(Player.class)
abstract class PlayerMixin {
	/** Measures health really lost, after armor and absorption, including the final hit. */
	@WrapMethod(method = "actuallyHurt")
	private void sensorai$hurt(ServerLevel level, DamageSource source, float damage, Operation<Void> original) {
		Player self = (Player) (Object) this;
		float before = self.getHealth();
		original.call(level, source, damage);
		if (self.getHealth() < before) {
			EventLog.hurt(self, source, before - self.getHealth());
		}
	}
}
