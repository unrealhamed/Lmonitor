// additive light (the prototype's add:1 sprites, blended One / One). The prototype adds in
// display (sRGB) space: the sum is made there and turned linear, so faint glows stay faint.
VARYING vec2 vuv;
void MAIN()
{
    vec4 tx = texture(tex, vuv);
    vec3 c = pow(max(col.rgb, vec3(0.0)), vec3(1.0 / 2.2)) * tx.rgb * tx.a * alpha * gain;
    FRAGCOLOR = vec4(pow(c, vec3(2.2)), 0.0);
}
