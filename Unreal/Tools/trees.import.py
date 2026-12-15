"""Run with UE 5.8 -run=pythonscript after trees.reduce.mjs."""
from pathlib import Path
import unreal as ue

cache = Path(__file__).resolve().parents[1] / "Saved" / "Trees"
tools = ue.AssetToolsHelpers.get_asset_tools()
assets = ue.EditorAssetLibrary
graph = ue.MaterialEditingLibrary


def load(file, kind):
    existing = "/Game/Trees/" + file.stem
    if kind == ue.StaticMesh:
        existing += "/StaticMeshes/" + file.stem
    if assets.does_asset_exist(existing):
        asset = assets.load_asset(existing)
        if isinstance(asset, kind):
            return asset
    task = ue.AssetImportTask()
    task.filename = str(file)
    task.destination_path = "/Game/Trees"
    task.automated = True
    task.save = True
    task.replace_existing = True
    tools.import_asset_tasks([task])
    ue.log("TREE import " + str(task.imported_object_paths))
    for path in task.imported_object_paths:
        asset = assets.load_asset(path)
        if isinstance(asset, kind):
            return asset
    raise RuntimeError(f"No {kind} in {file}")


def finish(key):
    source = key.replace("tree_small_02_branches", "tree_small_02_branch")
    source = source.replace("tree_small_02_trunk", "tree_small_02")
    name = "M_" + key
    path = "/Game/Trees/" + name
    if assets.does_asset_exist(path):
        material = assets.load_asset(path)
        graph.delete_all_material_expressions(material)
    else:
        material = tools.create_asset(name, "/Game/Trees", ue.Material, ue.MaterialFactoryNew())
    material.set_editor_property("two_sided", True)
    prop = ue.MaterialProperty

    def texture(suffix, row, mode=None):
        image = load(cache / f"{source}_{suffix}_1k.jpg", ue.Texture2D)
        node = graph.create_material_expression(material, ue.MaterialExpressionTextureSample, -530, row)
        if mode:
            image.set_editor_property("srgb", False)
            image.set_editor_property("compression_settings", mode)
            if suffix == "nor_gl":
                image.set_editor_property("flip_green_channel", True)
            assets.save_loaded_asset(image)
        node.set_editor_property("texture", image)
        if mode:
            sampler = ue.MaterialSamplerType.SAMPLERTYPE_MASKS
            if suffix == "nor_gl":
                sampler = ue.MaterialSamplerType.SAMPLERTYPE_NORMAL
            node.set_editor_property("sampler_type", sampler)
        return node

    colour = texture("diff", -680)
    graph.connect_material_property(colour, "RGB", prop.MP_BASE_COLOR)
    arm = texture("arm", -320, ue.TextureCompressionSettings.TC_MASKS)
    graph.connect_material_property(arm, "G", prop.MP_ROUGHNESS)
    graph.connect_material_property(arm, "R", prop.MP_AMBIENT_OCCLUSION)
    normal = texture("nor_gl", 0, ue.TextureCompressionSettings.TC_NORMALMAP)
    graph.connect_material_property(normal, "RGB", prop.MP_NORMAL)
    if key.endswith("leaves"):
        material.set_editor_property("blend_mode", ue.BlendMode.BLEND_MASKED)
        material.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
        graph.connect_material_property(colour, "RGB", prop.MP_SUBSURFACE_COLOR)
        alpha = texture("alpha", 300, ue.TextureCompressionSettings.TC_MASKS)
        graph.connect_material_property(alpha, "R", prop.MP_OPACITY_MASK)
    graph.recompile_material(material)
    assets.save_loaded_asset(material)
    return material


def set_lods(mesh, species):
    # The larger source includes a much denser trunk scan.
    factors = [1.0, 0.62, 0.30] if species == "Sapling" else [1.0, 0.28, 0.13]
    options = ue.StaticMeshReductionOptions()
    options.set_editor_property("auto_compute_lod_screen_size", False)
    settings = []
    for threshold, ratio in zip([1.0, 0.34, 0.13], factors):
        level = ue.StaticMeshReductionSettings()
        level.set_editor_property("percent_triangles", ratio)
        level.set_editor_property("screen_size", threshold)
        settings.append(level)
    options.set_editor_property("reduction_settings", settings)
    subsystem = ue.get_default_object(ue.StaticMeshEditorSubsystem)
    count = subsystem.set_lods(mesh, options)
    ue.log(f"TREE {species} {count} LODs, bounds {mesh.get_bounding_box()}")


for tree in ("Sapling", "Broadleaf"):
    mesh = load(cache / f"{tree}.gltf", ue.StaticMesh)
    slots = [slot.material_slot_name for slot in mesh.get_editor_property("static_materials")]
    ue.log("TREE mesh " + mesh.get_path_name() + " slots " + str(slots))
    for index, slot in enumerate(slots):
        mesh.set_material(index, finish(str(slot)))
    set_lods(mesh, tree)
    assets.save_loaded_asset(mesh)
    ue.log("TREE done " + tree)
