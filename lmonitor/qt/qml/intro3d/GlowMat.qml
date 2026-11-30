import QtQuick
import QtQuick3D

// Additive light (One / One), like the prototype's add:1 draws.
CustomMaterial {
    property color col: "white"
    property real alpha: 1
    property real gain: 1.35
    property Texture map: null
    property TextureInput tex: TextureInput { texture: map }
    shadingMode: CustomMaterial.Unshaded
    sourceBlend: CustomMaterial.One
    destinationBlend: CustomMaterial.One
    cullMode: Material.NoCulling
    depthDrawMode: Material.NeverDepthDraw
    vertexShader: "shaders/sprite.vert"
    fragmentShader: "shaders/glow.frag"
}
