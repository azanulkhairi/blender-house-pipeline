"""Procedural shader library: semua material dibuat di bpy tanpa aset eksternal.

The shaders are built from Noise/Wave/Voronoi/Brick nodes so that surfaces read
as oak, plaster, board-formed concrete, stone, marble, terrazzo, standing-seam
metal or fabric rather than flat colours.  Everything is version-tolerant: any
input that does not exist on the running Blender build is simply skipped.
"""

import bpy


def _principled(mat):
    node = mat.node_tree.nodes.get("Principled BSDF")
    if node is None:
        for candidate in mat.node_tree.nodes:
            if candidate.type == "BSDF_PRINCIPLED":
                node = candidate
                break
    return node


def _set(node, names, value):
    if node is None:
        return False
    if isinstance(names, str):
        names = [names]
    for name in names:
        sock = node.inputs.get(name)
        if sock is not None:
            sock.default_value = value
            return True
    return False


def _key(node, names, frame):
    if node is None:
        return
    if isinstance(names, str):
        names = [names]
    for name in names:
        sock = node.inputs.get(name)
        if sock is not None:
            sock.keyframe_insert(data_path="default_value", frame=frame)
            return


def _new(name):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    return mat


def _rgba(color):
    if len(color) == 4:
        return tuple(color)
    return (color[0], color[1], color[2], 1.0)


def _darken(color, factor):
    return tuple(max(0.0, c * factor) for c in color[:3]) + (1.0,)


def _lighten(color, factor):
    return tuple(min(1.0, c * factor) for c in color[:3]) + (1.0,)


def _ramp(nodes, a, b, pos_a=0.20, pos_b=0.82, loc=(-260, 200)):
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.location = loc
    ramp.color_ramp.elements[0].position = pos_a
    ramp.color_ramp.elements[0].color = a
    ramp.color_ramp.elements[1].position = pos_b
    ramp.color_ramp.elements[1].color = b
    return ramp


def _bump(nodes, links, height_socket, strength=0.25, distance=0.02, loc=(-40, -180)):
    bump = nodes.new("ShaderNodeBump")
    bump.location = loc
    bump.inputs["Strength"].default_value = strength
    bump.inputs["Distance"].default_value = distance
    links.new(height_socket, bump.inputs["Height"])
    return bump


def _noise(nodes, scale=8.0, detail=4.0, roughness=0.55, loc=(-620, 160)):
    tex = nodes.new("ShaderNodeTexNoise")
    tex.location = loc
    tex.inputs["Scale"].default_value = scale
    tex.inputs["Detail"].default_value = detail
    tex.inputs["Roughness"].default_value = roughness
    return tex


def make_wood(name, color, seed=0):
    mat = _new(name)
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    bsdf = _principled(mat)
    tc = nodes.new("ShaderNodeTexCoord")
    tc.location = (-960, 160)
    # Object coordinates are in metres, so the grain scale stays consistent
    # whether the part is a chair leg or a wardrobe front.
    wave = nodes.new("ShaderNodeTexWave")
    wave.location = (-620, 220)
    wave.wave_type = "BANDS"
    wave.bands_direction = "X"
    wave.wave_profile = "SIN"
    wave.inputs["Scale"].default_value = 7.0 + 0.4 * (seed % 5)
    wave.inputs["Distortion"].default_value = 1.4
    wave.inputs["Detail"].default_value = 3.0
    wave.inputs["Detail Scale"].default_value = 1.0
    links.new(tc.outputs["Object"], wave.inputs["Vector"])
    grain = _ramp(nodes, _darken(color, 0.72), _lighten(color, 1.08), 0.34, 0.66)
    links.new(wave.outputs["Fac"], grain.inputs["Fac"])
    # subtle broad tonal variation from a second, larger noise
    broad = _noise(nodes, scale=1.8, detail=2.5, roughness=0.45, loc=(-620, -80))
    broad_ramp = _ramp(nodes, (0.86, 0.84, 0.81, 1.0), (1.0, 1.0, 1.0, 1.0),
                       0.30, 0.78, loc=(-420, -80))
    links.new(broad.outputs["Fac"], broad_ramp.inputs["Fac"])
    mix = nodes.new("ShaderNodeMixRGB")
    mix.location = (-120, 180)
    mix.blend_type = "MULTIPLY"
    mix.inputs["Fac"].default_value = 0.30
    links.new(grain.outputs["Color"], mix.inputs["Color1"])
    links.new(broad_ramp.outputs["Color"], mix.inputs["Color2"])
    links.new(mix.outputs["Color"], bsdf.inputs["Base Color"])
    bump = _bump(nodes, links, wave.outputs["Fac"], strength=0.04, distance=0.004)
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    _set(bsdf, ["Roughness"], 0.52)
    return mat


