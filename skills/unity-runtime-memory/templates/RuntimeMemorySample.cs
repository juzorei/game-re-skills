#if UNITY_EDITOR || DEVELOPMENT_BUILD
using System;
using UnityEngine;
using UnityEngine.Profiling;

public static class RuntimeMemorySample
{
    [Serializable] private struct Memory
    {
        public long allocated;
        public long reserved;
    }

    [Serializable] private struct Fields
    {
        public bool active;
        public float world_y;
    }

    [Serializable] private struct Observation
    {
        public string id;
        public Fields fields;
    }

    [Serializable] private struct Snapshot
    {
        public string engine;
        public string session;
        public int sample;
        public Memory memory_bytes;
        public Observation[] objects;
    }

    public static string Capture(GameObject target, string id, string session, int sample)
    {
        if (target == null) throw new ArgumentNullException(nameof(target));
        if (string.IsNullOrWhiteSpace(id) || string.IsNullOrWhiteSpace(session))
            throw new ArgumentException("Supply a stable object ID and a session ID.");
        if (sample < 0) throw new ArgumentOutOfRangeException(nameof(sample));
        if (!Profiler.supported) throw new NotSupportedException("Profiler unavailable.");

        float y = target.transform.position.y;
        if (float.IsNaN(y) || float.IsInfinity(y))
            throw new InvalidOperationException("Non-finite transform.");

        // Measure before allocating the report or formatting JSON.
        var memory = new Memory {
            allocated = Profiler.GetTotalAllocatedMemoryLong(),
            reserved = Profiler.GetTotalReservedMemoryLong()
        };
        if (memory.allocated <= 0 || memory.reserved <= 0)
            throw new InvalidOperationException("No usable allocator counters.");

        var observed = new Observation {
            id = id,
            fields = new Fields { active = target.activeInHierarchy, world_y = y }
        };
        return JsonUtility.ToJson(new Snapshot {
            engine = "unity", session = session, sample = sample,
            memory_bytes = memory, objects = new[] { observed }
        });
    }
}
#endif
