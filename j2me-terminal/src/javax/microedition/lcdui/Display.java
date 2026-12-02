package javax.microedition.lcdui;

import java.awt.image.BufferedImage;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicBoolean;
import javax.microedition.midlet.MIDlet;
import phone.Host;

public final class Display {
    private static final Display INSTANCE = new Display();
    private volatile Thread eventThread;
    private final ExecutorService events = Executors.newSingleThreadExecutor(task -> {
        Thread thread = new Thread(task, "MIDP display");
        thread.setDaemon(true);
        eventThread = thread;
        return thread;
    });
    private final AtomicBoolean pending = new AtomicBoolean();
    private volatile Canvas current;
    private BufferedImage frame;

    public static Display getDisplay(MIDlet midlet) { return INSTANCE; }

    public void setCurrent(Displayable screen) {
        callSerially(() -> {
            if (screen == current) return;
            if (current != null) current.hideNotify();
            pending.set(false);
            current = (Canvas) screen;
            if (current != null) {
                current.sizeChanged(Host.width(), Host.height());
                current.showNotify();
                repaint(current);
            }
        });
    }

    public void callSerially(Runnable task) { events.execute(task); }

    void repaint(Canvas canvas) {
        if (current == canvas && pending.compareAndSet(false, true)) {
            callSerially(() -> paintPending(canvas));
        }
    }

    void flush(Canvas canvas) {
        if (current != canvas || !pending.get()) return;
        if (Thread.currentThread() == eventThread) {
            paintPending(canvas);
            return;
        }
        try {
            events.submit(() -> paintPending(canvas)).get();
        } catch (InterruptedException error) {
            Thread.currentThread().interrupt();
        } catch (ExecutionException error) {
            throw new IllegalStateException(error.getCause());
        }
    }

    private void paintPending(Canvas canvas) {
        if (current != canvas || !pending.getAndSet(false)) return;
        if (frame == null) frame = new BufferedImage(Host.width(), Host.height(), BufferedImage.TYPE_INT_RGB);
        Graphics graphics = new Graphics(frame);
        try {
            canvas.paint(graphics);
            Host.present(frame);
        } finally {
            graphics.close();
        }
    }

    public void hostKey(int key, boolean pressed) {
        callSerially(() -> {
            Canvas canvas = current;
            if (canvas == null) return;
            if (pressed) canvas.keyPressed(key);
            else canvas.keyReleased(key);
        });
    }

    public void hostPointer(int action, int x, int y) {
        callSerially(() -> {
            Canvas canvas = current;
            if (canvas == null) return;
            switch (action) {
                case 2 -> canvas.pointerReleased(x, y);
                case 3 -> canvas.pointerPressed(x, y);
                case 4 -> canvas.pointerDragged(x, y);
                default -> throw new IllegalArgumentException("Invalid pointer action");
            }
        });
    }
}
