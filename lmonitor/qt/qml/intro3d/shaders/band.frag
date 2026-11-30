// the light band running along the desktop's glass door (the prototype's sweep): a gaussian in
// x + .35 z around s, added in display (sRGB) space like the prototype. On the glass x is the
// door's edge and z runs from the front (u = 0) to the rear (u = 1).
VARYING vec2 vuv;
void MAIN()
{
    float z = z1 - vuv.x * cd;
    float d = (x1 + .35 * z - s) * 3.2;
    float a = exp(-d * d) * .55 * alpha;
    FRAGCOLOR = vec4(vec3(pow(a, 2.2) * 4.0), 0.0);          // x4: bright enough to bloom, as in the prototype
}
