package io.github.xinthral.sensorai;

import com.google.protobuf.ByteString;
import com.google.protobuf.Descriptors.FieldDescriptor;
import com.google.protobuf.Message;
import io.github.xinthral.sensorai.proto.Event;
import io.github.xinthral.sensorai.proto.StepReply;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

/** Fills every field with a distinct non-default value, so new fields are covered automatically. */
final class SampleMessage {
	private static final int RAYS = 32 * 18;
	private static final int SLOTS = 41;
	private int counter;

	static StepReply stepReply() {
		SampleMessage sample = new SampleMessage();
		StepReply.Builder reply = StepReply.newBuilder();
		sample.fill(reply);

		// "fill" sets one kind of event; replace it with one event of every kind.
		reply.clearEvents();
		for (FieldDescriptor kind : Event.getDescriptor().getOneofs().get(0).getFields()) {
			Event.Builder event = Event.newBuilder().setTick(++sample.counter);
			event.setField(kind, sample.value(event, kind));
			reply.addEvents(event);
		}
		reply.getObservationBuilder().getVisionBuilder().setWidth(32).setHeight(18);
		return reply.build();
	}

	private void fill(Message.Builder builder) {
		for (FieldDescriptor field : builder.getDescriptorForType().getFields()) {
			if (field.isRepeated()) {
				builder.addRepeatedField(field, value(builder, field));
				builder.addRepeatedField(field, value(builder, field));
			} else {
				builder.setField(field, value(builder, field));
			}
		}
	}

	private Object value(Message.Builder parent, FieldDescriptor field) {
		int n = ++counter;
		return switch (field.getJavaType()) {
			case INT -> n;
			case LONG -> Long.MAX_VALUE - n;
			case FLOAT -> n + 0.1f;
			case DOUBLE -> n + 0.1;
			case BOOLEAN -> true;
			case STRING -> "minecraft:sample_" + n;
			case BYTE_STRING -> array(parent.getDescriptorForType().getName(), field.getName());
			case ENUM -> field.getEnumType().getValues().get(1);
			case MESSAGE -> {
				Message.Builder child = parent.newBuilderForField(field);
				fill(child);
				yield child.build();
			}
		};
	}

	private static ByteString array(String message, String field) {
		int length = message.equals("Vision") ? RAYS : SLOTS;
		ByteBuffer buffer = ByteBuffer.allocate(length * 4).order(ByteOrder.LITTLE_ENDIAN);
		for (int i = 0; i < length; i++) {
			switch (field) {
				case "type_id", "back_type_id", "item_id" -> buffer.putShort((short) (65535 - i));
				case "light", "count" -> buffer.put((byte) (255 - i % 16));
				case "distance", "back_distance", "durability", "slot_x", "slot_y" -> buffer.putFloat(i + 0.1f);
				default -> throw new IllegalStateException("No array type for " + field);
			}
		}
		return ByteString.copyFrom(buffer.flip());
	}
}
