"""Check the saved rig, texture packing, topology and all the driver frames without editing the blend."""
from pathlib import Path
import bpy, bmesh, json, sys
import numpy as np

s=bpy.context.scene
root=Path(sys.argv[sys.argv.index('--')+1])
C={int(c.name[:2]):c for c in s.collection.children}
r=next(x for x in s.objects if x.type=='ARMATURE')
f=next(x for x in s.objects if x.name.startswith('Face  |'))
m=f.data
bm=bmesh.new()
bm.from_mesh(m)
report={
    'blender':bpy.app.version_string,'frame_range':[s.frame_start,s.frame_end],'bones':len(r.pose.bones),
    'head_mesh':[len(bm.verts),len(bm.edges),len(bm.faces)],
    'head_boundary_or_nonmanifold_edges':sum(not e.is_manifold for e in bm.edges),
    'head_degenerate_faces':sum(p.calc_area()<=1e-10 for p in bm.faces),
    'hair_objects':len(C[5].all_objects),'hair_groups':[c.name for c in C[5].children],
    'controls_action':r.animation_data.action.name,
    'shapes':[k.name for k in m.shape_keys.key_blocks],
    'cameras':sorted(x.name for x in C[9].objects),'preview_stills':[],
    'assets':sorted(a.name for a in bpy.data.actions if a.asset_data and a.preview and a.preview.image_size[0]>0),
    'maps':sorted(im.name for im in bpy.data.images if im.packed_file)
}
bm.free()
assert report['head_boundary_or_nonmanifold_edges']==report['head_degenerate_faces']==0
assert report['frame_range']==[1,150]
assert report['bones']==27 and len(report['maps'])==2 and len(report['assets'])==8
assert len(C[5].children[3].objects)==3
assert len(C[9].objects)==8
assert all(o.parent==r and o.parent_bone=='DEF.Head' for o in C[5].all_objects)
for ob in C[2].objects:
    if 'iris' in ob.name:
        im=next(n.image for n in ob.active_material.node_tree.nodes if n.type=='TEX_IMAGE')
        assert tuple(im.size)==(768,768) and ob.data.uv_layers.get('IrisUV')
        samples=np.array(list(im.pixels[(384*768+384)*4:(384*768+384)*4+3]))
        assert np.allclose(ob.data.color_attributes['Rose'].data[0].color[:3],((samples+.055)/1.055)**2.4,atol=.003)
d=[x.driver for y in [r]+list(bpy.data.shape_keys) if y.animation_data for x in y.animation_data.drivers]
report['drivers']=len(d)
report['checked_frames']=0
for i in range(1,151):
    s.frame_set(i)
    assert all(h.is_valid and h.is_simple_expression for h in d)
    assert np.isfinite([x.value for x in m.shape_keys.key_blocks]).all()
    report['checked_frames']+=1
    if i in [1,30,44,72,120,150]:
        morph=m.shape_keys.key_blocks
        closed=morph['Lid seal.L'].value
        mouth=morph['Jaw open'].value
        corner=r.pose.bones['Corner.L'].location.z
        if i in (1,150):assert max(abs(corner),closed,mouth)<1e-5
        if i==30:assert corner>.03
        if i==44:assert closed>.99
        if i==72:assert .32<closed<.48 and corner<0
        if i==120:assert mouth>.78
        report['preview_stills'].append({'frame':i,'blink':round(closed,4),'open':round(mouth,4),'corner':round(corner,4)})
root.write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
print(report)
