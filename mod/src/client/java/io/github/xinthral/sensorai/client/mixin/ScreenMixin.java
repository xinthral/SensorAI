package io.github.xinthral.sensorai.client.mixin;

import io.github.xinthral.sensorai.client.ScreenCheck;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.screens.Screen;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(Screen.class)
abstract class ScreenMixin {
	@Inject(method = "extractRenderStateWithTooltipAndSubtitles", at = @At("HEAD"))
	private void sensorai$beforeDrawing(GuiGraphicsExtractor graphics, CallbackInfo ci) {
		ScreenCheck.begin();
	}

	@Inject(method = "extractRenderStateWithTooltipAndSubtitles", at = @At("RETURN"))
	private void sensorai$afterDrawing(GuiGraphicsExtractor graphics, CallbackInfo ci) {
		ScreenCheck.end((Screen) (Object) this, graphics);
	}
}
