Shader "CropSim/SpikePointsBuffer"
{
    SubShader
    {
        Tags { "RenderType"="Opaque" "RenderPipeline"="UniversalPipeline" }
        Pass
        {
            ZWrite On
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma target 4.5
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            struct Pt { float3 p; uint rgba; };
            StructuredBuffer<Pt> _Points;
            struct v2f { float4 pos : SV_POSITION; float4 col : COLOR0; };
            v2f vert(uint id : SV_VertexID)
            {
                Pt p = _Points[id];
                v2f o;
                o.pos = mul(UNITY_MATRIX_VP, float4(p.p * 0.8 + float3(0.9, 0, 0), 1));
                o.col = float4((p.rgba & 255) / 255.0, ((p.rgba >> 8) & 255) / 255.0, ((p.rgba >> 16) & 255) / 255.0, 1);
                return o;
            }
            half4 frag(v2f i) : SV_Target { return i.col; }
            ENDHLSL
        }
    }
}