// the glass door's reflection (the prototype's rim layer: fresnel x a cool blue), a flat additive
// tint, darker at the door's frame; added in display (sRGB) space like the prototype
VARYING vec2 vuv;
void MAIN()
{
    vec2 e = min(vuv, 1.0 - vuv);
    float k = smoothstep(0.0, 0.04, min(e.x, e.y));
    FRAGCOLOR = vec4(pow(col.rgb * alpha * k, vec3(2.2)), 0.0);
}
