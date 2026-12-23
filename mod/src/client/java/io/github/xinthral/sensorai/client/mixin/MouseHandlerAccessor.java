package io.github.xinthral.sensorai.client.mixin;

import net.minecraft.client.MouseHandler;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.gen.Accessor;

@Mixin(MouseHandler.class)
public interface MouseHandlerAccessor {
	@Accessor("xpos")
	void sensorai$setX(double x);

	@Accessor("ypos")
	void sensorai$setY(double y);
}
