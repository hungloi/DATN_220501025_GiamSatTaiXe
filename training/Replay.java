import java.io.*;
import java.nio.file.*;
import java.util.*;
import vn.trinhhungloi.giamsat.*;

// Replay measured ratios through compiled Android classes, independently of ML Kit.
class Replay {
    public static void main(String[] args) throws IOException {
        var times = new EnumMap<Behavior, Long>(Behavior.class);
        for (var behavior : Behavior.values()) times.put(behavior, 2000L);
        var limits = new Limits(times, 1200L, 30., 25., 20., 16., 10000L, 3, .36, .19);
        var tracker = new Tracker(limits);
        var counts = new TreeMap<String,int[]>();
        for (String row : Files.readAllLines(Path.of(args[0]))) {
            var fields = row.split(",");
            int[] hits = counts.computeIfAbsent(fields[0], key -> new int[2]);
            long now = Math.round(Double.parseDouble(fields[1])*1000);
            if (now == 0 || fields[4].equals("1")) tracker.reset();
            float ear = Float.parseFloat(fields[2]);
            float mar = Float.parseFloat(fields[3]);
            Head face = Float.isNaN(ear) ? null :
                new Head(ear < .19f, mar > .36f, 0f, 0f, ear, mar, true);
            for (var event : tracker.update(new Observation(face, Set.of()), now).getConfirmed()) {
                if (event.getKind() == Behavior.EyesClosed) hits[0]++;
                if (event.getKind() == Behavior.Yawning) hits[1]++;
            }
        }
        System.out.println("sample,eyes_after,yawn_after");
        counts.forEach((k,v) -> System.out.println(k + "," + v[0] + "," + v[1]));
    }
}
