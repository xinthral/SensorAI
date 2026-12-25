package io.github.xinthral.sensorai.client.mixin;

import net.minecraft.client.gui.components.inventory.SlotWidget;
import net.minecraft.client.gui.screens.inventory.AbstractContainerScreen;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.gen.Accessor;
import org.spongepowered.asm.mixin.gen.Invoker;

@Mixin(AbstractContainerScreen.class)
public interface ContainerScreenAccessor {
	@Accessor("leftPos")
	int sensorai$left();

	@Accessor("topPos")
	int sensorai$top();

	@Accessor("imageWidth")
	int sensorai$imageWidth();

	@Accessor("imageHeight")
	int sensorai$imageHeight();

	/** Null when the cursor is between slots. */
	@Invoker("getHoveredSlot")
	SlotWidget sensorai$hoveredSlot();
}
