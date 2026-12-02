Shader "CropSim/PlantVertex" {
Properties { _Tint("Tint", Color) = (1,1,1,1) }
SubShader { Tags { "RenderPipeline"="UniversalPipeline" "RenderType"="Opaque" } Cull Off
Pass {
HLSLPROGRAM
#pragma vertex vert
#pragma fragment frag
#include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
struct Attributes { float4 positionOS:POSITION; float3 normalOS:NORMAL; float4 color:COLOR; };
struct Varyings { float4 positionCS:SV_POSITION; float3 normalWS:TEXCOORD0; float4 color:COLOR; };
float4 _Tint;
Varyings vert(Attributes a) { Varyings o; o.positionCS=TransformObjectToHClip(a.positionOS.xyz); o.normalWS=TransformObjectToWorldNormal(a.normalOS); o.color=a.color*_Tint; return o; }
half4 frag(Varyings i):SV_Target { float light=.3+.7*abs(dot(normalize(i.normalWS),normalize(float3(.4,.8,-.4)))); return half4(i.color.rgb*light,1); }
ENDHLSL
} } }
