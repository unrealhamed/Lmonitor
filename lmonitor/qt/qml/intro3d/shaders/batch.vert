VARYING vec2 vuv;
VARYING vec4 vcol;
void MAIN()
{
    vuv = UV0;
    vcol = COLOR;
    POSITION = MODELVIEWPROJECTION_MATRIX * vec4(VERTEX, 1.0);
}
