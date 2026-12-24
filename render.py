"""Ssenariy JSON (+ ixtiyoriy WAV) -> 1080x1920 vertikal video.
python3 render.py ssenariy.json chiqish.mp4 [--wav ovoz.wav] [--still vaqt,vaqt]"""
import argparse, json, math, os, subprocess, sys, tempfile, wave
from multiprocessing import Pool
import cairocffi as cairo
import numpy as np

W, H, FPS = 1080, 1920, 30
FONT = "BilimBaloo"
INK, WHITE = (.10, .12, .25), (1, 1, 1)
YEL, RED, BLUE, GRN, ORG = (1, .80, .20), (.93, .27, .30), (.22, .56, .95), (.24, .74, .52), (.98, .55, .24)
BG = [(.99, .85, .42), (.62, .85, .98), (.74, .92, .72), (1, .76, .70), (.86, .80, .99)]
NIGHT = (.14, .16, .36)

# ---------- yordamchilar ----------
clamp = lambda x, a=0., b=1.: max(a, min(b, x))
def ease(x): x = clamp(x); return 1 - (1 - x) ** 3
def pop(x):
    x = clamp(x)
    return 0 if x <= 0 else 1 + 2.2 * (x - 1) ** 3 + 1.2 * (x - 1) ** 2
def mix(a, b, k): return tuple(p + (q - p) * k for p, q in zip(a, b))

class At:
    """Siljitish / kattalashtirish / burish"""
    def __init__(s, c, x, y, k=1., r=0.): s.c, s.a = c, (x, y, k, r)
    def __enter__(s):
        x, y, k, r = s.a
        s.c.save(); s.c.translate(x, y); s.c.rotate(r); s.c.scale(max(k, .001), max(k, .001))
    def __exit__(s, *_): s.c.restore()

def paint(c, fill=None, line=INK, w=10):
    if fill:
        c.set_source_rgba(*fill)if len(fill) == 4 else c.set_source_rgb(*fill)
        c.fill_preserve() if line else c.fill()
    if line:
        c.set_source_rgb(*line); c.set_line_width(w); c.stroke()

def rr(c, x, y, w, h, r):
    c.new_sub_path()
    for cx, cy, a in ((x+w-r, y+r, -90), (x+w-r, y+h-r, 0), (x+r, y+h-r, 90), (x+r, y+r, 180)):
        c.arc(cx, cy, r, math.radians(a), math.radians(a+90))
    c.close_path()
def circ(c, x, y, r): c.new_sub_path(); c.arc(x, y, r, 0, 2*math.pi)
def poly(c, pts, close=True):
    c.move_to(*pts[0])
    for p in pts[1:]: c.line_to(*p)
    if close: c.close_path()

def text(c, s, x, y, size, color=INK, maxw=None):
    c.select_font_face(FONT); c.set_font_size(size)
    w = c.text_extents(s)[4]
    if maxw and w > maxw:
        size *= maxw / w; c.set_font_size(size); w = maxw
    c.set_source_rgb(*color); c.move_to(x - w/2, y); c.show_text(s)

# ---------- rasmlar: har biri (0,0) markazda, taxminan 300x300 ----------
def bulb(c, t, on=1.):
    if on > 0:
        for i in range(12):
            a = i*math.pi/6 + t*.25; r0 = 178; r1 = 222 + 14*math.sin(t*5+i*2)
            c.move_to(r0*math.cos(a), -40+r0*math.sin(a)); c.line_to(r1*math.cos(a), -40+r1*math.sin(a))
            c.set_source_rgba(1, .62, .10, on); c.set_line_width(16); c.stroke()
    c.new_path(); c.arc(0, -40, 130, math.radians(125), math.radians(55)); c.line_to(52, 110); c.line_to(-52, 110); c.close_path()
    paint(c, mix((.60, .64, .80), (1, .93, .45), on))
    c.move_to(-26, 100); c.line_to(-40, 0); c.line_to(-14, 26); c.line_to(0, -8); c.line_to(14, 26); c.line_to(40, 0); c.line_to(26, 100)
    paint(c, None, mix(INK, (.95, .45, .10), on), 9)
    rr(c, -56, 108, 112, 66, 14); paint(c, (.78, .81, .88))
    c.move_to(-54, 141); c.line_to(54, 131); paint(c, None, INK, 8)
    c.arc(0, 176, 24, 0, math.pi); c.close_path(); paint(c, INK, None)

