import java.io.ByteArrayInputStream;
import java.util.HexFormat;
import javax.microedition.lcdui.Canvas;
import javax.microedition.lcdui.Display;
import javax.microedition.lcdui.Graphics;
import javax.microedition.media.Manager;
import javax.microedition.media.MediaException;
import javax.microedition.media.Player;
import javax.microedition.midlet.MIDlet;

public final class MidiSmokeMIDlet extends MIDlet {
    // Original format-0 MIDI: 96 PPQ, A4 at velocity 96 for two quarter notes.
    private static final byte[] NOTE = HexFormat.of().parseHex(
        "4d546864000000060000000100604d54726b0000000d00904560814080450000ff2f00");
    private int color = 0x007f00;

    protected void startApp() {
        Display.getDisplay(this).setCurrent(new Canvas() {
            protected void paint(Graphics graphics) {
                graphics.setColor(color);
                graphics.fillRect(0, 0, getWidth(), getHeight());
            }

            protected void keyPressed(int key) {
                if (key != -5 || color != 0x007f00) return;
                color = playNote();
                repaint();
            }
        });
    }

    private static int playNote() {
        try {
            Player player = Manager.createPlayer(new ByteArrayInputStream(NOTE), "audio/midi");
            int result;
            try {
                try {
                    player.prefetch();
                } catch (MediaException unavailable) {
                    requireState(player, Player.REALIZED);
                    return 0x00007f;
                }
                requireState(player, Player.PREFETCHED);
                player.start();
                requireState(player, Player.STARTED);
                Thread.sleep(350);
                player.stop();
                requireState(player, Player.PREFETCHED);
                result = 0x7f0000;
            } finally {
                player.close();
                requireState(player, Player.CLOSED);
            }
            return result;
        } catch (Exception error) {
            throw new IllegalStateException("MIDI lifecycle failed", error);
        }
    }

    private static void requireState(Player player, int expected) {
        if (player.getState() != expected) {
            throw new IllegalStateException("Expected MIDI state " + expected
                                            + ", got " + player.getState());
        }
    }

    protected void pauseApp() {}
    protected void destroyApp(boolean unconditional) {}
}
