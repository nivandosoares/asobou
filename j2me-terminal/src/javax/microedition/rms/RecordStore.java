package javax.microedition.rms;

import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.ArrayList;
import java.util.List;
import java.util.Base64;
import phone.Host;

public final class RecordStore {
    private final Path file;
    private boolean closed;

    private RecordStore(Path file) { this.file = file; }

    private static Path path(String name) {
        if (name.isEmpty() || name.length() > 32) throw new IllegalArgumentException("Invalid store name");
        return Host.data().resolve(Base64.getUrlEncoder().withoutPadding()
                .encodeToString(name.getBytes(StandardCharsets.UTF_8)) + ".rms");
    }

    public static synchronized RecordStore openRecordStore(String name, boolean create)
            throws RecordStoreException {
        Path file = path(name);
        RecordStore store = new RecordStore(file);
        if (!Files.exists(file)) {
            if (!create) throw new RecordStoreNotFoundException(name);
            store.write(List.of());
        }
        return store;
    }

    public static synchronized void deleteRecordStore(String name) throws RecordStoreException {
        try {
            if (!Files.deleteIfExists(path(name))) throw new RecordStoreNotFoundException(name);
        } catch (IOException error) {
            throw new RecordStoreException(error);
        }
    }

    private List<byte[]> read() throws RecordStoreException {
        if (closed) throw new RecordStoreException("Store is closed");
        var records = new ArrayList<byte[]>();
        try (var input = new DataInputStream(new BufferedInputStream(Files.newInputStream(file)))) {
            for (int count = input.readInt(); count > 0; count--) {
                int length = input.readInt();
                if (length < 0 || length > Files.size(file)) throw new IOException("Invalid record size");
                byte[] record = input.readNBytes(length);
                if (record.length != length) throw new EOFException("Incomplete record");
                records.add(record);
            }
            return records;
        } catch (IOException error) {
            throw new RecordStoreException(error);
        }
    }

    private void write(List<byte[]> records) throws RecordStoreException {
        try {
            Files.createDirectories(file.getParent());
            Path temporary = Files.createTempFile(file.getParent(), "records-", ".tmp");
            try {
                try (var output = new DataOutputStream(new BufferedOutputStream(Files.newOutputStream(temporary)))) {
                    output.writeInt(records.size());
                    for (byte[] record : records) {
                        output.writeInt(record.length);
                        output.write(record);
                    }
                }
                Files.move(temporary, file, StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
            } finally {
                Files.deleteIfExists(temporary);
            }
        } catch (IOException error) {
            throw new RecordStoreException(error);
        }
    }

    private static byte[] copy(byte[] data, int offset, int length) {
        if (data == null && length == 0) return new byte[0];
        byte[] record = new byte[length];
        System.arraycopy(data, offset, record, 0, length);
        return record;
    }

    private static int index(int id, List<byte[]> records) throws RecordStoreException {
        if (id < 1 || id > records.size()) throw new RecordStoreException("Invalid record ID " + id);
        return id - 1;
    }

    public int addRecord(byte[] data, int offset, int length) throws RecordStoreException {
        synchronized (RecordStore.class) {
            var records = read();
            records.add(copy(data, offset, length));
            write(records);
            return records.size();
        }
    }

    public void setRecord(int id, byte[] data, int offset, int length) throws RecordStoreException {
        synchronized (RecordStore.class) {
            var records = read();
            records.set(index(id, records), copy(data, offset, length));
            write(records);
        }
    }

    public int getRecord(int id, byte[] buffer, int offset) throws RecordStoreException {
        synchronized (RecordStore.class) {
            var records = read();
            byte[] record = records.get(index(id, records));
            System.arraycopy(record, 0, buffer, offset, record.length);
            return record.length;
        }
    }

    public int getNumRecords() throws RecordStoreException {
        synchronized (RecordStore.class) { return read().size(); }
    }

    public void closeRecordStore() { synchronized (RecordStore.class) { closed = true; } }
}
