import sys, math; sys.path.insert(0,'seat_d6'); import recaro as R, numpy as np, trimesh
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
import chassis_params as C, revd_body as RB
TS=19.5; FACE_A=-235.0
secs={}
for pid in ["ST-C01","ST-C14","ST-C21","ST-C31","ST-C32","ST-C18","ST-C65","ST-C53","ST-C54"]:
    s=trimesh.load("out/stl/%s.stl"%pid).section(plane_origin=[0,0,0],plane_normal=[0,1,0])
    secs[pid]=s.discrete if s is not None else []
cases=[("Today: moulded seat ST-C53, torso 33°",None),
       ("RECARO at today's H-point, torso 33°",(564,279,33,0,False)),
       ("Option 1: torso 38°, 75 mm crush stroke kept,\nroll hoop + hump raised 76 mm, floor beam moved",(520,390,38,76,True)),
       ("Option 2: torso 40°, rigid mount, no seat crush stroke,\nfloor beam moved",(540,340,40,0,True))]
fig,axs=plt.subplots(2,2,figsize=(20,15))
for ax,(title,cs) in zip(axs.flat,cases):
    for pid,ls in secs.items():
        if cs and pid in ("ST-C53","ST-C54"): continue
        if cs and cs[4] and pid=="ST-C18": continue
        for e in ls: ax.plot(e[:,0],e[:,2],lw=1.0,color='0.35' if pid not in("ST-C53","ST-C54") else 'tab:red')
    hoop=1200.0; rise=0
    if cs:
        Hx,Hz,tv,rise,_=cs; phi=tv-TS; f=math.radians(phi)
        S=R.place(R.SIL,(Hx,Hz),phi); ax.fill(S[:,0],S[:,1],alpha=.35,color='tab:red',lw=0)
        M=R.place([(m[0],m[2]) for m in R.MOUNTS[::2]],(Hx,Hz),phi); ax.plot(M[:,0],M[:,1],'ks',ms=7)
        zt=Hz+910*math.cos(math.radians(tv))+35; hcz=zt-150
        b=(hcz-Hz-FACE_A*math.sin(f))/math.cos(f); hcx=Hx+FACE_A*math.cos(f)-b*math.sin(f)+160
        if rise: ax.plot([-65,-15,-15,-65,-65],[1150+rise,1150+rise,1200+rise,1200+rise,1150+rise],'b-')
    else:
        p=C.pilot_points(); hcx,hcz=p['head_c']; Hx,Hz=p['H']; tv=33
    ax.add_patch(plt.Circle((hcx,hcz),C.HELMET_R,fill=False,color='b',lw=2))
    xs=np.array([-100,1900]); z0=C.HOOP_TOP_Z+rise
    rl=lambda x: z0+(x-C.HOOP_X)/(C.X_CTB_F-C.HOOP_X)*(C.FRONT_HOOP_Z-z0)
    ax.plot(xs,[rl(x) for x in xs],'b--',lw=1.2)
    ax.plot(Hx,Hz,'k+',ms=14,mew=2)
    clr=rl(hcx)-(hcz+150)
    ax.text(1250,1290,"Helmet below roll line: %.0f mm (need 70)"%clr,fontsize=14,color='g' if clr>=69.5 else 'r')
    ax.set_title(title,fontsize=16); ax.set_xlim(-200,1300); ax.set_ylim(0,1350); ax.set_aspect('equal'); ax.grid(True,alpha=.4)
    ax.invert_xaxis(); ax.set_xlabel("STA x (mm), forward to the left",fontsize=12); ax.set_ylabel("WL z (mm)",fontsize=12); ax.tick_params(labelsize=11)
plt.suptitle("Strix HX-1 rev D: RECARO RS-G cockpit fit check (centreline section)",fontsize=20)
plt.tight_layout(); plt.savefig(sys.argv[1],dpi=80)
