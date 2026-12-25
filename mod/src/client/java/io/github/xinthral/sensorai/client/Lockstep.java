package io.github.xinthral.sensorai.client;

import io.github.xinthral.sensorai.Bridge;
import io.github.xinthral.sensorai.SensorAI;
import io.github.xinthral.sensorai.client.mixin.BlockableEventLoopInvoker;
import io.github.xinthral.sensorai.client.mixin.ClientLevelAccessor;
import io.github.xinthral.sensorai.client.mixin.MinecraftAccessor;
import io.github.xinthral.sensorai.proto.ModMessage;
import io.github.xinthral.sensorai.proto.Observation;
import io.github.xinthral.sensorai.proto.ResetReply;
import io.github.xinthral.sensorai.proto.ResetRequest;
import io.github.xinthral.sensorai.proto.StepReply;
import io.github.xinthral.sensorai.proto.Telemetry;
import java.util.ArrayList;
import java.util.Deque;
import java.util.List;
import java.util.concurrent.locks.LockSupport;
import net.minecraft.client.Minecraft;
import net.minecraft.client.OptionInstance;
import net.minecraft.client.gui.screens.LevelLoadingScreen;
import net.minecraft.core.BlockPos;
import net.minecraft.network.Connection;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.phys.Vec3;

/**
 * Advances the game only when the agent asks. Everything here runs on the client thread.
 *
 * <p>Off until an agent first connects; after that it stays on until the world closes, so a
 * trainer that crashes leaves the world frozen rather than running.
 */
public final class Lockstep {
	private static final int TICKS_PER_STEP = Math.clamp(Integer.getInteger("sensorai.ticksPerStep", 4), 1, 10);
	private static final long TIMEOUT_NANOS = Integer.getInteger("sensorai.timeoutSeconds", 300) * 1_000_000_000L;
	/** How long to wait for a request before drawing another frame, so the window stays responsive. */
	private static final long POLL_MILLIS = 50;
	/** The furthest the agent can ever see, in chunks. */
	static final int VIEW_DISTANCE = Integer.getInteger("sensorai.viewDistance", 8);
	private static final int SIMULATION_DISTANCE = Integer.getInteger("sensorai.simulationDistance", 6);
	/**
	 * A reset respawns the player if needed, moves them to spawn, waits until the terrain there has
	 * arrived, then places them again so every episode starts the same way however long that took.
	 */
	private static final int RESET_MOVE_AT_TICK = 3;
	private static final int RESET_SETTLE_TICKS = 6;
	private static final long TERRAIN_TIMEOUT_NANOS = 60_000_000_000L;
	private static final long TERRAIN_POLL_NANOS = 5_000_000L;
	private static final int TERRAIN_RADIUS_CHUNKS = 2;
	private static final long NEW_WORLD_TIMEOUT_NANOS = 110_000_000_000L;

	private static volatile TurnGate gate;

	private final Bridge bridge;
	private final Drawing drawing;
	private Bridge.Client episodeClient;
	private long lastReplyNanos;
	private long clientTickBase;
	private long serverTickBase;
	private final List<Runnable> savedOptions = new ArrayList<>();
	private final Advancements advancements = new Advancements();
	private int taskId;
	/** A reset waiting for its new world to open. */
	private Bridge.Request opening;

	// The request being carried out.
	private Bridge.Request request;
	private long startedNanos;
	private int ticksDone;
	private int ticksWanted;
	private boolean restored;
	private EpisodeReset reset;

	Lockstep(Bridge bridge) {
		this.bridge = bridge;
		this.drawing = new Drawing(bridge.port());
	}

	public static boolean isActive() {
		return gate != null;
	}

	/** Whether an inventory screen is open for the agent, so a person's mouse and keys must stay out. */
	public static boolean controlsScreen() {
		return gate != null && Cursor.canUse(Minecraft.getInstance().gui.screen());
	}

	/** The gate for this server, or null when it should run normally. */
	static TurnGate gateFor(Object server) {
		TurnGate g = gate;
		return g != null && g.server == server ? g : null;
	}

	/** Server thread: waits for the client's go-ahead. False when lockstep is off. */
	public static boolean waitForTurn(Object server) {
		TurnGate g = gateFor(server);
		if (g == null) {
			return false;
		}
		g.waitForTurn();
		return true;
	}

