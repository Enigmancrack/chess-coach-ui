package com.enigmancrack.chesscoach;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.File;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.util.ArrayList;
import java.util.List;
import java.util.TreeMap;

/**
 * Thin UCI bridge to the bundled Stockfish binary. Python never touches the
 * process directly: Chaquopy calls these methods and parses the JSON reply.
 */
public final class EngineBridge {
    private static volatile EngineBridge instance;

    private final String path;
    private final Object lock = new Object();
    private Process process;
    private BufferedWriter writer;
    private BufferedReader reader;

    private EngineBridge(String path) {
        this.path = path;
    }

    public static EngineBridge get(String binaryPath) {
        EngineBridge local = instance;
        if (local == null) {
            synchronized (EngineBridge.class) {
                local = instance;
                if (local == null) {
                    local = new EngineBridge(binaryPath);
                    instance = local;
                }
            }
        }
        return local;
    }

    private void ensureStarted() throws IOException {
        if (process != null && process.isAlive()) {
            return;
        }
        ProcessBuilder builder = new ProcessBuilder(path);
        builder.redirectErrorStream(true);
        File parent = new File(path).getParentFile();
        if (parent != null) {
            builder.environment().put("LD_LIBRARY_PATH", parent.getAbsolutePath());
        }
        process = builder.start();
        writer = new BufferedWriter(new OutputStreamWriter(process.getOutputStream()));
        reader = new BufferedReader(new InputStreamReader(process.getInputStream()));
        send("uci");
        waitFor("uciok");
        send("setoption name Threads value 2");
        send("setoption name Hash value 128");
        send("setoption name Skill Level value 20");
        send("isready");
        waitFor("readyok");
    }

    private void send(String command) throws IOException {
        writer.write(command);
        writer.write('\n');
        writer.flush();
    }

    private void waitFor(String token) throws IOException {
        String line;
        while ((line = reader.readLine()) != null) {
            if (line.startsWith(token)) {
                return;
            }
        }
        throw new IOException("Stockfish stopped before " + token);
    }

    private static int number(String[] tokens, int index, int fallback) {
        if (index >= tokens.length) {
            return fallback;
        }
        try {
            return Integer.parseInt(tokens[index]);
        } catch (NumberFormatException error) {
            return fallback;
        }
    }

    /** Returns a JSON array of {uci, san-less, cp|mate, pv}. */
    public String analyse(String fen, int depth, int multipv)
            throws IOException, JSONException {
        synchronized (lock) {
            ensureStarted();
            send("setoption name MultiPV value " + multipv);
            send("setoption name Skill Level value 20");
            send("position fen " + fen);
            send("go depth " + depth);

            TreeMap<Integer, JSONObject> found = new TreeMap<>();
            String best = null;
            String line;
            while ((line = reader.readLine()) != null) {
                if (line.startsWith("bestmove")) {
                    String[] parts = line.trim().split("\\s+");
                    if (parts.length > 1 && !"none".equals(parts[1])) {
                        best = parts[1];
                    }
                    break;
                }
                if (!line.startsWith("info ") || !line.contains(" pv ")) {
                    continue;
                }
                String[] tokens = line.trim().split("\\s+");
                int index = 1;
                int cp = 0;
                int mate = 0;
                boolean hasMate = false;
                List<String> pv = new ArrayList<>();
                for (int i = 0; i < tokens.length; i++) {
                    String token = tokens[i];
                    if ("multipv".equals(token)) {
                        index = number(tokens, i + 1, 1);
                    } else if ("score".equals(token) && i + 2 < tokens.length) {
                        String kind = tokens[i + 1];
                        if ("cp".equals(kind)) {
                            cp = number(tokens, i + 2, 0);
                        } else if ("mate".equals(kind)) {
                            mate = number(tokens, i + 2, 0);
                            hasMate = true;
                        }
                    } else if ("pv".equals(token)) {
                        for (int j = i + 1; j < tokens.length; j++) {
                            pv.add(tokens[j]);
                        }
                        break;
                    }
                }
                if (pv.isEmpty()) {
                    continue;
                }
                JSONObject entry = new JSONObject();
                entry.put("uci", pv.get(0));
                if (hasMate) {
                    entry.put("mate", Math.abs(mate));
                } else {
                    entry.put("cp", cp);
                }
                entry.put("pv", new JSONArray(pv));
                found.put(index, entry);
            }

            JSONArray out = new JSONArray();
            for (int i = 1; i <= multipv; i++) {
                JSONObject entry = found.get(i);
                if (entry != null) {
                    out.put(entry);
                }
            }
            if (out.length() == 0 && best != null) {
                JSONObject entry = new JSONObject();
                entry.put("uci", best);
                entry.put("cp", 0);
                entry.put("pv", new JSONArray().put(best));
                out.put(entry);
            }
            return out.toString();
        }
    }

    public String play(String fen, int level) throws IOException {
        synchronized (lock) {
            ensureStarted();
            int skill = Math.max(0, Math.min(20, (level - 4) * 20 / 12));
            int depth = 2 + level / 2;
            send("setoption name Skill Level value " + skill);
            send("setoption name MultiPV value 1");
            send("position fen " + fen);
            send("go depth " + depth + " movetime 350");
            String line;
            while ((line = reader.readLine()) != null) {
                if (line.startsWith("bestmove")) {
                    String[] parts = line.trim().split("\\s+");
                    if (parts.length > 1 && !"none".equals(parts[1])) {
                        return parts[1];
                    }
                    return "";
                }
            }
            throw new IOException("Stockfish stopped before bestmove");
        }
    }

    public void close() {
        synchronized (lock) {
            try {
                if (writer != null) {
                    send("quit");
                }
            } catch (IOException ignored) {
                // the process is already gone
            }
            if (process != null) {
                process.destroy();
                process = null;
            }
            writer = null;
            reader = null;
        }
    }
}
