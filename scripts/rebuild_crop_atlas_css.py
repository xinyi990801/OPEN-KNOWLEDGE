"""Rebuild static/crop-atlas-v4.css from data/crop-atlas/crop-art-manifest.json."""
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parent.parent
manifest = json.loads((ROOT / "data/crop-atlas/crop-art-manifest.json").read_text(encoding="utf-8"))
lines = ['''/* OpenGrow V4: generated from data/crop-atlas/crop-art-manifest.json.
   Only illustrated_draft rows with an existing file receive a URL; others stay pending. */
.zg-atlas .zg-crop-plate, .fj-crop-hero .fj-crop-art {background-image:var(--og-atlas-art,none)!important;background-repeat:no-repeat;background-size:contain;background-position:center;display:grid;place-items:center;}
.zg-atlas .zg-crop-plate::after,.fj-crop-hero .fj-crop-art::after{content:var(--og-art-label,"插画待补");color:#7b8976;font-size:.72rem;letter-spacing:.04em;text-align:center;}
.fj-catalog-entry{min-width:0;display:flex;flex-direction:column;}.fj-catalog-entry .crop-card{height:100%;flex:1;}
.fj-catalog-entry .crop-card::before{content:var(--og-art-label,"插画待补");display:var(--og-catalog-display,none);height:148px;place-items:center;color:#7b8976;font-size:.75rem;background:var(--og-atlas-art,none) no-repeat center/contain;mix-blend-mode:multiply;}
.fj-catalog-entry .crop-card:not(:has(img))::before{display:grid;}
.fj-catalog-entry .crop-card img{display:var(--og-existing-image-display,block);}
@media(max-width:760px){.fj-catalog-entry .crop-card::before{height:110px;}}
''']
for row in manifest.get("crops", []):
    key = row["key"]
    if not key or not all(c.isascii() and (c.isalnum() or c == "-") for c in key):
        raise ValueError(f"Invalid key: {key}")
    selector = f'[data-plant="{key}"],[data-crop="{key}"]'
    if row.get("status") == "illustrated_draft":
        asset = row.get("asset")
        expected = f"field-atlas/watercolor/{key}.webp"
        if asset != expected or not (ROOT / "opengrow/static" / asset).is_file():
            raise ValueError(f"Missing/invalid artwork for {key}")
        lines.append(selector + '{--og-atlas-art:url("' + asset + '");--og-art-label:"";--og-catalog-display:grid;--og-existing-image-display:none;}')
    elif row.get("status") == "review_required":
        lines.append(selector + '{--og-art-label:"名称待核实";}')
    else:
        lines.append(selector + '{--og-art-label:"插画待补";}')
(ROOT / "opengrow/static/crop-atlas-v4.css").write_text("\n".join(lines) + "\n", encoding="utf-8")
print(f"Rebuilt crop-atlas-v4.css for {len(manifest.get('crops', []))} crops; "
      f"{sum(1 for r in manifest.get('crops', []) if r.get('status') == 'illustrated_draft')} illustrated.")
