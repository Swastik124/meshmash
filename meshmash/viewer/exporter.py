from __future__ import annotations

import json
import hashlib
from pathlib import Path


def _write_text(path: Path, content: str) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as output:
        output.write(content)


def export_json(tree: dict, path: str | Path) -> Path:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    _write_text(output, json.dumps(tree, indent=2))
    return output


def export_markdown(tree: dict, path: str | Path) -> Path:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)

    def render(node: dict, depth: int = 0) -> list[str]:
        indent = "  " * depth
        tags = ", ".join(node.get("tags", []))
        label = node.get("label", node.get("url", "node"))
        line = f"{indent}- {label}" + (f" [{tags}]" if tags else "")
        lines = [line]
        for child in node.get("children", []):
            lines.extend(render(child, depth + 1))
        return lines

    _write_text(output, "\n".join(render(tree)))
    return output


def export_html(tree: dict, path: str | Path) -> Path:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    raw_payload = json.dumps(tree)
    payload = raw_payload.replace("</", "<\\/")
    map_key = hashlib.sha256(raw_payload.encode("utf-8")).hexdigest()[:20]
    d3_path = Path(__file__).resolve().parent.parent / "assets" / "d3.v7.9.0.min.js"
    d3_source = d3_path.read_text(encoding="utf-8").replace("</script", "<\\/script")
    d3_license_path = d3_path.with_name("D3-LICENSE.txt")
    d3_license = d3_license_path.read_text(encoding="utf-8").replace("--", "- -")
    html = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>meshmash map</title><!-- __D3_LICENSE__ --><script>__D3_SOURCE__</script>
