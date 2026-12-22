#version 440
// The cooling test's graphics card load (1.41.0, qt/gpuload.py, GpuLoad.qml): each pixel runs `iters`
// rounds of a 4x4 matrix multiply-add (16 multiply-adds a round). GpuLoad.qml raises `iters` until the
// card is fully busy. Compiled to gpuload.frag.qsb with PySide6's qsb (see the command in gpuload.py).
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float time;
    float iters;
};

void main() {
    vec2 p = qt_TexCoord0 * 2.0 - 1.0;
    vec4 v = vec4(p, sin(time * 0.7 + p.x), cos(time * 0.5 + p.y));
    float c = cos(time * 0.13), s = sin(time * 0.13);
    mat4 m = mat4(c, s, 0.10, 0.0,  -s, c, 0.0, 0.10,  0.05, 0.0, c, -s,  0.0, 0.05, s, c) * 0.995;
    vec4 add = vec4(p.yx * 0.01, 0.003, -0.002);
    vec4 acc = vec4(0.0);
    int n = int(iters);
    for (int i = 0; i < 65536; ++i) {
        if (i >= n) break;
        v = clamp(m * v + add, -8.0, 8.0);      // (at some moments the numbers grew without end and the picture went black, 1.41.1)
        acc += abs(v);
    }
    // the picture: soft moving rings; the loop's result goes in too (a touch), so it is really computed
    float r = length(p * vec2(1.78, 1.0));
    float a = atan(p.y, p.x);
    float w = sin(r * 9.0 - time * 1.6 + sin(a * 3.0 + time * 0.4) * 1.2) * 0.5 + 0.5;
    vec3 col = mix(vec3(0.05, 0.08, 0.16), vec3(0.20, 0.55, 1.0), w * (1.0 - r * 0.45));
    col += vec3(0.35, 0.15, 0.6) * pow(max(0.0, sin(a * 2.0 - time * 0.7)), 6.0) * (1.0 - r * 0.5);
    col += acc.xyz * 1e-9;
    fragColor = vec4(col, 1.0) * qt_Opacity;
}
