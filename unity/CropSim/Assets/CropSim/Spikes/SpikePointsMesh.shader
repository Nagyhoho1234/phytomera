Shader "CropSim/SpikePointsMesh"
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
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            struct appdata { float3 pos : POSITION; float4 col : COLOR; };
            struct v2f { float4 pos : SV_POSITION; float4 col : COLOR0; float size : PSIZE; };
            v2f vert(appdata v) { v2f o; o.pos = TransformObjectToHClip(v.pos); o.col = v.col; o.size = 2; return o; }
            half4 frag(v2f i) : SV_Target { return i.col; }
            ENDHLSL
        }
    }
}