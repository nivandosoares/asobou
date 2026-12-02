package javax.microedition.lcdui;

import java.awt.Color;
import java.awt.Graphics2D;
import java.awt.Rectangle;
import java.awt.geom.AffineTransform;
import java.awt.image.BufferedImage;

public final class Graphics {
    public static final int HCENTER = 1, VCENTER = 2, LEFT = 4, RIGHT = 8, TOP = 16, BOTTOM = 32;
    private final Graphics2D graphics;
    private final Rectangle bounds;

    Graphics(BufferedImage target) {
        graphics = target.createGraphics();
        bounds = new Rectangle(0, 0, target.getWidth(), target.getHeight());
        graphics.setClip(bounds);
        graphics.setColor(Color.BLACK);
    }

    void close() { graphics.dispose(); }
    public void setColor(int rgb) { graphics.setColor(new Color(rgb)); }
    public void setColor(int r, int g, int b) { graphics.setColor(new Color(r, g, b)); }
    public void setClip(int x, int y, int w, int h) {
        graphics.setClip(bounds.intersection(new Rectangle(x, y, w, h)));
    }
    public void clipRect(int x, int y, int w, int h) { graphics.clipRect(x, y, w, h); }
    public void drawArc(int x, int y, int w, int h, int start, int sweep) {
        graphics.drawArc(x, y, w, h, start, sweep);
    }
    public void drawLine(int x1, int y1, int x2, int y2) { graphics.drawLine(x1, y1, x2, y2); }
    public void drawRect(int x, int y, int w, int h) { graphics.drawRect(x, y, w, h); }
    public void fillRect(int x, int y, int w, int h) { graphics.fillRect(x, y, w, h); }

    private static int anchor(int point, int length, int flags, int center, int end) {
        if ((flags & end) != 0) return point - length;
        if ((flags & center) != 0) return point - length / 2;
        return point;
    }

    public void drawImage(Image image, int x, int y, int flags) {
        graphics.drawImage(image.pixels, anchor(x, image.getWidth(), flags, HCENTER, RIGHT),
                anchor(y, image.getHeight(), flags, VCENTER, BOTTOM), null);
    }

    public void drawRGB(int[] pixels, int offset, int stride, int x, int y, int w, int h, boolean alpha) {
        if (w <= 0 || h <= 0) return;
        BufferedImage image = new BufferedImage(w, h,
                alpha ? BufferedImage.TYPE_INT_ARGB : BufferedImage.TYPE_INT_RGB);
        for (int row = 0; row < h; row++) image.setRGB(0, row, w, 1, pixels, offset + row * stride, w);
        graphics.drawImage(image, x, y, null);
    }

    public void drawRegion(Image image, int sx, int sy, int w, int h, int transform,
                           int x, int y, int flags) {
        if (w <= 0 || h <= 0) return;
        BufferedImage region = image.pixels.getSubimage(sx, sy, w, h);
        boolean rotated = transform >= 4;
        var placement = AffineTransform.getTranslateInstance(
                anchor(x, rotated ? h : w, flags, HCENTER, RIGHT),
                anchor(y, rotated ? w : h, flags, VCENTER, BOTTOM));
        var orientation = switch (transform) {
            case 0 -> new AffineTransform();
            case 1 -> new AffineTransform(1, 0, 0, -1, 0, h);
            case 2 -> new AffineTransform(-1, 0, 0, 1, w, 0);
            case 3 -> new AffineTransform(-1, 0, 0, -1, w, h);
            case 4 -> new AffineTransform(0, 1, 1, 0, 0, 0);
            case 5 -> new AffineTransform(0, 1, -1, 0, h, 0);
            case 6 -> new AffineTransform(0, -1, 1, 0, 0, w);
            case 7 -> new AffineTransform(0, -1, -1, 0, h, w);
            default -> throw new IllegalArgumentException("Invalid sprite transform");
        };
        placement.concatenate(orientation);
        graphics.drawImage(region, placement, null);
    }
}
