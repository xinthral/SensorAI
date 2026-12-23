package io.github.xinthral.sensorai.client.mixin;

import io.netty.channel.Channel;
import net.minecraft.network.Connection;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.gen.Accessor;

@Mixin(Connection.class)
public interface ConnectionAccessor {
	@Accessor("channel")
	Channel sensorai$channel();

	@Accessor("receivedPackets")
	int sensorai$receivedPackets();
}
