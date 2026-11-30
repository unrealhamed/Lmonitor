// the lid: brushed metal with the brand, and the light sweep that crosses it (2.95 .. 3.9 s)
void MAIN()
{
    vec4 tx = qt_sRGBToLinear(texture(tex, UV0));
    BASE_COLOR = vec4(tx.rgb * 1.3, alpha);
    METALNESS = 0.25;
    ROUGHNESS = 0.2;
    SPECULAR_AMOUNT = 0.8;
    vec3 wp = VAR_WORLD_POSITION / 100.0;
    float sw = exp(-pow((wp.x + wp.z * 0.35 - sweep) * 3.2, 2.0)) * 0.55;
    EMISSIVE_COLOR = vec3(sw) * step(-50.0, sweep);
}
