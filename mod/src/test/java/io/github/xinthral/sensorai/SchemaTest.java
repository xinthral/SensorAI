package io.github.xinthral.sensorai;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import io.github.xinthral.sensorai.proto.StepReply;
import java.io.File;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class SchemaTest {
	@Test
	void survivesJavaOnly() throws Exception {
		StepReply sent = SampleMessage.stepReply();
		assertEquals(sent, StepReply.parseFrom(sent.toByteArray()));
	}

	@Test
	@Tag("roundtrip")
	void survivesPython(@TempDir Path folder) throws Exception {
		Path request = folder.resolve("request.bin");
		Path reply = folder.resolve("reply.bin");
		Path log = folder.resolve("python.log");
		StepReply sent = SampleMessage.stepReply();
		Files.write(request, sent.toByteArray());

		Process python = new ProcessBuilder("uv", "run", "--locked", "python", "scripts/echo_step_reply.py",
				request.toString(), reply.toString())
				.directory(new File(System.getProperty("sensorai.ml")))
				.redirectErrorStream(true)
				.redirectOutput(log.toFile())
				.start();
		boolean finished = python.waitFor(5, TimeUnit.MINUTES);
		if (!finished) {
			python.destroyForcibly().waitFor();
		}
		String output = Files.readString(log);
		assertTrue(finished, "Python timed out: " + output);
		assertEquals(0, python.exitValue(), output);
		assertEquals(sent, StepReply.parseFrom(Files.readAllBytes(reply)));
	}
}
