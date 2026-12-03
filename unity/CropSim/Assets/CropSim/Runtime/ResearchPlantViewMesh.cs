using System.Collections.Generic;
using CropSim.Core;
using UnityEngine;
using UnityEngine.Rendering;

namespace CropSim.Runtime
{
    sealed class ResearchPlantViewMesh
    {
        static readonly Color32 Stem = new Color32(143, 190, 83, 255);
        static readonly Color32 Support = new Color32(156, 169, 79, 255);
        static readonly Color32 Root = new Color32(194, 146, 104, 255);
        static readonly Color32 LeafDark = new Color32(37, 127, 82, 255);
        static readonly Color32 LeafLight = new Color32(107, 200, 105, 255);
        static readonly Color32 Vein = new Color32(162, 202, 109, 255);
        static readonly Color32 GreenFruit = new Color32(130, 195, 72, 255);
        static readonly Color32 RipeFruit = new Color32(236, 82, 57, 255);

        readonly List<Vector3> _positions = new List<Vector3>();
        readonly List<Vector3> _normals = new List<Vector3>();
        readonly List<Color32> _colors = new List<Color32>();
        readonly List<int> _indices = new List<int>();

        internal void Write(Mesh mesh, IReadOnlyList<ResearchOrganGeometry> organs)
        {
            _positions.Clear();
            _normals.Clear();
            _colors.Clear();
            _indices.Clear();
            foreach (var geometry in organs)
            {
                var origin = Position(geometry.Origin);
                var tip = Position(geometry.Tip);
                float radius = (float)geometry.Radius;
                switch (geometry.Organ.Kind)
                {
                    case "internode":
                        Tube(origin, tip, radius, radius, Stem);
                        break;
                    case "leaf":
                    case "cotyledon":
                        Leaf(geometry, origin, tip);
                        break;
                    case "truss_support":
                        Tube(origin, tip, radius, radius * 0.6f, Support);
                        break;
                    case "fruit":
                        if (radius <= 0) break;
                        Tube(origin, tip + Vector3.up * radius * 0.85f, radius * 0.18f, radius * 0.11f, Support);
                        Fruit(tip, radius, geometry.Organ.Ripe ? RipeFruit : GreenFruit);
                        break;
                    case "root":
                        Roots(origin, tip, radius);
                        break;
                }
            }

            mesh.Clear();
            mesh.indexFormat = IndexFormat.UInt32;
            mesh.SetVertices(_positions);
            mesh.SetNormals(_normals);
            mesh.SetColors(_colors);
            mesh.SetTriangles(_indices, 0);
        }

        static Vector3 Position(ResearchGeometryPoint point) =>
            new Vector3((float)point.X, (float)point.Y, (float)point.Z);

        int Vertex(Vector3 position, Vector3 normal, Color32 color)
        {
            int index = _positions.Count;
            _positions.Add(position);
            _normals.Add(normal);
            _colors.Add(color);
            return index;
        }

        void Quad(int a, int b, int c, int d)
        {
            _indices.Add(a);
            _indices.Add(b);
            _indices.Add(c);
            _indices.Add(a);
            _indices.Add(c);
            _indices.Add(d);
        }

        void Tube(Vector3 from, Vector3 to, float baseRadius, float tipRadius, Color32 color)
        {
            var axis = to - from;
            if (baseRadius <= 0 || axis.sqrMagnitude <= 0) return;
            axis /= axis.magnitude;
            var guide = Mathf.Abs(axis.y) > 0.95f ? Vector3.right : Vector3.up;
            var cross = Vector3.Cross(axis, guide).normalized;
            var tangent = Vector3.Cross(axis, cross);
            const int sides = 10;
            int first = _positions.Count;
            for (int i = 0; i < sides; ++i)
            {
                float angle = 2 * Mathf.PI * i / sides;
                Vector3 normal = Mathf.Cos(angle) * cross + Mathf.Sin(angle) * tangent;
                Vertex(from + normal * baseRadius, normal, color);
                Vertex(to + normal * tipRadius, normal, color);
            }
            int baseCenter = Vertex(from, -axis, color);
            int tipCenter = Vertex(to, axis, color);
            for (int i = 0; i < sides; ++i)
            {
                int a = first + i * 2;
                int b = first + (i + 1) % sides * 2;
                Quad(a, a + 1, b + 1, b);
                _indices.Add(baseCenter); _indices.Add(b); _indices.Add(a);
                _indices.Add(tipCenter); _indices.Add(a + 1); _indices.Add(b + 1);
            }
        }

