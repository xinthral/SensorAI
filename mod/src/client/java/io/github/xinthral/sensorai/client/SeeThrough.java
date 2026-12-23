package io.github.xinthral.sensorai.client;

import net.minecraft.world.level.block.BaseFireBlock;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.GrowingPlantBlock;
import net.minecraft.world.level.block.HalfTransparentBlock;
import net.minecraft.world.level.block.HoneyBlock;
import net.minecraft.world.level.block.IronBarsBlock;
import net.minecraft.world.level.block.LadderBlock;
import net.minecraft.world.level.block.LeavesBlock;
import net.minecraft.world.level.block.LilyPadBlock;
import net.minecraft.world.level.block.NetherPortalBlock;
import net.minecraft.world.level.block.SlimeBlock;
import net.minecraft.world.level.block.SpawnerBlock;
import net.minecraft.world.level.block.StainedGlassBlock;
import net.minecraft.world.level.block.StainedGlassPaneBlock;
import net.minecraft.world.level.block.SugarCaneBlock;
import net.minecraft.world.level.block.TintedGlassBlock;
import net.minecraft.world.level.block.VegetationBlock;
import net.minecraft.world.level.block.VineBlock;
import net.minecraft.world.level.block.WebBlock;

/**
 * How much of the view a block hides, in percent. A ray stops where the total reaches 100, so it
 * passes any amount of water and clear glass, three plants, or one leaf block.
 *
 * <p>Anything not listed is solid. A door with windows, for example, hides more than it should
 * rather than less.
 */
final class SeeThrough {
	static final int OPAQUE = 100;

	private SeeThrough() {
	}

	static int opacity(Block block) {
		if (block == Blocks.WATER) {
			return 0;
		}
		if (block instanceof LeavesBlock || block instanceof SlimeBlock || block instanceof HoneyBlock
				|| block instanceof NetherPortalBlock || block instanceof BaseFireBlock || block instanceof SpawnerBlock) {
			return 50;
		}
		if (block instanceof StainedGlassBlock || block instanceof StainedGlassPaneBlock || block instanceof TintedGlassBlock) {
			return 25;
		}
		if (block instanceof HalfTransparentBlock || block instanceof IronBarsBlock) {
			return block == Blocks.GLASS || block == Blocks.GLASS_PANE ? 0 : 25;
		}
		if (block instanceof LilyPadBlock) {
			return OPAQUE;
		}
		if (block instanceof VegetationBlock || block instanceof GrowingPlantBlock || block instanceof SugarCaneBlock
				|| block instanceof VineBlock || block instanceof LadderBlock || block instanceof WebBlock) {
			return 25;
		}
		return OPAQUE;
	}
}
