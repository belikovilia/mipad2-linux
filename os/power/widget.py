#!/usr/bin/python3
import json,sys,time,math
from pathlib import Path

def latest():
    try:
        s=json.loads(Path("/run/latte-power.json").read_text())
        if abs(time.time()-s["t"])<35 and s.get("ma") is not None:
            return s
    except (ValueError,OSError,KeyError):
        pass
    return {}

def inconsistent(s):
    return s.get("online") == "1" and s.get("pct", 100) < 80 and (
        s.get("status") == "Full" or s.get("mv", 0) >= 4100 and s.get("pct", 100) < 20
    )

def mode(s):
    if not s: return "Нет данных","#ADBACA"
    if s.get("ready"): return "К замеру готов","#64E3BD"
    if s.get("finished"): return "Замер окончен","#FFBE72"
    if s["ma"]< -30:
        if s["mv"]<=3500: return "Низкое напряжение","#FF9586"
        return ("USB · разряд" if s["online"]=="1" else "Разряд"),"#FFBE72"
    if inconsistent(s): return "Проверить %","#FFBE72"
    if s["status"]=="Full": return "Заряжен","#64E3BD"
    if s["online"]=="1" and s["ma"]>30: return "Зарядка","#64E3BD"
    return "Питание USB" if s["online"]=="1" else "Ожидание","#93C8FF"

if __name__=="__main__" and len(sys.argv)==1:
    s=latest()
    title,color=mode(s)
    icon="ϟ " if title=="Зарядка" else ""
    if s.get("ready"): icon="✓ "
    if s.get("finished"): icon="⚠ "
    if title=="Низкое напряжение": icon="⚠ "
    if inconsistent(s): icon="⚠ "
    print(f'<txt>  <span foreground="{color}"><b>{icon}{s.get("pct","—")}%</b></span>  </txt><txtclick>{Path(__file__).resolve()} open</txtclick><tool>{title} · Аккумулятор</tool>')
    sys.exit()

