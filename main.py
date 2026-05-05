import cv2,numpy as np,time,sys,json
from datetime import datetime
from pathlib import Path
try:
    import win32gui,win32con,win32api
    _W=True
except:_W=False
CFG=Path.home()/'.eye_auth'/'auth.json'
CFG.parent.mkdir(parents=True,exist_ok=True)
def load_pin():
    try:return json.loads(CFG.read_text()).get('pin','3016') if CFG.exists() else '3016'
    except:return '3016'
def save_pin(p):
    d={}
    try:
        if CFG.exists():d=json.loads(CFG.read_text())
    except:pass
    d['pin']=p;CFG.write_text(json.dumps(d));print('PIN saved:',p)
if '--setpin' in sys.argv:
    i=sys.argv.index('--setpin')
    save_pin(sys.argv[i+1] if i+1<len(sys.argv) else input('PIN: '))
    sys.exit()
if '--demo' in sys.argv:
    from blink_detector import BlinkDetector
    det=BlinkDetector();cap=cv2.VideoCapture(0)
    while True:
        ok,f=cap.read()
        if not ok:continue
        f=cv2.flip(f,1);blink,ear,face=det.process_frame(f)
        if blink:print(f'Blink #{det.blink_count}')
        cv2.putText(f,f'Blinks:{det.blink_count} EAR:{ear:.3f}',(10,30),cv2.FONT_HERSHEY_SIMPLEX,0.7,(0,255,100),2)
        cv2.imshow('Demo',f)
        if cv2.waitKey(1)&0xFF==27:break
    cap.release();cv2.destroyAllWindows();sys.exit()
PIN=load_pin()
sw=win32api.GetSystemMetrics(0) if _W else 1920
sh=win32api.GetSystemMetrics(1) if _W else 1080
WIN='BlinkAuth'
cv2.namedWindow(WIN,cv2.WINDOW_NORMAL);cv2.resizeWindow(WIN,sw,sh)
cv2.moveWindow(WIN,0,0);cv2.setWindowProperty(WIN,cv2.WND_PROP_FULLSCREEN,cv2.WINDOW_FULLSCREEN)
BG=(18,11,11);ACC=(200,240,74);TXT=(240,232,224);MUTED=(100,90,80)
OK=(80,220,74);BAD=(74,74,240);WARN=(74,170,240);PANEL=(38,30,25)
def put(c,t,pos,sc=0.7,col=TXT,th=1):
    f=cv2.FONT_HERSHEY_DUPLEX
    cv2.putText(c,t,pos,f,sc,(0,0,0),th+2,cv2.LINE_AA)
    cv2.putText(c,t,pos,f,sc,col,th,cv2.LINE_AA)
