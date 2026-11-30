// a batch of additive light sprites: vertex colour = display colour x opacity x gain
VARYING vec2 vuv;
VARYING vec4 vcol;
void MAIN()
{
    vec4 tx = texture(tex, vuv);
    vec3 c = vcol.rgb * tx.rgb * tx.a;
    FRAGCOLOR = vec4(pow(max(c, vec3(0.0)), vec3(2.2)), 0.0);
}
