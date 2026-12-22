#!/usr/bin/env python3
"""Podglądy PNG części z plików STEP (VTK, bez okna).

Użycie:
    python tools/preview.py <plik.step> <wynik.png> [opcje]

Opcje:
    --dir dx,dy,dz        kierunek, z którego patrzymy (domyślnie izometria 1,-1,0.8)
    --focus x,y,z         punkt w środku kadru (układ części, mm)
    --size mm             połowa wysokości kadru w mm (przybliżenie)
    --cut x|y|z:wartość   przekrój: odcina część po stronie dodatniej osi
    --up dx,dy,dz         kierunek „do góry” na obrazku (domyślnie z)
    --title tekst         podpis w rogu

Bez --focus i --size kadr obejmuje całą część.
"""
import argparse
import sys

import vtk
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.GCPnts import GCPnts_QuasiUniformDeflection
from OCP.gp import gp_Pnt
from OCP.IFSelect import IFSelect_RetDone
from OCP.STEPControl import STEPControl_Reader
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_REVERSED
from OCP.TopExp import TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS

KOLOR = (0.55, 0.75, 0.45)
KOLOR_PRZEKROJU = (0.85, 0.35, 0.30)


def read_step(path):
    r = STEPControl_Reader()
    if r.ReadFile(path) != IFSelect_RetDone:
        sys.exit(f'Nie mogę wczytać {path}')
    r.TransferRoots()
    return r.OneShape()


def section(shape, spec):
    """Odcina część po dodatniej stronie płaszczyzny x|y|z = wartość."""
    axis, value = spec.split(':')
    value, big = float(value), 1e4
    lo = [-big, -big, -big]
    lo['xyz'.index(axis)] = value
    box = BRepPrimAPI_MakeBox(gp_Pnt(*lo), 2 * big, 2 * big, 2 * big).Shape()
    return BRepAlgoAPI_Cut(shape, box).Shape(), 'xyz'.index(axis), value


def to_polydata(shape, tol):
    """Siatka trójkątów bryły jako vtkPolyData (z kolorem: przekrój osobno)."""
    BRepMesh_IncrementalMesh(shape, tol, False, 0.3, True)
    pts, cells = vtk.vtkPoints(), vtk.vtkCellArray()
    ex = TopExp_Explorer(shape, TopAbs_FACE)
    faces = []
    while ex.More():
        face = TopoDS.Face(ex.Current())
        loc = TopLoc_Location()
        tri = BRep_Tool.Triangulation_s(face, loc)
        if tri is not None:
            trsf = loc.Transformation()
            base = pts.GetNumberOfPoints()
            for i in range(1, tri.NbNodes() + 1):
                p = tri.Node(i).Transformed(trsf)
                pts.InsertNextPoint(p.X(), p.Y(), p.Z())
            rev = face.Orientation() == TopAbs_REVERSED
            for i in range(1, tri.NbTriangles() + 1):
                a, b, c = tri.Triangle(i).Get()
                if rev:
                    b, c = c, b
                cells.InsertNextCell(3, [base + a - 1, base + b - 1, base + c - 1])
            faces.append(face)
        ex.Next()
    pd = vtk.vtkPolyData()
    pd.SetPoints(pts)
    pd.SetPolys(cells)
    return pd


def edges_polydata(shape, tol):
    """Krawędzie B-rep jako linie."""
    pts, lines = vtk.vtkPoints(), vtk.vtkCellArray()
    ex = TopExp_Explorer(shape, TopAbs_EDGE)
    while ex.More():
        edge = TopoDS.Edge(ex.Current())
        if not BRep_Tool.Degenerated_s(edge):
            c = BRepAdaptor_Curve(edge)
            d = GCPnts_QuasiUniformDeflection(c, tol)
            if d.IsDone() and d.NbPoints() > 1:
                ids = []
                for i in range(1, d.NbPoints() + 1):
                    p = d.Value(i)
                    ids.append(pts.InsertNextPoint(p.X(), p.Y(), p.Z()))
                lines.InsertNextCell(len(ids), ids)
        ex.Next()
    pd = vtk.vtkPolyData()
    pd.SetPoints(pts)
    pd.SetLines(lines)
    return pd


