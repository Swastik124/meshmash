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
<style>:root{font-family:ui-monospace,monospace;color:#1f2923;background:#f4f6f2}body{margin:0}header{height:56px;display:flex;align-items:center;gap:12px;padding:0 18px;border-bottom:1px solid #d8ded5;background:#fff}header strong{font-size:18px}header input,header select{height:34px;border:1px solid #bdc7ba;background:#fff;padding:0 10px}main{display:grid;grid-template-columns:minmax(0,1fr) 320px;height:calc(100vh - 57px)}#map{overflow:auto;background:#edf1ea}#panel{border-left:1px solid #d8ded5;background:#fff;padding:18px;overflow:auto}.node circle{stroke:#fff;stroke-width:2px}.node text{font-size:12px;fill:#26352d}.link{fill:none;stroke:#9eaaa1;stroke-width:1.5px}.tag{display:inline-block;margin:3px 4px 3px 0;padding:3px 6px;border:1px solid #c7d0c4;border-radius:4px;background:#edf3ea}.muted{color:#69766e}textarea{width:100%;min-height:100px}</style>
</head><body><header><strong>meshmash</strong><input id="search" placeholder="Search nodes"><select id="filter"><option value="">All tags</option></select></header>
<main><div id="map"></div><aside id="panel"><span class="muted">Select a node</span></aside></main>
<script>
const data = __PAYLOAD__;
const tagColors={login:'#d95b43','admin area':'#315c87',API:'#4d8076','file upload':'#c38c32','payment/commerce':'#8a5b9c','user account':'#5d7a45',search:'#596a8a','password reset':'#8d6e63'};
const width=document.querySelector('#map').clientWidth,height=document.querySelector('#map').clientHeight;
const root=d3.hierarchy(data);root.x0=height/2;root.y0=0;
const svg=d3.select('#map').append('svg').attr('width',Math.max(width,900)).attr('height',Math.max(height,600)).append('g').attr('transform','translate(70,20)');
const tree=d3.tree().size([height-100,width-180]);
function descendants(n){return n.children?[n,...n.children.flatMap(descendants)]:[n]}
function descendantsOf(n){return n.children?[n.children.flatMap(descendants)]:[]}
const all=descendants(root.data);const tags=[...new Set(all.flatMap(n=>n.tags||[]))].sort();const select=document.querySelector('#filter');tags.forEach(t=>select.add(new Option(t,t)));
function update(source){const nodes=root.descendants(),links=root.links();tree(root);svg.selectAll('.link').data(links,d=>d.target.data.id).join('path').attr('class','link').attr('d',d3.linkHorizontal().x(d=>d.y).y(d=>d.x));const node=svg.selectAll('.node').data(nodes,d=>d.data.id).join('g').attr('class','node').attr('transform',d=>`translate(${d.y},${d.x})`).style('cursor','pointer').on('click',(event,d)=>{d.children?(d._children=d.children,d.children=null):(d.children=d._children,d._children=null);update(d)}).on('click.panel',(event,d)=>show(d.data));node.append('circle').attr('r',7).attr('fill',d=>tagColors[d.data.tags?.[0]]||'#73877b');node.append('text').attr('dy','0.31em').attr('x',d=>d.children||d._children?-12:12).attr('text-anchor',d=>d.children||d._children?'end':'start').text(d=>d.data.label||d.data.url||d.data.type)}
function show(n){const evidence=n.evidence||{};document.querySelector('#panel').innerHTML=`<h3>${n.label||n.url||n.type}</h3><p class="muted">${n.url||''}</p><div>${(n.tags||[]).map(t=>`<span class="tag">${t}</span>`).join('')}</div><h4>Reasons</h4><p>${(n.reason||[]).join('<br>')||'No classification rule matched'}</p><h4>Evidence</h4><pre>${JSON.stringify(evidence,null,2)}</pre><h4>Notes</h4><textarea id="notes" placeholder="Pentester note"></textarea>`}
function applyFilters(){const query=document.querySelector('#search').value.toLower;const tag=document.querySelector('#filter').value;svg.selectAll('.node').style('opacity',function(d){const text=JSON.stringify(d.data).toLower();return (!query||text.includes(query))&&(!tag||(d.data.tags||[]).includes(tag))?'1':'0.15'})}
document.querySelector('#search').addEventListener('input',applyFilters);document.querySelector('#filter').addEventListener('change',applyFilters);update(root);
</script></body></html>""".replace("__PAYLOAD__", payload)
    output.write_text(html, encoding="utf-8")
    return output
