package io.github.xinthral.sensorai.client;

import io.github.xinthral.sensorai.client.mixin.BlockableEventLoopInvoker;
import io.github.xinthral.sensorai.client.mixin.ConnectionAccessor;
import io.netty.channel.Channel;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.LockSupport;
import net.minecraft.client.server.IntegratedServer;
import net.minecraft.network.Connection;

/**
 * Makes the server tick only when the client says so, and never while the client is ticking.
 *
 * <p>Between ticks the server is parked in {@link #waitForTurn}. It still runs queued tasks there,
 * because the client may hand it one and wait for the result.
 */
final class TurnGate {
	private static final long PARK_NANOS = 1_000_000L;

	final IntegratedServer server;
	private final Semaphore go = new Semaphore(0);
	private final Semaphore parked = new Semaphore(0);
	private volatile boolean open = true;
	private volatile boolean entered;

	TurnGate(IntegratedServer server) {
		this.server = server;
	}

	/** Server thread: replaces the wait between ticks. */
	void waitForTurn() {
		entered = true;
		parked.release();
		while (open && server.isRunning()) {
			((BlockableEventLoopInvoker) server).sensorai$runAllTasks();
			if (go.tryAcquire()) {
				return;
			}
			LockSupport.parkNanos(this, PARK_NANOS);
		}
	}

	/** False until the server's first visit: it may still be in a normal, clock-based wait. */
	boolean isEntered() {
		return entered;
	}

	/** Client thread: runs exactly one server tick. False if the server is shutting down. */
	boolean runServerTick() {
		go.release();
		LockSupport.unpark(server.getRunningThread());
		return waitUntilParked();
	}

	/** Client thread: waits until the server has finished its tick. */
	boolean waitUntilParked() {
		try {
			while (!parked.tryAcquire(100, TimeUnit.MILLISECONDS)) {
				if (!open || !server.isRunning()) {
					return false;
				}
			}
			return true;
		} catch (InterruptedException e) {
			Thread.currentThread().interrupt();
			return false;
		}
	}

	/** Lets the server run freely again. */
	void release() {
		open = false;
		LockSupport.unpark(server.getRunningThread());
	}

	/**
	 * Client thread: waits until every packet already sent, in either direction, has been received.
	 *
	 * <p>Packets hop through two network threads, and a large batch can take several hops. Each
	 * pass runs a task on both threads, so everything queued before it has finished. A pass during
	 * which nothing was received means nothing is left.
	 */
	static void settle(Connection client, Connection server) {
		int before = -1;
		while (true) {
			if (!drain(client) || !drain(server)) {
				return;
			}
			int now = ((ConnectionAccessor) client).sensorai$receivedPackets()
					+ ((ConnectionAccessor) server).sensorai$receivedPackets();
			if (now == before) {
				return;
			}
			before = now;
		}
	}

	private static boolean drain(Connection connection) {
		Channel channel = ((ConnectionAccessor) connection).sensorai$channel();
		try {
			channel.eventLoop().submit(() -> { }).syncUninterruptibly();
			return true;
		} catch (RejectedExecutionException e) {
			return false;
		}
	}
}
