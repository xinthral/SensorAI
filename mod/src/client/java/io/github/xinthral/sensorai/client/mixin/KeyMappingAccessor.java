package io.github.xinthral.sensorai.client.mixin;

import net.minecraft.client.KeyMapping;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.gen.Accessor;

@Mixin(KeyMapping.class)
public interface KeyMappingAccessor {
	@Accessor("isDown")
	void sensorai$setDown(boolean down);

	@Accessor("clickCount")
	void sensorai$setClickCount(int count);
}
