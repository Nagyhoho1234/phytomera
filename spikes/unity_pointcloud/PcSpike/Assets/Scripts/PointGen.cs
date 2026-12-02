using System.Runtime.InteropServices;
using Unity.Burst;
using Unity.Collections;
using Unity.Jobs;
using Unity.Mathematics;

namespace PcSpike
{
    // 16-byte point layout of design 7.5: float3 position (Unity frame) + packed attributes.
    // packed = intensity (bits 0-15) | return number (16-18) | number of returns (19-21) | class (22-31)
    [StructLayout(LayoutKind.Sequential, Size = 16)]
    public struct PcPoint
    {
        public float3 pos;
        public uint packed;
    }

    public static class PcPack
    {
        public static uint Pack(uint intensity, uint ret, uint nret, uint cls)
            => (intensity & 0xFFFFu) | ((ret & 7u) << 16) | ((nret & 7u) << 19) | ((cls & 1023u) << 22);
    }

    /// <summary>3D IFS (Barnsley fern fronds around a vertical axis) plus a noisy ground disc.</summary>
    [BurstCompile(FloatPrecision.Standard, FloatMode.Default, CompileSynchronously = true)]
    public struct PointGenJob : IJobParallelFor
    {
        public const int Chunk = 1024;
        public int total;
        public int plantCount;
        public uint seed;
        [NativeDisableParallelForRestriction] public NativeArray<PcPoint> points;
        [NativeDisableParallelForRestriction] public NativeArray<uint> day;

        public void Execute(int chunk)
        {
            int start = chunk * Chunk;
            int end = math.min(total, start + Chunk);
            var rng = new Random(math.hash(new uint2((uint)chunk, seed)) | 1u);
            const int Fronds = 14;
            uint frond = (uint)(rng.NextInt(0, Fronds));
            float a = frond * (2f * math.PI / Fronds) + rng.NextFloat(-0.1f, 0.1f);
            float tilt = 0.55f + 0.35f * rng.NextFloat();       // fronds lean outward
            float scale = 0.075f + 0.05f * rng.NextFloat();
            float sa = math.sin(a), ca = math.cos(a);
            float x = 0, y = 0;
            uint fn = 2;
            for (int k = 0; k < 24; k++) Step(ref rng, ref x, ref y, ref fn);
            for (int i = start; i < end; i++)
            {
                PcPoint p;
                uint d;
                if (i < plantCount)
                {
                    Step(ref rng, ref x, ref y, ref fn);
                    float px = x * scale;
                    float py = y * scale;
                    // lean: bend the frond outward with height (radial coordinate grows with y)
                    float radial = px + tilt * py * py * 0.35f;
                    float thick = rng.NextFloat(-0.004f, 0.004f);
                    p.pos = new float3(radial * ca - thick * sa, py + 0.02f, radial * sa + thick * ca);
                    float ity = (fn == 1 ? 0.35f : fn == 2 ? 0.85f : 0.65f) * (0.75f + 0.25f * rng.NextFloat());
                    uint nr = 1u + (rng.NextFloat() < 0.30f ? 1u : 0u) + (rng.NextFloat() < 0.08f ? 1u : 0u);
                    uint rn = 1u + (uint)rng.NextInt(0, (int)nr);
                    p.packed = PcPack.Pack((uint)(ity * 65535f), rn, nr, fn);
                    d = (uint)math.clamp((int)(py * 110f + rng.NextInt(0, 12)), 0, 119);
                }
                else
                {
                    float r = 1.6f * math.sqrt(rng.NextFloat());
                    float th = rng.NextFloat(0f, 2f * math.PI);
                    float gx = r * math.cos(th), gz = r * math.sin(th);
                    float gy = 0.01f * math.sin(gx * 7f) * math.cos(gz * 5f) + rng.NextFloat(-0.004f, 0.004f);
                    p.pos = new float3(gx, gy, gz);
                    float ity = 0.15f + 0.25f * rng.NextFloat();
                    uint rn = rng.NextFloat() < 0.95f ? 1u : 2u;
                    p.packed = PcPack.Pack((uint)(ity * 65535f), rn, rn, 0u);
                    d = 0;
                }
                points[i] = p;
                day[i] = d;
            }
        }

        static void Step(ref Random rng, ref float x, ref float y, ref uint fn)
        {
            float r = rng.NextFloat();
            float nx, ny;
            if (r < 0.01f) { nx = 0f; ny = 0.16f * y; fn = 1; }
            else if (r < 0.86f) { nx = 0.85f * x + 0.04f * y; ny = -0.04f * x + 0.85f * y + 1.6f; fn = 2; }
            else if (r < 0.93f) { nx = 0.2f * x - 0.26f * y; ny = 0.23f * x + 0.22f * y + 1.6f; fn = 3; }
            else { nx = -0.15f * x + 0.28f * y; ny = 0.26f * x + 0.24f * y + 0.44f; fn = 3; }
            x = nx; y = ny;
        }
    }

    public static class PointGen
    {
        /// <summary>Generates n points (85 % plant, 15 % ground). Caller owns (disposes) the arrays.</summary>
        public static void Generate(int n, uint seed, out NativeArray<PcPoint> points, out NativeArray<uint> day)
        {
            points = new NativeArray<PcPoint>(n, Allocator.Persistent, NativeArrayOptions.UninitializedMemory);
            day = new NativeArray<uint>(n, Allocator.Persistent, NativeArrayOptions.UninitializedMemory);
            var job = new PointGenJob { total = n, plantCount = (int)(n * 0.85), seed = seed, points = points, day = day };
            job.Schedule((n + PointGenJob.Chunk - 1) / PointGenJob.Chunk, 4).Complete();
        }
    }
}
