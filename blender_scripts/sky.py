"""Asset-free, animated sky world.

Builds a vertical gradient (dark ground -> warm horizon -> blue zenith) from a
procedural Texture Coordinate node so the pipeline needs no HDRI files.  The
horizon/zenith colours and the background strength are keyframed to carry the
scene from midday through golden hour into night.
"""

import bpy


def _clear_world(world):
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    return nt


def setup_gradient_world(scene, keys):
    """Keys: list of (frame, horizon_rgba, zenith_rgba, strength)."""
    world = scene.world
    if world is None:
        world = bpy.data.worlds.new("World_Sky")
        scene.world = world
    nt = _clear_world(world)
    nodes, links = nt.nodes, nt.links

    out = nodes.new("ShaderNodeOutputWorld")
    out.location = (420, 0)
    bg = nodes.new("ShaderNodeBackground")
    bg.location = (180, 0)
    links.new(bg.outputs["Background"], out.inputs["Surface"])

    tc = nodes.new("ShaderNodeTexCoord")
    tc.location = (-760, 120)
    sep = nodes.new("ShaderNodeSeparateXYZ")
    sep.location = (-560, 120)
    links.new(tc.outputs["Generated"], sep.inputs["Vector"])

    mr = nodes.new("ShaderNodeMapRange")
    mr.location = (-380, 120)
    mr.inputs["From Min"].default_value = -1.0
    mr.inputs["From Max"].default_value = 1.0
    mr.inputs["To Min"].default_value = 0.0
    mr.inputs["To Max"].default_value = 1.0
    links.new(sep.outputs["Z"], mr.inputs["Value"])

    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.location = (-160, 140)
    ramp.color_ramp.interpolation = "EASE"
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[1].position = 0.52
    # Compress the horizon->zenith transition so the upper sky reads in a
    # normal architectural camera field of view instead of staying flat.
    third = ramp.color_ramp.elements.new(0.78)
    links.new(mr.outputs["Result"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bg.inputs["Color"])

    horizon_el = ramp.color_ramp.elements[1]
    zenith_el = third
    ground_el = ramp.color_ramp.elements[0]

    for frame, horizon, zenith, strength in keys:
        h = tuple(horizon)
        z = tuple(zenith)
        ground = tuple(c * 0.35 for c in h[:3]) + (1.0,)
        ground_el.color = ground
        horizon_el.color = h
        zenith_el.color = z
        bg.inputs["Strength"].default_value = float(strength)
        ground_el.color = ground
        ground_el.keyframe_insert(data_path="color", frame=frame)
        horizon_el.color = h
        horizon_el.keyframe_insert(data_path="color", frame=frame)
        zenith_el.color = z
        zenith_el.keyframe_insert(data_path="color", frame=frame)
        bg.inputs["Strength"].keyframe_insert(data_path="default_value", frame=frame)

    return world
