package io.github.xinthral.sensorai;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import io.github.xinthral.sensorai.proto.Action;
import io.github.xinthral.sensorai.proto.AgentMessage;
import io.github.xinthral.sensorai.proto.Hello;
import io.github.xinthral.sensorai.proto.HelloReply;
import io.github.xinthral.sensorai.proto.ModMessage;
import java.io.DataInputStream;
import java.io.IOException;
import java.net.InetAddress;
import java.net.Socket;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Timeout;

@Timeout(20)
class BridgeTest {
	private static final HelloReply HELLO = HelloReply.newBuilder().setModVersion("test").build();
	private static final AgentMessage STEP = AgentMessage.newBuilder().setStep(Action.newBuilder().setJump(true)).build();
	private Bridge bridge;

	@BeforeEach
	void open() throws IOException {
		bridge = new Bridge(0, () -> HELLO);
	}

	@AfterEach
	void close() throws IOException {
		bridge.close();
	}

	@Test
	void deliversRequestsAfterHello() throws Exception {
		try (Agent agent = new Agent()) {
			assertEquals(HELLO, agent.hello(SensorAI.SCHEMA_VERSION).getHello());
			agent.send(STEP);
			Bridge.Request request = bridge.poll(5000);
			assertEquals(STEP, request.message());
			request.client().sendError("reply");
			assertEquals("reply", agent.read().getError().getMessage());
		}
	}

	@Test
	void refusesAnotherSchemaVersion() throws Exception {
		try (Agent agent = new Agent()) {
			assertTrue(agent.hello(SensorAI.SCHEMA_VERSION + 1).getError().getMessage().contains("Schema version"));
			assertNull(bridge.client());
		}
	}

	@Test
	void refusesASecondAgent() throws Exception {
		try (Agent first = new Agent(); Agent second = new Agent()) {
			first.hello(SensorAI.SCHEMA_VERSION);
			assertTrue(second.hello(SensorAI.SCHEMA_VERSION).getError().getMessage().contains("already connected"));
			first.send(STEP);
			assertNotNull(bridge.poll(5000));
		}
	}

	@Test
	void acceptsANewAgentAndDropsTheOldOnesRequests() throws Exception {
		try (Agent first = new Agent()) {
			first.hello(SensorAI.SCHEMA_VERSION);
			first.send(STEP);
		}
		while (bridge.client() != null) {
			Thread.sleep(5);
		}
		try (Agent second = new Agent()) {
			assertTrue(second.hello(SensorAI.SCHEMA_VERSION).hasHello());
			assertNull(bridge.poll(100));
		}
	}

	private final class Agent implements AutoCloseable {
		private final Socket socket = new Socket(InetAddress.getLoopbackAddress(), bridge.port());

		Agent() throws IOException {
		}

		ModMessage hello(int version) throws IOException {
			send(AgentMessage.newBuilder().setHello(Hello.newBuilder().setSchemaVersion(version)).build());
			return read();
		}

		void send(AgentMessage message) throws IOException {
			byte[] body = message.toByteArray();
			socket.getOutputStream().write(ByteBuffer.allocate(4 + body.length).order(ByteOrder.LITTLE_ENDIAN)
					.putInt(body.length).put(body).array());
		}

		ModMessage read() throws IOException {
			DataInputStream in = new DataInputStream(socket.getInputStream());
			byte[] body = new byte[Integer.reverseBytes(in.readInt())];
			in.readFully(body);
			return ModMessage.parseFrom(body);
		}

		@Override
		public void close() throws IOException {
			socket.close();
		}
	}
}