        void Leaf(ResearchOrganGeometry leaf, Vector3 origin, Vector3 tip)
        {
            if (leaf.Organ.IntrinsicLaminaAreaM2 <= 0) return;
            var across = Position(leaf.HalfSpan);
            var normal = Vector3.Cross(across, tip - origin).normalized;
            Color32 edge = Color32.Lerp(LeafDark, LeafLight, leaf.Organ.Kind == "cotyledon" ? 0.48f : 0.18f);
            Color32 interior = leaf.Organ.Kind == "cotyledon" ? LeafLight : Color32.Lerp(LeafLight, LeafDark, 0.25f);

            // The midrib is color only. Every vertex is in the native equivalent lamina plane.
            int first = _positions.Count;
            Vertex(origin - across, normal, edge);
            Vertex(tip - across, normal, edge);
            Vertex(origin - across * 0.035f, normal, interior);
            Vertex(tip - across * 0.018f, normal, interior);
            Vertex(origin, normal, Vein);
            Vertex(tip, normal, interior);
            Vertex(origin + across * 0.035f, normal, interior);
            Vertex(tip + across * 0.018f, normal, interior);
            Vertex(origin + across, normal, edge);
            Vertex(tip + across, normal, edge);
            for (int stripe = 0; stripe < 4; ++stripe)
            {
                int index = first + stripe * 2;
                Quad(index, index + 2, index + 3, index + 1);
            }
        }

        void Fruit(Vector3 center, float radius, Color32 color)
        {
            const int rings = 10, sides = 16;
            int first = _positions.Count;
            for (int ring = 0; ring <= rings; ++ring)
            {
                float pitch = Mathf.PI * ring / rings;
                for (int side = 0; side < sides; ++side)
                {
                    float yaw = 2 * Mathf.PI * side / sides;
                    var normal = new Vector3(Mathf.Sin(pitch) * Mathf.Cos(yaw), Mathf.Cos(pitch),
                        Mathf.Sin(pitch) * Mathf.Sin(yaw));
                    var shape = new Vector3(normal.x, normal.y * 0.92f, normal.z);
                    Vertex(center + shape * radius, normal, color);
                }
            }
            for (int ring = 0; ring < rings; ++ring)
                for (int side = 0; side < sides; ++side)
                {
                    int a = first + ring * sides + side;
                    int b = first + ring * sides + (side + 1) % sides;
                    Quad(a, b, b + sides, a + sides);
                }
        }

        void Roots(Vector3 origin, Vector3 tip, float radius)
        {
            if (radius <= 0) return;
            Tube(origin, tip, radius, radius * 0.16f, Root);
            float length = origin.y - tip.y;
            for (int fork = 0; fork < 5; ++fork)
            {
                float theta = fork * 2.4f;
                var outward = new Vector3(Mathf.Cos(theta), 0, Mathf.Sin(theta));
                var start = Vector3.Lerp(origin, tip, 0.17f + fork * 0.1f);
                var elbow = start + length * (outward * 0.36f + Vector3.down * 0.16f);
                var end = elbow + length * (outward * 0.14f + Vector3.down * 0.27f);
                Tube(start, elbow, radius * 0.44f, radius * 0.24f, Root);
                Tube(elbow, end, radius * 0.24f, radius * 0.06f, Root);
            }
        }
    }
}
