package javax.microedition.midlet;

import phone.Host;

public abstract class MIDlet {
    protected abstract void startApp() throws MIDletStateChangeException;
    protected abstract void pauseApp();
    protected abstract void destroyApp(boolean unconditional) throws MIDletStateChangeException;

    public final void hostStart() throws MIDletStateChangeException { startApp(); }
    public final void hostDestroy() throws MIDletStateChangeException { destroyApp(true); }
    public final void notifyDestroyed() { Host.stop(); }
    public final String getAppProperty(String key) { return Host.property(key); }

    public final boolean platformRequest(String url) throws javax.microedition.io.ConnectionNotFoundException {
        throw new javax.microedition.io.ConnectionNotFoundException(url);
    }
}
