package javax.microedition.lcdui;

import java.awt.Color;
import java.awt.image.BufferedImage;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import javax.imageio.ImageIO;

public final class Image {
    final BufferedImage pixels;
    private final boolean mutable;

    private Image(BufferedImage pixels, boolean mutable) {
        this.pixels = pixels;
        this.mutable = mutable;
    }

    public static Image createImage(int width, int height) {
        BufferedImage pixels = new BufferedImage(width, height, BufferedImage.TYPE_INT_RGB);
        var graphics = pixels.createGraphics();
        graphics.setColor(Color.WHITE);
        graphics.fillRect(0, 0, width, height);
        graphics.dispose();
        return new Image(pixels, true);
    }

    public static Image createImage(byte[] bytes, int offset, int length) {
        try {
            BufferedImage pixels = ImageIO.read(new ByteArrayInputStream(bytes, offset, length));
            if (pixels != null) return new Image(pixels, false);
        } catch (IOException error) {
            throw new IllegalArgumentException("Invalid image", error);
        }
        throw new IllegalArgumentException("Unsupported image format");
    }

    public static Image createRGBImage(int[] data, int width, int height, boolean alpha) {
        BufferedImage pixels = new BufferedImage(width, height,
                alpha ? BufferedImage.TYPE_INT_ARGB : BufferedImage.TYPE_INT_RGB);
        pixels.setRGB(0, 0, width, height, data, 0, width);
        return new Image(pixels, false);
    }

    public int getWidth() { return pixels.getWidth(); }
    public int getHeight() { return pixels.getHeight(); }

    public Graphics getGraphics() {
        if (!mutable) throw new IllegalStateException("Immutable image");
        return new Graphics(pixels);
    }

    public void getRGB(int[] data, int offset, int stride, int x, int y, int w, int h) {
        pixels.getRGB(x, y, w, h, data, offset, stride);
    }
}
