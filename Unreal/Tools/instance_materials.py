import unreal as ue

library = ue.EditorAssetLibrary
graph = ue.MaterialEditingLibrary
paths = ['/Game/Street/' + item for item in ('Bench', 'Bin', 'Lamp', 'Hydrant')]
paths += [p for p in library.list_assets('/Game/Trees', recursive=False) if '/M_' in p]
for path in paths:
    material = library.load_asset(path)
    graph.set_material_usage(material, ue.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)
    graph.set_material_usage(material, ue.MaterialUsage.MATUSAGE_NANITE)
    graph.recompile_material(material)
    library.save_loaded_asset(material, only_if_is_dirty=False)
    ue.log('Saved instance shader ' + path)
