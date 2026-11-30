// a keycap: its legend from the atlas (uvr = its cell), lit by the RGB wave
void MAIN()
{
    vec2 u = UV0 * uvr.zw + uvr.xy;
    float t = texture(leg, u).r;
    BASE_COLOR = vec4(mix(col.rgb, vec3(0.62, 0.66, 0.72), t), alpha);
    ROUGHNESS = 0.42;
    METALNESS = 0.0;
    SPECULAR_AMOUNT = 0.45;
    EMISSIVE_COLOR = emi.rgb * (1.0 + t * 3.5) * 4.0;
}
