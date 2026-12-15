"""Import Poly Haven static meshes and construct UE material graphs in-editor."""
from pathlib import Path
import unreal as ue

root = Path(__file__).resolve().parents[1] / 'Saved' / 'Source'
destination = '/Game/Street'
tools = ue.AssetToolsHelpers.get_asset_tools()
library = ue.EditorAssetLibrary
graph = ue.MaterialEditingLibrary
prop = ue.MaterialProperty


def load_file(path):
    existing = destination + '/' + path.stem
    if library.does_asset_exist(existing):
        return library.load_asset(existing)
    task = ue.AssetImportTask()
    task.filename = str(path)
    task.destination_path = destination
    task.automated = True
    task.replace_existing = True
    task.save = True
    tools.import_asset_tasks([task])
    ue.log('Doua import ' + str(task.imported_object_paths))
    return library.load_asset(task.imported_object_paths[0])


def material(name, source, model=False):
    folder = root / source
    if model:
        mesh = load_file(folder / ('SM_' + source + '.gltf'))
        ue.log('Doua bounds ' + name + ' ' + str(mesh.get_bounding_box()))
        folder = folder / 'textures'
        suffixes = ['diff_1k', 'nor_gl_1k', 'arm_1k']
    else:
        suffixes = ['Diffuse', 'nor_dx', 'arm']
    diffuse, normal, packed = [load_file(folder / (source + '_' + suffix + '.jpg')) for suffix in suffixes]
    normal.set_editor_property('compression_settings', ue.TextureCompressionSettings.TC_NORMALMAP)
    normal.set_editor_property('flip_green_channel', model)
    normal.set_editor_property('srgb', False)
    packed.set_editor_property('compression_settings', ue.TextureCompressionSettings.TC_MASKS)
    packed.set_editor_property('srgb', False)
    library.save_loaded_asset(normal)
    library.save_loaded_asset(packed)

    path = destination + '/' + name
    if library.does_asset_exist(path):
        mat = library.load_asset(path)
        graph.delete_all_material_expressions(mat)
    else:
        mat = tools.create_asset(name, destination, ue.Material, ue.MaterialFactoryNew())
    mat.set_editor_property('two_sided', True)

    def node(kind, x, y):
        return graph.create_material_expression(mat, kind, x, y)

    def texture(asset, sampler, y):
        sample = node(ue.MaterialExpressionTextureSample, -1180, y)
        sample.set_editor_property('texture', asset)
        sample.set_editor_property('sampler_type', sampler)
        return sample

    def scalar(label, value, x, y):
        parameter = node(ue.MaterialExpressionScalarParameter, x, y)
        parameter.set_editor_property('parameter_name', label)
        parameter.set_editor_property('default_value', value)
        return parameter

    def connect(a, channel, b, slot):
        if not graph.connect_material_expressions(a, channel, b, slot):
            raise ValueError(f'Cannot connect {channel} to {slot}')

    sampler = ue.MaterialSamplerType
    base = texture(diffuse, sampler.SAMPLERTYPE_COLOR, -540)
    bump = texture(normal, sampler.SAMPLERTYPE_NORMAL, -180)
    mask = texture(packed, sampler.SAMPLERTYPE_MASKS, 200)
    graph.connect_material_property(bump, 'RGB', prop.MP_NORMAL)
    graph.connect_material_property(mask, 'R', prop.MP_AMBIENT_OCCLUSION)
    graph.connect_material_property(mask, 'B', prop.MP_METALLIC)
    if model:
        graph.connect_material_property(base, 'RGB', prop.MP_BASE_COLOR)
        graph.connect_material_property(mask, 'G', prop.MP_ROUGHNESS)
    else:
        tint = node(ue.MaterialExpressionVectorParameter, -900, -820)
        tint.set_editor_property('parameter_name', 'Tint')
        tint.set_editor_property('default_value', ue.LinearColor(1, 1, 1, 1))
        colour = node(ue.MaterialExpressionMultiply, -480, -470)
        if name == 'RoadPaint':
            # Reuse the road microrelief to wear the paint at aggregate scale.
            wear = node(ue.MaterialExpressionPower, -810, 240)
            wear.set_editor_property('const_exponent', 3.2)
            connect(mask, 'R', wear, 'Base')
            connect(wear, '', colour, 'A')
        else:
            connect(base, 'RGB', colour, 'A')
        connect(tint, '', colour, 'B')
        graph.connect_material_property(colour, '', prop.MP_BASE_COLOR)
        rain = scalar('Wetness', 0, -780, 530)
        rough = node(ue.MaterialExpressionLinearInterpolate, -450, 180)
        rough.set_editor_property('const_b', 0.145)
        connect(mask, 'G', rough, 'A')
        connect(rain, '', rough, 'Alpha')
        graph.connect_material_property(rough, '', prop.MP_ROUGHNESS)
    graph.recompile_material(mat)
    library.save_loaded_asset(mat)
    if model:
        mesh.set_material(0, mat)
        library.save_loaded_asset(mesh)


material('Bitumen', 'asphalt_02')
material('RoadPaint', 'asphalt_02')
material('Sidewalk', 'rectangular_paving')
material('Lawn', 'grass_ground')
material('Steel', 'rusty_painted_metal')
material('Bench', 'painted_wooden_bench', True)
material('Bin', 'metal_trash_can', True)
material('Hydrant', 'fire_hydrant', True)
material('Lamp', 'street_lamp_01', True)