def tv(c, t, on=1.):
    c.move_to(-60, 100); c.line_to(-90, 150); c.move_to(60, 100); c.line_to(90, 150); paint(c, None, INK, 16)
    rr(c, -165, -110, 330, 215, 24); paint(c, (.30, .33, .48))
    rr(c, -142, -88, 284, 170, 12); paint(c, mix((.17, .18, .28), (.45, .82, .98), on), INK, 7)
    if on > .5:
        c.save(); rr(c, -138, -84, 276, 162, 10); c.clip()
        circ(c, 85, -40, 26); paint(c, YEL, None)
        x = -60 + 22*math.sin(t*1.6)
        for dx, r in ((-34, 26), (0, 36), (36, 26)): circ(c, x+dx, -20, r); paint(c, WHITE, None)
        c.rectangle(-142, 40, 284, 60); paint(c, GRN, None); c.restore()

def phone(c, t, on=1.):
    with At(c, 0, 0, 1, .05*math.sin(t*9)*on):
        rr(c, -82, -150, 164, 300, 30); paint(c, (.30, .33, .48))
        rr(c, -64, -122, 128, 228, 12); paint(c, mix((.17, .18, .28), (.99, .66, .42), on), INK, 6)
        circ(c, 0, 128, 9); paint(c, WHITE, None)
        if on > .5:
            for i in range(6):
                rr(c, -46 + (i % 3)*34, -96 + (i//3)*44, 25, 25, 7); paint(c, (WHITE, YEL, BLUE, GRN, RED, WHITE)[i], None)
            rr(c, -46, 20 , 92, 48, 14); paint(c, WHITE, None)

def fridge(c, t, on=1.):
    rr(c, -105, -165, 210, 320, 24); paint(c, mix((.62, .66, .78), (.90, .96, 1), on))
    c.move_to(-105, -50); c.line_to(105, -50); paint(c, None, INK, 9)
    for y0, y1 in ((-120, -80), (-15, 60)): c.move_to(-72, y0); c.line_to(-72, y1); paint(c, None, INK, 13)
    if on > .3:  # qor parchasi
        with At(c, 25, 55, .9*on, t*.6):
            for i in range(3):
                a = i*math.pi/3; x, y = 48*math.cos(a), 48*math.sin(a); c.move_to(-x, -y); c.line_to(x, y)
            paint(c, None, BLUE, 11)

def socket(c, t, on=1.):
    rr(c, -165, -165, 330, 330, 46); paint(c, WHITE)
    circ(c, 0, 0, 118); paint(c, (.88, .90, .95))
    for x in (-46, 46): circ(c, x, 0, 19); paint(c, INK, None)
    for y in (-108, 108): rr(c, -16, y-12, 32, 24, 6); paint(c, (.72, .75, .84), INK, 6)

def ball(c, t, on=1.):
    with At(c, 0, 0, 1, math.sin(t*2)*.5):
        circ(c, 0, 0, 120); paint(c, RED)
        c.save(); circ(c, 0, 0, 115); c.clip(); c.rectangle(-130, -32, 260, 64); paint(c, WHITE, INK, 8); c.restore()
        c.new_path(); poly(c, [(26*(1 if i % 2 == 0 else .45)*math.sin(i*math.pi/5), -26*(1 if i % 2 == 0 else .45)*math.cos(i*math.pi/5)) for i in range(10)]); paint(c, BLUE, None)

def teddy(c, t, on=1.):
    F, L = (.80, .55, .33), (.96, .82, .62)
    for x in (-62, 62): c.save(); c.translate(x, 128); c.scale(1, .75); circ(c, 0, 0, 42); c.restore(); paint(c, F)
    c.save(); c.translate(0, 70); c.scale(.95, 1); circ(c, 0, 0, 82); c.restore(); paint(c, F)
    circ(c, 0, 78, 46); paint(c, L, None)
    wv = .25*math.sin(t*5)
    for s in (-1, 1):
        with At(c, s*72, 38, 1, s*(-.9 + (wv if s > 0 else 0))): rr(c, -24, 0, 48, 88, 24); paint(c, F)
    for x in (-68, 68): circ(c, x, -122, 34); paint(c, F); circ(c, x, -122, 14); paint(c, L, None)
    circ(c, 0, -62, 88); paint(c, F)
    c.save(); c.translate(0, -34); c.scale(1.2, 1); circ(c, 0, 0, 34); c.restore(); paint(c, L, None)
    for x in (-34, 34): circ(c, x, -76, 10); paint(c, INK, None)
    circ(c, 0, -48, 12); paint(c, INK, None); c.arc(0, -36, 18, .3, math.pi-.3); paint(c, None, INK, 7)

def kite(c, t, on=1.):
    with At(c, 0, -30, 1, .12*math.sin(t*2.2)+.2):
        c.move_to(0, 120)
        for i in range(1, 25): c.line_to(16*math.sin(i*.55+t*4)*min(1, i/6), 120+i*5)
        paint(c, None, INK, 7)
        P = [(0, -130), (92, -20), (0, 120), (-92, -20)]
        for i, col in enumerate((ORG, YEL, GRN, BLUE)): poly(c, [(0, -20), P[i], P[(i+1) % 4]]); paint(c, col, None)
        poly(c, P); paint(c, None); c.move_to(0, -130); c.line_to(0, 120); c.move_to(-92, -20); c.line_to(92, -20); paint(c, None, INK, 6)

def bolt(c, t, on=1.):
    poly(c, [(30, -150), (-80, 25), (-8, 25), (-34, 150), (84, -38), (10, -38)]); paint(c, YEL)

def _cloud(c, y=0, col=WHITE):
    c.new_path()
    for x, dy, r in ((-85, 10, 58), (-20, -35, 82), (70, 0, 66)): circ(c, x, y+dy, r)
    c.rectangle(-85, y+10, 160, 58); paint(c, None, INK, 20)
    for x, dy, r in ((-85, 10, 58), (-20, -35, 82), (70, 0, 66)): circ(c, x, y+dy, r); paint(c, col, None)
    c.rectangle(-85, y+5, 160, 63); paint(c, col, None)
def cloud(c, t, on=1.): _cloud(c, 10*math.sin(t*2))
def _drop(c, x, y, k=1.):
    with At(c, x, y, k):
        c.move_to(0, -40); c.curve_to(10, -10, 30, 5, 30, 24); c.curve_to(30, 62, -30, 62, -30, 24); c.curve_to(-30, 5, -10, -10, 0, -40); c.close_path(); paint(c, BLUE)
def drop(c, t, on=1.): _drop(c, 0, -30, 2.7+.1*math.sin(t*4))
def rain(c, t, on=1.):
    for i in range(5):
        u = (t*.9+i*.37) % 1; _drop(c, -90+i*45, 55+u*95, .55*min(1, (1-u)*5))
    _cloud(c, -50, (.78, .84, .94))
def storm(c, t, on=1.):
    f = 1 if math.sin(t*5) > -.3 else .82
    with At(c, 0, 80, .72*f): bolt(c, t)
    _cloud(c, -60, (.55, .60, .76))
def snow(c, t, on=1.):
    with At(c, 0, 0, 1, t*.4):
        for i in range(6):
            with At(c, 0, 0, 1, i*math.pi/3):
                c.move_to(0, 0); c.line_to(0, -140); c.move_to(-34, -118); c.line_to(0, -84); c.line_to(34, -118); paint(c, None, INK, 32)
        for i in range(6):
            with At(c, 0, 0, 1, i*math.pi/3):
                c.move_to(0, 0); c.line_to(0, -140); c.move_to(-34, -118); c.line_to(0, -84); c.line_to(34, -118); paint(c, None, WHITE, 15)
def sun(c, t, on=1.):
    for i in range(10):
        with At(c, 0, 0, 1, i*math.pi/5+t*.3): poly(c, [(-22, -108), (22, -108), (0, -160)]); paint(c, ORG)
    circ(c, 0, 0, 96); paint(c, YEL)
def moon(c, t, on=1.):
    circ(c, 0, 0, 130); paint(c, (.93, .93, .86))
    for x, y, r in ((-45, -40, 28), (50, 10, 36), (-20, 65, 20), (30, -75, 15)): circ(c, x, y, r); paint(c, (.78, .79, .78), None)
def earth(c, t, on=1.):
    circ(c, 0, 0, 135); paint(c, BLUE)
    c.save(); circ(c, 0, 0, 130); c.clip()
    for k in (-1, 0, 1):
        x = (t*40) % 330 + k*330
        for dx, y, a, b in ((-60, -50, 70, 48), (-20, 45, 42, 62), (90, 0, 55, 40)):
            c.save(); c.translate(x+dx-100, y); c.scale(a, b); circ(c, 0, 0, 1); c.restore(); paint(c, GRN, None)
    c.restore(); circ(c, 0, 0, 135); paint(c, None)
def magnet(c, t, on=1.):
    with At(c, 0, 0, 1, .08*math.sin(t*4)):
        for w, col in ((86, INK), (64, RED)):
            c.set_line_cap(0); c.new_path(); c.arc(0, 30, 82, 0, math.pi); c.line_to(-82, -110); c.move_to(82, 30); c.line_to(82, -110); paint(c, None, col, w)
        for x in (-82, 82): c.rectangle(x-37, -120, 74, 58); paint(c, WHITE)
        c.set_line_cap(1)
        for i in range(3):
            a = .5+.5*math.sin(t*6-i); c.new_path(); c.arc(0, -95, 30+i*22 if i < 1 else 30, math.pi*1.15, math.pi*1.85); c.set_source_rgba(*ORG, a); c.set_line_width(9); c.stroke()
def battery(c, t, on=1.):
    rr(c, -34, -160, 68, 40, 10); paint(c, (.78, .81, .88)); rr(c, -80, -126, 160, 280, 24); paint(c, GRN)
    rr(c, -80, -126, 160, 84, 24); paint(c, ORG); text(c, "+", 0, -48, 110, WHITE); text(c, "-", 0, 130, 110, WHITE)
def tree(c, t, on=1.):
    rr(c, -24, 30, 48, 125, 10); paint(c, (.62, .42, .27)); q = 5*math.sin(t*2)
    for w in (1, 0):
        for x, y, r in ((-65, 0, 66), (65, 0, 66), (0, -72, 82)): circ(c, x+q, y, r); paint(c, None if w else GRN, INK if w else None, 20)
def fire(c, t, on=1.):
    for k, col in ((1, ORG), (.55, YEL)):
        z = 12*math.sin(t*9+k*4)
        with At(c, 0, 135*(1-k), k):
            c.move_to(z, -150); c.curve_to(20, -70, 105, -40, 100, 50); c.curve_to(95, 170, -95, 170, -100, 50); c.curve_to(-100, 0, -65, -30, -55, -70); c.curve_to(-30, -50, -20, -80, z, -150); c.close_path(); paint(c, col)
def speaker(c, t, on=1.):
    poly(c, [(-130, -45), (-70, -45), (0, -110), (0, 110), (-70, 45), (-130, 45)]); paint(c, ORG)
    for i in range(3):
        a = clamp(.5+.6*math.sin(t*6-i*1.1), .15); c.new_path(); c.arc(10, 0, 50+i*42, -.8, .8); c.set_source_rgba(*INK, a); c.set_line_width(15); c.stroke()
def house(c, t, on=1.):
    c.rectangle(-105, -30, 210, 175); paint(c, (1, .93, .78)); poly(c, [(-145, -25), (0, -150), (145, -25)]); paint(c, RED)
    c.rectangle(-75, 45, 62, 100); paint(c, (.62, .42, .27)); c.rectangle(18, 20, 62, 58); paint(c, mix((.55, .62, .78), YEL, on))
def rainbow(c, t, on=1.):
    c.set_line_cap(0)
    for i, col in enumerate((RED, ORG, YEL, GRN, (.30, .75, .95), BLUE, (.55, .35, .85))): c.new_path(); c.arc(0, 90, 172-i*17, math.pi, 2*math.pi); paint(c, None, col, 18.5)
    c.set_line_cap(1)
    for x in (-125, 125):
        with At(c, x, 100, .42): _cloud(c)

ICONS = {f.__name__: f for f in (bulb, tv, phone, fridge, socket, ball, teddy, kite, bolt, cloud, drop, rain, storm, snow, sun, moon, earth, magnet, battery, tree, fire, speaker, house, rainbow)}

def teacher(c, t, talk, mood="ok", point=0.):
    """Boshlovchi ustoz: ayol ovozi uchun"""
    SK, HR, DR = (.98, .80, .65), (.24, .15, .16), (.90, .33, .42)
    nod = .035*math.sin(t*2.1)
    with At(c, 0, 20, 1, nod): rr(c, -112, -170, 224, 200, 96); paint(c, HR)       # orqa soch
    a = .32+.06*math.sin(t*2.6)
    for s, r in ((-1, a), (1, -a-1.95*point+.12*math.sin(t*5)*point)):
        with At(c, s*76, 48, 1, r):
            rr(c, -17, 44, 34, 58, 17); paint(c, SK); rr(c, -23, -8, 46, 74, 22); paint(c, DR)
    c.move_to(-52, 26); c.curve_to(-98, 30, -96, 60, -112, 160); c.line_to(112, 160); c.curve_to(96, 60, 98, 30, 52, 26); c.close_path(); paint(c, DR)
    rr(c, -22, 2, 44, 44, 16); paint(c, SK)
    for s in (-1, 1): poly(c, [(0, 52), (s*20, 24), (s*58, 34), (s*36, 72)]); paint(c, WHITE, INK, 7)
    with At(c, 0, 20, 1, nod):
        circ(c, 0, -190, 44); paint(c, HR)
        for s in (-1, 1): circ(c, s*92, -66, 18); paint(c, SK); circ(c, s*96, -42, 9); paint(c, YEL, INK, 5)
        rr(c, -92, -150, 184, 160, 78); paint(c, SK)
        c.move_to(-94, -72); c.curve_to(-100, -190, 100, -190, 94, -72); c.curve_to(72, -112, 40, -122, 20, -126); c.curve_to(-10, -96, -60, -92, -94, -72); c.close_path(); paint(c, HR)
        bl = .1 if (t % 3.3) < .13 else 1
        for x in (-38, 38):
            c.save(); c.translate(x, -62); c.scale(1, bl); circ(c, 0, 0, 11); c.restore(); paint(c, INK, None)
            if bl == 1: circ(c, x+4, -66, 4); paint(c, WHITE, None)
            circ(c, x, -62, 27); paint(c, None, INK, 7); circ(c, x*1.5, -28, 12); paint(c, (1, .55, .50, .55), None)
        c.move_to(-11, -64); c.line_to(11, -64); paint(c, None, INK, 7)
        if mood == "stop":
            for s in (-1, 1): c.move_to(s*58, -104); c.line_to(s*24, -95)
            paint(c, None, INK, 8)
        if talk > .08: c.save(); c.translate(0, -18); c.scale(1.15, .25+talk*.75); circ(c, 0, 0, 15); c.restore(); paint(c, (.80, .16, .22), INK, 6)
        else: c.new_path(); c.arc(0, -30, 19, .35, math.pi-.35); paint(c, None, INK, 7)

def robot(c, t, talk, mood="ok", point=0.):
    """Boshlovchi robotcha"""
    B = (.20, .72, .74)
    for x in (-34, 34): rr(c, x-17, 112, 34, 44, 12); paint(c, (.30, .33, .48))
    a = .35 + .12*math.sin(t*3)
    with At(c, -84, 40, 1, a): rr(c, -18, 0, 36, 78, 18); paint(c, B)
    with At(c, 84, 40, 1, -a - 2.0*point + .15*math.sin(t*6)*point): rr(c, -18, 0, 36, 86, 18); paint(c, B)
    rr(c, -84, 18, 168, 104, 34); paint(c, B)
    with At(c, 0, 72, .22): bolt(c, t)
    with At(c, 0, 20, 1, .04*math.sin(t*2.3)):
        c.move_to(0, -150); c.line_to(0, -186); paint(c, None, INK, 10)
        circ(c, 0, -198, 18); paint(c, mix(RED, YEL, .5+.5*math.sin(t*5)))
        rr(c, -118, -150, 236, 160, 54); paint(c, B)
        rr(c, -92, -124, 184, 108, 38); paint(c, (.93, .98, 1), INK, 8)
        bl = .1 if (t % 3.1) < .13 else 1
        for x in (-40, 40): c.save(); c.translate(x, -82); c.scale(1, bl); circ(c, 0, 0, 14); c.restore(); paint(c, INK, None)
        if mood == "stop":
            for s in (-1, 1): c.move_to(s*58, -112); c.line_to(s*26, -102)
            paint(c, None, INK, 8)
        if talk > .08: c.save(); c.translate(0, -44); c.scale(1, .25+talk*.8); circ(c, 0, 0, 17); c.restore(); paint(c, RED, INK, 6)
        else: c.arc(0, -56, 20, .35, math.pi-.35); paint(c, None, INK, 8)

# ---------- sahna shablonlari ----------
def cue(s, word, T, default=.3):
    i = s["narration"].lower().find(str(word or "\0").lower())
    return T * (i / len(s["narration"]) if i >= 0 else default)

def label(c, s, t, t0=.35, color=WHITE):
    k = pop((t-t0)/.5)
    if k > 0:
        with At(c, 540, 330, k): text(c, s.get("label", ""), 0, 0, 104, color, 920)

def hero(c, s, t, T, talk):
    tc = cue(s, s.get("cue"), T, .5); on = ease((t-tc)/.35)
    with At(c, 540, 800, pop((t-.1)/.6)*(1.55 + .12*math.sin(math.pi*clamp((t-tc)/.4)))):
        if s["icons"][0] != "bulb" and on: circ(c, 0, 0, 190); paint(c, (1, 1, 1, .5*on), None)
        c.move_to(0, -170); c.line_to(0, -170); ICONS[s["icons"][0]](c, t, on)
    for i, (x, y) in enumerate(((205, 640), (885, 600), (930, 960))):
        with At(c, x, y + 16*math.sin(t*2+i*2), pop((t-.8-i*.25)/.5)*(1-on), .16*math.sin(t*1.7+i)): text(c, "?", 0, 55, 175, mix(YEL, RED, on))
    label(c, s, t, .4, mix(WHITE, INK, on))
    return on

def compare_flow(c, s, t, T, talk):
    tc = cue(s, s.get("cue"), T, .4)
    k = ease((t-tc)/.6)
    # avval chaqmoq belgisi, keyin suv quvuri va sim solishtiriladi
    if k < 1:
        with At(c, 540, 830, pop((t-.3)/.5)*2.3*(1-k), .06*math.sin(t*4)): bolt(c, t)
    for row, (y, name) in enumerate(((640, s["labels"][0]), (1020, s["labels"][1]))):
        q = ease((t-tc-.15-row*1.3)/.7)
        if q <= 0: continue
        with At(c, (1-q)*(-1100 if row == 0 else 1100), y):
            if row == 0:
                rr(c, 60, -70, 960, 140, 40); paint(c, (.80, .93, 1), INK, 12)
                c.save(); rr(c, 68, -62, 944, 124, 34); c.clip()
                c.move_to(0, 80)
                for x in range(0, 1081, 20): c.line_to(x, -28+9*math.sin(x*.02-t*7))
                c.line_to(1080, 80); c.close_path(); paint(c, BLUE, None)
                for i in range(9):
                    circ(c, (i*131+t*300) % 1100, 14+22*math.sin(i*2.1), 9+i % 3*3); paint(c, (1, 1, 1, .75), None)
                c.restore()
                for x in (60, 960): rr(c, x-10, -92, 70, 184, 16); paint(c, (.62, .67, .80))
            else:
                rr(c, 60, -58, 960, 116, 58); paint(c, ORG, INK, 12)
                rr(c, 92, -30, 896, 60, 30); paint(c, (.99, .87, .62), INK, 7)
                c.save(); rr(c, 96, -28, 888, 56, 28); c.clip()
                for i in range(10):
                    x = (i*112+t*300) % 1120 - 20; circ(c, x, 0, 23); paint(c, YEL, INK, 6)
                    c.move_to(x-9, 0); c.line_to(x+9, 0); paint(c, None, INK, 6)
                c.restore()
            text(c, name, 540, -105, 88, INK)
            poly(c, [(720, -150), (790, -150), (790, -170), (835, -135), (790, -100), (790, -120), (720, -120)]); paint(c, WHITE, INK, 7)
    label(c, s, t, .5, INK)

def power(c, s, t, T, talk):
    ic = s["icons"][:3]; cues = s.get("cues") or []
    P = [(280, 600), (810, 600), (545, 978)] if len(ic) == 3 else [(300, 800), (790, 800)][:len(ic)]
    hub = (545, 725)
    for i, (n, (x, y)) in enumerate(zip(ic, P)):
        tc = cue(s, cues[i] if i < len(cues) else None, T, .3+.2*i); on = ease((t-tc)/.35); q = ease((t-.2-i*.15)/.5)
        X, Y = hub[0]+(x-hub[0])*q, hub[1]+(y-hub[1])*q
        c.move_to(*hub); c.line_to(X, Y); paint(c, None, INK, 30); c.move_to(*hub); c.line_to(X, Y); paint(c, None, ORG, 14)
        for j in range(4):
            u = (t*.9+j/4) % 1; circ(c, hub[0]+(X-hub[0])*u, hub[1]+(Y-hub[1])*u, 13); paint(c, YEL, INK, 5)
    for i, (n, (x, y)) in enumerate(zip(ic, P)):
        tc = cue(s, cues[i] if i < len(cues) else None, T, .3+.2*i); on = ease((t-tc)/.35)
        z = math.sin(math.pi*clamp((t-tc)/.45))
        if on: circ(c, x, y, 205*on+10*math.sin(t*4+i)); paint(c, (1, 1, 1, .6), None)
        with At(c, x, y, pop((t-.2-i*.15)/.5)*(1.02+.14*z)): ICONS[n](c, t, on)
    with At(c, *hub, pop((t-.1)/.4)): circ(c, 0, 0, 74); paint(c, WHITE); c.scale(.38, .38); bolt(c, t)
    label(c, s, t, .4, INK)

def danger(c, s, t, T, talk):
    tc = cue(s, s.get("cue"), T, .3); sh = 12*math.sin(t*45)*clamp(1-(t-tc)/.6) if t > tc else 0
    with At(c, 540+sh, 800, pop((t-.1)/.5)*1.45): ICONS[s["icons"][0]](c, t, 1)
    for a, (x0, y0, x1, y1) in enumerate(((330, 590, 750, 1010), (750, 590, 330, 1010))):
        q = ease((t-tc-a*.22)/.22)
        if q > 0:
            for w, col in ((74, INK), (52, RED)):
                c.set_line_cap(1); c.move_to(x0+sh, y0); c.line_to(x0+(x1-x0)*q+sh, y0+(y1-y0)*q); paint(c, None, col, w)
    for i, x in enumerate((150, 930)):
        with At(c, x, 640, pop((t-tc-.5-i*.15)/.4)*(1+.06*math.sin(t*6))):
            c.set_line_join(1); poly(c, [(0, -90), (100, 80), (-100, 80)]); paint(c, YEL, INK, 14); text(c, "!", 0, 62, 150)
    label(c, s, t, tc+.2, (.70, .06, .14))

def question(c, s, t, T, talk):
    ic = s["icons"][:3]; tc = cue(s, s.get("cue"), T, .3)
    P = [(270, 620), (800, 680), (300, 1040)][:len(ic)]
    for i, (n, (x, y)) in enumerate(zip(ic, P)):
        with At(c, x, y-26*abs(math.sin(t*2.4+i*1.1)), pop((t-.2-i*.3)/.5)*1.12): ICONS[n](c, t, 1)
    with At(c, 760, 1060, pop((t-tc)/.5)*(1+.05*math.sin(t*5)), .1*math.sin(t*3)): text(c, "?", 0, 130, 400, RED)
    label(c, s, t, .5, INK)

def trio(c, s, t, T, talk):
    ic = s["icons"][:3]; cues = s.get("cues") or []
    P = {1: [(540, 780)], 2: [(290, 780), (790, 780)], 3: [(290, 600), (790, 600), (540, 985)]}[len(ic)]
    for i, (n, (x, y)) in enumerate(zip(ic, P)):
        tc = min(cue(s, cues[i] if i < len(cues) else None, T, .08+.22*i), T*.8); k = pop((t-tc)/.5)
        circ(c, x, y, 205*k); paint(c, (1, 1, 1, .6), None)
        with At(c, x, y+6*math.sin(t*3+i), k*(1.55 if len(ic) == 1 else 1.05)): ICONS[n](c, t, 1)
    label(c, s, t, .4, INK)

def pair(c, s, t, T, talk):
    """sabab -> natija"""
    a, b = (s["icons"]*2)[:2]; tc = min(cue(s, s.get("cue"), T, .45), T*.75); q = ease((t-tc)/.4)
    with At(c, 275, 800, pop((t-.15)/.5)*1.3): ICONS[a](c, t, 1)
    if q:
        c.save(); c.rectangle(455, 700, 170*q, 200); c.clip()
        poly(c, [(465, 775), (545, 775), (545, 735), (615, 800), (545, 865), (545, 825), (465, 825)]); paint(c, ORG); c.restore()
    with At(c, 805, 800, pop((t-tc-.25)/.5)*1.3): ICONS[b](c, t, 1)
    label(c, s, t, .4, INK)

TEMPLATES = dict(trio=trio, pair=pair, hero=hero, compare_flow=compare_flow, power=power, danger=danger, question=question)

# ---------- yozuvlar ----------
def chunks(narr, n=34):
    out, cur = [], ""
    for w in narr.split():
        if cur and (len(cur)+len(w)+1 > n or cur[-1] in ".!?:"): out.append(cur); cur = w
        else: cur = (cur+" "+w).strip()
    out.append(cur)
    if len(out) > 1 and len(out[-1]) < 9: tail = out.pop(); out[-1] += " "+tail
    return out

def captions(c, s, t, T):
    ch = chunks(s["narration"]); tot = sum(map(len, ch)); a = 0
    for i, x in enumerate(ch):
        b = a+T*len(x)/tot
        if a <= t < b or i == len(ch)-1:
            c.select_font_face(FONT); c.set_font_size(74)
            words, lines = x.split(), [x]
            if c.text_extents(x)[4] > 800:
                lines = min(([" ".join(words[:j]), " ".join(words[j:])] for j in range(1, len(words))), key=lambda l: max(c.text_extents(l[0])[4], c.text_extents(l[1])[4]))
            h = 100*len(lines)+50; w = min(max(c.text_extents(l)[4] for l in lines), 860)+100
            with At(c, 540, 1610, .94+.06*ease((t-a)/.15)):
                rr(c, -w/2, -h/2+10, w, h, 44); paint(c, INK, None)
                rr(c, -w/2, -h/2, w, h, 44); paint(c, WHITE, INK, 9)
                for j, l in enumerate(lines): text(c, l, 0, -h/2+101+100*j, 74, INK, 860)
            return
        a = b

HOST = robot
def host_of(spec): return teacher if spec.get("host") == "teacher" else robot
def draw(c, i, scenes, t, times, talk):
    s, T = scenes[i], times[i]
    c.set_line_cap(1); c.set_line_join(1)
    bg = BG[i % len(BG)]
    if s["template"] == "hero": bg = mix(NIGHT, bg, ease((t-cue(s, s.get("cue"), T, .5))/.35))
    c.set_source_rgb(*bg); c.paint()
    c.set_source_rgba(1, 1, 1, .16)
    for j in range(7): circ(c, (j*197+60) % W, (j*331+t*14*(1+j % 3)) % (H+300)-150, 60+j % 4*42); c.fill()
    c.save(); c.translate(540, 1780); c.scale(1, .28); circ(c, 0, 0, 900); c.restore(); paint(c, mix(bg, INK, .16), None)
    TEMPLATES[s["template"]](c, s, t, T, talk)
    stop = s["template"] == "danger"
    with At(c, 540 if s["template"] != "question" else 540, 1382+5*math.sin(t*3), .93): HOST(c, t, talk, "stop" if stop else "ok", clamp(math.sin(t*.9)*2))
    captions(c, s, t, T)
    n = len(scenes)  # ko'rish chizig'i
    for j in range(n):
        x, w = 70+j*(940/n), 940/n-16; rr(c, x, 150, w, 18, 9); paint(c, (1, 1, 1, .55), None)
        p = 1 if j < i else (clamp(t/T) if j == i else 0)
        if p > .06: rr(c, x, 150, w*p, 18, 9); paint(c, RED, None)
    if i and t < .45:  # oldingi sahna rangidan ochilish
        c.set_fill_rule(1); c.rectangle(0, 0, W, H); circ(c, 540, 860, 1300*ease(t/.45)); c.set_source_rgb(*BG[(i-1) % len(BG)]); c.fill(); c.set_fill_rule(0)

# ---------- ovoz: sahna vaqtlari va og'iz harakati ----------
def timing(spec, wav):
    lens = [len(s["narration"])+8 for s in spec["scenes"]]
    if not wav:
        D = float(spec.get("seconds") or sum(lens)/12.5); return [D*l/sum(lens) for l in lens], None, D
    with wave.open(wav) as w:
        sr, nch = w.getframerate(), w.getnchannels(); assert w.getsampwidth() == 2
        a = np.frombuffer(w.readframes(1 << 30), "<i2").astype(np.float32)[::nch]
    hop = sr//FPS; n = len(a)//hop; env = np.sqrt((a[:n*hop].reshape(n, hop)**2).mean(1)); env /= np.percentile(env, 95)+1e-6
    D = n/FPS; q = env < .06; gaps = []; st = None
    for i, v in enumerate(list(q)+[False]):
        if v and st is None: st = i
        if not v and st is not None:
            if i-st >= 6: gaps.append(((st+i)/2/FPS, (i-st)/FPS))
            st = None
    cuts, acc = [0.], 0
    for l in lens[:-1]:  # taxminiy chegaraga eng yaqin, eng uzun pauza
        acc += l; g = D*acc/sum(lens)
        near = [(d-abs(m-g)*.25, m) for m, d in gaps if abs(m-g) < 3.5 and m > cuts[-1]+2]
        cuts.append(max(near)[1] if near else max(g, cuts[-1]+2))
    cuts.append(D); return [b-a for a, b in zip(cuts, cuts[1:])], np.clip(env, 0, 1), D

def frames(times):
    b = [round(sum(times[:i])*FPS) for i in range(len(times)+1)]; return b
def talk_at(env, f): return float(env[min(f, len(env)-1)]) if env is not None else abs(math.sin(f/FPS*11))*(.4+.6*abs(math.sin(f/FPS*2.7)))

def scene(a):
    global HOST
    i, spec, times, env, out = a; b = frames(times); tmp = out+".part.mp4"
    HOST = host_of(spec)  # yangi jarayon global qiymatni meros olmasligi mumkin (Python 3.14+)
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr0", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", "-threads", "1", tmp], stdin=subprocess.PIPE)
    sf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
    for f in range(b[i], b[i+1]):
        draw(cairo.Context(sf), i, spec["scenes"], (f-b[i])/FPS, times, talk_at(env, f)); sf.flush(); p.stdin.write(sf.get_data())
    p.stdin.close()
    if p.wait(): raise RuntimeError("ffmpeg")
    os.replace(tmp, out); return out

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("spec"); ap.add_argument("out"); ap.add_argument("--wav"); ap.add_argument("--still"); o = ap.parse_args()
    global HOST; spec = json.load(open(o.spec)); HOST = host_of(spec); times, env, D = timing(spec, o.wav); b = frames(times)
    for s in spec["scenes"]:
        if s["template"] not in TEMPLATES or any(n not in ICONS for n in s.get("icons", [])): sys.exit("Noma'lum shablon yoki rasm: "+json.dumps(s, ensure_ascii=False))
    if o.still:
        for x in o.still.split(","):
            f = int(float(x)*FPS); i = max(j for j in range(len(times)) if b[j] <= f)
            sf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H); draw(cairo.Context(sf), i, spec["scenes"], (f-b[i])/FPS, times, talk_at(env, f)); sf.write_to_png(f"{o.out}-{x}.png")
        return
    with tempfile.TemporaryDirectory() as d:
        with Pool(os.cpu_count()) as pool: files = pool.map(scene, [(i, spec, times, env, f"{d}/{i}.mp4") for i in range(len(times))], 1)
        open(d+"/l.txt", "w").write("".join(f"file '{f}'\n" for f in files))
        snd = ["-i", o.wav, "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "160k", "-shortest"] if o.wav else []
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", d+"/l.txt", *snd, "-c:v", "copy", "-movflags", "+faststart", o.out], check=True)
if __name__ == "__main__": main()
