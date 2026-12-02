Shader "PcSpike/Edl"
{
    SubShader
    {
        Tags { "RenderPipeline"="UniversalPipeline" }
        ZWrite Off ZTest Always Cull Off
        Pass
        {
            Name "EDL"
            HLSLPROGRAM
            #pragma target 4.5
            #pragma vertex Vert
            #pragma fragment Frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.core/Runtime/Utilities/Blit.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/DeclareDepthTexture.hlsl"

            float _EdlRadius;
            float _EdlStrength;

            float LogDepth(float2 uv, out bool bg)
            {
                float d = SampleSceneDepth(uv);
            #if UNITY_REVERSED_Z
                bg = d < 1e-7;
            #else
                bg = d > 1.0 - 1e-7;
            #endif
                return log2(max(1e-4, LinearEyeDepth(d, _ZBufferParams)));
            }

            half4 Frag(Varyings i) : SV_Target
            {
                float2 uv = i.texcoord;
                float4 col = SAMPLE_TEXTURE2D_X(_BlitTexture, sampler_LinearClamp, uv);
                bool bg;
                float zc = LogDepth(uv, bg);
                if (bg) return col;
                float2 px = _EdlRadius / _ScreenParams.xy;
                float obscurance = 0.0;
                [unroll] for (int k = 0; k < 8; k++)
                {
                    float ang = k * 0.78539816;
                    float2 o = float2(cos(ang), sin(ang)) * px;
                    bool nb;
                    float zn = LogDepth(uv + o, nb);
                    // neighbour closer to the camera than the centre darkens the centre; background does not
                    if (!nb) obscurance += max(0.0, zc - zn);
                }
                float shade = exp(-obscurance * _EdlStrength);
                return half4(col.rgb * shade, col.a);
            }
            ENDHLSL
        }
    }
}