def make_floor(name, color, seed=0):
    """Straight, narrow plank flooring rather than wavy furniture grain."""
    mat = _new(name)
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    bsdf = _principled(mat)
    tc = nodes.new("ShaderNodeTexCoord")
    tc.location = (-900, 120)
    wave = nodes.new("ShaderNodeTexWave")
    wave.location = (-600, 160)
    wave.wave_type = "BANDS"
    wave.bands_direction = "Y"
    wave.wave_profile = "SAW"
    wave.inputs["Scale"].default_value = 1.25 + 0.05 * (seed % 4)
    wave.inputs["Distortion"].default_value = 0.06
    wave.inputs["Detail"].default_value = 1.0
    wave.inputs["Detail Scale"].default_value = 1.0
    links.new(tc.outputs["Object"], wave.inputs["Vector"])
    ramp = _ramp(nodes, _darken(color, 0.86), _lighten(color, 1.05), 0.42, 0.52)
    links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    weave = _noise(nodes, scale=42.0, detail=2.0, roughness=0.5, loc=(-600, -120))
    bump = _bump(nodes, links, weave.outputs["Fac"], strength=0.03, distance=0.003)
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    _set(bsdf, ["Roughness"], 0.46)
    return mat


def make_plaster(name, color):
    mat = _new(name)
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    bsdf = _principled(mat)
    tex = _noise(nodes, scale=140.0, detail=2.0, roughness=0.55)
    ramp = _ramp(nodes, _darken(color, 0.94), _lighten(color, 1.03), 0.30, 0.75)
    links.new(tex.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bump = _bump(nodes, links, tex.outputs["Fac"], strength=0.06, distance=0.006)
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    _set(bsdf, ["Roughness"], 0.84)
    return mat


def make_concrete(name, color):
    mat = _new(name)
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    bsdf = _principled(mat)
    tex = _noise(nodes, scale=42.0, detail=5.0, roughness=0.62)
    ramp = _ramp(nodes, _darken(color, 0.76), _lighten(color, 1.04), 0.22, 0.82)
    links.new(tex.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bump = _bump(nodes, links, tex.outputs["Fac"], strength=0.14, distance=0.012)
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    _set(bsdf, ["Roughness"], 0.90)
    return mat


def make_stone(name, color=(0.44, 0.43, 0.40, 1.0)):
    mat = _new(name)
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    bsdf = _principled(mat)
    tc = nodes.new("ShaderNodeTexCoord")
    tc.location = (-900, 120)
    vor = nodes.new("ShaderNodeTexVoronoi")
    vor.location = (-620, 160)
    vor.feature = "DISTANCE_TO_EDGE"
    vor.inputs["Scale"].default_value = 7.0
    links.new(tc.outputs["Object"], vor.inputs["Vector"])
    ramp = _ramp(nodes, _darken(color, 0.55), _lighten(color, 1.10), 0.05, 0.45)
    links.new(vor.outputs["Distance"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bump = _bump(nodes, links, vor.outputs["Distance"], strength=0.45, distance=0.03)
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    _set(bsdf, ["Roughness"], 0.86)
    return mat


def make_marble(name, color=(0.92, 0.92, 0.90, 1.0)):
    mat = _new(name)
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    bsdf = _principled(mat)
    tex = _noise(nodes, scale=3.2, detail=7.0, roughness=0.55)
    ramp = _ramp(nodes, _darken(color, 0.80), color, 0.35, 0.62)
    links.new(tex.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    _set(bsdf, ["Roughness"], 0.16)
    return mat


def make_terrazzo(name, color=(0.86, 0.85, 0.81, 1.0)):
    mat = _new(name)
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    bsdf = _principled(mat)
    tc = nodes.new("ShaderNodeTexCoord")
    tc.location = (-900, 120)
    vor = nodes.new("ShaderNodeTexVoronoi")
    vor.location = (-620, 160)
    vor.inputs["Scale"].default_value = 34.0
    links.new(tc.outputs["Object"], vor.inputs["Vector"])
    ramp = _ramp(nodes, _darken(color, 0.48), color, 0.08, 0.30)
    links.new(vor.outputs["Distance"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    _set(bsdf, ["Roughness"], 0.55)
    return mat


def make_roof_metal(name, color=(0.20, 0.22, 0.25, 1.0)):
    mat = _new(name)
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    bsdf = _principled(mat)
    tc = nodes.new("ShaderNodeTexCoord")
    tc.location = (-900, 120)
    mapping = nodes.new("ShaderNodeMapping")
    mapping.location = (-740, 120)
    mapping.inputs["Scale"].default_value = (1.0, 18.0, 1.0)
    wave = nodes.new("ShaderNodeTexWave")
    wave.location = (-540, 160)
    wave.wave_type = "BANDS"
    wave.bands_direction = "Y"
    wave.wave_profile = "SAW"
    wave.inputs["Scale"].default_value = 1.0
    wave.inputs["Distortion"].default_value = 0.0
    links.new(tc.outputs["Object"], mapping.inputs["Vector"])
    links.new(mapping.outputs["Vector"], wave.inputs["Vector"])
    ramp = _ramp(nodes, _darken(color, 0.72), _lighten(color, 1.18), 0.30, 0.70)
    links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bump = _bump(nodes, links, wave.outputs["Fac"], strength=0.30, distance=0.02)
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    _set(bsdf, ["Metallic"], 0.62)
    _set(bsdf, ["Roughness"], 0.34)
    return mat


def make_glass(name, tint=(0.82, 0.90, 0.94, 1.0), frosted=False):
    mat = _new(name)
    bsdf = _principled(mat)
    _set(bsdf, ["Base Color"], tint)
    _set(bsdf, ["Roughness"], 0.28 if frosted else 0.12)
    _set(bsdf, ["Metallic"], 0.0)
    _set(bsdf, ["IOR"], 1.45)
    # Alpha is what actually makes the pane see-through in EEVEE Next; keeping
    # transmission at zero avoids the opaque "coloured board" look.
    _set(bsdf, ["Alpha"], 0.32 if frosted else 0.10)
    _set(bsdf, ["Transmission Weight", "Transmission"], 0.0)
    _set(bsdf, ["Specular IOR Level", "Specular"], 0.35)
    for method in ("BLENDED", "DITHERED"):
        try:
            mat.surface_render_method = method
            break
        except (AttributeError, TypeError):
            continue
    try:
        mat.blend_method = "BLEND"
    except (AttributeError, TypeError):
        pass
    try:
        mat.use_transparency_overlap = False
    except (AttributeError, TypeError):
        pass
    return mat


def make_metal(name, color=(0.55, 0.58, 0.62, 1.0), roughness=0.28):
    mat = _new(name)
    bsdf = _principled(mat)
    _set(bsdf, ["Base Color"], color)
    _set(bsdf, ["Metallic"], 0.88)
    _set(bsdf, ["Roughness"], roughness)
    return mat


def make_foliage(name, color, seed=0):
    mat = _new(name)
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    bsdf = _principled(mat)
    tex = _noise(nodes, scale=20.0 + seed % 6, detail=3.0, roughness=0.5)
    ramp = _ramp(nodes, _darken(color, 0.52), _lighten(color, 1.28), 0.22, 0.80)
    links.new(tex.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bump = _bump(nodes, links, tex.outputs["Fac"], strength=0.18, distance=0.02)
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    _set(bsdf, ["Roughness"], 0.72)
    return mat


def make_grass(name, color):
    mat = _new(name)
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    bsdf = _principled(mat)
    tex = _noise(nodes, scale=46.0, detail=4.0, roughness=0.6)
    ramp = _ramp(nodes, _darken(color, 0.62), _lighten(color, 1.18), 0.20, 0.85)
    links.new(tex.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bump = _bump(nodes, links, tex.outputs["Fac"], strength=0.10, distance=0.01)
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    _set(bsdf, ["Roughness"], 0.92)
    return mat


def make_fabric(name, color):
    mat = _new(name)
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    bsdf = _principled(mat)
    _set(bsdf, ["Base Color"], _rgba(color))
    tex = _noise(nodes, scale=90.0, detail=2.0, roughness=0.5)
    bump = _bump(nodes, links, tex.outputs["Fac"], strength=0.08, distance=0.004)
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    _set(bsdf, ["Roughness"], 0.94)
    _set(bsdf, ["Sheen Weight", "Sheen"], 0.25)
    return mat


def make_emission(name, color, strength=4.0):
    mat = _new(name)
    bsdf = _principled(mat)
    _set(bsdf, ["Base Color"], _darken(color, 0.3))
    _set(bsdf, ["Emission Color", "Emission"], _rgba(color))
    _set(bsdf, ["Emission Strength"], strength)
    _set(bsdf, ["Roughness"], 0.35)
    return mat


def make_lamp(name, color, strength=0.0):
    return make_emission(name, color, strength)


def set_emission(mat, strength, frame=None):
    bsdf = _principled(mat)
    if bsdf is None:
        return
    sock = bsdf.inputs.get("Emission Strength")
    if sock is not None:
        sock.default_value = strength
        if frame is not None:
            sock.keyframe_insert(data_path="default_value", frame=frame)
        return
    sock = bsdf.inputs.get("Emission")
    if sock is not None:
        sock.default_value = (strength, strength, strength, 1.0)
        if frame is not None:
            sock.keyframe_insert(data_path="default_value", frame=frame)


def make_solid(name, color, roughness=0.6, metallic=0.0):
    mat = _new(name)
    bsdf = _principled(mat)
    _set(bsdf, ["Base Color"], _rgba(color))
    _set(bsdf, ["Roughness"], roughness)
    _set(bsdf, ["Metallic"], metallic)
    return mat


def make_solar(name):
    mat = make_solid(name, (0.04, 0.08, 0.16, 1.0), roughness=0.18, metallic=0.45)
    bsdf = _principled(mat)
    _set(bsdf, ["Coat Weight", "Clearcoat"], 0.6)
    return mat


def make_water(name):
    mat = _new(name)
    bsdf = _principled(mat)
    _set(bsdf, ["Base Color"], (0.10, 0.32, 0.40, 1.0))
    _set(bsdf, ["Roughness"], 0.04)
    _set(bsdf, ["Transmission Weight", "Transmission"], 0.80)
    _set(bsdf, ["IOR"], 1.33)
    try:
        mat.surface_render_method = "DITHERED"
    except (AttributeError, TypeError):
        pass
    return mat


def build_material_set(palette, seed=0):
    p = palette
    frame_color = (0.12, 0.13, 0.14, 1.0)
    return {
        "wood": make_wood("MAT_Wood", p["wood"], seed),
        "wood_dark": make_wood("MAT_WoodDark", _darken(p["wood"], 0.66), seed + 2),
        "wood_light": make_wood("MAT_WoodLight", _lighten(p["wood"], 1.26), seed + 4),
        "deck": make_wood("MAT_Deck", _darken(p["wood"], 0.86), seed + 6),
        "floor": make_floor("MAT_FloorOak", p["wood"], seed),
        "plaster": make_plaster("MAT_Plaster", p["plaster"]),
        "concrete": make_concrete("MAT_Concrete", p["concrete"]),
        "accent": make_solid("MAT_Accent", p["accent"], roughness=0.48),
        "glass": make_glass("MAT_Glass"),
        "glass_frost": make_glass("MAT_GlassFrost", (0.80, 0.90, 0.94, 1.0), frosted=True),
        "metal": make_metal("MAT_Metal"),
        "metal_dark": make_metal("MAT_MetalDark", (0.18, 0.19, 0.21, 1.0), 0.36),
        "frame": make_solid("MAT_Frame", frame_color, roughness=0.38, metallic=0.55),
        "foliage": make_foliage("MAT_Foliage", p["foliage"], seed),
        "foliage2": make_foliage("MAT_Foliage2", _darken(p["foliage"], 0.72), seed + 3),
        "grass": make_grass("MAT_Grass", p["foliage"]),
        "lamp": make_lamp("MAT_LampWarm", p["lamp"]),
        "soil": make_solid("MAT_Soil", (0.24, 0.17, 0.11, 1.0), roughness=0.95),
        "mulch": make_solid("MAT_Mulch", (0.16, 0.11, 0.07, 1.0), roughness=0.98),
        "fabric": make_fabric("MAT_Fabric", _darken(_lighten(p["plaster"], 1.02), 0.82)),
        "fabric_light": make_fabric("MAT_FabricLight", _lighten(p["plaster"], 1.02)),
        "stone": make_stone("MAT_Stone"),
        "marble": make_marble("MAT_Marble"),
        "terrazzo": make_terrazzo("MAT_Terrazzo"),
        "tile": make_terrazzo("MAT_Tile", (0.80, 0.80, 0.78, 1.0)),
        "roof_metal": make_roof_metal("MAT_RoofMetal"),
        "roof_tile": make_solid("MAT_RoofTile", (0.28, 0.18, 0.13, 1.0), roughness=0.85),
        "solar": make_solar("MAT_Solar"),
        "water": make_water("MAT_Water"),
        "gravel": make_stone("MAT_Gravel", (0.36, 0.34, 0.31, 1.0)),
        "path": make_concrete("MAT_Path", (0.60, 0.58, 0.54, 1.0)),
        "screen": make_solid("MAT_Screen", (0.03, 0.04, 0.05, 1.0), roughness=0.18),
        "art": make_solid("MAT_Art", (0.62, 0.44, 0.32, 1.0), roughness=0.85),
        "neon": make_emission("MAT_Neon", p["accent"], 2.2),
        "white": make_solid("MAT_White", (0.95, 0.95, 0.93, 1.0), roughness=0.55),
    }
