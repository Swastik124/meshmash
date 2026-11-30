from __future__ import annotations

import json
from pathlib import Path


def export_json(tree: dict, path: str | Path) -> Path:
    output = Path(path)
    output.write_text(json.dumps(tree, indent=2), encoding="utf-8")
    return output


def export_markdown(tree: dict, path: str | Path) -> Path:
    output = Path(path)

    def render(node: dict, depth: int = 0) -> list[str]:
        indent = "  " * depth
        tags = ", ".join(node.get("tags", []))
        label = node.get("label", node.get("url", "node"))
        line = f"{indent}- {label}" + (f" [{tags}]" if tags else "")
        lines = [line]
        for child in node.get("children", []):
            lines.extend(render(child, depth + 1))
        return lines

    output.write_text("\n".join(render(tree)), encoding="utf-8")
    return output


def export_html(tree: dict, path: str | Path) -> Path:
    output = Path(path)
    payload = json.dumps(tree).replace("</", "<\\/")
    html = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>meshmash map</title><script src="https://cdn.jsdelivr.net/npm/d3@7"></script>
<style>
:root{font-family:ui-monospace,monospace;color:#1f2923;background:#f4f6f2}body{margin:0}header{height:56px;display:flex;align-items:center;gap:12px;padding:0 18px;border-bottom:1px solid #d8ded5;background:#fff}header strong{font-size:18px}header input,header select{height:34px;border:1px solid #bdc7ba;background:#fff;padding:0 10px}.icon-button{width:34px;height:34px;border:1px solid #bdc7ba;background:#fff;color:#26352d;font:700 16px ui-monospace,monospace;cursor:pointer}main{display:grid;grid-template-columns:minmax(0,1fr) 320px;height:calc(100vh - 57px)}#map{overflow:auto;background:#edf1ea}#panel{border-left:1px solid #d8ded5;background:#fff;padding:18px;overflow:auto}.canvas-label{font-family:ui-monospace,monospace}.node circle{stroke:#fff;stroke-width:2px}.node text{font-size:12px;fill:#26352d}.link{fill:none;stroke:#9eaaa1;stroke-width:1.5px}.tag{display:inline-block;margin:3px 4px 3px 0;padding:3px 6px;border:1px solid #c7d0c4;border-radius:4px;background:#edf3ea}.muted{color:#69766e}textarea{width:100%;min-height:100px}.node{cursor:pointer}
</style>
</head><body><header><strong>meshmash</strong><input id="search" placeholder="Search nodes"><select id="filter"><option value="">All tags</option></select><button class="icon-button" id="expand-all" title="Expand all nodes" aria-label="Expand all nodes">+</button><button class="icon-button" id="collapse-all" title="Collapse all nodes" aria-label="Collapse all nodes">-</button></header>
<main><div id="map"></div><aside id="panel"><span class="muted">Select a node</span></aside></main>
<script>
const data = __PAYLOAD__;
const tagColors={login:'#d95b43','admin area':'#315c87',API:'#4d8076','file upload':'#c38c32','payment/commerce':'#8a5b9c','user account':'#5d7a45',search:'#596a8a','password reset':'#8d6e63'};
const map=document.querySelector('#map');
const root=d3.hierarchy(data);root.x0=40;root.y0=0;
const treeLayout=d3.tree().nodeSize([54,220]);
const baseSvg=d3.select('#map').append('svg').attr('class','canvas-label').append('g').attr('transform','translate(80,30)');

function flatten(n){return n.children?[n,...n.children.flatMap(flatten)]:[n]}
const all=flatten(root.data);const tags=[...new Set(all.flatMap(n=>n.tags||[]))].sort();
const select=document.querySelector('#filter');tags.forEach(t=>select.add(new Option(t,t)));

function update(source){
  treeLayout(root);
  const nodes=root.descendants();
  const links=root.links();
  const minX=d3.min(nodes,d=>d.x);const maxX=d3.max(nodes,d=>d.x);
  const maxY=d3.max(nodes,d=>d.y);
  const canvasWidth=Math.max(map.clientWidth,Math.ceil(maxY+300));
  const canvasHeight=Math.max(map.clientHeight,Math.ceil(maxX-minX+180));
  d3.select('#map svg').attr('width',canvasWidth).attr('height',canvasHeight);
  baseSvg.attr('transform',`translate(80,${-minX+90})`);

  baseSvg.selectAll('.link').data(links,d=>d.target.data.id).join('path').attr('class','link')
    .attr('d',d3.linkHorizontal().x(d=>d.y).y(d=>d.x));

  const node=baseSvg.selectAll('.node').data(nodes,d=>d.data.id).join(
    enter=>enter.append('g'),
    update=>update,
    exit=>exit.remove()
  )
    .attr('class','node').attr('transform',d=>`translate(${d.y},${d.x})`)
    .on('click',(event,d)=>{show(d.data);event.stopPropagation();d.children?(d._children=d.children,d.children=null):(d.children=d._children,d._children=null);update(d);});

  node.append('circle').attr('r',7).attr('fill',d=>tagColors[d.data.tags?.[0]]||'#73877b').append('title').text(d=>d.data.label||d.data.url||d.data.type);
  node.append('text').attr('dy','0.31em').attr('x',d=>d.children||d._children?-12:12)
    .attr('text-anchor',d=>d.children||d._children?'end':'start')
    .text(d=>d.data.label||d.data.url||d.data.type);
}

function show(n){const evidence=n.evidence||{};document.querySelector('#panel').innerHTML=`<h3>${n.label||n.url||n.type}</h3><p class="muted">${n.url||''}</p><div>${(n.tags||[]).map(t=>`<span class="tag">${t}</span>`).join('')}</div><h4>Reasons</h4><p>${(n.reason||[]).join('<br>')||'No classification rule matched'}</p><h4>Evidence</h4><pre>${JSON.stringify(evidence,null,2)}</pre><h4>Notes</h4><textarea id="notes" placeholder="Pentester note"></textarea>`}

function applyFilters(){const query=document.querySelector('#search').value.toLowerCase();const tag=document.querySelector('#filter').value;baseSvg.selectAll('.node').style('opacity',d=>{const text=JSON.stringify(d.data).toLowerCase();return (!query||text.includes(query))&&(!tag||(d.data.tags||[]).includes(tag))?'1':'0.15'})}
document.querySelector('#search').addEventListener('input',applyFilters);document.querySelector('#filter').addEventListener('change',applyFilters);
document.querySelector('#expand-all').addEventListener('click',()=>{root.descendants().forEach(d=>{if(d._children){d.children=d._children;d._children=null}});update(root);});
document.querySelector('#collapse-all').addEventListener('click',()=>{root.descendants().forEach(d=>{if(d.depth>0&&d.children){d._children=d.children;d.children=null}});update(root);});
update(root);
</script></body></html>""".replace("__PAYLOAD__", payload)
    output.write_text(html, encoding="utf-8")
    return output