	/** Whether this server's ticks are now driven by the agent instead of the clock. */
	public static boolean controls(Object server) {
		TurnGate g = gateFor(server);
		return g != null && g.isEntered();
	}

	/** Decides how many ticks this frame runs. */
	public int ticksForFrame(Minecraft mc, int normalTicks) {
		if (updateGate(mc)) {
			return 0;
		}
		if (gate == null) {
			checkOpening();
			return normalTicks;
		}
		drawing.checkKey(mc);
		if (opening != null) {
			Bridge.Request reset = opening;
			opening = null;
			return beginReset(mc, reset);
		}
		if (request != null) {
			return ticksThisFrame(); // a reset waiting for terrain, or a step being watched
		}
		if (episodeClient != null && episodeClient != bridge.client()) {
			endEpisode();
		}
		Bridge.Request next;
		try {
			next = bridge.poll(POLL_MILLIS);
		} catch (InterruptedException e) {
			Thread.currentThread().interrupt();
			return 0;
		}
		if (next == null) {
			if (episodeClient != null && System.nanoTime() - lastReplyNanos > TIMEOUT_NANOS) {
				SensorAI.LOGGER.warn("No action for {} seconds; dropping the agent", TIMEOUT_NANOS / 1_000_000_000L);
				episodeClient.close();
				endEpisode();
			}
			return 0;
		}
		return begin(mc, next);
	}

	private int begin(Minecraft mc, Bridge.Request next) {
		switch (next.message().getBodyCase()) {
			case RESET -> {
				if (next.message().getReset().getKind() != ResetRequest.Kind.KIND_HARD) {
					return beginReset(mc, next);
				}
				replaceWorld(mc, next);
				return 0;
			}
			case STEP -> {
				if (episodeClient == null) {
					next.client().sendError("Reset before stepping");
					return 0;
				}
				AgentInput.begin(mc, next.message().getStep());
				ticksWanted = TICKS_PER_STEP;
			}
			default -> {
				next.client().sendError("Unexpected message " + next.message().getBodyCase());
				return 0;
			}
		}
		return start(next);
	}

	private int beginReset(Minecraft mc, Bridge.Request next) {
		ServerLevel overworld = gate.server.overworld();
		String problem = EpisodeReset.problem(overworld, next.message().getReset());
		if (problem != null) {
			next.client().sendError(problem);
			return 0;
		}
		reset = new EpisodeReset(overworld, next.message().getReset());
		mc.gui.setScreen(null);
		AgentInput.release(mc);
		ticksWanted = Integer.MAX_VALUE; // set once the player is restored
		restored = false;
		return start(next);
	}

	private int start(Bridge.Request next) {
		request = next;
		ticksDone = 0;
		startedNanos = System.nanoTime();
		return ticksThisFrame();
	}

	/** Runs the game normally until the new world is ready; the reset then goes on there. */
	private void replaceWorld(Minecraft mc, Bridge.Request next) {
		String problem = next.message().getReset().hasArea() ? "A lesson area needs a flat world" : Worlds.problem(gate.server);
		if (problem != null) {
			next.client().sendError(problem);
			return;
		}
		closeGate(mc);
		opening = next;
		startedNanos = System.nanoTime();
		Worlds.replace(mc, next.message().getReset().getWorldSeed());
	}

	private void checkOpening() {
		if (opening != null && System.nanoTime() - startedNanos > NEW_WORLD_TIMEOUT_NANOS) {
			opening.client().sendError("The new world did not open in time");
			opening = null;
		}
	}

	private int ticksThisFrame() {
		return Math.min(ticksWanted - ticksDone, drawing.ticksPerFrame());
	}

	/** Whether particles and ambient effects can be left out because nobody is watching. */
	public boolean skipsEffects() {
		return gate != null && !drawing.isWatching();
	}

	/** False if this frame should be skipped. Work that sensing relies on is done either way. */
	public boolean shouldDraw(Minecraft mc) {
		if (gate == null || drawing.shouldDraw()) {
			return true;
		}
		if (mc.level != null) {
			updateLight(mc);
		}
		return false;
	}

