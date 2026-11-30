import QtQuick
import QtQuick3D

// The material of a SpriteBatch: additive, colour per vertex (display values x opacity x gain).
CustomMaterial {
    property Texture map: null
    property TextureInput tex: TextureInput { texture: map }
    shadingMode: CustomMaterial.Unshaded
    sourceBlend: CustomMaterial.One
    destinationBlend: CustomMaterial.One
    cullMode: Material.NoCulling
    depthDrawMode: Material.NeverDepthDraw
    vertexShader: "shaders/batch.vert"
    fragmentShader: "shaders/batch.frag"
}
