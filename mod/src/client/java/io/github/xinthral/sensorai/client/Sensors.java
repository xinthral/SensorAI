package io.github.xinthral.sensorai.client;

import com.google.protobuf.ByteString;
import io.github.xinthral.sensorai.client.Vision.Seen;
import io.github.xinthral.sensorai.client.mixin.ContainerScreenAccessor;
import io.github.xinthral.sensorai.proto.Body;
import io.github.xinthral.sensorai.proto.Context;
import io.github.xinthral.sensorai.proto.Crosshair;
import io.github.xinthral.sensorai.proto.Gui;
import io.github.xinthral.sensorai.proto.Inventory;
import io.github.xinthral.sensorai.proto.Observation;
import io.github.xinthral.sensorai.proto.Slots;
import io.github.xinthral.sensorai.proto.StatusEffect;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.List;
import java.util.stream.IntStream;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.components.inventory.SlotWidget;
import net.minecraft.client.gui.screens.inventory.AbstractContainerScreen;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.core.BlockPos;
import net.minecraft.world.effect.MobEffectInstance;
import net.minecraft.world.inventory.Slot;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.EntityHitResult;
import net.minecraft.world.phys.HitResult;
import net.minecraft.world.phys.Vec3;

/** Gathers one observation: only what the player could perceive. */
final class Sensors {
	/** Main inventory (hotbar first), then armor from the feet up, then the off hand. */
	private static final int SLOTS = 41;
	private static final int BREAK_STAGES = 10;
	/** From an item picture's corner to its middle, in screen pixels. */
	private static final double HALF_ITEM = 8;

	private Sensors() {
	}

	static Observation observe(Minecraft mc, int taskId, List<Integer> unlockedAdvancements) {
		LocalPlayer player = mc.player;
		Vision vision = new Vision(mc.level, player);
		Context.Builder context = Context.newBuilder().setTaskId(taskId).addAllUnlockedAdvancements(unlockedAdvancements);
		if (mc.level.canSeeSky(BlockPos.containing(player.getEyePosition()))) {
			context.setTimeOfDay((int) Math.floorMod(mc.level.getOverworldClockTime(), 24000L));
		}
		Gui gui = gui(mc);
		ScreenCheck.expect(gui);
		return Observation.newBuilder()
				.setVision(pack(vision.look()))
				.setCrosshair(crosshair(mc, vision))
				.setBody(body(player))
				.setInventory(Inventory.newBuilder()
						.setSlots(slots(IntStream.range(0, SLOTS).mapToObj(player.getInventory()::getItem).toList()))
						.setSelectedHotbar(player.getInventory().getSelectedSlot()))
				.setGui(gui)
				.setContext(context)
				.build();
	}

	private static io.github.xinthral.sensorai.proto.Vision pack(Seen[] rays) {
		ByteBuffer type = buffer(rays.length * 2);
		ByteBuffer distance = buffer(rays.length * 4);
		ByteBuffer light = buffer(rays.length);
		ByteBuffer backType = buffer(rays.length * 2);
		ByteBuffer backDistance = buffer(rays.length * 4);
		for (Seen ray : rays) {
			type.putShort((short) ray.type);
			distance.putFloat(ray.distance);
			light.put((byte) ray.light);
			backType.putShort((short) ray.backType);
			backDistance.putFloat(ray.backDistance);
		}
		return io.github.xinthral.sensorai.proto.Vision.newBuilder()
				.setWidth(Vision.WIDTH)
				.setHeight(Vision.HEIGHT)
				.setTypeId(ByteString.copyFrom(type.flip()))
				.setDistance(ByteString.copyFrom(distance.flip()))
				.setLight(ByteString.copyFrom(light.flip()))
				.setBackTypeId(ByteString.copyFrom(backType.flip()))
				.setBackDistance(ByteString.copyFrom(backDistance.flip()))
				.build();
	}