	/** Normally done while drawing, a few chunks per frame. Sensing needs all of it. */
	private static void updateLight(Minecraft mc) {
		Deque<Runnable> updates = ((ClientLevelAccessor) mc.level).sensorai$lightUpdateQueue();
		for (Runnable update = updates.poll(); update != null; update = updates.poll()) {
			update.run();
		}
		mc.level.getChunkSource().getLightEngine().runLightUpdates();
	}

	/** Runs one client tick and, in lockstep, the server tick that follows it. */
	public void tick(Minecraft mc, Runnable clientTick) {
		if (gate == null) {
			clientTick.run();
			return;
		}
		if (request == null) {
			return; // the step already ended early
		}
		drawing.pace();
		ScreenCheck.outdated();
		boolean resetting = request.message().hasReset();
		if (resetting) {
			if (!prepareReset(mc)) {
				return;
			}
		} else {
			AgentInput.hold(mc, ticksDone == 0);
		}

		Connection client = mc.getConnection().getConnection();
		Connection server = gate.server.getConnection().getConnections().getFirst();
		clientTick.run();
		TurnGate.settle(client, server);
		if (!gate.runServerTick()) {
			request = null;
			return;
		}
		TurnGate.settle(client, server);
		mc.packetProcessor().processQueuedPackets();
		((BlockableEventLoopInvoker) mc).sensorai$runAllTasks();

		ticksDone++;
		EventLog.checkScreen(mc.gui.screen(), ((MinecraftAccessor) mc).sensorai$clientTickCount() - clientTickBase);
		if (ticksDone >= ticksWanted || !resetting && mc.player.isDeadOrDying()) {
			finish(mc, resetting);
		}
	}

	/** False if the reset had to be abandoned. */
	private boolean prepareReset(Minecraft mc) {
		if (ticksDone == 0 && mc.player.isDeadOrDying()) {
			mc.player.respawn();
			mc.gui.setScreen(null);
		} else if (ticksDone == RESET_MOVE_AT_TICK) {
			String problem = gate.server.submit(reset::restoreWorld).join();
			if (problem != null) {
				abandonReset(problem);
				return false;
			}
			restorePlayer(mc);
		} else if (ticksDone > RESET_MOVE_AT_TICK && !restored) {
			if (terrainArrived(mc)) {
				restorePlayer(mc);
				restored = true;
				ticksWanted = ticksDone + RESET_SETTLE_TICKS;
			} else if (System.nanoTime() - startedNanos > TERRAIN_TIMEOUT_NANOS) {
				abandonReset("The terrain at the start did not load in time");
				return false;
			} else {
				LockSupport.parkNanos(TERRAIN_POLL_NANOS); // loading takes time, not ticks
			}
		}
		return true;
	}

	private void abandonReset(String problem) {
		request.client().sendError(problem);
		request = null;
		endEpisode();
	}

	private void restorePlayer(Minecraft mc) {
		gate.server.submit(() -> reset.restorePlayer(serverPlayer())).join();
		mc.player.getInventory().setSelectedSlot(0);
	}

	private static boolean terrainArrived(Minecraft mc) {
		ChunkPos center = mc.player.chunkPosition();
		for (int dx = -TERRAIN_RADIUS_CHUNKS; dx <= TERRAIN_RADIUS_CHUNKS; dx++) {
			for (int dz = -TERRAIN_RADIUS_CHUNKS; dz <= TERRAIN_RADIUS_CHUNKS; dz++) {
				if (!mc.level.getChunkSource().hasChunk(center.x() + dx, center.z() + dz)) {
					return false;
				}
			}
		}
		return true;
	}

