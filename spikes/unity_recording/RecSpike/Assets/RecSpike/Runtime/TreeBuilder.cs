using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

namespace RecSpike
{
    /// <summary>Deterministic recursive branching tree. Submesh 0 = wood, submesh 1 = emissive tips.</summary>
    public static class TreeBuilder
    {
        sealed class B
        {
            public List<Vector3> v = new List<Vector3>();
            public List<Vector3> n = new List<Vector3>();
            public List<int> wood = new List<int>();
            public List<int> glow = new List<int>();
            public System.Random rng;
        }

        public static Mesh Build(int seed, int maxDepth, out int branchCount)
        {
            var b = new B { rng = new System.Random(seed) };
            int count = 0;
            Grow(b, Vector3.zero, Vector3.up, 2.2f, 0.12f, 0, maxDepth, ref count);
            branchCount = count;
            var m = new Mesh { name = "RecursiveTree", indexFormat = IndexFormat.UInt32 };
            m.SetVertices(b.v);
            m.SetNormals(b.n);
            m.subMeshCount = 2;
            m.SetIndices(b.wood, MeshTopology.Triangles, 0);
            m.SetIndices(b.glow, MeshTopology.Triangles, 1);
            m.RecalculateBounds();
            return m;
        }

        static float R(B b, float lo, float hi) => lo + (float)b.rng.NextDouble() * (hi - lo);

        static void Grow(B b, Vector3 p, Vector3 dir, float len, float rad, int depth, int maxDepth, ref int count)
        {
            count++;
            Vector3 end = p + dir * len;
            float endRad = rad * 0.70f;
            Frustum(b, p, end, rad, endRad, 6);
            if (depth >= maxDepth)
            {
                Tip(b, end, dir, 0.09f);
                return;
            }
            int kids = 2 + (b.rng.NextDouble() < 0.5 ? 1 : 0);
            float az0 = R(b, 0f, 360f);
            for (int i = 0; i < kids; i++)
            {
                float az = az0 + i * (360f / kids) + R(b, -25f, 25f);
                float tilt = R(b, 22f, 42f);
                Vector3 side = Vector3.Cross(dir, Mathf.Abs(dir.y) < 0.95f ? Vector3.up : Vector3.right).normalized;
                Vector3 axis = Quaternion.AngleAxis(az, dir) * side;
                Vector3 nd = Quaternion.AngleAxis(tilt, axis) * dir;
                nd = (nd + Vector3.up * 0.12f).normalized;
                Grow(b, end, nd, len * R(b, 0.68f, 0.80f), endRad, depth + 1, maxDepth, ref count);
            }
        }

        static void Frustum(B b, Vector3 p0, Vector3 p1, float r0, float r1, int sides)
        {
            Vector3 d = (p1 - p0).normalized;
            Vector3 u = Vector3.Cross(d, Mathf.Abs(d.y) < 0.95f ? Vector3.up : Vector3.right).normalized;
            Vector3 w = Vector3.Cross(d, u);
            int baseIdx = b.v.Count;
            for (int i = 0; i < sides; i++)
            {
                float a = i * Mathf.PI * 2f / sides;
                Vector3 r = Mathf.Cos(a) * u + Mathf.Sin(a) * w;
                b.v.Add(p0 + r * r0); b.n.Add(r);
                b.v.Add(p1 + r * r1); b.n.Add(r);
            }
            for (int i = 0; i < sides; i++)
            {
                int i0 = baseIdx + i * 2, i1 = i0 + 1;
                int j0 = baseIdx + ((i + 1) % sides) * 2, j1 = j0 + 1;
                b.wood.Add(i0); b.wood.Add(i1); b.wood.Add(j0);
                b.wood.Add(j0); b.wood.Add(i1); b.wood.Add(j1);
            }
        }

        static void Tip(B b, Vector3 c, Vector3 d, float s)
        {
            Vector3 u = Vector3.Cross(d, Mathf.Abs(d.y) < 0.95f ? Vector3.up : Vector3.right).normalized * s;
            Vector3 w = Vector3.Cross(d, u).normalized * s;
            Vector3 top = c + d * s * 2.2f, bot = c - d * s * 0.2f;
            Vector3[] ring = { c + u, c + w, c - u, c - w };
            int bi = b.v.Count;
            b.v.Add(top); b.n.Add(d);
            b.v.Add(bot); b.n.Add(-d);
            for (int i = 0; i < 4; i++) { b.v.Add(ring[i]); b.n.Add((ring[i] - c).normalized); }
            for (int i = 0; i < 4; i++)
            {
                int a = bi + 2 + i, c2 = bi + 2 + ((i + 1) % 4);
                b.glow.Add(bi); b.glow.Add(a); b.glow.Add(c2);
                b.glow.Add(bi + 1); b.glow.Add(c2); b.glow.Add(a);
            }
        }
    }
}
