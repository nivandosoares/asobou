package javax.microedition.media;

public interface Player {
    int CLOSED = 0, UNREALIZED = 100, REALIZED = 200, PREFETCHED = 300, STARTED = 400;
    int getState();
    void prefetch() throws MediaException;
    void start() throws MediaException;
    void stop() throws MediaException;
    void close();
    void setLoopCount(int count);
    long setMediaTime(long time) throws MediaException;
}
