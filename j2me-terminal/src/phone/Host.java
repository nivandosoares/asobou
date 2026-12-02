package phone;

import java.awt.image.BufferedImage;
import java.awt.image.DataBufferInt;
import java.io.*;
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.file.Path;
import java.util.jar.Attributes;
import java.util.jar.JarFile;
import javax.microedition.lcdui.Display;
import javax.microedition.midlet.MIDlet;

public final class Host {
    private static final Object FRAME_LOCK = new Object();
    private static volatile boolean running = true;
    private static volatile boolean failed;
    private static int width, height;
    private static int[] latest;
    private static boolean frameReady;
    private static Path data;
    private static Attributes properties;

    private Host() {}
    public static int width() { return width; }
    public static int height() { return height; }
    public static Path data() { return data; }
    public static String property(String key) { return properties.getValue(key); }

    public static void stop() {
        synchronized (FRAME_LOCK) {
            running = false;
            FRAME_LOCK.notifyAll();
        }
    }

    public static void present(BufferedImage frame) {
        synchronized (FRAME_LOCK) {
            int[] pixels = ((DataBufferInt) frame.getRaster().getDataBuffer()).getData();
            if (latest == null) latest = new int[pixels.length];
            System.arraycopy(pixels, 0, latest, 0, pixels.length);
            frameReady = true;
            FRAME_LOCK.notifyAll();
        }
    }

    private static void keys() {
        var input = new DataInputStream(new BufferedInputStream(System.in));
        try {
            while (running) {
                int action = input.readUnsignedByte();
                int first = input.readInt();
                int second = input.readInt();
                Display display = Display.getDisplay(null);
                if (action <= 1) display.hostKey(first, action == 1);
                else display.hostPointer(action, first, second);
            }
        } catch (IOException error) {
            stop();
        }
    }

    public static void main(String[] args) throws Exception {
        // Reserve stdout for the framebuffer stream, including when a MIDlet prints logs.
        var output = new BufferedOutputStream(System.out);
        System.setOut(System.err);
        Thread.setDefaultUncaughtExceptionHandler((thread, error) -> {
            error.printStackTrace(System.err);
            failed = true;
            stop();
        });
        Path game = Path.of(args[0]);
        width = Integer.parseInt(args[1]);
        height = Integer.parseInt(args[2]);
        data = Path.of(args[3]);

        try (var jar = new JarFile(game.toFile())) {
            properties = jar.getManifest().getMainAttributes();
        }
        String entry = properties.getValue("MIDlet-1").split(",", 3)[2].trim();
        try (var gameClasses = new URLClassLoader(new URL[]{game.toUri().toURL()}, Host.class.getClassLoader())) {
            MIDlet midlet = (MIDlet) gameClasses.loadClass(entry).getDeclaredConstructor().newInstance();
            Thread keyboard = new Thread(Host::keys, "terminal input");
            keyboard.setDaemon(true);
            keyboard.start();
            midlet.hostStart();

            byte[] bytes = new byte[width * height * 3];
            while (running) {
                synchronized (FRAME_LOCK) {
                    while (running && !frameReady) FRAME_LOCK.wait();
                    if (!running) break;
                    for (int i = 0, j = 0; i < latest.length; i++) {
                        int pixel = latest[i];
                        bytes[j++] = (byte) (pixel >>> 16);
                        bytes[j++] = (byte) (pixel >>> 8);
                        bytes[j++] = (byte) pixel;
                    }
                    frameReady = false;
                }
                output.write(bytes);
                output.flush();
                Thread.sleep(33);
            }
            midlet.hostDestroy();
        }
        System.exit(failed ? 1 : 0);
    }
}