<style>
:root{font-family:ui-monospace,monospace;color:#1f2923;background:#f4f6f2}body{margin:0}header{height:56px;display:flex;align-items:center;gap:12px;padding:0 18px;border-bottom:1px solid #d8ded5;background:#fff}header strong{font-size:18px}header input,header select{height:34px;border:1px solid #bdc7ba;background:#fff;padding:0 10px}.icon-button{width:34px;height:34px;border:1px solid #bdc7ba;background:#fff;color:#26352d;font:700 16px ui-monospace,monospace;cursor:pointer}main{display:grid;grid-template-columns:minmax(0,1fr) 320px;height:calc(100vh - 57px)}#map{overflow:hidden;background:#edf1ea;position:relative}#panel{border-left:1px solid #d8ded5;background:#fff;padding:18px;overflow:auto}.node circle{stroke:#fff;stroke-width:2px}.node text{font-size:12px;fill:#26352d}.link{fill:none;stroke:#9eaaa1;stroke-width:1.5px}.tag{display:inline-block;margin:3px 4px 3px 0;padding:3px 6px;border:1px solid #c7d0c4;border-radius:4px;background:#edf3ea}.muted{color:#69766e}textarea{width:100%;min-height:100px}.node{cursor:pointer}.zoom-controls{display:flex;gap:6px;margin-left:auto}.zoom-label{align-self:center;color:#69766e;font-size:12px}
</style>
</head><body><header><strong>meshmash</strong><input id="search" placeholder="Search nodes"><select id="filter"><option value="">All tags</option></select><button class="icon-button" id="expand-all" title="Expand all nodes" aria-label="Expand all nodes">+</button><button class="icon-button" id="collapse-all" title="Collapse all nodes" aria-label="Collapse all nodes">-</button><button class="icon-button" id="export-json" title="Export annotated JSON" aria-label="Export annotated JSON">E</button><div class="zoom-controls"><button class="icon-button" id="zoom-out" title="Zoom out" aria-label="Zoom out">-</button><span class="zoom-label" id="zoom-level">100%</span><button class="icon-button" id="zoom-in" title="Zoom in" aria-label="Zoom in">+</button><button class="icon-button" id="zoom-reset" title="Reset view" aria-label="Reset view">R</button></div></header>
<main><div id="map"></div><aside id="panel"><span class="muted">Select a node</span></aside></main>
<script>
const data=__PAYLOAD__;const tagColors={login:'#d95b43','admin area':'#315c87',API:'#4d8076','file upload':'#c38c32','payment/commerce':'#8a5b9c','user account':'#5d7a45',search:'#596a8a','password reset':'#8d6e63'};
const map=document.querySelector('#map');const svg=d3.select('#map').append('svg').attr('width','100%').attr('height','100%').style('display','block');const viewport=svg.append('g').attr('class','viewport');
const root=d3.hierarchy(data);const tree=d3.tree().nodeSize([58,220]);let zoom=d3.zoom().scaleExtent([0.2,3]).on('zoom',event=>{viewport.attr('transform',event.transform);updateZoomLabel(event.transform.k)});svg.call(zoom).on('dblclick.zoom',null);

function flatten(n){return n.children?[n,...n.children.flatMap(flatten)]:[n]}
const all=flatten(root.data);const tags=[...new Set(all.flatMap(n=>n.tags||[]))].sort();const select=document.querySelector('#filter');tags.forEach(t=>select.add(new Option(t,t)));

function setExpanded(d,expanded){if(expanded&&d._children){d.children=d._children;d._children=null}else if(!expanded&&d.children){d._children=d.children;d.children=null}}
function diagonal(source,target){return `M${source.y},${source.x}C${(source.y+target.y)/2},${source.x} ${(source.y+target.y)/2},${target.x} ${target.y},${target.x}`}

function update(source){tree(root);const duration=280;const nodes=root.descendants();const links=root.links();const minX=d3.min(nodes,d=>d.x),maxX=d3.max(nodes,d=>d.x),maxY=d3.max(nodes,d=>d.y);
  const transition=viewport.transition().duration(duration);
  const link=viewport.selectAll('.link').data(links,d=>d.target.data.id);
    link.enter().append('path').attr('class','link').attr('d',d=>diagonal(source||d.source,source||d.source)).merge(link).transition(transition).attr('d',d=>diagonal(d.source,d.target));link.exit().transition(transition).style('opacity',0).remove();
  const node=viewport.selectAll('.node').data(nodes,d=>d.data.id);const enter=node.enter().append('g').attr('class','node').attr('transform',d=>`translate(${source?source.y:80},${source?source.x:0})`).style('opacity',0);
  enter.append('circle').attr('r',7).append('title');enter.append('text').attr('dy','0.31em');
  const merged=node.merge(enter).on('click',(event,d)=>{event.stopPropagation();show(d.data);if(d.children||d._children){setExpanded(d,!d.children);update(d)}});
  merged.transition(transition).attr('transform',d=>`translate(${d.y},${d.x})`).style('opacity',1);
  merged.select('circle').attr('fill',d=>tagColors[d.data.tags?.[0]]||'#73877b').select('title').text(d=>d.data.label||d.data.url||d.data.type);
  merged.selectAll('.tag-dot').remove();merged.each(function(d){const group=d3.select(this);(d.data.tags||[]).slice(0,5).forEach((tag,index)=>{group.append('circle').attr('class','tag-dot').attr('r',3).attr('cx',-10+index*5).attr('cy',-10).attr('fill',tagColors[tag]||'#73877b')})});
  merged.select('text').attr('x',d=>d.children||d._children?-12:12).attr('text-anchor',d=>d.children||d._children?'end':'start').text(d=>d.data.label||d.data.url||d.data.type);
  node.exit().transition(transition).attr('transform',d=>`translate(${source?source.y:80},${source?source.x:0})`).style('opacity',0).remove();
  if(!source){resetView()}
}

function resetView(){const box=viewport.node().getBBox();const width=map.clientWidth,height=map.clientHeight;if(!box.width||!box.height){return};const scale=Math.min(1,Math.max(0.2,Math.min((width-120)/box.width,(height-120)/box.height)));const x=(width-box.width*scale)/2-box.x*scale;const y=(height-box.height*scale)/2-box.y*scale;svg.transition().duration(280).call(zoom.transform,d3.zoomIdentity.translate(x,y).scale(scale))}
function setZoom(scale){svg.transition().duration(180).call(zoom.scaleTo,scale)}
function updateZoomLabel(scale){document.querySelector('#zoom-level').textContent=`${Math.round(scale*100)}%`}
const notesKey='meshmash-notes:'+__MAP_KEY__;let savedNotes=JSON.parse(localStorage.getItem(notesKey)||'{}');
function show(n){const panel=document.querySelector('#panel');panel.replaceChildren();const title=document.createElement('h3');title.textContent=n.label||n.url||n.type;const url=document.createElement('p');url.className='muted';url.textContent=n.url||'';panel.append(title,url);
const tags=document.createElement('div');(n.tags||[]).forEach(tag=>{const span=document.createElement('span');span.className='tag';span.textContent=tag;tags.append(span)});panel.append(tags);
const reasons=document.createElement('h4');reasons.textContent='Reasons';const reasonText=document.createElement('p');reasonText.textContent=(n.reason||[]).length?(n.reason||[]).join(String.fromCharCode(10)):'No classification rule matched';panel.append(reasons,reasonText);
const evidence=document.createElement('h4');evidence.textContent='Evidence';const evidenceText=document.createElement('pre');evidenceText.textContent=JSON.stringify(n.evidence||{},null,2);panel.append(evidence,evidenceText);
const notes=document.createElement('h4');notes.textContent='Notes';const textarea=document.createElement('textarea');textarea.placeholder='Pentester note';textarea.value=n.note||savedNotes[n.id]||'';textarea.addEventListener('input',()=>{n.note=textarea.value;savedNotes[n.id]=textarea.value;localStorage.setItem(notesKey,JSON.stringify(savedNotes))});panel.append(notes,textarea)}
function applyFilters(){const query=document.querySelector('#search').value.toLowerCase();const tag=document.querySelector('#filter').value;viewport.selectAll('.node').style('opacity',d=>{const text=JSON.stringify(d.data).toLowerCase();return (!query||text.includes(query))&&(!tag||(d.data.tags||[]).includes(tag))?'1':'0.15'})}
document.querySelector('#search').addEventListener('input',applyFilters);document.querySelector('#filter').addEventListener('change',applyFilters);
document.querySelector('#expand-all').addEventListener('click',()=>{root.descendants().forEach(d=>setExpanded(d,true));update(root);});document.querySelector('#collapse-all').addEventListener('click',()=>{root.descendants().forEach(d=>{if(d.depth>0)setExpanded(d,false)});if(root.children){setExpanded(root,false)}update(root)});document.querySelector('#zoom-reset').addEventListener('click',resetView);
document.querySelector('#export-json').addEventListener('click',()=>{function applyNotes(node){node.note=savedNotes[node.id]||node.note||'';(node.children||[]).forEach(applyNotes)}applyNotes(data);const blob=new Blob([JSON.stringify(data,null,2)],{type:'application/json'});const link=document.createElement('a');link.href=URL.createObjectURL(blob);link.download='annotated-map.json';link.click();setTimeout(()=>URL.revokeObjectURL(link.href),1000)});
function zoomBy(factor){const current=d3.zoomTransform(svg.node());svg.transition().duration(180).call(zoom.transform,d3.zoomIdentity.translate(current.x,current.y).scale(current.k*factor))}document.querySelector('#zoom-in').onclick=()=>zoomBy(1.25);document.querySelector('#zoom-out').onclick=()=>zoomBy(0.8);

if(root.children){setExpanded(root,false)}
update(root);
</script></body></html>""".replace("__D3_SOURCE__", d3_source).replace("__D3_LICENSE__", d3_license).replace("__MAP_KEY__", json.dumps(map_key)).replace("__PAYLOAD__", payload)
    _write_text(output, html)
    return output
