import addon_utils
import bmesh
import bpy


module = addon_utils.enable("toggle_selected_edge_marks", default_set=False)
assert module is not None

# Three quads in a row. Select the left two, which share edge (1, 5).
mesh = bpy.data.meshes.new("Strip")
mesh.from_pydata(
    [(x, y, 0) for y in range(2) for x in range(4)],
    [],
    [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6)],
)
obj = bpy.data.objects.new("Strip", mesh)
bpy.context.collection.objects.link(obj)
bpy.ops.object.select_all(action='DESELECT')
obj.select_set(True)
bpy.context.view_layer.objects.active = obj
bpy.ops.object.mode_set(mode='EDIT')
bm = bmesh.from_edit_mesh(mesh)


def key(edge):
    return tuple(sorted(v.index for v in edge.verts))


def weights():
    layer = bm.edges.layers.float.get("bevel_weight_edge")
    return {key(e): e[layer] for e in bm.edges if layer and e[layer]}


operators = (
    (bpy.ops.mesh.toggle_each_selected_seam, lambda: {key(e) for e in bm.edges if e.seam}),
    (bpy.ops.mesh.toggle_each_selected_sharp, lambda: {key(e) for e in bm.edges if not e.smooth}),
    (bpy.ops.mesh.toggle_each_selected_edge_bevel_weight, lambda: set(weights())),
)
border = {(0, 1), (1, 2), (0, 4), (4, 5), (5, 6), (2, 6)}
shared = (1, 5)

bpy.ops.mesh.select_mode(type='FACE')
bpy.ops.mesh.select_all(action='DESELECT')
bm.faces.ensure_lookup_table()
for face in (bm.faces[0], bm.faces[1]):
    face.select_set(True)
bm.select_flush_mode()
for toggle, marked in operators:
    assert toggle() == {'FINISHED'}
    assert marked() == border, (toggle.idname(), marked())
    assert toggle() == {'FINISHED'}
    assert not marked()
assert {f.index for f in bm.faces if f.select} == {0, 1}

# A pre-marked interior must survive both directions, including a fractional weight.
interior = next(e for e in bm.edges if key(e) == shared)
interior.seam = True
interior.smooth = False
interior[bm.edges.layers.float["bevel_weight_edge"]] = 0.375
for toggle, marked in operators:
    assert toggle() == {'FINISHED'}
    assert marked() == border | {shared}
    assert toggle() == {'FINISHED'}
    assert marked() == {shared}
assert weights() == {shared: 0.375}

# Edge mode still operates directly on the selected edge, including an interior one.
bpy.ops.mesh.select_mode(type='EDGE')
bpy.ops.mesh.select_all(action='DESELECT')
interior.select_set(True)
bm.select_flush_mode()
for toggle, marked in operators:
    assert toggle() == {'FINISHED'}
    assert not marked()
    assert toggle() == {'FINISHED'}
    assert marked() == {shared}

# A fully selected closed mesh has no face border and needs no bevel attribute.
bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.mesh.primitive_cube_add()
cube = bpy.context.object
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_mode(type='FACE')
bpy.ops.mesh.select_all(action='SELECT')
cube_bm = bmesh.from_edit_mesh(cube.data)
for toggle, _ in operators:
    assert toggle() == {'CANCELLED'}
assert not any(e.seam or not e.smooth for e in cube_bm.edges)
assert cube_bm.edges.layers.float.get("bevel_weight_edge") is None

addon_utils.disable("toggle_selected_edge_marks", default_set=False)
print("TOGGLE_SELECTED_EDGE_MARKS_OK")