def draw(_,c):
    import cairo
    s=latest()
    title,accent=mode(s)
    white="#F4F8FF"; muted="#A0B3C9"; card="#182639"; mint="#64E3BD"; orange="#FFBE72"
    def rgb(hex):
        return tuple(int(hex[i:i+2],16)/255 for i in (1,3,5))
    def col(hex,a=1): c.set_source_rgba(*rgb(hex),a)
    def box(x,y,w,h,r,color):
        c.new_path()
        for i,(u,v) in enumerate([(x+w-r,y+r),(x+w-r,y+h-r),(x+r,y+h-r),(x+r,y+r)]):
            c.arc(u,v,r,(i-1)*math.pi/2,i*math.pi/2)
        c.close_path(); col(color); c.fill()
    def text(x,y,t,size=24,color=white,bold=False,align=0):
        c.select_font_face("Ubuntu",0,int(bold)); c.set_font_size(size)
        col(color); c.move_to(x-c.text_extents(t)[4]*align,y); c.show_text(t)
    def line(x,y,X,Y,color,w=2):
        col(color); c.set_line_width(w); c.move_to(x,y); c.line_to(X,Y); c.stroke()
    def num(n,d=1): return f"{n:.{d}f}".replace(".",",")
    col("#0E1827"); c.paint()
    text(40,63,"Аккумулятор",37,white,True)
    if s: text(926,60,"Обновлено  "+time.strftime("%H:%M:%S",time.localtime(s["t"])),21,muted,False,1)
    box(950,12,82,78,24,"#233247")
    line(980,40,1002,62,white,4); line(980,62,1002,40,white,4)
    if not s:
        text(530,405,"Жду данные контроллера…",30,muted,False,.5); return
    online=s["online"]=="1"
    box(32,106,996,298,30,card)
    c.set_line_cap(1)
    for a,color in [(1,"#304159"),(s["pct"]/100,accent)]:
        if a:
            col(color); c.set_line_width(17); c.arc(192,255,110,-math.pi/2,math.pi*(2*a-.5)); c.stroke()
    text(192,261,str(s["pct"])+"%",63,white,True,.5)
    text(192,302,title,18 if len(title)>13 else 24,accent,False,.5)
    power=s["ma"]*s["mv"]/1e6
    text(365,158,"В аккумулятор" if power>0 else "От аккумулятора",23,muted)
    text(365,224,num(abs(power),2)+" Вт",54,accent,True)
    text(720,158,"Ток батареи",23,muted)
    text(720,219,f'{s["ma"]:+.0f} мА',38,white,True)
    line(365,254,984,254,"#304159")
    for x,label,value in [(365,"Батарея",num(s["mv"]/1000,2)+" В"),(574,"Температура",num(s["temp"])+" °C" if s.get("temp")!=None else "—"),(806,s["port"] if online and len(s["port"])<14 else "USB",num(s["vbus"])+" В" if online and s.get("vbus") else "—")]:
        text(x,307,label,21,muted); text(x,356,value,31,white,True)
    box(32,424,996,302,30,card)
    text(64,480,"Ток батареи",29,white,True)
    box(674,437,330,70,21,"#0E1827")
    for i,h in enumerate(("1","24")):
        x=678+i*161
        if period==h: box(x,441,161,62,18,"#33516A")
        text(x+80,481,"Час" if i==0 else "Сутки",25,white if period==h else muted,True,.5)
    points=s.get("plot"+period,[])
    samples=[p for p in points if p]
    used,gained,secs=s[period]
    if len(samples)>1:
        start=samples[0][0]; end=samples[-1][0]
        lo=min(p[1] for p in samples); hi=max(p[1] for p in samples)
        pad=max(60,(hi-lo)*.14); lo-=pad; hi+=pad
        for y,v in [(534,hi),(622,lo)]:
            line(166,y,980,y,"#304159"); text(148,y+7,f"{v/1000:.2f} А".replace(".",","),19,muted,False,1)
        last=None
        for p in points:
            if not p: last=None; continue
            x=166+814*(p[0]-start)/max(1,end-start); y=622-88*(p[1]-lo)/(hi-lo)
            color=mint if p[1]>=0 else orange
            if last: line(*last,x,y,color,4)
            last=x,y
        if last: col(color); c.arc(*last,6,0,2*math.pi); c.fill()
    else: text(520,583,"Собираю показания…",24,muted,False,.5)
    text(64,687,f"+{gained} мА·ч",27,mint,True)
    text(330,687,f"−{used} мА·ч",27,orange,True)
    text(988,686,f"Замер  {secs//3600} ч {secs%3600//60} мин" if secs>=60 else f"Замер  {secs} с",22,muted,False,1)
    first=("Замер ёмкости",title if online else "Неполный цикл")
    if online and s.get("stable"):
        first=("Замер ёмкости","Можно отключить" if s.get("ready") else f"Проверка {s['stable']}/120 с")
    elif s.get("finished"): first=("Замер завершён","Подключи USB")
    elif s.get("qualified"): first=("Замер ёмкости","Идёт замер")
    if "minutes" in s: first=("До резерва",f"≈ {s['minutes']//60} ч {s['minutes']%60} мин")
    if inconsistent(s):
        first=("Оценка заряда","Неточная")
    limit = s.get("ico_limit") or s.get("limit")
    usb_label = "Лимит ICO" if s.get("ico_limit") else "Лимит USB"
    if s.get("current_limited"): usb_label = "Упор в ток USB"
    if s.get("voltage_limited"): usb_label = "Просадка USB"
    for i,(label,value) in enumerate([first,("Полезная ёмкость",str(s["usable"])+" мА·ч" if s.get("usable") else "Сбор данных"),(usb_label if online else "С отключения",num(limit/1000,2)+" А" if online and limit else ("—" if online else str(s.get("used",0))+" мА·ч"))]):
        x=32+i*338; box(x,746,320,126,25,card)
        text(x+25,791,label,22,muted); text(x+25,842,value,29,white,True)

if __name__=="__main__":
    import gi
    gi.require_version("Gtk","3.0")
    from gi.repository import Gtk,Gdk,GLib
    period="1"
    w=Gtk.Window(title="Аккумулятор")
    w.set_decorated(False); w.set_resizable(False)
    w.set_position(Gtk.WindowPosition.CENTER)
    a=Gtk.DrawingArea(); a.set_size_request(1060,904)
    a.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
    def tap(_,e):
        global period
        if e.x>=935 and e.y<=101: w.destroy()
        elif e.x>650 and 420<e.y<520:
            period="1" if e.x<839 else "24"
            a.queue_draw()
    def tick():
        a.queue_draw(); return True
    a.connect("draw",draw); a.connect("button-press-event",tap)
    w.connect("key-press-event",lambda _,e:w.destroy() if e.keyval==Gdk.KEY_Escape else None)
    w.connect("destroy",Gtk.main_quit)
    w.add(a); w.show_all()
    GLib.timeout_add_seconds(5,tick)
    Gtk.main()

