"""Re-seat the existing quiver and strengthen the bow's silhouette without moving a nock."""
import numpy as np

from task271_foot_mesh import components, joint_names


def clothier_bow(glb):
    # The first primitive is the issued gear from the fixed anatomical donor;
    # its leather, steel, arrows and bowstring already have UVs and skin weights.
    part=glb.document["meshes"][0]["primitives"][0]
    attr=part["attributes"]
    joints=glb.array(attr["JOINTS_0"])
    weights=glb.array(attr["WEIGHTS_0"])
    bone=np.asarray(joint_names(glb.document))[joints[np.arange(len(joints)),weights.argmax(1)]]
    xyz=glb.array(attr["POSITION"]).copy()
    normals=glb.array(attr["NORMAL"]).copy()
    tangent=glb.array(attr["TANGENT"]).copy() if "TANGENT" in attr else None
    triangles=glb.array(part["indices"]).reshape(-1,3)

    def directions(ids,matrix):
        n=normals[ids]@np.linalg.inv(matrix)
        normals[ids]=n/np.linalg.norm(n,axis=1)[:,None]
        if tangent is not None:
            t=tangent[ids,:3]@matrix.T
            t-=normals[ids]*np.sum(t*normals[ids],axis=1)[:,None]
            tangent[ids,:3]=t/np.linalg.norm(t,axis=1)[:,None]

    # The single slung case transfers from low on the far hip to the shoulder:
    # its mouth and the existing three fletchings now clear the flat archer cap.
    case=np.flatnonzero(bone=="Chest")
    affine=np.array(((1.48,-.67,0),(0,1.16,0),(0,0,1.22)))
    above=np.maximum(xyz[case,1]-.502,0)
    xyz[case]=(xyz[case]-(-.117,.398,-.08))@affine.T+(-.086,.417,-.095)
    # Only the feathered ends rise past the cap; the case mouth stays below
    # the ear. Extending the upper shaft keeps each feather on its own arrow.
    xyz[case,1]+=.95*above
    directions(case[above==0],affine)
    extended=affine.copy()
    extended[1,1]+=.95
    directions(case[above>0],extended)

    bows=[]
    for group in components(xyz,triangles):
        ix=np.unique(triangles[group])
        if set(bone[ix])=={"UpperLimb","LowerLimb","Hand.L"}:
            bows.append(ix)
    limbs,=bows
    # Crosscuts of the actual limbs, not the independent string or nocked
    # arrow. Leave both the grip ring and end rings exactly at their bind pose.
    ordered=limbs[np.argsort(xyz[limbs,1])]
    rings=np.split(ordered,np.where(np.diff(xyz[ordered,1])>.004)[0]+1)
    centers=np.array([xyz[r].mean(axis=0) for r in rings])
    hand_rings=[i for i,r in enumerate(rings) if set(bone[r])=={"Hand.L"}]
    hand=hand_rings[len(hand_rings)//2]
    grip=centers[hand]
    curved=centers.copy()
    widths=np.ones(len(rings))
    for i,center in enumerate(centers):
        if i in (0,hand,len(centers)-1):
            continue
        tip=centers[0 if i<hand else -1]
        t=(center[1]-grip[1])/(tip[1]-grip[1])
        # Lay one continuous belly inside the chord between the existing
        # nocks; neither limb may curve back across the straight string.
        curved[i,[0,2]]=grip[[0,2]]+(tip[[0,2]]-grip[[0,2]])*t**2
        widths[i]=1+.84*np.sin(np.pi*t)
    slope=np.gradient(centers,centers[:,1],axis=0)
    curved_slope=np.gradient(curved,centers[:,1],axis=0)
    for i,ring in enumerate(rings):
        if i in (0,hand,len(rings)-1):
            continue
        scale=widths[i]
        profile=np.diag((scale,1.,scale))
        profile[[0,2],1]=curved_slope[i,[0,2]]-scale*slope[i,[0,2]]
        xyz[ring]=(xyz[ring]-centers[i])@profile.T+curved[i]
        directions(ring,profile)

    for name,values in (("POSITION",xyz),("NORMAL",normals),("TANGENT",tangent)):
        if values is not None:
            old=glb.source_accessors[attr[name]]
            attr[name]=glb.accessor(values,old["componentType"],old["type"],bounds=name=="POSITION")
