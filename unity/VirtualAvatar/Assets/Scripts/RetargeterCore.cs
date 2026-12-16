using System;

public struct Vec3
{
    public float x, y, z;

    public Vec3(float x, float y, float z) { this.x = x; this.y = y; this.z = z; }

    public static Vec3 operator +(Vec3 a, Vec3 b) { return new Vec3(a.x + b.x, a.y + b.y, a.z + b.z); }
    public static Vec3 operator -(Vec3 a, Vec3 b) { return new Vec3(a.x - b.x, a.y - b.y, a.z - b.z); }
    public static Vec3 operator *(Vec3 v, float s) { return new Vec3(v.x * s, v.y * s, v.z * s); }
}

public struct Quat
{
    public float x, y, z, w;

    public Quat(float x, float y, float z, float w) { this.x = x; this.y = y; this.z = z; this.w = w; }
}

public enum ArmSide { Left, Right }

public struct ArmRotations
{
    public Quat upper, lower;

    public ArmRotations(Quat upper, Quat lower) { this.upper = upper; this.lower = lower; }
}

public sealed class RetargeterCore
{
    public const float EPS_PARALLEL = 1e-6f;
    public const float EPS_ZERO = 1e-9f;
    public const float Z_WEIGHT = 0.5f;
    public const float C_MIN = 0.4f;

    public static readonly Vec3 Right = new Vec3(1f, 0f, 0f);
    public static readonly Vec3 Left = new Vec3(-1f, 0f, 0f);
    public static readonly Quat IDENTITY = new Quat(0f, 0f, 0f, 1f);

    Quat leftUpper = IDENTITY, leftLower = IDENTITY;
    Quat rightUpper = IDENTITY, rightLower = IDENTITY;

    public static float Dot(Vec3 a, Vec3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
    public static Vec3 Cross(Vec3 a, Vec3 b)
    {
        return new Vec3(a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x);
    }
    public static float Length(Vec3 v) { return (float)Math.Sqrt(Dot(v, v)); }
    public static Vec3 Normalize(Vec3 v) { return v * (1f / Length(v)); }
    public static Quat Multiply(Quat a, Quat b)
    {
        return new Quat(
            a.w * b.x + a.x * b.w + a.y * b.z - a.z * b.y,
            a.w * b.y - a.x * b.z + a.y * b.w + a.z * b.x,
            a.w * b.z + a.x * b.y - a.y * b.x + a.z * b.w,
            a.w * b.w - a.x * b.x - a.y * b.y - a.z * b.z);
    }
    public static Quat Conjugate(Quat q) { return new Quat(-q.x, -q.y, -q.z, q.w); }
    public static Vec3 Rotate(Quat q, Vec3 v)
    {
        Quat r = Multiply(Multiply(q, new Quat(v.x, v.y, v.z, 0f)), Conjugate(q));
        return new Vec3(r.x, r.y, r.z);
    }
    public static Quat AngleAxis(float degrees, Vec3 axis)
    {
        float half = degrees * ((float)Math.PI / 360f);
        float sine = (float)Math.Sin(half);
        Vec3 unit = Normalize(axis);
        return new Quat(unit.x * sine, unit.y * sine, unit.z * sine, (float)Math.Cos(half));
    }
    public static Quat FromTo(Vec3 from, Vec3 to)
    {
        Vec3 f = Normalize(from);
        Vec3 t = Normalize(to);
        float d = Math.Max(-1f, Math.Min(1f, Dot(f, t)));
        Vec3 axis = Cross(f, t);
        float s = Length(axis);
        if (s < EPS_PARALLEL)
        {
            if (d > 0f) return IDENTITY;
            axis = Cross(f, new Vec3(0f, 1f, 0f));
            if (Length(axis) < EPS_PARALLEL) axis = Cross(f, new Vec3(0f, 0f, 1f));
            axis = Normalize(axis);
            return new Quat(axis.x, axis.y, axis.z, 0f);
        }
        axis = axis * (1f / s);
        float half = (float)Math.Acos(d) * 0.5f;
        float sine = (float)Math.Sin(half);
        return new Quat(axis.x * sine, axis.y * sine, axis.z * sine, (float)Math.Cos(half));
    }

    public ArmRotations Retarget(ArmSide side, Vec3 shoulder, float shoulderConfidence,
        Vec3 elbow, float elbowConfidence, Vec3 wrist, float wristConfidence)
    {
        Quat upper = side == ArmSide.Left ? leftUpper : rightUpper;
        Quat lower = side == ArmSide.Left ? leftLower : rightLower;
        Vec3 upperRaw = elbow - shoulder;
        Vec3 lowerRaw = wrist - elbow;
        Vec3 dampedUpper = DampZ(upperRaw);
        bool upperApplied = shoulderConfidence >= C_MIN && elbowConfidence >= C_MIN && Length(dampedUpper) >= EPS_ZERO;
        Vec3 directionUpper = new Vec3();
        if (upperApplied)
        {
            directionUpper = Normalize(dampedUpper);
            upper = FromTo(Reference(side), directionUpper);
            if (side == ArmSide.Left) leftUpper = upper; else rightUpper = upper;
        }

        Vec3 dampedLower = DampZ(lowerRaw);
        bool lowerApplied = upperApplied && wristConfidence >= C_MIN && Length(dampedLower) >= EPS_ZERO;
        if (lowerApplied)
        {
            Vec3 directionLower = Normalize(dampedLower);
            float bend = (float)Math.Acos(Math.Max(-1f, Math.Min(1f, Dot(directionUpper, directionLower))));
            float limit = 150f * ((float)Math.PI / 180f);
            if (bend > limit)
            {
                Vec3 perpendicular = directionLower - directionUpper * Dot(directionUpper, directionLower);
                if (Length(perpendicular) < EPS_ZERO)
                {
                    Vec3 axis = Cross(directionUpper, new Vec3(0f, 1f, 0f));
                    if (Length(axis) < EPS_PARALLEL) axis = Cross(directionUpper, new Vec3(0f, 0f, 1f));
                    directionLower = Rotate(AngleAxis(150f, axis), directionUpper);
                }
                else
                {
                    perpendicular = Normalize(perpendicular);
                    directionLower = directionUpper * (float)Math.Cos(limit) + perpendicular * (float)Math.Sin(limit);
                }
            }
            lower = FromTo(Reference(side), Rotate(Conjugate(upper), directionLower));
            if (side == ArmSide.Left) leftLower = lower; else rightLower = lower;
        }
        return new ArmRotations(upper, lower);
    }

    static Vec3 DampZ(Vec3 v) { return new Vec3(v.x, v.y, v.z * Z_WEIGHT); }
    static Vec3 Reference(ArmSide side) { return side == ArmSide.Left ? Left : Right; }
}
