"""Part cards for the twin's click-a-part panel: sim/data/parts.json {pn: {name, kind, material, qty, finish, process, drawing, maker_pn, vendor, notes}}."""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "design")]
import table  # noqa: E402
import gantry  # noqa: E402
import params as P  # noqa: E402

out = {}
for p in table.PARTS + gantry.PARTS:
    d = dict(name=p.name, kind={"SM": "sheet metal (made)", "MP": "plate (made)", "PR": "profile (made)", "BUY": "bought"}[p.kind],
             qty=p.qty if p.kind == "BUY" else (len(p.place) or p.qty), material=p.material, finish=p.finish, process=p.process,
             drawing=("BOUGHT" if p.kind == "BUY" else (p.sheet or p.pn)), notes=p.notes[:3], machine="DDT-38" if p.pn.startswith("DDT") else "DCG-38")
    if p.kind == "BUY":
        d.update(maker_pn=p.maker_pn, vendor=p.vendor)
    else:
        d["mass_kg"] = round(p.mass(), 2)
    out[p.pn] = d
af = P.airflow()
gc = P.gantry_calcs()
meta = dict(airflow=dict(cfm=P.Q_CFM, face_fpm=round(af["face_fpm"]), sp_clean_in=round(af["sp_clean_in"], 1), sp_dirty_in=round(af["sp_dirty_in"], 1),
                         air_to_media=round(af["air_to_media"], 1), bhp_dirty=round(af["bhp_dirty"], 1)),
            gantry=dict(x_travel=round(gc["x_travel"]), y_travel=gc["y_travel"], z_travel=gc["z_travel"], x_model=451.1, nose_z=929.0, bed_z=P.CNC_BED_Z),
            grille=[P.GRILLE_X0, P.GRILLE_X1, P.GRILLE_Y0, P.GRILLE_Y1, P.WORK_Z])
(HERE / "data").mkdir(exist_ok=True)
(HERE / "data" / "parts.json").write_text(json.dumps(dict(parts=out, meta=meta), indent=1, ensure_ascii=False))
print(len(out), "part cards")
