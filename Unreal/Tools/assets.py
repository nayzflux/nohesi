"""Run with UnrealEditor-Cmd -run=pythonscript after generating grain.png."""
from pathlib import Path
import unreal as ue

tools = ue.AssetToolsHelpers.get_asset_tools()
assets = ue.EditorAssetLibrary
graph = ue.MaterialEditingLibrary
here = Path(__file__).resolve().parent


def import_asset(source):
    task = ue.AssetImportTask()
    task.filename = str(source)
    task.destination_path = "/Game/Drive"
    task.automated = True
    task.replace_existing = True
    task.save = True
    tools.import_asset_tasks([task])
    return assets.load_asset(task.imported_object_paths[0])


for sample in ("idle", "load", "redline"):
    wave = import_asset(here.parents[1] / "src" / "sounds" / (sample + ".wav"))
    wave.set_editor_property("looping", True)
    assets.save_loaded_asset(wave)

grain = import_asset(here / "grain.png")
leaves = import_asset(here / "leaves.png")
asphalt = import_asset(here / "AsphaltGrain.png")
paving = import_asset(here / "PavingSlabs.png")


def create_material(name, environment):
    path = "/Game/Drive/" + name
    if assets.does_asset_exist(path):
        material = assets.load_asset(path)
        graph.delete_all_material_expressions(material)
    else:
        material = tools.create_asset(name, "/Game/Drive", ue.Material, ue.MaterialFactoryNew())
    material.set_editor_property("two_sided", True)

    def node(kind, x, y):
        return graph.create_material_expression(material, kind, x, y)

    color = node(ue.MaterialExpressionVectorParameter, -900, -380)
    color.set_editor_property("parameter_name", "Tint")
    color.set_editor_property("default_value", ue.LinearColor(1, 1, 1, 1))
    base = color
    if environment:
        texture = node(ue.MaterialExpressionTextureSample, -900, -100)
        if name == "Canopy":
            material.set_editor_property("blend_mode", ue.BlendMode.BLEND_MASKED)
            material.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
            texture.set_editor_property("texture", leaves)
            graph.connect_material_property(texture, "A", ue.MaterialProperty.MP_OPACITY_MASK)
        else:
            textures = {"Asphalt": asphalt, "Paving": paving, "Masonry": grain}
            texture.set_editor_property("texture", textures[name])
        base = node(ue.MaterialExpressionMultiply, -510, -240)
        graph.connect_material_expressions(color, "", base, "A")
        graph.connect_material_expressions(texture, "RGB", base, "B")

    graph.connect_material_property(base, "", ue.MaterialProperty.MP_BASE_COLOR)
    if name == "Canopy":
        graph.connect_material_property(base, "", ue.MaterialProperty.MP_SUBSURFACE_COLOR)
    for index, (parameter, prop, default) in enumerate((
        ("Roughness", ue.MaterialProperty.MP_ROUGHNESS, 0.8),
        ("Metallic", ue.MaterialProperty.MP_METALLIC, 0.0),
    )):
        scalar = node(ue.MaterialExpressionScalarParameter, -310, 120 + index * 190)
        scalar.set_editor_property("parameter_name", parameter)
        scalar.set_editor_property("default_value", default)
        graph.connect_material_property(scalar, "", prop)
    if not environment:
        glow = node(ue.MaterialExpressionVectorParameter, -320, 500)
        glow.set_editor_property("parameter_name", "Glow")
        glow.set_editor_property("default_value", ue.LinearColor(0, 0, 0, 1))
        graph.connect_material_property(glow, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)
    graph.recompile_material(material)
    assets.save_loaded_asset(material)


create_material("Paint", False)
create_material("Masonry", True)
create_material("Canopy", True)
create_material("Asphalt", True)
create_material("Paving", True)
ue.log("DOUA assets ready")
