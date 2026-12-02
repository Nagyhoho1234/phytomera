Shader "PcSpike/Splat"
{
    Properties { }
    SubShader
    {
        Tags { "RenderType"="Opaque" "Queue"="Geometry" "RenderPipeline"="UniversalPipeline" }
        Pass
        {
            Name "Splat"
            Tags { "LightMode"="UniversalForward" }
            ZWrite On
            ZTest LEqual
            Cull Off

            HLSLPROGRAM
            #pragma target 4.5
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile_local _COLOR_INTENSITY _COLOR_HEIGHT _COLOR_RETURN _COLOR_LABEL _COLOR_DAY
            #pragma multi_compile_local _ _USE_INDEX_LIST
            #pragma multi_compile_local _ _SIZE_WORLD
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"

            struct Pt { float3 pos; uint packed; };
            StructuredBuffer<Pt> _Points;
            StructuredBuffer<uint> _Visible;
            StructuredBuffer<uint> _Extra;
            Texture2D<float4> _Palette;
            float _SizePx;
            float _SizeWorld;
            float2 _HeightRange;   // min y, max y (Unity frame, y up)
            float _DayMax;

            struct Varyings
            {
                float4 positionCS : SV_POSITION;
                float2 uv : TEXCOORD0;
                nointerpolation float3 color : TEXCOORD1;
            };

            static const float2 kCorners[6] = { float2(-1,-1), float2(1,-1), float2(1,1), float2(-1,-1), float2(1,1), float2(-1,1) };

            float3 Pal(uint i) { return _Palette.Load(int3(min(i, 255u), 0, 0)).rgb; }

            Varyings vert(uint vid : SV_VertexID)
            {
                uint q = vid / 6u;
                uint c = vid - q * 6u;
            #if defined(_USE_INDEX_LIST)
                uint idx = _Visible[q];
            #else
                uint idx = q;
            #endif
                Pt p = _Points[idx];
                float2 corner = kCorners[c];
                float4 clip;
            #if defined(_SIZE_WORLD)
                float3 right = UNITY_MATRIX_V[0].xyz;
                float3 up = UNITY_MATRIX_V[1].xyz;
                float3 wp = p.pos + (right * corner.x + up * corner.y) * (_SizeWorld * 0.5);
                clip = mul(UNITY_MATRIX_VP, float4(wp, 1.0));
            #else
                clip = mul(UNITY_MATRIX_VP, float4(p.pos, 1.0));
                clip.xy += corner * (_SizePx / _ScreenParams.xy) * clip.w;
            #endif

                uint packed = p.packed;
                float3 col;
            #if defined(_COLOR_HEIGHT)
                float t = saturate((p.pos.y - _HeightRange.x) / max(1e-4, _HeightRange.y - _HeightRange.x));
                col = Pal((uint)(t * 255.0));
            #elif defined(_COLOR_RETURN)
                uint rn = (packed >> 16) & 7u;
                col = rn == 1u ? float3(0.2, 0.9, 0.3) : (rn == 2u ? float3(1.0, 0.8, 0.1) : float3(0.95, 0.2, 0.2));
            #elif defined(_COLOR_LABEL)
                uint cls = (packed >> 22) & 1023u;
                col = Pal(cls * 16u + 8u);
            #elif defined(_COLOR_DAY)
                float dd = saturate(_Extra[idx] / max(1.0, _DayMax));
                col = Pal((uint)(dd * 255.0));
            #else
                float it = (packed & 0xFFFFu) / 65535.0;
                col = float3(0.35, 0.4, 0.45) + 0.65 * it;
            #endif
                Varyings o;
                o.positionCS = clip;
                o.uv = corner;
                o.color = col;
                return o;
            }

            half4 frag(Varyings i) : SV_Target
            {
                clip(1.0 - dot(i.uv, i.uv));
                return half4(i.color, 1.0);
            }
            ENDHLSL
        }
    }
}
