package io.github.xinthral.sensorai.client.mixin;

import com.llamalad7.mixinextras.injector.wrapmethod.WrapMethod;
import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import io.github.xinthral.sensorai.client.ItemMoves;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.inventory.AbstractContainerMenu;
import net.minecraft.world.inventory.ContainerInput;
import org.spongepowered.asm.mixin.Mixin;

@Mixin(AbstractContainerMenu.class)
abstract class AbstractContainerMenuMixin {
	@WrapMethod(method = "clicked")
	private void sensorai$moved(int slot, int button, ContainerInput input, Player player, Operation<Void> original) {
		ItemMoves.around((AbstractContainerMenu) (Object) this, slot, input, player, () -> original.call(slot, button, input, player));
	}
}