def mid(c,t,y,sc=0.9,col=TXT,th=1):
    w=c.shape[1];tw=cv2.getTextSize(t,cv2.FONT_HERSHEY_DUPLEX,sc,th)[0][0]
    put(c,t,((w-tw)//2,y),sc,col,th)
def top():
    if not _W:return
    try:
        h=win32gui.FindWindow(None,WIN)
        if h:win32gui.SetWindowPos(h,win32con.HWND_TOPMOST,0,0,0,0,win32con.SWP_NOMOVE|win32con.SWP_NOSIZE)
    except:pass
c=np.full((sh,sw,3),BG,dtype=np.uint8)
mid(c,'BlinkAuth',sh//2-30,sc=2.0,col=ACC)
mid(c,'Loading camera...',sh//2+40,sc=0.7,col=MUTED)
cv2.imshow(WIN,c);cv2.waitKey(1);top()
from blink_detector import BlinkDetector
det=BlinkDetector()
cap=cv2.VideoCapture(0)
cap.set(3,640);cap.set(4,480)
fails=0;locked_until=0.0;last_blink=0.0;pm=False;pi='';pm_msg='';pm_msg_ts=0.0
dots=[False,False];dots_ts=0.0;cam_frame=None;unlocked=False
while not unlocked:
    ok,raw=cap.read()
    if ok:
        raw=cv2.flip(raw,1);blink,ear,face=det.process_frame(raw)
        cam_frame=cv2.resize(raw,(240,180))
    else:blink,ear,face=False,0.0,False
    locked=time.time()<locked_until
    if blink and not locked and face:
        now=time.time()
        if now-last_blink<0.6 and last_blink!=0:unlocked=True
        last_blink=now
        if not dots[0]:dots[0]=True
        elif not dots[1]:dots[1]=True
        dots_ts=time.time()+0.7
    if time.time()>dots_ts and any(dots):dots=[False,False]
    c=np.full((sh,sw,3),BG,dtype=np.uint8)
    n=datetime.now()
    mid(c,n.strftime('%H:%M'),sh//5,sc=3.5,col=TXT,th=2)
    mid(c,n.strftime('%A, %d %B %Y'),sh//5+65,sc=0.75,col=MUTED)
    px,py,pw,ph=sw//2-270,sh//2-30,540,210
    ov=c.copy();cv2.rectangle(ov,(px,py),(px+pw,py+ph),PANEL,-1)
    cv2.addWeighted(ov,0.88,c,0.12,0,c);cv2.rectangle(c,(px,py),(px+pw,py+3),ACC,-1)
    if locked:
        mid(c,f'Locked {int(locked_until-time.time())}s',py+52,sc=0.85,col=BAD)
        mid(c,'Press P for PIN',py+85,sc=0.55,col=MUTED)
    elif not face:
        mid(c,'No face detected',py+52,sc=0.85,col=MUTED)
        mid(c,'Move closer',py+85,sc=0.55,col=MUTED)
    else:
        mid(c,'Blink TWICE to unlock',py+52,sc=0.85,col=ACC)
        mid(c,f'Fails:{fails}/5  P=PIN',py+85,sc=0.52,col=MUTED)
    bx,by,bw,bh=px+30,py+112,pw-60,14
    cv2.rectangle(c,(bx,by),(bx+bw,by+bh),(40,35,30),-1)
    fill=int(min(max(ear/0.35,0),1.0)*bw)
    if fill>0:cv2.rectangle(c,(bx,by),(bx+fill,by+bh),OK if ear>0.21 else WARN,-1)
    dcx=sw//2;dy=py+170
    cv2.circle(c,(dcx-18,dy),13,ACC if dots[0] else (45,40,38),-1)
    cv2.circle(c,(dcx+20,dy),13,ACC if dots[1] else (45,40,38),-1)
    cv2.circle(c,(px+pw-18,py+20),9,OK if face else BAD,-1)
    if cam_frame is not None:
        cx2,cy2=sw-260,sh-200
        c[cy2:cy2+180,cx2:cx2+240]=cam_frame
    if pm:
        bx2,by2=sw//2-200,sh*3//4-55
        ov2=c.copy();cv2.rectangle(ov2,(bx2,by2),(bx2+400,by2+115),PANEL,-1)
        cv2.addWeighted(ov2,0.95,c,0.05,0,c)
        cv2.rectangle(c,(bx2,by2),(bx2+400,by2+3),WARN,-1)
        put(c,'Enter PIN:',(bx2+18,by2+32),0.6,MUTED)
        mid(c,'* '*len(pi)+'- '*(8-len(pi)),by2+72,sc=0.85,col=TXT)
        if pm_msg and time.time()<pm_msg_ts:mid(c,pm_msg,by2+130,sc=0.55,col=BAD)
    cv2.imshow(WIN,c);top()
    key=cv2.waitKey(1)&0xFF
    if key in(ord('p'),ord('P')):pm=not pm;pi='';pm_msg=''
    elif pm:
        if ord('0')<=key<=ord('9'):
            if len(pi)<8:pi+=chr(key)
        elif key in(8,127):pi=pi[:-1]
        elif key in(13,10):
            if pi==PIN:unlocked=True
            else:
                pm_msg='Wrong PIN';pm_msg_ts=time.time()+2.5;pi=''
                fails+=1
                if fails>=5:locked_until=time.time()+60;fails=0;pm=False
        elif key==27:pm=False;pi=''
for _ in range(25):
    c=np.full((sh,sw,3),(15,35,15),dtype=np.uint8)
    cv2.rectangle(c,(0,0),(sw,sh),OK,22)
    mid(c,'ACCESS GRANTED',sh//2-30,sc=2.4,col=OK,th=2)
    mid(c,'Welcome back!',sh//2+50,sc=0.95,col=TXT)
    cv2.imshow(WIN,c);cv2.waitKey(30)
cv2.destroyAllWindows();cap.release();det.release()

