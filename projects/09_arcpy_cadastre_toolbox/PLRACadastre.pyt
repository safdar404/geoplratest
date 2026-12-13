# -*- coding: utf-8 -*-
"""
PLRA Cadastre toolbox for ArcGIS Pro (Python toolbox, ArcPy).

UNTESTED in this repository's CI: ArcPy needs an ArcGIS Pro licence.
Written for ArcGIS Pro 3.x. Add it in Pro: Catalog pane > Toolboxes > Add Toolbox.

Tools
  1. Validate Parcel Topology   geodatabase topology: Must Not Overlap / Must Not Have Gaps, exports errors
  2. Area Mismatch Report       map area vs record area per khasra, beyond a tolerance
  3. Split Parcel By Area       taqseem: cut one khasra into two by an area share (bisection with Polygon.cut)
  4. Export Murabba Map Book    exports the layout's map series (one page per murabba) to PDF
"""
import os

import arcpy

KANAL = 505.857
MARLA = KANAL / 20


class Toolbox(object):
    def __init__(self):
        self.label = "PLRA Cadastre"
        self.alias = "plracadastre"
        self.tools = [ValidateParcelTopology, AreaMismatchReport, SplitParcelByArea, ExportMurabbaMapBook]


def _param(name, label, dtype, direction="Input", ptype="Required", default=None):
    p = arcpy.Parameter(name=name, displayName=label, datatype=dtype, direction=direction, parameterType=ptype)
    if default is not None:
        p.value = default
    return p


class ValidateParcelTopology(object):
    def __init__(self):
        self.label = "Validate Parcel Topology"
        self.description = "Copies parcels into a feature dataset, builds a topology with cadastral rules, validates it and exports the errors."
        self.canRunInBackground = True

    def getParameterInfo(self):
        return [_param("parcels", "Parcel polygons", "GPFeatureLayer"),
                _param("workspace", "Output file geodatabase folder", "DEFolder"),
                _param("tolerance", "Cluster tolerance (m)", "GPDouble", default=0.001),
                _param("errors", "Topology errors (polygons)", "DEFeatureClass", "Output", "Derived")]

    def execute(self, parameters, messages):
        parcels, folder, tol = parameters[0].valueAsText, parameters[1].valueAsText, parameters[2].value
        gdb = arcpy.management.CreateFileGDB(folder, "parcel_qa.gdb", "CURRENT")[0]
        sr = arcpy.Describe(parcels).spatialReference
        if sr.factoryCode != 32643:
            messages.addWarningMessage("Parcels are not in WGS 84 / UTM 43N; areas and tolerance are in the source units.")
        fd = arcpy.management.CreateFeatureDataset(gdb, "cadastre", sr)[0]
        fc = arcpy.conversion.ExportFeatures(parcels, os.path.join(fd, "parcel"))[0]
        topo = arcpy.management.CreateTopology(fd, "parcel_topology", tol)[0]
        arcpy.management.AddFeatureClassToTopology(topo, fc, 1, 1)
        arcpy.management.AddRuleToTopology(topo, "Must Not Overlap (Area)", fc)
        arcpy.management.AddRuleToTopology(topo, "Must Not Have Gaps (Area)", fc)
        arcpy.management.ValidateTopology(topo)
        arcpy.management.ExportTopologyErrors(topo, gdb, "parcel_err")
        err_poly = os.path.join(gdb, "parcel_err_poly")
        err_line = os.path.join(gdb, "parcel_err_line")
        n_poly = int(arcpy.management.GetCount(err_poly)[0]) if arcpy.Exists(err_poly) else 0
        n_line = int(arcpy.management.GetCount(err_line)[0]) if arcpy.Exists(err_line) else 0
        # "Must Not Have Gaps" always flags the outer boundary once; that one is not an error
        messages.addMessage(f"Overlap errors (polygons): {n_poly}; gap errors (lines, incl. outer boundary): {n_line}")
        parameters[3].value = err_poly


class AreaMismatchReport(object):
    def __init__(self):
        self.label = "Area Mismatch Report"
        self.description = "Adds MAP_M2, DIFF_PCT and QA_FLAG fields comparing geometry area with the record area."
        self.canRunInBackground = True

    def getParameterInfo(self):
        return [_param("parcels", "Parcel feature class", "DEFeatureClass"),
                _param("record_field", "Record area field (m2)", "Field"),
                _param("tolerance", "Tolerance (%)", "GPDouble", default=5.0)]

    def updateParameters(self, parameters):
        parameters[1].parameterDependencies = [parameters[0].name]
        return

    def execute(self, parameters, messages):
        fc, rec_field, tol = parameters[0].valueAsText, parameters[1].valueAsText, parameters[2].value
        existing = {f.name.upper() for f in arcpy.ListFields(fc)}
        for name, ftype in (("MAP_M2", "DOUBLE"), ("DIFF_PCT", "DOUBLE"), ("QA_FLAG", "TEXT")):
            if name not in existing:
                arcpy.management.AddField(fc, name, ftype)
        flagged = 0
        with arcpy.da.UpdateCursor(fc, ["SHAPE@AREA", rec_field, "MAP_M2", "DIFF_PCT", "QA_FLAG"]) as cur:
            for area, rec, _, _, _ in cur:
                diff = (area - rec) / rec * 100 if rec else None
                flag = "NO RECORD AREA" if diff is None else ("CHECK" if abs(diff) > tol else "OK")
                flagged += flag != "OK"
                cur.updateRow([area, rec, round(area, 2), None if diff is None else round(diff, 2), flag])
        messages.addMessage(f"{flagged} parcels outside {tol}% (QA_FLAG = CHECK)")


