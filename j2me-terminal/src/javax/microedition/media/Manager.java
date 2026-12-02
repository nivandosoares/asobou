package javax.microedition.media;

import java.io.InputStream;
import java.io.IOException;
import javax.sound.midi.*;

public final class Manager {
    private Manager() {}

    public static Player createPlayer(InputStream data, String type) throws IOException, MediaException {
        try {
            Sequence sequence = MidiSystem.getSequence(new java.io.BufferedInputStream(data));
            return new MidiPlayer(sequence);
        } catch (InvalidMidiDataException error) {
            throw new MediaException("Unsupported media format: " + type);
        }
    }

    private static final class MidiPlayer implements Player {
        private final Sequence sequence;
        private Sequencer sequencer;
        private int loops = 1;
        private long time;
        private boolean closed;

        MidiPlayer(Sequence sequence) { this.sequence = sequence; }

        public int getState() {
            if (closed) return CLOSED;
            if (sequencer == null) return REALIZED;
            return sequencer.isRunning() ? STARTED : PREFETCHED;
        }

        public void prefetch() throws MediaException {
            if (closed) throw new IllegalStateException("Player is closed");
            if (sequencer != null) return;
            try {
                sequencer = MidiSystem.getSequencer();
                sequencer.open();
                sequencer.setSequence(sequence);
            } catch (MidiUnavailableException | InvalidMidiDataException error) {
                if (sequencer != null) sequencer.close();
                sequencer = null;
                throw new MediaException(error.toString());
            }
        }

        public void start() throws MediaException {
            prefetch();
            sequencer.setLoopCount(loops == -1 ? Sequencer.LOOP_CONTINUOUSLY : loops - 1);
            sequencer.setMicrosecondPosition(time);
            sequencer.start();
        }

        public void stop() {
            if (sequencer != null) {
                sequencer.stop();
                time = sequencer.getMicrosecondPosition();
            }
        }

        public void close() {
            if (sequencer != null) sequencer.close();
            closed = true;
        }

        public void setLoopCount(int count) {
            if (count == 0 || count < -1) throw new IllegalArgumentException("Invalid loop count");
            loops = count;
        }

        public long setMediaTime(long time) {
            this.time = Math.max(0, Math.min(time, sequence.getMicrosecondLength()));
            if (sequencer != null) sequencer.setMicrosecondPosition(this.time);
            return this.time;
        }
    }
}
