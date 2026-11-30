import QtQuick
import QtQuick3D

// Unlit: the screen, the shadow, LEDs. bright above 1 blooms.
CustomMaterial {
    property color col: "white"
    property color emi: "black"
    property real bright: 1
    property real alpha: 1
    property real useTex: map ? 1 : 0
    property real flipU: 0
    property Texture map: null
    property TextureInput tex: TextureInput { texture: map }
    shadingMode: CustomMaterial.Unshaded
    sourceBlend: CustomMaterial.One
    destinationBlend: CustomMaterial.OneMinusSrcAlpha
    cullMode: Material.NoCulling
    vertexShader: "shaders/sprite.vert"
    fragmentShader: "shaders/unlit.frag"
}
