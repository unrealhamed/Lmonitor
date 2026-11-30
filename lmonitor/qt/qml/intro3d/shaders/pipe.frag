// copper heat pipe with the travelling glow: uv.x runs along the pipe (the prototype's wave)
void MAIN()
{
    BASE_COLOR = vec4(col.rgb * bright, 1.0);
    METALNESS = 1.0;
    ROUGHNESS = 0.2;
    SPECULAR_AMOUNT = 1.0;
    float w = pow(max(0.0, sin((UV0.x * wave.z - wave.y) * 6.2832)), 4.0) * wave.w;
    EMISSIVE_COLOR = emi.rgb + waveCol.rgb * w * 1.6;
}
