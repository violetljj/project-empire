"""Attribute the bytes of oversized final GLBs to their actual embedded buffer views."""
from html import escape
import io
import json
import struct

from PIL import Image

from task271_full_review_data import confirm, locate


def details(path):
    raw=path.read_bytes()
    header=struct.unpack_from("<4sIIII",raw)
    if header[:3]!=(b"glTF",2,len(raw)) or header[4]!=0x4e4f534a:
        raise ValueError(f"Invalid GLB: {path}")
    json_size=header[3];doc=json.loads(raw[20:20+json_size])
    start=28+json_size
    views=doc["bufferViews"];images=[];embedded=set();geometry=set()
    for i,image in enumerate(doc.get("images",[])):
        view=image["bufferView"]
        v=views[view];n=v["byteLength"];offset=v.get("byteOffset",0)
        with Image.open(io.BytesIO(raw[start+offset:start+offset+n])) as im:
            w,h=im.size
        images.append(dict(name=image.get("name",str(i)),width=w,height=h,bytes=n,view=view))
        embedded.add(view)
    accessors=doc["accessors"]
    for mesh in doc["meshes"]:
        for primitive in mesh["primitives"]:
            acc=list(primitive["attributes"].values())
            if "indices" in primitive: acc.append(primitive["indices"])
            for morph in primitive.get("targets",[]): acc.extend(morph.values())
            geometry.update(accessors[i]["bufferView"] for i in acc if "bufferView" in accessors[i])
    bytes_in=lambda indexes:sum(views[i]["byteLength"] for i in indexes)
    textures=bytes_in(embedded)
    mesh_bytes=bytes_in(geometry-embedded)
    return dict(bytes=len(raw),embeddedBytes=textures,geometryBytes=mesh_bytes,
                remainingBytes=len(raw)-textures-mesh_bytes,images=images)


def section(pages):
    rows=[];evidence={}
    for batch,page in pages.items():
        for key,asset in page["assets"].items():
            path=locate(key)
            if path.stat().st_size<=10_000_000: continue
            confirm(path,asset["sha256"])
            fact=details(path)
            evidence[key]={"sha256":asset["sha256"],"triangles":asset["triangles"],**fact}
            most=max(fact["images"],key=lambda im:im["bytes"])
            pc=fact["embeddedBytes"]/fact["bytes"]
            by_type=[(fact["embeddedBytes"],"内嵌贴图"),(fact["geometryBytes"],"网格属性及索引"),
                     (fact["remainingBytes"],"其余数据（骨骼、动作、文档与对齐）")]
            why=max(by_type)[1]+"占用最大"
            image_info="；".join(f'{escape(im["name"])} {im["width"]}×{im["height"]} / {im["bytes"]/1e6:.2f} MB' for im in fact["images"])
            rows.append(f'<li><div><a href="task271-full-{batch.lower()}-index.html#{key}"><b>{escape(key)}</b></a>'
                f'　{fact["bytes"]/1e6:.3f} MB（{fact["bytes"]:,} B），{asset["triangles"]:,} 实绘三角。'
                f'<br>{why}：内嵌图合计 {fact["embeddedBytes"]/1e6:.3f} MB（{pc:.1%}），'
                f'网格 {fact["geometryBytes"]/1e6:.3f} MB，其余 {fact["remainingBytes"]/1e6:.3f} MB。'
                f'最大内嵌图为 {escape(most["name"])}。<br><small>{image_info}</small></div></li>')
    payload=json.dumps(evidence,ensure_ascii=False,separators=(",",":")).replace("<","\\u003c")
    note="按十进制 1 MB = 1,000,000 字节；去重累加 GLB 内嵌图片、顶点属性和索引的 bufferView。独立 VAT 位置／法线图不计入 GLB 大小。"
    listing="".join(rows) if rows else "<li>没有超过 10 MB 的本批 GLB。</li>"
    return f'<section><h2>大于 10 MB 的模型</h2><p>{note}</p><ul>{listing}</ul></section><script id="asset-storage" type="application/json">{payload}</script>'
