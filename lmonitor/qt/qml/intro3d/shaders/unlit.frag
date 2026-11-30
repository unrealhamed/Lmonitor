// unlit (screen, shadow, LEDs): texture or plain colour, brightness can go above 1 (it blooms)
VARYING vec2 vuv;
vec4 lin(vec4 c) { return vec4(pow(max(c.rgb, vec3(0.0)), vec3(2.2)), c.a); }
void MAIN()
{
    vec4 tx = useTex > 0.5 ? lin(texture(tex, vec2(flipU > 0.5 ? 1.0 - vuv.x : vuv.x, vuv.y))) : vec4(1.0);
    float a = alpha * tx.a;
    FRAGCOLOR = vec4(col.rgb * tx.rgb * bright * a + emi.rgb * a, a);
}