class SplitParcelByArea(object):
    def __init__(self):
        self.label = "Split Parcel By Area"
        self.description = "Cuts one selected parcel into two parts across its longer side so part 1 has the given share of the area."
        self.canRunInBackground = False

    def getParameterInfo(self):
        return [_param("parcels", "Parcel layer (select exactly one parcel)", "GPFeatureLayer"),
                _param("share", "Part 1 share of area (0-1)", "GPDouble", default=0.5),
                _param("khasra_field", "Khasra number field", "Field")]

    def updateParameters(self, parameters):
        parameters[2].parameterDependencies = [parameters[0].name]
        return

    def updateMessages(self, parameters):
        s = parameters[1].value
        if s is not None and not 0 < s < 1:
            parameters[1].setErrorMessage("Share must be between 0 and 1.")
        return

    def execute(self, parameters, messages):
        lyr, share, kfield = parameters[0].valueAsText, parameters[1].value, parameters[2].valueAsText
        sel = arcpy.Describe(lyr).FIDSet
        if not sel or len(sel.split(";")) != 1:
            raise arcpy.ExecuteError("Select exactly one parcel to split.")
        with arcpy.da.SearchCursor(lyr, ["SHAPE@", kfield]) as cur:
            poly, khasra = next(cur)
        sr, ext = poly.spatialReference, poly.extent
        along_x = ext.width >= ext.height
        lo, hi = (ext.XMin, ext.XMax) if along_x else (ext.YMin, ext.YMax)
        target = poly.area * share
        part1 = part2 = None
        for _ in range(50):                              # bisection on the cut position
            mid = (lo + hi) / 2
            pts = ([arcpy.Point(mid, ext.YMin - 1), arcpy.Point(mid, ext.YMax + 1)] if along_x
                   else [arcpy.Point(ext.XMin - 1, mid), arcpy.Point(ext.XMax + 1, mid)])
            left, right = poly.cut(arcpy.Polyline(arcpy.Array(pts), sr))
            a = left.area if along_x else right.area     # left of a south-north line is west
            part1, part2 = (left, right) if along_x else (right, left)
            if abs(a - target) < 0.01:
                break
            lo, hi = (mid, hi) if a < target else (lo, mid)
        fields = [f.name for f in arcpy.ListFields(lyr) if f.type not in ("OID", "Geometry") and not f.name.upper().startswith("SHAPE")]
        with arcpy.da.SearchCursor(lyr, fields) as cur:
            attrs = list(next(cur))
        k_idx = fields.index(kfield)
        with arcpy.da.Editor(arcpy.Describe(lyr).path):
            with arcpy.da.UpdateCursor(lyr, ["SHAPE@", kfield]) as cur:
                for _ in cur:
                    cur.updateRow([part1, f"{khasra}/1"])
            with arcpy.da.InsertCursor(lyr, ["SHAPE@"] + fields) as ins:
                attrs[k_idx] = f"{khasra}/2"
                ins.insertRow([part2] + attrs)
        for name, g in ((f"{khasra}/1", part1), (f"{khasra}/2", part2)):
            t = round(g.area / MARLA)
            messages.addMessage(f"{name}: {t // 20} kanal {t % 20} marla ({g.area:.1f} m2)")


class ExportMurabbaMapBook(object):
    def __init__(self):
        self.label = "Export Murabba Map Book"
        self.description = "Exports every page of the current project's map series (index layer = murabba grid) to one PDF."
        self.canRunInBackground = False

    def getParameterInfo(self):
        return [_param("layout", "Layout name", "GPString"),
                _param("pdf", "Output PDF", "DEFile", "Output"),
                _param("dpi", "Resolution (dpi)", "GPLong", default=200)]

    def execute(self, parameters, messages):
        aprx = arcpy.mp.ArcGISProject("CURRENT")
        layouts = aprx.listLayouts(parameters[0].valueAsText)
        if not layouts:
            raise arcpy.ExecuteError("Layout not found in the current project.")
        ms = layouts[0].mapSeries
        if ms is None or not ms.enabled:
            raise arcpy.ExecuteError("Enable a spatial map series on the layout (index layer: murabba grid).")
        ms.exportToPDF(parameters[1].valueAsText, "ALL", resolution=parameters[2].value)
        messages.addMessage(f"Exported {ms.pageCount} pages to {parameters[1].valueAsText}")
