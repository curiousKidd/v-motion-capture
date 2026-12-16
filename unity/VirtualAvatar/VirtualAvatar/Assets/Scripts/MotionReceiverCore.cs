using System;
using System.Collections.Generic;
using System.Text;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

// These fields deliberately mirror the wire names (§14).
[Serializable]
public sealed class Joint
{
    public float[] p;
    public float c;
}

[Serializable]
public sealed class MotionPacket
{
    public int version;
    public uint sessionId;
    public int sequence;
    public long capturedAtMs;
    public Dictionary<string, Joint> body;
}

[Serializable]
public sealed class MotionReceiverCounters
{
    public long accepted;
    public long discardedDuplicate;
    public long discardedOutOfOrder;
    public long discardedStaleSession;
    public long discardedVersion;
    public long discardedParse;
    public long discardedRange;
    public long discardedOversize;
    public long sessionResets;
    public long sequenceGaps;
}

/// Engine-free §12 state machine. Call HandleDatagram only from one receive thread.
public sealed class MotionReceiverCore
{
    const int MaxPacketBytes = 1200;
    static readonly string[] Keys = {
        "head", "leftShoulder", "rightShoulder", "leftElbow",
        "rightElbow", "leftWrist", "rightWrist", "hipCenter"
    };

    readonly object slotLock = new object();
    readonly UTF8Encoding utf8 = new UTF8Encoding(false, true);
    MotionPacket latestFrame;
    uint appliedSessionId;
    int appliedSequence = -1;
    uint currentSessionId;
    int lastSequence = -1;
    long maxCapturedAtMs = -1;

    public readonly MotionReceiverCounters counters = new MotionReceiverCounters();

    public void HandleDatagram(byte[] data, int length)
    {
        if (length > MaxPacketBytes) { counters.discardedOversize++; return; }
        if (data == null || length < 0 || length > data.Length) { counters.discardedParse++; return; }

        MotionPacket packet;
        try { packet = Parse(data, length); }
        catch { counters.discardedParse++; return; }

        if (packet.version != 1) { counters.discardedVersion++; return; }

        foreach (string name in Keys)
        {
            Joint joint = packet.body[name];
            foreach (float value in joint.p)
                if (!(value >= -10f && value <= 10f)) { counters.discardedRange++; return; }
            if (!(joint.c >= 0f && joint.c <= 1f)) { counters.discardedRange++; return; }
        }

        if (packet.sessionId != currentSessionId)
        {
            if (currentSessionId != 0 && packet.capturedAtMs < maxCapturedAtMs)
            { counters.discardedStaleSession++; return; }
            currentSessionId = packet.sessionId;
            lastSequence = packet.sequence;
            maxCapturedAtMs = packet.capturedAtMs;
            counters.sessionResets++;
            counters.accepted++;
            Publish(packet);
            return;
        }

        if (packet.sequence == lastSequence) { counters.discardedDuplicate++; return; }
        if (packet.sequence < lastSequence) { counters.discardedOutOfOrder++; return; }

        counters.sequenceGaps += packet.sequence - lastSequence - 1;
        lastSequence = packet.sequence;
        maxCapturedAtMs = Math.Max(maxCapturedAtMs, packet.capturedAtMs);
        counters.accepted++;
        Publish(packet);
    }

    public MotionPacket TakeLatest()
    {
        // ponytail: one lock is enough for one UDP producer and Unity consumer; use atomics only if profiling demands it.
        lock (slotLock)
        {
            if (latestFrame == null ||
                (latestFrame.sessionId == appliedSessionId && latestFrame.sequence == appliedSequence)) return null;
            appliedSessionId = latestFrame.sessionId;
            appliedSequence = latestFrame.sequence;
            return latestFrame;
        }
    }

    void Publish(MotionPacket packet)
    {
        lock (slotLock) latestFrame = packet;
    }

    MotionPacket Parse(byte[] data, int length)
    {
        JObject root = JObject.Parse(utf8.GetString(data, 0, length));
        JToken version = RequiredInteger(root, "version");
        JToken sessionId = RequiredInteger(root, "sessionId");
        JToken sequence = RequiredInteger(root, "sequence");
        JToken capturedAtMs = RequiredInteger(root, "capturedAtMs");
        JObject body = RequiredObject(root, "body");
        if (body.Count != Keys.Length) throw new JsonException();

        uint parsedSessionId = sessionId.Value<uint>();
        int parsedSequence = sequence.Value<int>();
        if (parsedSessionId == 0 || parsedSequence < 0) throw new JsonException();

        var joints = new Dictionary<string, Joint>(Keys.Length);
        foreach (string name in Keys)
        {
            JObject source = RequiredObject(body, name);
            JArray positions = RequiredArray(source, "p");
            JToken confidence = RequiredNumber(source, "c");
            if (positions.Count != 3) throw new JsonException();
            var p = new float[3];
            for (int i = 0; i < p.Length; i++) p[i] = RequiredNumber(positions[i]).Value<float>();
            joints.Add(name, new Joint { p = p, c = confidence.Value<float>() });
        }

        return new MotionPacket {
            version = version.Value<int>(), sessionId = parsedSessionId,
            sequence = parsedSequence, capturedAtMs = capturedAtMs.Value<long>(), body = joints
        };
    }

    static JToken RequiredInteger(JObject source, string name)
    {
        JToken value;
        if (!source.TryGetValue(name, out value) || value.Type != JTokenType.Integer) throw new JsonException();
        return value;
    }

    static JToken RequiredNumber(JToken value)
    {
        if (value == null || (value.Type != JTokenType.Integer && value.Type != JTokenType.Float)) throw new JsonException();
        return value;
    }

    static JToken RequiredNumber(JObject source, string name)
    {
        JToken value;
        if (!source.TryGetValue(name, out value)) throw new JsonException();
        return RequiredNumber(value);
    }

    static JObject RequiredObject(JObject source, string name)
    {
        JToken value;
        if (!source.TryGetValue(name, out value) || value.Type != JTokenType.Object) throw new JsonException();
        return (JObject)value;
    }

    static JArray RequiredArray(JObject source, string name)
    {
        JToken value;
        if (!source.TryGetValue(name, out value) || value.Type != JTokenType.Array) throw new JsonException();
        return (JArray)value;
    }
}
