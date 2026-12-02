package javax.microedition.lcdui;

import phone.Host;

public abstract class Canvas extends Displayable {
    protected abstract void paint(Graphics graphics);
    protected void keyPressed(int key) {}
    protected void keyReleased(int key) {}
    protected void pointerPressed(int x, int y) {}
    protected void pointerDragged(int x, int y) {}
    protected void pointerReleased(int x, int y) {}
    protected void sizeChanged(int width, int height) {}
    protected void showNotify() {}
    protected void hideNotify() {}
    public final int getWidth() { return Host.width(); }
    public final int getHeight() { return Host.height(); }
    public boolean hasPointerEvents() { return true; }
    public boolean hasPointerMotionEvents() { return true; }
    public void setFullScreenMode(boolean fullscreen) {}
    public final void repaint() { Display.getDisplay(null).repaint(this); }
    public final void serviceRepaints() { Display.getDisplay(null).flush(this); }
}
