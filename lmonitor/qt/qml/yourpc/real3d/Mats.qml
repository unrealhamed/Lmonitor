import QtQuick
import QtQuick3D

// The materials of the 3D view, made once and shared by every part (PBR: metals reflect the
// studio light in tex/studio.hdr). All draw both sides: the meshes give their own normals.
Node {
    property PrincipledMaterial plastic: PrincipledMaterial { baseColor: "#1F2226"; roughness: 0.58; clearcoatAmount: 0.08; cullMode: Material.NoCulling }
    property PrincipledMaterial plasticDark: PrincipledMaterial { baseColor: "#141518"; roughness: 0.45; cullMode: Material.NoCulling }
    property PrincipledMaterial blade: PrincipledMaterial { baseColor: "#1B1D21"; roughness: 0.32; clearcoatAmount: 0.3; cullMode: Material.NoCulling }
    property PrincipledMaterial pcb: PrincipledMaterial { baseColor: "#111316"; roughness: 0.32; clearcoatAmount: 0.7; clearcoatRoughnessAmount: 0.18; cullMode: Material.NoCulling }
    property PrincipledMaterial pcbGreen: PrincipledMaterial { baseColor: "#13382A"; roughness: 0.3; clearcoatAmount: 0.7; clearcoatRoughnessAmount: 0.15; cullMode: Material.NoCulling }
    property PrincipledMaterial copper: PrincipledMaterial { baseColor: "#D38B57"; metalness: 1; roughness: 0.2; cullMode: Material.NoCulling }
    property PrincipledMaterial copperPlate: PrincipledMaterial { baseColor: "#C9804A"; metalness: 0.55; roughness: 0.3; clearcoatAmount: 0.3; cullMode: Material.NoCulling }
    property PrincipledMaterial nickel: PrincipledMaterial { baseColor: "#B8BEC6"; metalness: 1; roughness: 0.18; cullMode: Material.NoCulling }
    property PrincipledMaterial alu: PrincipledMaterial { baseColor: "#C8CDD3"; metalness: 1; roughness: 0.3; cullMode: Material.NoCulling }
    property PrincipledMaterial steel: PrincipledMaterial { baseColor: "#8A9199"; metalness: 1; roughness: 0.36; cullMode: Material.NoCulling }
    property PrincipledMaterial darkMetal: PrincipledMaterial { baseColor: "#2A2E34"; metalness: 0.85; roughness: 0.34; cullMode: Material.NoCulling }
    property PrincipledMaterial caseSteel: PrincipledMaterial { baseColor: "#16181C"; metalness: 0.4; roughness: 0.5; clearcoatAmount: 0.2; cullMode: Material.NoCulling }
    property PrincipledMaterial screw: PrincipledMaterial { baseColor: "#5D636B"; metalness: 1; roughness: 0.28; cullMode: Material.NoCulling }
    property PrincipledMaterial black: PrincipledMaterial { baseColor: "#050506"; roughness: 0.6; cullMode: Material.NoCulling }
    property PrincipledMaterial gold: PrincipledMaterial { baseColor: "#E2B556"; metalness: 1; roughness: 0.22; cullMode: Material.NoCulling }
    property PrincipledMaterial die: PrincipledMaterial { baseColor: "#252B38"; metalness: 0.85; roughness: 0.06; clearcoatAmount: 1; cullMode: Material.NoCulling }
    property PrincipledMaterial smd: PrincipledMaterial { baseColor: "white"; vertexColorsEnabled: true; roughness: 0.42; cullMode: Material.NoCulling }
    property PrincipledMaterial choke: PrincipledMaterial { baseColor: "#3C3F44"; metalness: 0.5; roughness: 0.42; cullMode: Material.NoCulling }
    property PrincipledMaterial cableBlack: PrincipledMaterial { baseColor: "#0C0C0D"; roughness: 0.5; cullMode: Material.NoCulling }
    property PrincipledMaterial cableGrey: PrincipledMaterial { baseColor: "#7A7E84"; roughness: 0.5; cullMode: Material.NoCulling }
    property PrincipledMaterial sleeve: PrincipledMaterial { baseColor: "#121316"; roughness: 0.75; cullMode: Material.NoCulling }
    property PrincipledMaterial foam: PrincipledMaterial { baseColor: "#2A2C30"; roughness: 0.95; cullMode: Material.NoCulling }
    property PrincipledMaterial ground: PrincipledMaterial { baseColor: "#0A0C0F"; roughness: 0.8 }
    property PrincipledMaterial ihs: PrincipledMaterial { baseColor: "#B9BEC4"; metalness: 1; roughness: 0.26; cullMode: Material.NoCulling }
    property PrincipledMaterial cell: PrincipledMaterial { baseColor: "#2A3A52"; roughness: 0.35; clearcoatAmount: 0.8; cullMode: Material.NoCulling }
    property PrincipledMaterial shroudGrey: PrincipledMaterial { baseColor: "#2B2F35"; metalness: 0.3; roughness: 0.42; clearcoatAmount: 0.4; cullMode: Material.NoCulling }
    // the glow around the part under the pointer (and the light scan)
    property PrincipledMaterial halo: PrincipledMaterial { baseColor: "#2DD4A0"; emissiveFactor: Qt.vector3d(0.18, 0.83, 0.63); lighting: PrincipledMaterial.NoLighting
                                                          opacity: 0.9; cullMode: Material.NoCulling }
}
