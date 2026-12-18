"""Optional two-page technical brief for the frozen Pilot 03 results. Requires ReportLab."""
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen.canvas import Canvas
from pathlib import Path

OUT = Path("output/pdf/occlusion-bench.pdf")
OUT.parent.mkdir(parents=True,exist_ok=True)
c = Canvas(str(OUT),pagesize=(612,792))
c.setAuthor("Occlusion Bench")
c.setTitle("Occlusion Bench | Can the vehicle finish a hidden crossing?")
navy, teal, grey, orange = "#143142","#006C62","#45606B","#A13921"
url = "https://github.com/JiasenZheng/occlusion-bench"
nhtsa = "https://www.nhtsa.gov/sites/nhtsa.gov/files/2024-04/final-rule-automatic-emergency-braking-systems-light-vehicles_web-version.pdf#page=186"


def box(x,y,w,h,color):
    c.setFillColor(HexColor(color))
    c.rect(x,792-y-h,w,h,stroke=0,fill=1)


def label(x,y,s,n=10,color=navy,bold=False,right=False):
    c.setFillColor(HexColor(color))
    c.setFont("Helvetica-Bold" if bold else "Helvetica",n)
    (c.drawRightString if right else c.drawString)(x,792-y,s)


def para(y,s,width=520,x=46,n=11):
    for line in simpleSplit(s,"Helvetica",n,width):
        label(x,y,line,n)
        y += n+4
    return y


def link(y,s,dest):
    label(46,y,s,9,teal,True)
    c.linkURL(dest,(46,790-y,560,802-y),relative=0)


def frame(page,topic):
    box(0,0,612,7,teal)
    label(46,40,"OCCLUSION BENCH    /    PILOT 03",10,teal,True)
    label(566,40,topic,9,grey,True,True)
    box(46,746,520,1,"#B5CBC8")
    label(46,764,"DEC 2026     /     SYNTHETIC 2D STUDY     /     AI-ASSISTED CODE AND ANALYSIS",8,grey,True)
    label(566,764,f"{page}   /   2",9,grey,True,True)


def heading(y,s):
    label(46,y,s,15,navy,True)


def table(y,rows,columns):
    for i,row in enumerate(rows):
        box(46,y,520,24,navy if not i else ["#EAF3F0","#F5F7F7"][i%2])
        for j,cell in enumerate(row):
            label(columns[j],y+16,cell,9.5,"#FFFFFF" if not i else navy,not i or j==0,j>0)
        y+=24


frame(1,"PAIRED CROSSING TESTS")
label(46,86,"Can the vehicle finish a hidden crossing?",25,navy,True)
para(116,"A vehicle that never moves can avoid contact and still fail its task. This benchmark pairs an empty path with a crossing pedestrian behind the same obstruction. It records both outcomes.")
box(46,161,520,86,"#E6F3EE")
for x,value,caption in [(60,"48","obstruction layouts"),(222,"13,392","pedestrian cases"),(403,"144","empty controls")]:
    label(x,201,value,25,teal,True)
    label(x,224,caption,10,navy,True)
heading(280,"Two changes explain different gains")
para(304,"Brake keeps a 1 m stopping reserve. Peek reduces the reserve near the obstruction to gain sight. Go keeps the original reserve and can commit to crossing before a hidden pedestrian could arrive. Dual combines the two changes. Both Go and Dual assume at most 2 m/s pedestrian speed.")
table(359,[("Policy","Empty finishes","Empty mean","Pedestrian mean","Smallest gap"),
           ("Brake","90 / 144","Incomplete","8.185 s","1.00 m"),
           ("Go","123 / 144","Incomplete","8.155 s","0.35 m"),
           ("Peek","144 / 144","6.050 s","8.164 s","0.15 m"),
           ("Dual","144 / 144","5.528 s","8.134 s","0.15 m")],[56,220,325,456,555])
para(498,"All four completed every pedestrian case on this grid with no detected contact. The smallest gap is sampled at 50 ms intervals. Timeouts at 15 s prevent a full-group mean.",n=10)
heading(548,"What changed when the vehicle could commit?")
para(572,"Peek alone resolved all 54 empty timeouts, at the cost of a smaller minimum gap. Against Peek, Dual finished all 144 empty trials sooner, saving 0.522 s on average. It finished 64 pedestrian cases sooner and tied in 13,328. Those 64 gains occurred at front offsets of 5 or 8 m.")
para(642,"These are paired comparisons on a constructed grid. Faster pedestrians expose a failure mode in the commitment rule. See page 2.",n=10)
link(699,"Data   /   Main grid metrics and paired effects",url+"/tree/main/results/passage/main-50ms")
link(720,"Code   /   JiasenZheng/occlusion-bench on GitHub",url)
c.showPage()
frame(2,"ASSUMPTIONS AND FAILURE ANALYSIS")
label(46,86,"When the speed assumption fails",26,navy,True)
para(118,"The stress test increased pedestrian speed to 2.5, 3.5 or 5 m/s. Dual could commit too soon. Guarded was added after reviewing those failures. It uses 5 m/s as the bound and keeps the same stopping reserve as Dual.")
box(46,174,520,67,"#FAEBE5")
label(60,202,"15 contacts fell between samples",16,orange,True)
label(60,223,"Dual recorded 574 contacts at sampled instants and 589 with the interval check.",10,navy)
heading(276,"Pedestrian cases with contact")
table(291,[("Test group","Cases per policy","Peek","Dual","Guarded"),
           ("Main grid","13,392","0","0","0"),
           ("Offset grid","2,464","0","0","0"),
           ("Speed stress","5,859","0","589","0"),
           ("Finite rectangle","5,292","0","197","0")],[56,311,380,457,555])
para(431,"The finite-rectangle follow-up changed the visibility calculation, layout values and pedestrian launch times. Both grids include a continuous check within each time step. These follow-ups were conducted by the project, with no independent field validation.")
heading(503,"The more conservative rule has a cost")
para(528,"Guarded completed all 144 main empty trials in 5.851 s on average. In the main pedestrian cases it matched Peek and never committed. The 25 ms and 10 ms runs repeated the main completion and contact findings. They test sensitivity on the same scenarios.")
heading(595,"Scope and public context")
para(617,"NHTSA describes an obstructed crossing in its 2024 light-vehicle braking test discussion. This benchmark uses different geometry and ideal observations. It supplies no compliance finding, crash probability, hardware validation or evidence of third-party adoption.",n=10)
link(680,"Context   /   NHTSA, Automatic Emergency Braking Systems for Light Vehicles, 2024, p. 186",nhtsa)
link(701,"Evidence   /   Trial records, checksums and offline replay",url+"/tree/main/results/passage")
link(722,"Reproduction   /   Run python3 verify_study.py in the repository",url+"/blob/main/verify_study.py")
c.save()
