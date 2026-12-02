import javax.microedition.lcdui.Canvas;
import javax.microedition.lcdui.Display;
import javax.microedition.lcdui.Graphics;
import javax.microedition.midlet.MIDlet;
import javax.microedition.rms.RecordStore;

public final class SmokeMIDlet extends MIDlet {
    private int color;

    protected void startApp() {
        try {
            RecordStore store = RecordStore.openRecordStore("launches", true);
            int previous = 0;
            if (store.getNumRecords() == 0) {
                store.addRecord(new byte[]{1}, 0, 1);
            } else {
                byte[] record = new byte[1];
                store.getRecord(1, record, 0);
                previous = record[0];
                store.setRecord(1, new byte[]{(byte) (previous + 1)}, 0, 1);
            }
            color = previous == 0 ? 0x007F00 : 0x00007F;
            store.closeRecordStore();
        } catch (Exception error) {
            throw new IllegalStateException(error);
        }

        Display.getDisplay(this).setCurrent(new Canvas() {
            protected void paint(Graphics graphics) {
                graphics.setColor(color);
                graphics.fillRect(0, 0, getWidth(), getHeight());
            }

            protected void keyPressed(int key) {
                color = 0x7F0000;
                repaint();
            }
        });
    }

    protected void pauseApp() {}
    protected void destroyApp(boolean unconditional) {}
}
