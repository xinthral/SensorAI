package io.github.xinthral.sensorai;

import io.github.xinthral.sensorai.proto.AgentMessage;
import io.github.xinthral.sensorai.proto.Error;
import io.github.xinthral.sensorai.proto.HelloReply;
import io.github.xinthral.sensorai.proto.ModMessage;
import java.io.BufferedInputStream;
import java.io.DataInputStream;
import java.io.IOException;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.TimeUnit;
import java.util.function.Supplier;

/**
 * Listens on localhost for one Python client at a time.
 *
 * <p>Each message is a 4-byte little-endian length followed by Protobuf. Requests are read on a
 * background thread and queued; the game thread takes them with {@link #poll} and answers.
 */
public final class Bridge implements AutoCloseable {
	private static final int MAX_MESSAGE_BYTES = 16 * 1024 * 1024;
	private static final int HELLO_TIMEOUT_MILLIS = 5000;

	public record Request(Client client, AgentMessage message, long receivedNanos) {
	}

	private final ServerSocket listener;
	private final Supplier<HelloReply> hello;
	private final BlockingQueue<Request> requests = new LinkedBlockingQueue<>();
	private Client current;

	public Bridge(int port, Supplier<HelloReply> hello) throws IOException {
		this.listener = new ServerSocket(port, 4, InetAddress.getLoopbackAddress());
		this.hello = hello;
		startThread("SensorAI bridge", this::acceptClients);
	}

	public int port() {
		return listener.getLocalPort();
	}

	/** The connected client, or null. */
	public synchronized Client client() {
		return current;
	}

	/** Waits for the next request from the connected client; null if none arrives in time. */
	public Request poll(long timeoutMillis) throws InterruptedException {
		Request request = requests.poll(timeoutMillis, TimeUnit.MILLISECONDS);
		return request != null && request.client() == client() ? request : null;
	}

	@Override
	public void close() throws IOException {
		listener.close();
		Client client = client();
		if (client != null) {
			client.close();
		}
	}

	private void acceptClients() {
		while (!listener.isClosed()) {
			try {
				Client client = new Client(listener.accept());
				startThread("SensorAI client", client::run);
			} catch (IOException e) {
				if (!listener.isClosed()) {
					SensorAI.LOGGER.warn("Could not accept a connection", e);
				}
			}
		}
	}

	private static void startThread(String name, Runnable body) {
		Thread.ofPlatform().daemon().name(name).start(body);
	}

	private synchronized boolean claim(Client client) {
		if (current != null) {
			return false;
		}
		current = client;
		return true;
	}

	private synchronized void release(Client client) {
		if (current == client) {
			current = null;
		}
	}

	public final class Client {
		private final Socket socket;

		private Client(Socket socket) {
			this.socket = socket;
		}

		private void run() {
			try {
				socket.setTcpNoDelay(true);
				DataInputStream in = new DataInputStream(new BufferedInputStream(socket.getInputStream(), 1 << 16));
				if (!greet(in)) {
					return;
				}
				SensorAI.LOGGER.info("Agent connected");
				while (true) {
					AgentMessage message = read(in);
					requests.add(new Request(this, message, System.nanoTime()));
				}
			} catch (IOException e) {
				SensorAI.LOGGER.info("Agent disconnected ({})", e.toString());
			} finally {
				close();
			}
		}

		private boolean greet(DataInputStream in) throws IOException {
			socket.setSoTimeout(HELLO_TIMEOUT_MILLIS);
			AgentMessage first = read(in);
			socket.setSoTimeout(0);
			int version = first.getHello().getSchemaVersion();
			if (!first.hasHello() || version != SensorAI.SCHEMA_VERSION) {
				sendError("Schema version mismatch: the mod uses " + SensorAI.SCHEMA_VERSION + ", the agent " + version);
				return false;
			}
			if (!claim(this)) {
				sendError("Another agent is already connected");
				return false;
			}
			send(ModMessage.newBuilder().setHello(hello.get()).build());
			return true;
		}

		private static AgentMessage read(DataInputStream in) throws IOException {
			int length = Integer.reverseBytes(in.readInt());
			if (length < 0 || length > MAX_MESSAGE_BYTES) {
				throw new IOException("Invalid message length " + length);
			}
			byte[] body = new byte[length];
			in.readFully(body);
			return AgentMessage.parseFrom(body);
		}

		/** Sends a message. A failure closes the connection instead of throwing. */
		public synchronized void send(ModMessage message) {
			byte[] body = message.toByteArray();
			ByteBuffer frame = ByteBuffer.allocate(4 + body.length).order(ByteOrder.LITTLE_ENDIAN);
			frame.putInt(body.length).put(body);
			try {
				socket.getOutputStream().write(frame.array());
			} catch (IOException e) {
				close();
			}
		}

		public void sendError(String text) {
			SensorAI.LOGGER.warn("Told the agent: {}", text);
			send(ModMessage.newBuilder().setError(Error.newBuilder().setMessage(text)).build());
		}

		public void close() {
			release(this);
			try {
				socket.close();
			} catch (IOException e) {
				SensorAI.LOGGER.debug("Closing the agent's socket failed", e);
			}
		}
	}
}