	private void finish(Minecraft mc, boolean resetting) {
		long finished = System.nanoTime();
		if (resetting) {
			ScreenCheck.report();
			gate.server.submit(() -> reset.finish(serverPlayer())).join();
			EventLog.start(serverTickBase);
			taskId = request.message().getReset().getTaskId();
		}
		updateLight(mc);
		Cursor.follow(mc);
		Observation observation = Sensors.observe(mc, taskId, advancements.unlocked(serverPlayer()));
		long sensed = System.nanoTime();
		Telemetry telemetry = telemetry(mc);
		ModMessage.Builder reply = ModMessage.newBuilder();
		if (resetting) {
			episodeClient = request.client();
			reply.setReset(ResetReply.newBuilder().setObservation(observation).setTelemetry(telemetry)
					.addAllAdvancements(advancements.table(gate.server)));
		} else {
			boolean dead = mc.player.isDeadOrDying();
			reply.setStep(StepReply.newBuilder()
					.setObservation(observation)
					.addAllEvents(EventLog.take())
					.setTelemetry(telemetry)
					.setDead(dead)
					.setQueueNanos(startedNanos - request.receivedNanos())
					.setGameNanos(finished - startedNanos)
					.setSenseNanos(sensed - finished));
			if (dead) {
				endEpisode();
			}
		}
		Bridge.Client client = request.client();
		request = null;
		client.send(reply.build());
		lastReplyNanos = System.nanoTime();
	}

	private Telemetry telemetry(Minecraft mc) {
		ServerPlayer player = serverPlayer();
		Telemetry.Builder telemetry = Telemetry.newBuilder();
		BlockPos target = reset.area == null ? null : reset.area.nearestLog(player.getEyePosition());
		if (target != null) {
			Vec3 towards = Vec3.atCenterOf(target).subtract(player.getEyePosition()).normalize();
			double cosine = Math.clamp(towards.dot(mc.player.getViewVector(1)), -1, 1);
			telemetry.setTargetDistance((float) LessonArea.distance(target, player.getEyePosition()))
					.setTargetAngle((float) Math.toDegrees(Math.acos(cosine)));
		}
		return telemetry
				.setWorldTime(player.level().getGameTime())
				.setX(player.getX())
				.setY(player.getY())
				.setZ(player.getZ())
				.setSeed(player.level().getSeed())
				.setClientTick(((MinecraftAccessor) mc).sensorai$clientTickCount() - clientTickBase)
				.setServerTick(gate.server.getTickCount() - serverTickBase)
				.build();
	}

	/** Safe from the client thread only because the server is parked. */
	private ServerPlayer serverPlayer() {
		return gate.server.getPlayerList().getPlayers().getFirst();
	}

	private void endEpisode() {
		EventLog.stop();
		episodeClient = null;
		AgentInput.release(Minecraft.getInstance());
	}

	private <T> void override(OptionInstance<T> option, T value) {
		T saved = option.get();
		savedOptions.add(() -> option.set(saved));
		option.set(value);
	}

	private void closeGate(Minecraft mc) {
		gate.release();
		gate = null;
		request = null;
		endEpisode();
		savedOptions.forEach(Runnable::run);
		savedOptions.clear();
		mc.updateTitle();
		SensorAI.LOGGER.info("Lockstep off");
	}

	/** True if lockstep was just switched on; ticking then starts with the next frame. */
	private boolean updateGate(Minecraft mc) {
		if (gate != null) {
			if (mc.level == null || mc.getSingleplayerServer() != gate.server || !gate.server.isRunning()) {
				closeGate(mc);
			}
			return false;
		}
		boolean worldReady = mc.hasSingleplayerServer() && mc.level != null && mc.player != null
				&& mc.gui.overlay() == null && !(mc.gui.screen() instanceof LevelLoadingScreen) && !mc.getSingleplayerServer().getPlayerList().getPlayers().isEmpty();
		if (bridge.client() == null || !worldReady) {
			return false;
		}
		// If the game was paused, this frame's end clears the pause. The server skips ticks until then.
		mc.gui.setScreen(null);
		override(mc.options.enableVsync(), false);
		override(mc.options.renderDistance(), VIEW_DISTANCE);
		override(mc.options.simulationDistance(), SIMULATION_DISTANCE);
		// What a person watching sees should match what the agent sees.
		override(mc.options.fov(), Vision.FIELD_OF_VIEW);
		override(mc.options.fovEffectScale(), 0.0);
		override(mc.options.bobView(), false);
		drawing.updateTitle(mc);
		TurnGate opened = new TurnGate(mc.getSingleplayerServer());
		gate = opened;
		if (opened.waitUntilParked()) {
			clientTickBase = ((MinecraftAccessor) mc).sensorai$clientTickCount();
			serverTickBase = opened.server.getTickCount();
			SensorAI.LOGGER.info("Lockstep on, {} ticks per step", TICKS_PER_STEP);
		}
		return true;
	}
}