def render(shape, out, direction=(1, -1, 0.8), focus=None, size=None, cut=None, up=(0, 0, 1),
           title=None, width=1000, height=800):
    """Zapisuje PNG z widokiem bryły."""
    cut_axis = cut_value = None
    if cut:
        shape, cut_axis, cut_value = section(shape, cut)
    tol = 0.01 if size and size < 10 else 0.05
    mesh = to_polydata(shape, tol)
    normals = vtk.vtkPolyDataNormals()
    normals.SetInputData(mesh)
    normals.SetFeatureAngle(30)
    normals.Update()

    ren = vtk.vtkRenderer()
    ren.SetBackground(1, 1, 1)
    mapper = vtk.vtkPolyDataMapper()
    mapper.SetInputConnection(normals.GetOutputPort())
    actor = vtk.vtkActor()
    actor.SetMapper(mapper)
    actor.GetProperty().SetColor(*KOLOR)
    actor.GetProperty().SetSpecular(0.2)
    ren.AddActor(actor)

    if cut_axis is not None:  # ściany przekroju na czerwono
        plane = vtk.vtkPlane()
        o = [0, 0, 0]
        o[cut_axis] = cut_value - 1e-3
        n = [0, 0, 0]
        n[cut_axis] = 1
        plane.SetOrigin(*o)
        plane.SetNormal(*n)
        clip = vtk.vtkClipPolyData()
        clip.SetInputData(mesh)
        clip.SetClipFunction(plane)
        clip.Update()
        cm = vtk.vtkPolyDataMapper()
        cm.SetInputConnection(clip.GetOutputPort())
        ca = vtk.vtkActor()
        ca.SetMapper(cm)
        ca.GetProperty().SetColor(*KOLOR_PRZEKROJU)
        ren.AddActor(ca)

    em = vtk.vtkPolyDataMapper()
    em.SetInputData(edges_polydata(shape, tol / 2))
    em.SetResolveCoincidentTopologyToPolygonOffset()
    ea = vtk.vtkActor()
    ea.SetMapper(em)
    ea.GetProperty().SetColor(0.1, 0.1, 0.1)
    ea.GetProperty().SetLineWidth(1.2)
    ren.AddActor(ea)

    if title:
        txt = vtk.vtkTextActor()
        txt.SetInput(title)
        txt.GetTextProperty().SetFontSize(22)
        txt.GetTextProperty().SetColor(0, 0, 0)
        txt.SetDisplayPosition(12, 12)
        ren.AddViewProp(txt)

    win = vtk.vtkRenderWindow()
    win.SetOffScreenRendering(1)
    win.AddRenderer(ren)
    win.SetSize(width, height)
    cam = ren.GetActiveCamera()
    cam.SetParallelProjection(True)
    b = mesh.GetBounds()
    f = focus or ((b[0] + b[1]) / 2, (b[2] + b[3]) / 2, (b[4] + b[5]) / 2)
    cam.SetFocalPoint(*f)
    cam.SetPosition(*(f[i] + 1000 * direction[i] for i in range(3)))
    cam.SetViewUp(*up)
    ren.ResetCamera()
    cam.SetFocalPoint(*f)
    cam.SetPosition(*(f[i] + 1000 * direction[i] for i in range(3)))
    if size:
        cam.SetParallelScale(size)
    ren.ResetCameraClippingRange()
    win.Render()
    grab = vtk.vtkWindowToImageFilter()
    grab.SetInput(win)
    grab.Update()
    png = vtk.vtkPNGWriter()
    png.SetFileName(out)
    png.SetInputConnection(grab.GetOutputPort())
    png.Write()


def vec(s):
    return tuple(float(v) for v in s.split(','))


def main():
    p = argparse.ArgumentParser()
    p.add_argument('step')
    p.add_argument('png')
    p.add_argument("--dir", type=vec)
    p.add_argument('--focus', type=vec)
    p.add_argument('--size', type=float)
    p.add_argument('--cut')
    p.add_argument('--up', type=vec, default=(0, 0, 1))
    p.add_argument('--title')
    a = p.parse_args()
    if a.dir is None:  # przy przekroju patrzymy od strony odciętej, na ścianę przekroju
        a.dir = (1, -1, 0.8) if not a.cut else tuple(float(c == a.cut[0]) for c in "xyz")
        if a.cut and a.cut[0] == "z" and a.up == (0, 0, 1):
            a.up = (0, 1, 0)
    render(read_step(a.step), a.png, a.dir, a.focus, a.size, a.cut, a.up, a.title)


if __name__ == '__main__':
    main()