	static Crosshair crosshair(Minecraft mc, Vision vision) {
		HitResult target = mc.player.raycastHitResult(1, mc.player);
		Crosshair.Builder crosshair = Crosshair.newBuilder()
				.setInReach(target.getType() != HitResult.Type.MISS)
				.setBreakProgress(Math.max(0, mc.gameMode.getDestroyStage() + 1) / (float) BREAK_STAGES);
		if (target instanceof EntityHitResult hit) {
			if (!hit.getEntity().isInvisibleTo(mc.player)) {
				crosshair.setTypeId(vision.isDark(hit.getEntity()) ? Types.DARK : Types.of(hit.getEntity()));
			}
		} else if (target.getType() == HitResult.Type.BLOCK) {
			BlockHitResult hit = (BlockHitResult) target;
			BlockState state = mc.level.getBlockState(hit.getBlockPos());
			if (Vision.isDrawn(state)) {
				boolean dark = vision.isDark(state, hit.getBlockPos(), hit.getDirection());
				crosshair.setTypeId(dark ? Types.DARK : Types.of(state.getBlock()));
			}
		} else {
			crosshair.setTypeId(vision.lookAhead().type);
		}
		return crosshair.build();
	}

	private static Body body(LocalPlayer player) {
		double yaw = Math.toRadians(player.getYRot());
		// How far the player really moved in the last tick, so walking into a wall counts as standing still.
		Vec3 moved = player.position().subtract(player.xo, player.yo, player.zo);
		Body.Builder body = Body.newBuilder()
				.setHealth(player.getHealth())
				.setHunger(player.getFoodData().getFoodLevel())
				.setAir(Math.max(0, player.getAirSupply()))
				.setArmor(player.getArmorValue())
				.setVelocityForward((float) (-Math.sin(yaw) * moved.x + Math.cos(yaw) * moved.z))
				.setVelocityRight((float) (-Math.cos(yaw) * moved.x - Math.sin(yaw) * moved.z))
				.setVelocityUp((float) moved.y)
				.setPitch(player.getXRot())
				.setOnGround(player.onGround())
				.setInWater(player.isInWater());
		for (MobEffectInstance effect : player.getActiveEffects()) {
			if (effect.showIcon()) {
				body.addEffects(StatusEffect.newBuilder()
						.setTypeId(Types.of(effect.getEffect()))
						.setAmplifier(effect.getAmplifier())
						.setTicksLeft(effect.isInfiniteDuration() ? Integer.MAX_VALUE : effect.getDuration()));
			}
		}
		return body.build();
	}

	/** Nothing at all while no screen is open, and only the type for screens without slots. */
	private static Gui gui(Minecraft mc) {
		Gui.Builder gui = Gui.newBuilder().setScreenType(Types.of(mc.gui.screen()));
		if (!(mc.gui.screen() instanceof AbstractContainerScreen<?> screen)) {
			return gui.build();
		}
		ContainerScreenAccessor place = (ContainerScreenAccessor) screen;
		List<Slot> shown = screen.getMenu().slots.stream().filter(Slot::isActive).toList();
		ByteBuffer x = buffer(shown.size() * 4);
		ByteBuffer y = buffer(shown.size() * 4);
		for (Slot slot : shown) {
			x.putFloat((float) ((place.sensorai$left() + slot.x + HALF_ITEM - screen.width / 2.0) / Cursor.SLOT));
			y.putFloat((float) ((place.sensorai$top() + slot.y + HALF_ITEM - screen.height / 2.0) / Cursor.SLOT));
		}
		SlotWidget hovered = place.sensorai$hoveredSlot();
		if (hovered != null) {
			gui.setHoveredSlot(shown.indexOf(hovered.slot()));
		}
		return gui.setCursorX((float) Cursor.x())
				.setCursorY((float) Cursor.y())
				.setSlots(slots(shown.stream().map(Slot::getItem).toList()))
				.setSlotX(ByteString.copyFrom(x.flip()))
				.setSlotY(ByteString.copyFrom(y.flip()))
				.setCarried(slots(List.of(screen.getMenu().getCarried())))
				.build();
	}

	private static Slots slots(List<ItemStack> stacks) {
		ByteBuffer item = buffer(stacks.size() * 2);
		ByteBuffer count = buffer(stacks.size());
		ByteBuffer durability = buffer(stacks.size() * 4);
		for (ItemStack stack : stacks) {
			item.putShort((short) Types.of(stack));
			count.put((byte) stack.getCount());
			durability.putFloat(stack.isDamageableItem() ? 1 - (float) stack.getDamageValue() / stack.getMaxDamage() : 1);
		}
		return Slots.newBuilder()
				.setItemId(ByteString.copyFrom(item.flip()))
				.setCount(ByteString.copyFrom(count.flip()))
				.setDurability(ByteString.copyFrom(durability.flip()))
				.build();
	}

	private static ByteBuffer buffer(int bytes) {
		return ByteBuffer.allocate(bytes).order(ByteOrder.LITTLE_ENDIAN);
	}
}
