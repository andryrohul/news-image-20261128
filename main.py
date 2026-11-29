#!/usr/bin/env python3
"""THE WORLD IN ONE DAY - Saturday 28 November 2026 in one image.
Stdlib-only renderer: draws at 2x and box-downscales to 1024x1024.
Writes entry.png to $MAKEFUN_OUTPUT_DIR.
"""
import base64
import json
import math
import os
import struct
import zlib

SS = 2                      # supersampling factor
W = H = 1024                # final size
DW, DH = W * SS, H * SS     # draw size
buf = bytearray(DW * DH * 3)

# ---------------------------------------------------------------- palette
PAGE = (246, 239, 221)
CARD = (255, 253, 246)
INK = (32, 26, 20)
GREY = (107, 98, 82)
LINE = (216, 207, 184)
RED = (176, 42, 32)
DARKRED = (146, 32, 24)
TAN = (238, 228, 200)

LABEL_COLORS = {
    "OFFICIAL": (38, 74, 140),
    "CONFIRMED": (34, 120, 60),
    "REPORTED": (190, 124, 18),
    "CLAIM": (198, 62, 28),
    "PENDING": (122, 70, 160),
    "FORECAST": (18, 128, 138),
}

CLIP = [0, 0, DW, DH]


def set_clip(x, y, w, h):
    CLIP[0] = int(x * SS); CLIP[1] = int(y * SS)
    CLIP[2] = int((x + w) * SS); CLIP[3] = int((y + h) * SS)


def clear_clip():
    CLIP[0] = 0; CLIP[1] = 0; CLIP[2] = DW; CLIP[3] = DH


def _span(xa, xb, y, color):
    """Fill a horizontal span (draw coords) respecting CLIP."""
    if y < CLIP[1] or y >= CLIP[3]:
        return
    if xa > xb:
        xa, xb = xb, xa
    xa = max(xa, CLIP[0], 0)
    xb = min(xb, CLIP[2] - 1, DW - 1)
    if xa > xb:
        return
    row = bytes(color) * (xb - xa + 1)
    i = (y * DW + xa) * 3
    buf[i:i + len(row)] = row


def rect(x, y, w, h, color):
    x0 = int(round(x * SS)); y0 = int(round(y * SS))
    x1 = int(round((x + w) * SS)); y1 = int(round((y + h) * SS))
    for yy in range(y0, y1):
        _span(x0, x1 - 1, yy, color)


def grad(x, y, w, h, top, bot):
    """Vertical gradient."""
    y0 = int(round(y * SS)); y1 = int(round((y + h) * SS))
    x0 = int(round(x * SS)); x1 = int(round((x + w) * SS))
    n = max(1, y1 - y0 - 1)
    for i, yy in enumerate(range(y0, y1)):
        t = i / n
        c = (int(top[0] + (bot[0] - top[0]) * t),
             int(top[1] + (bot[1] - top[1]) * t),
             int(top[2] + (bot[2] - top[2]) * t))
        _span(x0, x1 - 1, yy, c)


def circle(cx, cy, r, color):
    cxd = cx * SS; cyd = cy * SS; rd = r * SS
    y0 = int(cyd - rd); y1 = int(cyd + rd)
    for yy in range(y0, y1 + 1):
        dy = yy - cyd
        dx = math.sqrt(max(0.0, rd * rd - dy * dy))
        _span(int(cxd - dx), int(cxd + dx), yy, color)


def ellipse(cx, cy, rx, ry, color):
    cxd = cx * SS; cyd = cy * SS; rxd = rx * SS; ryd = ry * SS
    y0 = int(cyd - ryd); y1 = int(cyd + ryd)
    for yy in range(y0, y1 + 1):
        t = (yy - cyd) / ryd if ryd else 0
        dx = rxd * math.sqrt(max(0.0, 1 - t * t))
        _span(int(cxd - dx), int(cxd + dx), yy, color)


def poly(points, color):
    pts = [(px * SS, py * SS) for px, py in points]
    ys = [p[1] for p in pts]
    y0 = int(min(ys)); y1 = int(max(ys))
    n = len(pts)
    for yy in range(y0, y1 + 1):
        xs = []
        for i in range(n):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % n]
            if (y1 <= yy < y2) or (y2 <= yy < y1):
                xs.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _span(int(xs[i]), int(xs[i + 1]), yy, color)


def line(x1, y1, x2, y2, color, wdt=1.2):
    steps = int(max(abs(x2 - x1), abs(y2 - y1)) * SS / max(1.0, wdt)) + 1
    for i in range(steps + 1):
        t = i / steps
        circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, wdt / 2, color)


def outline(x, y, w, h, color, t=1.0):
    rect(x, y, w, t, color)
    rect(x, y + h - t, w, t, color)
    rect(x, y, t, h, color)
    rect(x + w - t, y, t, h, color)


def rrect(x, y, w, h, r, color):
    rect(x + r, y, w - 2 * r, h, color)
    rect(x, y + r, w, h - 2 * r, color)
    circle(x + r, y + r, r, color)
    circle(x + w - r, y + r, r, color)
    circle(x + r, y + h - r, r, color)
    circle(x + w - r, y + h - r, r, color)


# ---------------------------------------------------------------- fonts
# Embedded bitmap font data (DejaVu Serif Bold / Liberation Sans /
# Liberation Sans Bold), rasterised at 80px em, alpha quantised to 32
# levels, zlib + base85 packed. Pure stdlib decode at runtime.
CHARS = (" abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
         ".,;:'\u2019\u2018\u201c\u201d-–—·/()[]%$&+!?×≈…•|@#*áéíóúñüçşğ"
         "ÁÉÍÓÚÑÜÇĞàè")
ALPHA = [round(v * 255 / 31) for v in range(32)]

SERIF_B85 = "c-ri}Nw4d;(jaI})?`_dZ4K6B;9F;1oO!6fQm93t(92qN?;8Ez+p=s+BqM^Pd|&3xd!_e~$UKS&i)73ZB>&(4`al2m-@l&z`mg`>fB*0Q`tP3~fBo10`M>_3|Mg%0{eS$Am(L$xAAddF{`Wus`XBGlKfd1ndj0Fay}kbR_W9S_+wj--AK!0(J^%IJKA!)2fBEa<<*%2gkFWEKx33?cFE{Yl9{l~~`{j=DI>GpS{(9?QJpK57zG1xg7|%~{Pd%;Iw;yk3!WWd+&%e(9e13WT`kE3u<MhPNZ{9xM-upLSKb}9YIPdS5H=ke6pFOpwAFtonH!l}zFVD}P{inTr{rG-A)4IL-JcGS_J%0~BbpD_zxtF)^_ZOJl*XvXNLtk${K0f+4=a2h(?q}iU`}_TE`f>edzxQumU*BGPocGrsuOGKb`06L&_5JJVWjfQ>p+23b;`{jxn1rXl-kzUc`!{bdKb~)2@b)~c!}H|}-rj#ay<c(8pMU<HxA*U1dOrF|IRDQ1!_J@b{&8OIkJs1xSNC7=a{cPJ?~k{BcHTaIoIm!zy$r9;KXm@*%hToKKE8f@onH-DXO8G!oxkCu$NK#7d1kKu#oPDg#hDYH0CMLMy?>uqeE9BR9eSk84}HA6eD`lYUVc0cKlJ|f*T<RN`hPyX^z=SHe|%hcvH#oi<;~~kYd@(UuRlIMFK@ojzuy1Q=kv?w1?T(6>(>qELhbYI<NNaF%%`_E@57s~w_%Ase%xQY_AkDk-(Rnj@cMfDneYB*zTQ4Ato`}^<NSx~&wO8SzMkJMO#j(4{qW}X^3mTf&+kveo3m{8Y}&v2{_FGoukY9I3)1<k-(MMW-ydI}ufw;!yx%_VrGNAM^z`-Fi^|v6kN1!3tFP;;*RSvA{_|dcJl|*Tb9nXj@%B0V)W`RAOy>zYkLmgO<^94a=NWpw5j<1wv7SF(FQ36-eZHPweSf_4zx8oh_34a1zr4MCUq1fKDQ8j_tTRmiTQ6TvPZv4AjQDBzt;>j?U!T6d-iP1%yhz#g<G;_Z-UiWRndN;z`+E84r}yi-S9I5R-@|;oy*#}>-SLKB`?$XPeEs+szVZ3_hIaju_owsN2FW=y>&t{?&QkdLbrs$_2fkfc<N5vb{rThm>ihEQ^};yMA5U-Z<E!h0ybZ5jKHoq2S05LGAMda4uiS6FKMh!4&(GtlkINTc34T65eZ2AnFEa9c9`gG)fOQ_%=b1akS8vlL`}}@-edb>c1kXzLxqmg7oioAbv#R?zPsRDwd4k7R{S2S==+j>>AN{NE&&#U|51gmBSHu^q^8EGw_C3D(yu3OSeCvPf<Nd22*UQ_F_x{a=sn3f3{O0rJ<@Nqk11CP8Nxt^4-rmMn!(`lFeciOy)64bM*-BkreZ5|E>hS6+%hy-m&lfxS`ugLgpNq5UILqgmgPy;io-QWm?diwU<<0q1UjFKT?&;;bXPK|@#pm_K``62K_Fms_v-f?rluyGvoJTk??(5TEXS;NM_4YZclh3=+JAd5w>)S-ryfLrd-!9TRygE<Z<=uIT`!D}|y_opd+ayh1oj<;p$<ND7JYOd1^P)9go}SJNa%YR-JI=P{vtQ=309~}?%a50v{`~kFu)ba{2J@`jpU&p>{Ob9y;r}n^ArF@9y;ok(!=TTT@!oUCnJvDC75Tbpl-G;cot5j?)9amLkJcOD&t8aL&J6nYI{mf5FrC-srPmDaw^bQ9_v7+&FE8hL{2V-|o}GIWcs5<<kN7&jd-=Xd>v>)JH6Nz&`>(H_5nn$)zHbEkFFY^KQ~&>$m$$dC@B3HuuRi}8{(mO-dU^GB@zRF*Ju~~+guT4Jd|XWD-GMtR*Iw+-U-){q#9vd_tAF)Ay!w2(D2CC!dFwyC|L5D&^FZ+CtMphGHTv>)9`e)FRp=G@K=8~_?@x?lcJY1A|9pA-`gnO~u!dLX-#WVy7o*F$ll@Y@zkfVGiLT7$)p@x-8DFz^NG`K`)}U{!yYPAWrSm^uKCVXjZsE^=e80Z>zPh3}t9<_B*(&$1KF`APH8pKlf@iilYvixjsU_-PeO_LDJq>2`Zeg#l&IG^S&vL|IeOz9h|NZ;vtY1aHrN{d2U8Je6@p<9+Gwy4zP+$&teR})2s1A_>&W7^y%)bBg|67fZ<wv{xSU26N>zb-K#DTR!9y8omC-JG%wFqm3d3VB|qtAmUC-NyQE$~z8!r*n{+vdu&{iJ5#I~M@&Hj}@F?G(PT1aOwb%5J9cnE<}wCctC9$K}8)VSWpQd;$?)tpaAWCJSx~;1=^W!AkZpgH5I23>Otr@RH#+J@8Hs{ABR2oiNSHx<#0oojPyd(0n-s52};w8NsdmbW#U*nv({&#X@)cz&3!HF(J-7l@>CQCct>7(pb^p?AqBY8r)|7c34TkH_YEc8F<S4&5?m0aK?bZbDZrU@QnEzqYi5Te9!!Cs-KNcI@GE9@FAWFnZM<jTDpO=+GO%I5zLXSVAM7OeFNWcx<6i<hP^2<em81F9`Ymb$JNS(ML#!65S*KwQ70ncD^C#C%3I;!D>GqCQ5ga}GXXyjI7rV5?9?^oA+iZY=l~@466N{3;S7(v;4C=*LL9?Si(b;(V-~wgI7Y%~pC+}WIIf^SyVRg@d`N}XYYJx#YuzruaSoV6)%hq+|0~_jvkcomu)o+j7*4ODZ!cX|c~=IC(^}Z81jU)UC_DD+ECi=vf)K$7fjF$g&RW6NfN|Iej{UfMz`)_Kyv3RA1Bla7jCCI@`{yHz!%f1;hH$tb#5jSYWpOf2Qd$;g3-TxxINeu*)(15>aWoDm8kq_X=MLpFekcD=eVfW0%$aL`O*@4(ox?kGcyx{|%#pcSvYir3is_JghOU~U6A9fL|3n=>*b?__OFYn)K>n!AW`RB|W*dFV@1<=p;wzK39`mo|J_Yn#e3$O*yHv36GBQe-=EtV(y0)o~SsM8Wc_#(tw$8Q!aTm|6w1;pK$eRaAmU2u4$r3Pk(2!l0b{{yVVXdQF0OjJ!iO;n@vY=jvi?fkWK~45MBQD=tO+eX<Lb(F-mlx3WNs>J*@1Pl_;O;ShA*zRL1?Mb#(CvvD)ZG*mV$|#bp!opGrA<zjs%K7SAUA~bMrX(?0+d}Uajhm#b~>r%V)GN4^^t%UKj#B9hNUrC8cX29`4v!`sk4g$6Am2R89Zxmu}La~q+5n%;kTj~8b~H(tsvaVWNm1bVRaJ<v?9tFcY#aDG4qvje+w{kZ)JjG8FXA(%d-u`4)&dxy9Ny7bfj!mz}%sb2ch)hWFTPeL!4v9LfWqg477ab$A?QLqphnv36!kz3i@{E55rjj`TYfF!TE=A3@^^Bi#X@0r-Wng*edqckl_Hjt6I}IF68^R9)%Oa0Zr@RI04#QkYPAn*wpRM`rYy_>b*m7xLVOYTw2$-4oR>yqSIkGR)?DP2*crG->D%nS{R4>dro;*j?91pA&CQWE|*SlV4Ma_fWT=O2Tqz8REo#}%b6|diaAs73w0)Q2q!&J>7EtHqX*g*25}_rGble2NB*bb%=xwh?c--ZYpx?A6NRnm9Nw{J@aP;_;Kf%-=H|#Yr$Y)A9m1`UlCI))VyvPQ=jh&*QR(Y=p5ED(STb9(f>UsS&0-s9)NCW$bpnPbf(_<6Rg`SK(A}coQve+?hL>D@mm>96%FjC57d=|nR>f{Z`B7pkR-Gcv4@e`{0RXp4%<breSUl{A5HVvFLCh#u-!kmYwE9vQLNb7L6^sL{oCB~P!f^b(`e?UcE}d0-Ye=c)ND=G^rA;DCH3xv^b+K_D0SCZD+m_b+6tl{k&1vieU0&g>k+o3oDT!K;&8LtGLbGr9)Ko!K8+UxlD<^<UUQts|v&z(gPe!f*Z0i6!I-lY0)svM%wvcW}jnuP{d{-}-hdk@wlPnufR8371m~)Y!`bv0DRJzh6<CT9(u}Ta~w9$+PJd|Zc!>P-2MA{_S;0&z&b`I=q+TfBmHsr>nhzr?FN|5eRU;~3=)MM=0hGDten^LJQVrh8KfSV$pC@k%T%%8Dsk@C|TOj-jy`*pI$lic3+Q1l7KuBne%5=inIR*+=J=KKq7Q&(lNPd1*-ezLJCps!_^Dnw>r0%W49VgxdeCpi$SpL)A&`8fv^fx;3qKt@B*&%r{3$5tJ3=!;seqLo8-WU9@I5y(+#IrE4TKaz=wVW9Be2b4<8;x7yIubuG)XaQP)etRH~P+{?}3?wPONFMz}$&7@ITJeR!3H1|9s>PQH&Qg3?iZ4s?WhuTa#h0b{@=F(Am?TD^-<Y6Ue0jXl0`n;{dE<yse90)LSL*UKm2i$48O{|Xk);xfi6$<NXg1hG@-G8UE6*I)!a%{My&4t!BbI$;bVXx`6Dl6~VAf)7g~jPYK0kNl%OJqQ?JXu>hn{l5E_Si?F6VBnH(XinU{DMK7TO}3si1@&AOqGWBkFURho(G}9LTA5MI>pbbb{@!s4mIUwmIgz$Td_l^;DSkr=V#>o(tN7_Af;<{Ioa9{TWQi{wDy9xBro$f)<Na9!H7>R(4xYf@Z=E6GC~8L&FNgM-r_!Etk#QXJ?SCVG2idls4#<*ECu^`aC-#0N~L)EH>CtXeH_r9VxU3_1HRtKw~_>9qv$ucmaZo2V5Mj#Cu`bsbtaE{k?3WAjHvj1lk5iOXi`)3)+IVpe<;cXlOwq6;$Lj&ikFw#(uqh-L=O=jJS-O*%xBlsp;c_<>?Q0OtXvGq0ue7o{TBo;k{NwZl1u};0Zi7PnYB7muuoF5C?&t!_~^gX8vz^JUo8<J6}m9dU>_HT3*e5h1cSvzw_0KZ%u5vCI@t)bIY`ryjon3!8zOW$(FX+jBkX8KPBF?*P&HXgXj^%vAEwl;QmU0j*CmxPdWe^zQAxV_Z-F213vSA%L5(fx%vBFNj=Qv)$(e2wY>U?uVOr<#^(0Cu8WaA1Z$dbE7;`f)I_vwitaRS4)M9{;~0vu%>!o}b+M+txw68F&(p$2zUh;haHjcUh@h1B)(}7VV(y~x{Pi#$b~<!Tzc0d43SnkOKL2{OrA)M-Eoc-PuqkT&hofEIUIL2B)?0wV-j$}_x((^M%+Ol5>rTME-g27-#Wxt5g*5_^XhZDU`FcF*UTk0M>ap_BOIJI35-=n`J4;V+60m3|L)#+-T;;lWYpbHMb@9qjL)&qieh)f9E1ug>MeAHew3^LkH<l9G(c;<=3l+57xF1vs_4^@cL#mu>Bn?zqIi#BzP{CoR1z2@NOxa{iri#X0?6XzXB`(^pKx?iox$3x{WXmF@p{iah<?abanL4d%s{pHm+1?PQR76^w6lfYj^Nu-?vl}JkPeWU(JIkx()$(e2wUqb%qvbv3F~fb?bf>l{_k3Hw;iY-qp4z(Hhn8ac%VBSW$R}R3#opzXuT=;pLi_IS<}yV>R&shM3{233&RiMdV*}a(T$nULq~*7F=8;!9O%Q7a-mVPnIJOPtdiGv%o4Wlaf!r;yRzKchJ6XWaN^8;)&+UR*gWZeL)4%U&+Y<~Z#6tKj8)J~kZr>x@fTvx%6+T&9?w%kx4L!ML>q@Pf9pX{O7Wd3p4oQffEaJDOV&<F_o4lBEwvYFJS$GT^;stycFU1@9XM}j%yT-9r_-|2R(+Tf2>)6819D>>71nq_3LU19t5L^f@1l0(7M0{W&uX@*~(N2CX1eFOAp&7MH5)HuUU6L4@WS1n2Cfy~e6EaN-3tEBEvP*J!mR*vkWtZfFwxBI&%Pz@jo&S&6C3#C&->=MQ$}9=Uqn)4wz^fGN*fCS=baC+XoT$Y+OLF0}tnx%XEw>$H&7QCw*oL)cuOViWW6WI_0o!>cT0rJ%jES*jI}q;t$|iviXqL|dZ8<aD%q(0_ezH3>eaA^j0yrkDVP~_1m%XKCN2SumgW<SaDmbsa5^{~4*UD8<av^Qq;b~nl_Z;yTl=AnvCVU*S!IRfOD*DJ1;C*fGc)XVXK)$Dm`}vb0Ik=H`lP$^NkUYGt3$Ob<y5rTIPu=yB@B?=y)n1$5^!VA<lb54R9t|LZQ<wLls%0tblNi!hYgAv=2J}~4AG&bk8m4czNJ|%@&zaD~sb%(pYvQsB+8zaZ_73WZG!x98x;pkcp-sHE-50lG=w$wYkb5~}o)M23mwR!5kM65m20NuqYDsa#!!x_opmD&HJ?~Xl5N8da{deOW2<K2CYsqv^bGOjkQZ2TB=&;m|aIN^My1nF1^PV(}@;I%9y-HA=5KUf;?ba@#J?#@*eRNNFRgyca@qX1fhvTpC%*x%xbt%QWfy>n{XH8ak4fZ}*moiZNIoLLY!x=%o1=5Fb_%7cT%+<L>u1CnQrVtLlJD~<Aj>h3cBU8aSf_{kB@8tifZ&R6rIdjdgX{WHJb9iSCkIs>WIWjj(wo_tBF&$FR&{cDEBB6WZpQz&pTjHK=iKlE!=GZLMHu^Yw$ZRkobEK`u<dpI$aM`~2E|+^lGw^gxS|7mAg7c^2IJk%Z$KbHR#d0YQP>x+L#aS-J5#7q=Qk>;doC(fyDb8xS6bDLkE|=oaw%(cHQ>a~vBgFxp1!uw0#xZff+x$~-E;?+RRsF`h`k3vukk>ru+<?g)b{HUEvcUk?e0YEWIzo8{1~kO1O9%G1T(n!gT^oiSmIUB|F*gYg$Yro{3NYcTf(T$OxCaQ}M&N%Kun`OLFyId5laO*P2tY#-uwE$w=Bj{uRlrmgFi{1J7r+JZR|ll-U;fttP7GmRZ9ki|?$kABqn2!dTi?tGYIUpj8=L91!*8prcmCC?dJWm6aMePRQ=YD1>}ZR~wTzW%`|**@#!ub)<22vz9w%Vaghge79W{Hdup=~7<To&zROv&Mwr69>PF$MZ6)dK`6YmO^VpXC^S&j#*#V(I}0OL+d3e?QksZPL75F4o06p3%H=(6U0L3X}Dv|LT89ww&Ns0kKoViOH?*%0u)^}=gOro8R2U)gjg&d6RtMbewB@qzg1kckn~5*ZDjgEQQ121(-@Sif~5Oyw3~2#)0b!k%KP-C_x59zv57at|s}3;Cbi6LKckhgq3}hmC~EWyKy}L<P&d?)6g(gQ{6H_Yvjn=dmY6#N)sj*;^mE_O;3U)M;RwE5mXlmjC)g@jRJE9jd2Nuxh=MgVi^Qv4bQ>WU$$DKC$8W+w@Qz`_8Y^W&7MA2713tGS|7l{JUUG3A_2fAk4C+3(NxZE5H~EFe|vu<ue(I7W9)sCTUcG8KQ(y3mKTpDVRnyur=Lge|ZgLnT&$VzOe0ysbiRa$rrx@I?e(sQ1`i-`Z2~10^#oya)leqE8w_iGf4Wo2YNGKmxst9T08bg<KAQ@erGg!$4{`JEockcf~J_Sr_eU@&>|d-wPOdNs)C@|L<Qr3qnSjPMM;z}@GObZ5opy3OW%2fGUo<h<90YDW_gnGu{#P4n@Zta%9Lv6xyAElcB0X^cAw0*ZoAeRvW9fP(hY!ZoaAdvIGbGC0g1-#t-Jk}y^^3oTfY0#OJ!($qOZ%=m~+PGqSo8Ica_?@*o9PKdW%fp=zj5CRq^kH0(jqGnX=}}J1oC829|%c&>S^z>0>73C}To1jTHeVA!d>NY}W;^sjj^g%vQ#f!15Cy4qlvq0FY!MK}$`5*?|>uY67-M2|UN^&lOVG!zaK62TxAG0j;<vh#p1;57bO-#u7BJ8bBtXBFgbT*!tkYTn9E=1{3pzwi`ebFbp0mErAn24IY_*qofxh5GG(v4j!C<y`<MdoPeQ;GoVoT3D`&m4@`h;@Ztot(!q-p0BbdJ0;Gcn%Z801ZEGuN4@Eu!^1=81Q=>Qd{z+wqLoxxap@PCpK&phn1PqRpsl;sBRE_vpehxnl@CZ4<hll8lEz*-&n?c8ia{n{v9H21BfZP}^=HPDSZgF-fr=Ggt4Qz3x9{?<8VbW3JemiiEUx9o(CuHm^_CUiUH!MC_*y4g5P{ZOa-w_W-4!kE*po_u`j9W@(U`MebkqZE0Jc}E!!{Q6w*uaG7En|lz*e`Zq4l=Ciz$#F+!2=8MRt5*I-+N%Fei_!Tg9er$X1M_dHVn%F&(^FEjlBc>t#J6Z4KOfAWN&C-^*F4UJ6tClhn30g^7`&%IsBoa=G~D6t*|(-@WxA_Ft9Z?EIx5m-)u>|;!h3AZw3;%F|g(aHelO=b?OIJ6V64-IR~3jMEHTNDWkjQ29}Syh#wd=EPh~qH&G$nz-ly95Z$Y0s;jw1U)q;g<4Fm#BkM?1a}29}Gor9A_Zv&J`%KthhPL6bMn%wQ<hJSx8<sdQa*J_{JJ57PI_)J#cmi`ryMb&)(Zo{=lAY6AJbfFe4~rWZcdA&YJ}f5t%Nv#Hz+4%fEjBD>V6tH`xeeZ^Oa`XlyqDOprap`~tUcLsn2B!b?|=Z<HSRjxLBq1L&u^6}g*mP{Rmz`E5_4kR2@RHfJL`SHhEqLbX+U;Az`VqQQSPGEn>mV+#zrxfKQO9$QZ}uZxixA^n{roC^>ce!Rs6DHzEd{|;2Fh=TG#Z(mXax8#}t{^xv~xOBNi>To`(4Yjo@BGHLx6lKkkXB)~RG#!j*<u5T#G_L_~L^By%!QH#K#+{Y4qHTTJ>8kqCL!gU;<BbO*5!{Xiw}F68*J!*d%=J~&pG+d+I{c>PLjM(_H>;+oJCWJdA+BNv>}05?tC+zvCkr&j$S&M2o(__^HxW#F4%N1Qj~{SF9N!)t@a1JUn<0y*0b7Nj|7`ge!uiV}DCTN5@sp;#9LJ^S%J7s~B{R097MDH-zllEDMYBM0nTDM_>2lEDMf@lG~)(abOaTg0t4@p-N>me^r!BOY21aIoO;fU9_9p3M#q;(d6Yw^U3~gEf;18@%YXUcbd7t086!%=3Zv9e{bJ1`h<po^0@<N1e$A4|s95Wbi=lAe9Xsm}je#mx8#A^id_6Ohv^hJ4eFSF9M3*wY(0-TQ!wB*ipL($VUn)hiI^7K&c4Gdh$v|K*kIx76GRv48<bgGyrfEQN}2vP{kO{ZK#ZLn`hO*Pt0wqj&Yl3M+0S;=RyZ#Q0bu###%aftKTyh@@_yXO+rn=BfFCh-r{V%!r(17Md~Yry93H?8>QO{ZJB67tqQG`>0V1gzH$yuHRKghDnl2gvZSl+@1|-+IB*tI#+zNypG;F7B5ABo?_-{b^e+#X4}iHWL)IT_1_H)FlOY7?Lc9V1^2wkffCT_KLwL<$iGUGYwGaULs5V#3lAzg(gJND}qnL5wb9aSeR<N;@JVU%H!6zZGb||}5OE&Sn(`XtiRqS`-Q>|D%gU`Pl4YkZ%=O~ueLPZY@OF#1c*r<BULFSjI3?re~J#dlRVT}zeAS|5#ATOQn3I>cM{o6M{M=G5IATON&^ACV~IrCotos-&Atp5doDxt_>HRl;cwX<fRPXmE?27XATY;@dkrDB4l=AUch@3s3Usq~AM&kmVLoiG9HRM=>tdt^hS`~eD1Yn`YCkd(a!egfckraJzG^*fm!M4!PrZ#dJYE(FEU7rfK0s4+RYL`V&*3c>Ei@yF8~As8|>Ip9VmO8A@mVEIFV8zmt)j+4F9PR!iA;uuV>m#We8P2-l@LNEmE8RCe_g&<~3CqIL7A*k8VbVqtCnBNy+`C(bmdp$kV#A?2>J{?<_rSL?$QJ~Fq@w_9vdxix*k{)v+W&I76VJBO0O2||c%3BoHpsOA#yDWP!*CfoKL)y$z8guLvJ!|a2Y-y#4j|hRMijLUQOc@`HTP<~T(4kC-q4Ajlz@Z%6MQmzIX+Ry4ZW4Vy?#SgfY0(KGa3qd)EU~3KiFz0MOl?3$N_Bq}+)5otodQe<D!GG_6Aq=TU>kfw2o5SPZUqX#UZJrmz$Kyk)A3cb*5&BBJ#ciLr=fFBHFrFo7IKfjHRdCq(ftRI0kd5~eu-(>ezX^N5~eE1H(@Fyv0F)cMEpe&T;m>%EJ$gpgUkzKtA%V)Moxyz$10H)@{VvYq{s<jTcyZb!aLRdWxdbd6Bb#DTtBc>)a|xX<dX8lB*-!8g^|bx=Y#Tx3=_yk$W7MKR?{SoAM<CAb+IAytgxqvExB6;ddo%ZD*1Gf#)ppH*7@usc=mER&t?#_ZCH*Q?S%lKjdb+(j`#6OTZ26vepJm`M=<#4p>;Hnje;lwOO=5`*h(p~;J{6Se>t*?hh}nQp&nc4AoEk!=^!6YSXMy+d51PNDIlk4URD8Fa5ilXWMN0SsexRhSr9q0gS*Ib<oE#&Gg~}v*0s-!V<AHp^531UifkRobO(iOCt`!cPC@nB?q+ucly^GYSwFSGY)`*S&ADMhHJ-n(hur2{M=vz$&(ErgERB5C+MXRG{jC^ne;;#Qo-sXzf{3-rp{A93JmM5ggN6ki2f|K)v2CQoJ_I6e*r-kNj!n;4yh18tzdvl=UWa>L-7t&Oa{R(rc`wHhxm<oBM$-+5xRqBDr<ZPFCB#(LnSx{su&U8`+X38b(wfrZqC)5fn@w<lRCVaqZVL9C#0r&6&~{o1B~-``lnN!76O_@8RchA2l*+aNhc`r_{n=0{)B;~xDQYFbZ&mJfXl4}`fjoJnh$#4)s`c3Lq_-Nl@1fepo1SJ>ZUNU))w=BecEs7AI(u?vFUM>K@aD3dHM{*|u2{_%<n7!}6JA+$$~`j2nd_mckb|*vgf{_&yocb*U|L3}os`FTGq+Xv(gZTBwXEVi%Ft1j>pU*usp>r3n+ey5yMopC6Ok<=6;2PKH2PMK8NfX!oD-Pyt2rhbd4G*`JB_fy<qmUnt@UP7ssLL{Hgb;~F`vd(a<iB-D|{$rTOcARV5t%%RqceyVGNNDNnmLfyt=kIhgQ2S8k8wVg-y1xAL=pa=PEKE!ta^PdI<kaAu$xvzt>EF>G*NZCsAup75|!aiE6o$rgI=$zV+JB!xs+Y76?ddVKuGQ<T=@nRQ~e3S48$*DP-&_Jfp0HADkX3P>G%lV^UP`Q=<P<1>YrlR#fnX^t7vqpX0eWCHw>*fD(Ryd+18|Lf$se!#D7{gc82600&L{`jPqq;HK7^_<TjF)x>|O!~tde|7QG0zrTE-=<qYv?@|82j{sD{7Y-kZ_3+nt^g2&}n2+hN>OuXP{=NG9QTvh3EaPDI)6l~Y3G+F}f6(+l=p(SC`0K~~C%d7OArky`BMEBhW)<FlJ?Qwa^ZjQ9|NYVU;cty!9*Ljk#cy5P{-pSkNmKr=SbEm*s!$iKe+!mw%=?RD#Yir7!TRY~VB5hTi?#5^FM{>EYPJQ7C>YlZ)<1<c%d1?lrWvQ-5eZ?Yfa*|LkbZe2Qb+&0kZL&XvLO9LB<T4gkrs~lr;&a~6}BKPNWTb@%t=iC6eQ%agLt10ZEt<wTfW-{D(!OCCIegiy5laSTB_;YLFYhahwcwjI6xQNA+%`}V*`GVkj;N;zopqSSEjx8lcK}g6V8v%ed~cOKpIhnp>mbWBXFq9rUOy=8<oImw2uI4jCKmK9RcEQp%80P5ZI;RP`MU0>VhesMdeQvC3kS-3@SHJ`b0TrifYppVdQ5o|Gq=}ps3MaCcIOfUZ!Xdj8uMx=eT>QB5UVpr^ZTb*^;;9qdSN+4xF65_27Z+4i9Xxn7^$<JP=TQ>%#o)D-Ud$d0?B)16zY0LVe(a)usuK(v%hlL{(!65LJy4K~!6b{XtYMq2o|<w53gos-s{yR0nM&l%fjC)KN!`Ps(<VM>Q3X&IeF=2_Vi46;SO?RVRv`Q>?l?A}a3?`0A*<8&VtUsJu4bX`u4M-Dsflj^0KCl^26Ou(~1U)^bj5yJeB>EwOK&ccr_0>s@vs*<Q4(1TWs5=fKyApstNrA#7;(-ppXdn;9Z0n3c(q4fnvz&<X?#QW4{JU?FnSD><gLMO%n0L>3|ok%fo~5w&L_qD^FBwuQ(-WFfK;S%~mNmKgA#A@WbYR%D#z_40aoy}Vvt|KhKIeN!XpTRQ#=z_3LK)q2$yumx-ZTfi2u1#AKPmx5sp=SQ_Z6t3L?yEc+*dcZmcI;Gwuu3xd7Brm3)$(=ftPQa#ZCK2MFaxGbGXJ#|)O_{Xba?MIH)4~!ViL1tBz`9$*$Oc`|VS09+X;^-SckbXG;C`h5)@`XZygeD;8tCu%-kDRCfc=9`nC4Y;IivQNC14+kV%i4-j29vZ5xq?7t&^@%x<Cy%gzwsaRN1T9MC_}+$<5VlB5o^6iY}4xD(6HWqw1Z9E!B1<A!1yGza|@?CD$ZfHGN56qC*l{UnTw^X_BXi_#MQadPJ@rft`Ho6;9;ZaNWo+xJQZHIQ^*7aE%bTbGp)105Fl;LF?&iHJiwFgHETqCjcU%!s!wsH%{-=Tm1zh)=}^Uw24g5GmK{vNf{?0nn&cM=I!aVVgx^fNay_oBBK|iK}6hD*Upe)kKYV;Y8-uL^Mw)Bwm#bn_pO{NOJ4xDVg}HhEyYvM+tAl1JJDe=^fg;1x}o|+46z~lps%P6k&|~bOhzT`fKo7Cmf(5goBMDJ=!l;FM&A~%TU8}Rc?F^{cD}xU5-2Ju+EWs?C&B7P;<Jgu*gE>&qp(5i)Y$qi=w4J(mcBDA3S(tz69I&gS5gYTy>Z0Ui*nEe3!_#S#npqWe*%$})BXe^kTB{K0fcb|5#7c3H{fUn(+kdmv*0W^3(kVG;QZD&B@@XlIKL*&jKf!dJDdaZLV5(v7V9#@C`!*<skJFe61w3@n_^36$d39H>2sDmX}6v$zM}5474IAq5-_e_BH203qDY)hvY$s0SI}0cN|EC+^i+`{>)9w!<mCWK8XK2TJS!C_dIeFn=Q|i&C5l{Hy0dTrELTbt`4$i`Z5dq43u+X(L>qXt*@aTIQlw~b3kVcl+*_hkjUs>QNrmLa`j1zn$e(m0Bs%ST*-4QipKUL|vi{{*994?^X-QlLbQr^Kr9qL;A08k9w6!R%DT6ccLblSPDAe!(0o0`E69%W6td=@OUKF>y0Q%Y#aZxO%T(3dVz;vn0R2noWqUSAT%qQzm<VDfr1yGwJFN!%Yfcg||$ly!_P@f_%iu-YP?U@u^(clama9GWx$b%<0E?v*2$km5hgAu?v6nRmMd_kq_Qsf#H>q0O)x)cqlrEl{HMW9H`nQv{1W+!o^wJC}<XwKQ!r)Wz85`Bt7Rn2~wqDu#MGbnO6>z_a|ApMm&6q#_+|0xtB%I}*+(P)VXY!*eG<kg=|5sKI|n$nugr5qQEKZjzh)fN^*X&m5>t^F_wvBN>11m5_hP6Ex&fh2A(xxdqWj0Om!)qki)g6#NHBLTM3Xp%V9=EEe2&NyWfc;Z!^1lmKUK?3Xj(jkGggzAt$mX;s^bePtb9*KCXwzL!ppyLtJiX;grmz!#mfSQ^%dL)F);31DnLPEHY9#~o#380^kUs@>%sBCdG^hijTR)K_UX;nx-OB?BtkSwhd3214%wH^s*X&XzA1hurPB%snnu1R7A9JsvGBmph$R*wX@w1FOpl?yMe4he8+Z9Nju(pIJ(32<pmJrdB;9yCdyU8d?Jz@^nB0WGaA3213`Nq{b^CJC^hs7V57MAjt%Ev+sIU}?2Uh)b(aLRi`vB>1I`i4||umUb2ic4=pkV3&3t31(?$l9(>7Bz|+FU3RQ5+pL?qI3%I^7P^(2K#dMv9;sZLV<*I22jxbxvC%$AI#${(LBZT9^t?3arbdr#4`>hJ+B6Ky+j2ogZV^ob_vwl!5v9W&Bme}x20QX2H`f6p)SVD{8>~ku?(211G6*<GqhVk4CC~~07}TeTk0{cHw^DJ1i^(^djY@w5UrX6zr2*_x9;1av$+yU$DUBUmvdmN!fCswj_DN;-E>8>jw#kWFS+cvxff~0g^<-TPWCJPv=L20vJWXn|hETDw#4+tC{nUwb)#@bHY9Z)TyNC)&W}gSEcNtqI^pfe_$i}-`o#wS{!VWe|?`}4s(&*^jcP4!8djA-{`zZdS-~Z_RJ-U96^3S9EYilK?MfrJDeubb=SAQfA>aR!j=cD>t;0ay(G2ea_KgE6uGpK97d9K#=A68cTnE%3uYr6iEFfv{LjbB-9|B(;Cwf$G#0oL`O#qkmTdkb@j--z+Us*fKErTF3O$L=4BU&IfEDvGiQEPW(?8^kQF=EslMneh7f^>TIGIesk<DH^{j?0V>$W1enoZM@rrGnZ;>?XoESd3a|YvFG8P+JLlpmztdE1pAgM9<1=4G)CO%G>=Vcfa`{G6^NZXHvg^DOD?G$KLOE0M(z~KPjm+?hUcD8TS)Ir;%)F=5sy!oREl_!;D@Q<g{Zem<9Vo;N#psbcl)3D&h5;3nY#`R>idv*KJGM=cm?h&Qg|VuDhND>*A$hK+`27VP9*Tmq$48%bv?KtBL>t;_^Ua1nYEgMS9sFM1}K)N3J2Fn?WP)ED@R}p-h#K_{f2llzcu?q@s@hsQm<R;bxXZ&e!g?5*DdwBrCztx>;8#)-RTdn*M*PQ>)Z$QX9eYqH1v1!V7<=%DfPPiUs|v89;??K{@Hq+O9-Zd{}?`2uM^H*F)|JR88osQ{=26fKj_u#(oP|Mp%k3Gmr$s;k_gP&)<hL4RH@fFaS41ya|l&#vbYs@Hp!vv<JVg@R0Eg!mYb@u=i%RFyW6j4;ZF{es`ruaScWD6=wvjl9m~ao_*VNEK5%Zd9=_Otu8DuYT4pZ(%FG_aKdZmvWB6zFGS(KndAw|R(f%S-o?gAXt;$0ZSaa*;cW(nK80gibOaC!^Q4wgLa){gu1m-g>CjfdEBE5X5U!4>@EFzz3@LqRoY35^jxBH-pZ`9HtMeo*xSQDRjy-MADbdJ?=74c))1W54t30Q05`!XL_6W@98`_0GZuYGX+4iEBAsEHrp4JRu2W-X0zb>#P;sXw@+d|^DKzjlVQ{xfZ#*PoTI7TF{ABT&r@0HudKveYvRJhIGvl>dGaJcds@!Q%XzPRPgWt*cqj^SI;!ezXR{Km5%lwV_#03>32qDF0?^`7!)DC2*6BhWx}z&M%J7AJA6n)?*`;1P`S@YOI+_QGaa|QskumtK>|ib@kI$x1P-vRDpA$_4?fsUHiucft~IRO|DFgWc7UBfwDF69f=Dn?I$?U9+VW{?m#(Kzv%}oPIv0~;IY&i_`r2vdiZAh7(TQ;x#QD5yL@QVZtCio@8XS*+bsV8UP#p)53w%@m_g;WhUCmtv-`DzJ@x6eMd6uZ{V@spq>yPlL7a6U`~>{KPKObeBK(-hgf2_nG#tDuF)ia2WIiV;h%LQeAn0=fg1JEM6#hU2S=@B{Y)PfUQ&=Osds2YEeuU2&zeZMA@i`&G-9_^be~={xChE!O^k`$sb3VD$bEni~<;&oC&OdJGj{;8P%Qu#K$?Ezmsc%v<3#OlTA*4%=WU@Vr9J&ev^~JhW=m-vH+7}h6sFFIsvolBo*?q#yqY}b+AGoRZ3zN$uH?0c7<WdJSQNftHJ!YgZ42v&JX#BwND}GWEB^B^i0mI#9SQ8u?Ksiwc{SI}pv*8~E6v;&^7T?ug%H-QV%6)etSJ4c<x2IZ^?gscowFuvchisEg2lW8oS&B^(`89S(6jfS!g>MWsmFeGN6SeDpJM$jPcoJiGV~0u>yYJcHwi;bK5Io>2-ILgAZ_-8UOWZY$#ag~1;FUtMfY1NzBX{tZ+|7=WvStm%dbn$PWdS=<Nu4xPK{Ufdqg!RQH@jnpltoabV0(QT^jJ4-Uxlg94)NAA@zvIQ@;?uiK6zY7tL_%m-xzh}^pBy3YV|m3TbM$P%It!=pf0Ej>VmqUE~pFY-;A2j-n0G3qUuyP;8f*8VnPC`$I?mWddRDA&q87$v5;6uEF=~Z3yFV#L<5pIDzu8RB$9{x*Gtt<=msy;i)h!o2ZW9;uH;GX3bo*_w4GY#;pJJwGaf7T4o(X*YpPyzDS$~USwii?ku`7g^9KA#r_LA+GSpmoKG#^69=DmQ#jA8F*0I8GS4H`ADEx!-&GBbN-{BX_%5b10UYD*T%AH4*V)M2A2bpalC`iSzT+cCWErojMz@rgM#Lc90T>xz*Ti-E_m0_*JT`ifWOI5E>DkYI(Y$!B>b&(_*_hco^Lg6r<km`=e6*rK<J2@qt@ZzMnn=~uyw!550R25kgu4xSf7ggo5cox`&z)fitCmkzzZL+or6(i~WIEre!QEFYkNjYEw6P@;!1298;$(U;V7#eK1v?D-y0`av)gI1BX#4QuYSe+CdGau<O;#<m4KO*PavhKREQ_HZ~Xn+1*&0eLbS>{h^fNl3+bW@eYC~QqO#PIlYOG`yD7{9Keo6yH`28!9sJu=fMlkw_8VAtzf<7}SG^vYHuXueFZ)G|@8X}#jpt#+ax$e*r<i2*JU>~L)bg}bNpN-FVAA%Um`M%%3vG&ZbP!dp9-g3SQ+N-1s28^smUD{F=LarDyxy|S0IY-0j(n{}BO-~tg&m9C1T<imQU0ytAqAl9SdQFHZTNUvmS9iJ29$?6qL#qVIvH>+0?SVNHx#8j`Si2*JUo|+io0+E$UO}2zUXqW$Xs%^@s)34GOO+JNQMNS^v>K=b8dY;-xX2j}V8<i9qpRFzd&hu0j1I+W>uk@cv;;cxYNT=6aW@y7X1SSH}8nXyEGN%=^0!&joAt9MGrE)5DXiq1sGkz}ZkcvVcq@7W``WS7aW49zoX@f?!R<YeKu1pS;mUa|eL?WsQsR6|b3bIC37^inybPEq^hrz)`K$x_b8x3I(YmC{S4eet^D`}XG2f`M`Uy$4D$hIckrK^+_BE;l-tg>q;15FSg&~9WQGZfkmqZii7lvr@6nP0GRKH`D$+u02|-vL^WJ>u9%jyt&MouZ`&*CO`PBJ)`Tb43R-(cz)u${#WSxKvg^rjmB3yG$NJaTtV!7lWM`qIfC}=T7j4WBQQKwK!ZXGHL`p>4;vt%O_k8YO&{<o5>1T@sw9Mfm$$=K$X`LO{CbM`A3w0#pM)SC`ID1$&*Yqui-E=*?=*3%qpCXYM{JjW^xCLLCMOVsTz5eOn$(J({I)^?km(|TWd0tH~C&8N<5bY(IJdiGK^b;O5E%uv6%@TdSSA9F$I-)D9xee5Z;DmTn|*@2We_%1L5VI{b~SZJg|YI6WL{VBe+4u;IhcRLLga+mM!4@1s_o2ds%z}h_ru2D+ym_cbg|yFO9ap8o@2$%QROtC(Y7TJf0`|hoPXvQ>Cbv7il*Y8J8D>WRNH6;Rw7)r#0Yn@XY`Ysk%|i)<Q8l@5>w%b16H8+M_iyQw8-ArwWdzQUU}>pLq%nb3P|Q3Hcn3iZia1@!Bf{C`#F7L8L*(O-?GsEm@KZW?Ug4RLq5KRFZ&=N+b<fHWkL*X%)aRk%k%9o0(yaB%vlC2Cgb?TZM5CR5C?1xo#<lfqLGa5$RGz3^dZgj!N-AS86IFmAIoI1_zzIWvalqrnDuGyhD0}S>Ib4?oY)YI8Hc344mUDSR_@OU<chEGhm5=k@Io7rPPjD4L&B}uGY>04aZ(Z$@Tu20f+>87-&w`udeq$qgv4-FP1K3>RK@6liM)1a?>jC-GQCcjx432EN2`~WN1yZT&m_JCE%{GfoLQ3Rg5FRa@XU8d<8uXu-snVkccc7&`hRO{!ui&7FhO;RW*G8AZt|HL{-;m)N9T9p=z<fa*ftiAIU6N9%s3YR%NhzVBP?h)2fjA^Z5nRaqNwZ`pjM#b4RV?><y=|c8x+rgW9yM5P_;3q<H1D5~x9Cs$AaM5X(tp=BrZQfGpSAO46MnlV7MX*?oR;tw`?5WIn3pNS4caz6dl}E)oIu(xd~+WUTHM4XZ~oSuD|VwMjFXM9Up;ChMe^Yk(|=d7<LT$B@6c$93;U%5nj<KO~d*p_CUYTn#(=q0nK-lMswPYV1$NCVDP7ap0w;{*zF_WIOH}gn|LA6b;PK-^iRM?<!ix6!3QV1SjnJ4i>1CIIuCE7h6lp63|Qqh?5|nDPWF}JhZPeM`|+#&XL+o<wUO?JyQYcNL7TNJm`MZ3!-K!k$BDcOxc~p<;7<zm-ZuKGZiQ}oA69Y=7^dp*&N|BC7mN=rV^Do!e+`>cF2X9Qkf&X3Zxo+9p;C-P@t_E_iX0|Ex=4Q>fOBF0|D+~KI&#cT~HU)1@&j6N^acT{lTb`v+1D6{>`zdn)?oF5s_g9V1tGP%WlD(p9HIf^NciBf<&7nmdIzxN{S`sfXkH}ONfi_2}lA<be-foJ6G#Yp(jROjZjHUALb;(H*;Ejg#4|F&J=UTDn*i=ycJ4CJW_?Md@HHfs)<LdP(4Y0PRp4>BZVj)weEdOs+=T>$99f*6m!Hwg_Fd9%bz12yE)>az)7Nbbj}>{*vt`+Y>s%Sa8fy^n4HWh3X0;P!by!%dy2Gj7|aom-5l{yFa)A_pqw<hr|6(=2u7@p1}ELIMDZXJ2{$ZJJSanO!`hv6%KBHVKrb(I#cK5o!GL9)W<0+wmdMF|k{z42zc#4c$F79+P2m!xE+bUDnSxgt)tCasuY)^6;$=|x%>l=!SyKit0^2a0s3trZbCQkgZtjDzNA-(Q!bT#;)a(vXr54hH>Z7Lh02&RZ7|nKE2cYY=#YNJB(&X%BC{EipfJ?riyq6N_hCWh8U@uxQhctz(*}H7sh=q7k><?hxauQ%bMY^ei=i2H!uybOn+&MGbuE-XFMzDMQ1`K|8iN&`#@UfUJSOIR#{B|u%Fl&;##7!Y~kZg_S5e}v#I^xx1;mE=%UgNAa5h_;`p>}14owwl+BS=3<d(hg`s=aVB)-Z&SO`G|&*;`Y9e3^(kLRQNYq+Fr|wAGBBBHQY!N=H)}S3vzsuI{;C-9mi?w;8cCP1Y^;k8x%)!S)!!?E3JJ2dH7+BR>3I({*6I`-yXsp)sIUL+;Ox$g|ng<;w$$cd*28%%s|9x~-m*SRpACOVbV2cXS7wAicZNhuEWCX=B?e<o38Deqk^>Q^*t=u}VS_y3Sqzv%xjvz>EaG#gqjL?!TAeU?Y!|u8D))RARFcRJ;h*rRGWwmfMiQ;K1&8pHpD%c+)EZW?86}!Z>6BTfi2u1#AKPt-(~1d-<;ocC&H)UFAhpH{Gf0nyNU&0hGlx{5S(IPjB|DALeX}j`-mwG10J0eA?Jhh8_LQDQvcJOv7?EnXu(6;9#?H*wz88cG$3A9zm5u8_Do)p>9zu<z9;EVjC+d@gZw#Twx1^8r6n40bV?Wet?Av82m?c11#KJAe>Ea;}zbcMn$~PsCi}@uzQWNUUnj5bLxA^BV>*m^}bfUpy&uGN#*)*rcr>VO6uHMJ>*{0NWDJD?*F0-R7_%_CF}o8SWkm8>s!+W?&&U{(o!z2?&#Py0`dm(DLC57b$H3f;Ym{ADCw$j?g4g}NNQg}t4egtk#w@Ex^ow>Qr3zPb$D8&W(3Z<b3g&iDFYkc2GxS4=n1TOS1~!fP$R5=Gu$nfVY$JYcO93b+;@fbZi3YkEH%JJ>IKpGu)zK@uv57RwrN&Yb$j&^_puK%$U52|LI1BxIeY0uSxb6z8)K#6DxNA&2YRBkCeU@_+eYs$?mMjW><&HUdow}0?{3f)E2C};`W;v3#+EetR8#0s+9BnS(7?ftzzKlVO(;j8a$=)S1HWz6xIxz{4MX+~T4{r_qt(`Ct(0AX)8q<l70>WUL)RduVC_&Rbr(u#)5>&ag!YX#8jiBVdA}_JY?!tm^Pvc0cfr{6h&7>!(8m;K4<5QrsA2*1CB??nfIhnnJGA}Fv|Uj#wh>*s;D6;{DEed9IX86JThhfR-04Vn3i21wR9d1YAug?klZ(~T&<8Ei<Sj&~?A>FU7_ALUdPjLtP9iMyhcw~f&8707U`QxL)U@+ay&Dk$FyAK784<w&V%8$Ub+d3tNN~g7DA=^>{%f5pU79{~5n*~UhP;SzB)h4G_JrGdGJf3o*1dQ$K`Nd=x(8<o$-;#zb?E)guo`YmW&+QCPRg1b!`&jz<Eh%gHpEy5+uhkQZ7z;!Ta{TFd8&JK_k0pe_IM{v45QM;5FAMvhS*vx!w?(PB^bcE(-_chZ5jjW93?UQlP1Qs@4Z&X7<5@3DPvqK-u^}z<9HQZWsE^Xw3af)^$?(FrHoPBlhKM8gNnN}+^b=j?HGWmVI1zcazzYpnkH7kxS9a4Ef&TY%)sq{5(SJkYxor~N;b(W#~65ZJYGbKah23~rHqmDIae7*AY{uW7*|Q%t&}l#LOYfO!v&m26631K^OZ72%q@i!!|5PTkHRQGkA}e5z>X@8ab=HmrHrvZX+E3$H^ESJw-q+4Ef{|chIH4E`8#2h3UXwlUg`q-Pr|C+7_h+pZLsU@;n=tBv~_XV`X&x*C47RT+*%+kvO_Rii?CjUrT|Pb+QgH?ci19Yn=8}t_xx{cdDvq7GNHveVPV;<nA^cR8obGji#Bh0o~*9xNS0P0+Y|WgXQYvEByWfIHS(nVMKfgCpwh^Z9yBU6iN*(SQLd0@J5!B3>h34OMjGF+)yU-vIpr;0n&C4n>n+Z26`yI{qFo;1_OLD5m=p*u^A^qb@+BnmIx!0894EI)1kOR_Z!$CQ6TX*yZ7^9JZYul^Sl|0XPE^#&+<|4~$)cCBXPbt#4uvAn9%c}zytG-V!j8=&hL@1KI_G-sOh3s%6Hsp9N}}c8J55iQ9)hi>aN5i|+T}xfx2=!)KH0c<=`744>(v%%C~6*iM<u5@?PKofS!BWe=A;46B>kIR;Fv4J^0p-mJ~b}&w1%`U0r2T(XC_>#2|(48VP-AhawwRMyJk!RsKnx<${_$WTZvcE1Hg)gcrrH-3pn!I>C9HO;ZoG~@*6b@^<w6V-}x#%EGHCtFVyQHa(}c2%C>HtRlTe><zed*<-2}O?X<<qK`v)iOh{aJ7Hs8n#5Zkx&~V~yNLw_i)$KjYu!9_e7js9=Z7w#Qs0gTIUbbS3Mh%zppo(e+H6W~U=g1W=Vr+2s>&dq#%5|*xmK*vE?E~)~G^CnM_@Cxy#-$v=S~%O+CLL(AAafx6&i?fQ=zPN4di<1ZIO6*lf{hk<=<0zRTHrp<!SqmFzJN|oq{UZV$z|#UjwhL*5X$)^i}mW<R%hU~@Ha|4D$$v3i2jEN_(EK?Z>})2>l{}c_gP?$K*QA19*(N-N-yltW}|5%<e*Z0R(qB#ci0u_SP6Yk*tTcBfph$UJ&e#Mh@)U_1+TfwH<YbCJI;sl>d_Vl!3oaPYYxT&`)`EJhc(VrnlxNFtUorlNnuB_QrHPuDeQ!-40cLZ20JAyfn~@lHoz#H%jhj+e+jb1LUtjmOV(Y;E@ZXI=Kna^i{t7>yZqSiw>tH0t%oEewr5!2o_l_0{yiYWJ(XrFIIbq$(bI4_t932&ewfXwTotZAqsm-!+Zpl^fjg1;mgY7~Bpx{;B^s{mhP33_a3XcAyg>mR7?y6JNO*^rQ3^3L%vHG>u0jJu4&e$f!@5A?$w%{&S6Vfer4n;q5diNJQBDMWk4M0Vz&HBD_jo`w9}x3nPR){h{*ORLlv>{istX<gi^x@aOD;8Xe~=^wdlr5Q=d`EgNV|qOh~3h|B(+U8ztPLD!^m&LN7)`#Wg5-_<JIgQDX5eY5|leowzvvmXm^hvb1eQqKxZJjJ=0iWGc#Am?s<OfkeRb~3#UWQ>teuK^`7PMI*i{~MOi@H&>DD&It6q9Tj1u7Yw$#I@rgpmCI4TXFm4t(`uqbH-FUF!lj2-~zM>l>YJTfdf!O-{=jMD+PiINjr5?Or>A{DZ@B#NdrDVL`UTZ#2_EyZy5<L;E><p5fP-v*glI>A27#qB7B9t~R8n@zG5U{H4Ra0_T7fgS^X`#j0V4ji7D!j^snY>8`eZm>X<2ZGmtQ5^BO=XqtQ|$|dbYdI-5z4U|0j$u=7_VsBLA)=jrn~sV^)XK)`fPkFNV4*BTtVMy5UnX-I}vnxd%$Y3nD<;qz)w)KDNN+bp?znr!-%yN-R{f^b~qL4V){XA2Ks&sO$@`c_i0S-(%69-=5Rv%1ET@_Cl{CV1SoIkxSCpv3frMNtvbOzC4|e&dRrx+RMtfGXD#knwTRl%PTXBc>B~mkzE8HNt@)8QWV6$jSGP5(>~p^IRY`2E7Wm27>wL^<z0(=$DTs9@@)U&{%XB)$js_C|2k)=RhRPio^9jATd!A|7{uHs{j6Iy25WXu5r;4I|6-_n_nHEzG!9XN}`9svwMA@*@1uDI1fNrq!1*lZkw>8jBLN&aI$bE{Lh1Abo;J53L(<@VH@VH|Rk9{H1BK$(bPx5QS&OWjM4Jz$m^6;4bC$uERC#~kI3<$D`ry~4KN%NKbBDxL00S7z-m;(bn0A~N{vOw&05ZzQjZ|vAVru34IoqY!|tUG^71B&DoyyM{4Q)nOf!s*E<>~4er98h=ItWCqP*6b0Vtw-ri!Sl3N>fpjDY7{u&78)*cMpm=K#mDxe^ibRyVaqH<^TE!p>e^#saT0Vr`ESR{N601UYF6HOSB<l7J|6|~?*&(nqc8kE|9zA1-@xPJvuh^sHvp~!+G-j=(kmc-&HzD400$rh%#$tZo(lNc6i|S!*mzkHzdE_-uLd|3$a&|YLv_0waN6M>i25xO2YR27@eGWKExB%XW{;zcn69BwFYbAjW|f$rxcj<mOQwo(_a5stq;1DDTc*r>+e^-RC^2NiD$oTnA<bapkQ>ORvt^1D$c)|ZZk(iOyK!=i+Xpnvgn5U{EUBK8@;g1C!3UcWK^Gs&XPJ;MW<eg;8VXE9$a_zOFqm=YE9l2lC<t+ZgjfZ|LigXEbn4fTgB=3M_aRO)(s$PMMBTx(1V$@DdrUeOr>-cdKL#P<6-e(C9t2i5OJAx!c+J5n4NhP1s)E-Nyx8-)fq&0y1VI__dO%PCqV)gU1Rq(C>k>=WqhsTk4V~}TUJstWXg_!(!+-yIe1~y-cl!13_iv*5jKx1~L@zB6wVW#|SW{51wWy;q(adi}Z{U7qSSwUz1M%DMc=ugIuBeSmK_Mo>kVD}!Lm~M;ihFJIHMQ}?*jwgyQUkaa9}fJ*XF~sTe89KX?fFDN*l;D6fxD;Ird!vc*OpjbzIB05E;YLbrsh$Yp1tswK$z#z-M!yD9t&xSaajw|R))fg-FK#1Cj#%z4tp_Ft%M-m5FL=U$jY9WBMC)+WQ%1Xu|+eIgKQaBZpCeD5Eu43vjMf#w|?jmPh9+Qsc(29J4}*txrs4IF0g~hGKl~qGLb8IGyq#we2@Sz+D6oBBJ0(Hx)PZY&^jV}W<q!=GVHj?zs6ZO5Q~>0Q>UT=71_KH&;Z771+6ZMf+gm;MB!MA?y@K@z8Hmz0u+MnUx@K)#B`u&&KiNs00Y+ua|)QeR-g?S!4om3wMg4Q4dq&l7evz;iVPzf)1A;00+`oI=t~h<e=W|pXo7bFzlcV8^rds$Odp8+y=b^o)Rd1sjyDw|8uzi7+d7!Jzh5{pUN|B;06Q@YAi4y%NMV{05uJnqudryhVcm%rV2F-Hz}|d;WlZZo_l4xZxqNy5Q=Wy+LgyhmL(3CeV(FL?OUkCU0<Ki|E0tKbj9H^fEX=bPv!y_5bU|&IfX{47G2e^vm%%gK9kOB_!~GOoYP2THzF;9XA}ilH+*87}&>qM_IoODH;6nf=U~9ozKko*Er&8|7a(DwZf~YNRLN09ucLH(6Zg6S0<kFUK6OhW%Zq$|*Tmf=vgZWFlBA3>CU}<Y=Y1e8?>rle=$kKu>69u)jrrOf_R2Ru3OB+&p6FziEZD}J?Z|X0t19V>jdQ*RCEwL^I>CG8S+wmbMs5fUUZOiA1LA^O+Y1K^PjHRt8lZbaRB|E&i863QuBlBV(kSQ~6UXk!>eb3(=9Yo&w8!gAn4tdpP9kG6|$yTNq?O5U#WRia5uEU!421bZp6^`T#_=d!BK$A8ou48M*bYOy_DjKC};~Q%@Y`pm|MVc>HT;HdUciUQMRNvyQrAKs7EU!R&lE4JQ7E($8yL2aPSX>9Di}$&%@y=rhZyUC;#z1xoBmC7C>Kc(^5x+%zp^v{JW`meRV&<v!+T*KC@CLzAEFYFDMeZedo{$tmz9^|AWSP<c%w%!uozOOfj$%mihYe2;l8W$-P~lR+$wnx_7*6)62+qi4Z;W6jt@4CAzT@4$z%9w+L7hiOES{ZkZ(v<ejzWpPI{R@safpqb?h5?qsP@#R7WS%dSGRDl61+|MHr<UFhm4miX9CsnI^)JeqZi1Z92r|Yr)x~l<ovtIZBm7Sd3(UDW{7^^v{;Dvo+sh<7N#*eN1SYc<WvuEXA(2r^AQ|q0GSEm)X<bm|DYP*TA^y4`4HoT>#7#lnMc%4a67s-xLx0&17k-PL(P+r+3au=!dO(oHipVJe~oBa&NdQQ;Vl1x7#A@c#2gYcPpnstvlPJ_I7bnDNN_K~^Ms_}@<m9chdL{i2B<MnVCWTa@=4TDYn0qnAMQ~ffYY!O-Fq}Kjm^E8{1C6NM|Rm8h)v;IIwzJ$xEc8NrrTnsZEqn~@8H0;vfCruD$t`Qm`35Lu>Ng-uHY|O{=EEo`SbGU<<I}QKmR@2K7cz${*!-(hr9fF`SbGU<<HBX|AT-2C$;_k{+7DjZO8)=BBIE84i2~M2^cwk>ghGYM2=7eu2MobsT{zZ9b7)S4jhJciGujFY2G%*13DU_JPY3dIGz^99X?XvpAT<)uDQaRd&1i_uAR^D@fD$fSY!GBTa@3zTyhkWRy#CD?-Q*hlZr<tt^hYv*PW}!m1N;6F~h>uSz@9$VVcD#fwT*QbiK}FkFabdX0I(Ik(Gnh8==Esva}{#d<uvbA+}Vv2U2gTFx@3a$bb@qU=AuJ8o0D5UAF}jcQLAtZpcS9#7<eo84ro35u6KbkqfRxJn|46nlsmoD0bxaVH?pp_<|^|i3T62W@(@jTtcZ)1+B8@Yc3JdS*NAxOwukvt0!pRX!?zvEv1B7gj~Tcp;pQ=+_7M1PA9TfxPDP$Ik&tUU~P6~-JelYWwD?>y&ARVS2rMI8;-``;}0gsJ&daxaJ5UOxZ$D}tmt@a-G1WrcnpKs;Ngs0l^MLAfO0iE<JpRZYuNFL?Ae6d@m#J7P_i4yyS0>%&A0&(Z@kJA)!7G>BCc-0cx+oGFrrK(eMV?PLE}4c{}3?UtQ$~>_Ov^ZZH@OQVfAJwwq8_f%g5OzV7ubvGxroF&Ms|$+E%7CQ6cx)v8bje+LgEs@@kh#sMrN`l5{ww9ls`ffYJ{5&J|qVPgf69Dh20v=IAz}5YRJTW77@TrFmQc*`-;W>4GiXEhQ}>W#D<clv5IH>x8EPp;ZbhJk9W+s}?k!uNR(fQ0)t^oQIp946_IhWtSlCAFWjB8dfY>xR?r0;XC^x1-rDuo3aRNt`MGHxHh9b4A?Fq-xco5=IZsVrPgw#^emwN3Q)s~v!c3o+4VP+#{qcQxDgg$^6j|ePI5G2>df|IGV<5@c#=FfvEOtjMbK&UP!`yi88B=wE(Op@d&=b!`Ejzwcw+#aoG7*z=5@<}Zh5Q4EI~8{t$Cf4L)P74A~NPoao&S*SetBvJdoT$Ga==}f!cS_$vP!4XVo{*NtAJQ@_5h#0D5hjMERA`z{fQO%I%ZQJRFq2v-s4s7^n|39dwAPfn6ui?1c+l5`v+NjS0A^$kXi|tdk3PG8^>0V9FCa?YA<*ldG-@3GCDZ^d*{r$<XkJM4#{m#Iyes6`j&23~T47*zG>HoY$zJ`U2|j>HEeR*)lc_Qo;umys<+YBSl-laNWQF5oR_@0d$XnhSLw&2r<AElsTYwBcz=fiJeZ?MwqlIs5$k{Hi9oZ1@)&9#}#xugp2_#rg_qvv@~mSUVATj6s%j<`yJHISwC_rgL&-P<^XEC+k)>--JBGjbfpM->zp^dl$JpD`e-XmOIWHpu>ao)w*6&*&GpdBwl4O<wb6@9_J@G3rk6wZcj08aZQvLyoyXkd5dYO#?AvM-tQ}=UEEN)4+9_3_VajZzoQBEDZN72Lm1&2QTi`9V#RIyO$1B35G?+GZb_dK}mB!Q`<O)}}-C8mlF6uOlI$uVEv5r3MiOOhXxI=Px(q%MC@;f|z8hf}bDWky@AUbO`=ZU3GkNn|wZf<4~VN*E@g$5a~W1SOvA2QyMrt|Pu+#Tl-Nq+(nhu4Hh-8r#=TYC99feLveh>?Qom>UjB!^7?`W4D1&G*TkoF_dT+6W!4Yd5=tm26GQkz}$U+q`@O0#L2iH4akt}KJ*Szq(j=6zj{h21?OC#;{cz%kz`^kE&*FYx|qM_id84W2_0Kl&}u}han+H4i)t7(y2Dcd(@SM8LNRV4WA<(_nQWfz#!DfFHjfO^8Ec??HFDpYF`Oa7couFgdhIyPSWUW=Sa~-H^Lek<d;HX8h$<K+ix18(NAw=~s%b&`TSg(OlSB|iHf11m4H$e%p$x?0Z6PskW+_jMWD+Uooy8MStzy{`I`_*G%ORbMRH@LCi&aacn7exrtRx974F}5oK}sNYLlfb27F>yPT9SxS1FR@II5d$!rTJ6rH$9NzDV(9ca-gKv0dmGC_L04v1-W7LAYsKi4KBfp8)bN|lO>{ZC}JCi@QYF{j=R<eLXyVH$w&%EA5Y0l8W7ie^jiv_%Gj1{H7{#{%*>WJsRe9=bi(T$w0&VvA!UO;ozQWxpe!g0%7T)dbf4XV@@t|j%)g*4C<}@r3hTNb*$hU;9goMhUu>Au=T07bIv;z2c*p+Ikxg@CtRtMVjUF2|0p+o0_*hKIqGN;jicP3wY}zDc<GBr+>hi|i{Fswy*wTK%HU;e2^kB?p2Ld*$ux8s@O)mG*uq^~7+k9|fvmY^=g$UW~h0AtTuG##^f9^jYd4jCznmptRbjLo}Hpk3I-z$(Yu@jqE3)o~@#%3aFHigm_TpY~ea+JB><-dyiW`0E1ae15MP*#1vQ`a2xT_hGl*3kjzdu{iV^rRIY@Ibw~|DdF|=XQ6stQoNNS+H&&+NNQ-F^AX%Q?SXsEkPp|e~v&_flDj(?Zro^(byHbevV+Rj!kv8#sF4HsyV>`mXc-C{>zVW%Qn{?Jb>9U2mF$j0osSQa9<|>aH$Db4Gg;sd8<Y(QTw+1M5T+_e7STN!<tS!B6)da*MQaX90EREi7Zi?TVw|)pG*W>{*6?jv27LBlA=y8QV9>#h0?jdHRj5|3QxY0#~AGk8NixjmiScZvmxeu0sFO{_2t^#SW?N}v4#bCGPt})s49G?EPKWBUai3ZQwO|q!Svo<O^Yg03#IiToslZeo9Zg4uBn_u++5ZMVdSIQaobZ#!yDyzq21-KJQDs=?7J4#t~cuuZ5h|n;06AE4<8DDFC?Df-B#B2F)2HC?(`yb5Pn+J>HL)ho`LQs$DP1emJE7&>7W1)Kojs51kD!YCh*e&C{y_a;iu58ix&K@B|!ojfG45PA!Wl<3mIsr^NE3XYY8+9f09BY@GahhWj8v|Ks~sjw?}jE5@-%y3e6VEYg-3e3NIAlNqDi^K5cfFP9r&7_*?-DehSU77zocmvkVNt+YL7zBs|0HqVRF>Q)pPU*D`1n9)U*SQD|1_UE$ZQqDsBMlh7Qz%Ro!bK|8e`n6Wv6)<eOR_169huV5$#-{1m&l$+tZ_2_hrysir|_c8pmXu7UB?jurT1UFCJ-c4PzD#5VM!QW8QvBcKQB7}U>b#<)*h2S=^M))ancP$(ldo=4)OpkH1lJ;6_vgmA4Ikb|v(LJ-abLwBRZq}^tD8<&b4ATkFEogVumR$GbOeWOY;Cl&rM!cZxOd&1@P57|qFS%~D6nRPfsq2oy<dk61iXBf)R=2-V-jbfWz1bgo_AYjTx%wH8s=WBOEQX^fFXypq%8OIp_H?Pr%caG+mzRU0yu>$ofzL1y<>kJuX6H1&xV&^(<eCcdQr+aGo*scu$xC*Xmu9n4lb1HS%1a7ze;~H09j@|HqcsbQ$!m}D;*oM-jq<|Xyo6qfYo}G$RVl#NR&s2+YUixjs*;$xyWQ;G2_2SU$0P-JXftMv<_{yb#~?(L86KKbUUNxU{)*x8IigLc1)CNYt}PztlYKMQ(Of1bLUXVI+E>nP?T%tJ!@NNo+&Sv;&-jix^I`ItDSTZ@v{5nV()B-sKYj+EPUK}XTV8&O++P0}WmS9X>U=9;FcvFg(PFM4b#e)rA-230*60cYn%D$0k~c2}$S<;`2Lp5A`cp;m-Oh>72tKtZJQp(0nmS2gLv655wv^c;Uy@{9>Vpj8rL)2fUX9QDF!PwVeK}YRIUD0DIq;6C3@*wIYWK!sfSWUosd(08OQp<?vP|UpDC>`Tth0$Y-1s?P{$=@>-{4;eKhfDFhoWvShlbW=mTuO%z5VvKfWnqCR^L-=Ziy(qj+OS1+B@0qjlJ|l0COilUJ3}Fxw<=h^IM*Vo^2W{!?e9kIyr-;Ax=^@rxvwN#GPbbdXGQ$*n+JmRuWAx`S}<ff$zr;E~o`v=S2E;v?-13@YHK>4p77xUC><45Z7ziTK;Rs+~ZD(GY6x^?d%?RIY){N9<%oBvV;}cOhFV$6R4(}YDnykbBR6P7^^)6<AUGE)9B@AhMt#zF9Yi)M8iod)&1bDgP8KE&#rG%q*%0l9Dh3ktI<|E74OS#u0Z%^Z~XBZVmD!<S!MuKE*qFT#<8-eIb*<KG65>v+kYNJa{zkh_id?DD)yDh?sFS}HTh%Y7^V|lrtt`@Wi_yjFSZSAxTNFdZyg+{?JoZM-J{H)Zi5gKdWK3gbbpnCEXS}XxdEwMhO)lz$hO7yJnqJc0-|yWJUxf)?OhQ!VE7P~%Od%KkhMslaGY(8^0@3ouoYw|2h$-80|?);6MEEYv=<~s=VdPh+8wGqHvpB3JgyJ?LYq)dgfliCNBO?fbR#Bn0u?H|3)>S^LKQ0IB`@;eh^&Fd_rg?a&2BXOXDWzHjW$IBTK+g_gRLOa`HAgt2W+3mjB(Pte*{FDcXKM9%8*>J$3}ce8o89uT9C%wjm7VpVJ+1Rd!EW=wuh5{OJQ9RE#>iAYEYsf6NAe%<}~N;t?mt=dsg>MPH}*=chIuh+pn14R<a~Ra{f*zyafse;h=G;RcrX2&Rq<sQ;CIb`8y2R!kC)1KiX_QwF=<`BISA15#tiqJ26IRBwkRt^KVkq_x`6L*r^ebox#e_ah`X`cjKKDLRwX?Uejw9D~Lx)2exAT-2N0YW6#{dc!10p@0Icc^zb+==-84NF^g%3`}&hcy^@FsjHtmbCmYn+BoZzVKDMqEJ>pUtCJot$F@!yq63MGC!iLQdB%yoB5Ljz}dl)~pmc&42D$iClk(?Q1nUgwFV<<C5Ys+1xqdlA$I8?MbgxadZSVw7gJ6^IpB!R6-z!M#zwNlugh=r%S)3cTa)r`||_kdb*sGX=8Ta~b$8e+5z5gnp4bBN8~HAMH98KQa8fA$OFFNe4SYWb=7Co;3T5rgFo8u?D2yX`f_c!|sh*J9S99?PACSro@(E17p-h~dLSv{i;!{R%@Q&tu(d3~@JuPpt*<mqUc2K(V2RWK>hEP~1%=$*8_)1U)5LOhqG@D5;xeh|3WF&LQ%8R9a0;71Z=3zbGr%-V#L8f?cQ(8cb#aG<b(V$OTP;!YCQ@z+(gMHI2*E)}1ladrxy%Yy@(to|lsuyYD1rxZv8sx0#lO(~09=vi1Bv{WTVVhTpF54*#TLzhf?Zz5Mp^mduOB=(y`Gw>>#5GQHB@O|up4t!>a6QwF7V`KDxj589jQE?6_U#U1VCckdCokPR@lKr3_&-Tq-jT;JXi<?L{hN+^lkffAgt;Sv+aV5RVNP-=EE+OA@XoXm*L_@20`h66zpuMzSo;~ZbQIIin9Ubb**`m6k==b2wRuJ3#>X+dq{X>Z=qVfo5suJ~SaEu2$6y$9mf-QwR*hGksL?L=E$Zlt;$GILddcR6xLIqKzdY#X(Cxy(o9K+E|y)zuqw^pL7vQ`M8IdRJAC3x!}6l*#2`Dz|SRPCB{i;G~mRA3sGY3!iB<?gUC<4BLZp!jEr(KSixwCe(tyeM+vDbG^!Ip$5Itg1&xAsaQ_PuPrF6<(dCjessMctLvJoIK%<!rkdd%%D2}kpxKNt$8-EgA599vPhn|+^UZw8*x2aX{W;%0cPJ2hihKfWo?thYGVOT@K!Q6!AQQkhSUQ#8Jd%K&2y91v#({4LMcIF<$%2alWMO-6kf*_$;i0EOH`{<u$!!?W0q^v{#p}$SFuk5c4n6GDd3(vu#VL4DNs}2PxTSL3{2g3v1LY0e;tr?V2etvsj0thx*{Me+(gYZf(d-~NyLR@9250wo9aa)>c6UoC15de4EE4bo&KMAQj<X#Ep5a-p8USbaIjy0B4?ffl?Cg!;?2errQ%g5+Zu8-qcX;_pLyjYf5C-NpEw%C5H0(`@@jJSeD~GlOutx(;p~0S?6|$Wvg*Sp-l!hRzmAAsdnHa7YsSw~9CeSg0v>e)R4v{^_MbL5hwcLFjXJ5zF*K+iA+<YA;U(3bUaqxBAdoAZ)$F<jS?6utb#i^hBtfPHVT{=&yVz;46>7t)fr-)`iyp#g~ZlhaWJ3(!PR0B|EK<SPvBm34_xlc89fnIKR{Z*!kDo1?cyO0{w0pHb<J=M9Bn<#zAuw|HaWHxeeJrhFXL?*i6ITj?a<35VM5#x{ef;ncl@-sa#>~XU@!PHcE+)%TpmY=xo^V~a|KiGf`3_8w5*-*eO_t9Lum=nO|YOh{xY*v{@ZPLg!fNdRMN9Qx#JvAGW$h=U=V1mmnYM~R(NO+k`p>0dJ;?z`0lR{#}nOqAxc^gTmmeZmhI?=|Y1vI29*>?bYC6X5Wr>mEHfV7Nok=%hzWV1`o9oM(#9V?dgrh81?qre9I!41dQwGG2^xA$77MJx@UM&hQ(C&FHF&#JL)kz^B?sD~0-b%N*g4R3oW>S34jF-rnxrO1RrbFz!S8e^GGNU81cS00|)87YdDvK`)V<KeH&8t)3+<6`9FQN+!?Pw-ksiia^fJYd+Ze!B-cMI`=*-mQS-!SZf-x4ip%-r*+-MSuG{g}jMg)<QFJp_#kTOkbQ%vIATBuTe{Q+{4gHEkANUYD4Kjle_y~tAXFXrdG@<7JA?j=zrp0Gq`8+!?BsKX;s08uW8q-<@pJZ;oXx}O_@oyNkOi6m0}BLrkGz3Hr7Nf9yEw|z*zKwpZuNHYbGMe1KY6H30^E^uHo)(zPVZO85k%jHQ6o8q_9TIz+Rqx03(cP|52=1|GMrew>vzV-vYtv?t~0WNIG5W)n<p*sD$iLypr7qRSBtwoQ%G?w+{b{9TM2w?cJJB9FbX;1ONGaa)dj@@5mE4(utXt|G)yZlGoH#M#J+(FTP%#OW<u?c-`;O9k1?u>aLfBAGpNFUYp<a_}SKzm!nJ`4IoRVF7NHdxv`Y>Net<$HQqsDK!3&c;e9IDMhQ&cPI4KJf<9-G80<;$kiFp2Ayz@#qd?EzL4F@sZ=T4It7ESd+QfU?{g5qd`|Hp&w@r`7qbc@N^6RgIwFSGn)ITxTIV|Bg3oF(NafDASwT^Q*Y6U#}C+Zb?*WDbfo8zMx1#vc66Kky%LUAgj*6hznv?8SC`6nI+szzXb#~2a(&S;R8Wjktu1#LlF&=xd2s8dGU%tMQCv^Cy$%mv~MnoWeb2OP~LBG(c}Tj2pI*8`m5p<YMS5>sLTHXfU%#4LwGIu}91rc!9iO{uu|R)#RM6OG1oL1(^o3(Oh{ZG~NyR6!RlY=r_h-)>+BB-#qRXsohV5;Q2Q+4oDx(D?4aE?bMz4Hx*=+q}OlsI7~g)*)L)R5V>%Y^UCJ-L@^gVf}vFW0#tYRD~+R2GiCOu%SQjR8R`J#5#*GXQ@jZ<J#3_%1bH`vk+Lsc|57KmmswaSK#Zlta38w)-~I;lu0ARn;w~-Xi0}wDKmEa{-sAcNJ`F3G}Xv<dThHo4_C|cCzPZ7G_Tsr2FTb2xgO|fVXw2~4?e`uVzG<Nk)nZ}qpc@FGvQ*@r2P*>!x~SIWRATzS>4V%8%A$W>V9E=%>6u!fKp&QT0N>oHnZ%LXdV`r?<h2;k+s1mB_!G$m}%_{0*%pBJG=@P5+#HL&*q0jk8X@lWk@)^Tg;2&(RKvd21iTgp~VZ@g0`S7Xqspq<sHY^%iwoL<NT%Vv1`leBzxJ}UEa|?_U$I%v6gkUQmrp9jZE@05#Y%XWxCthTP@mM00&fCKJ@Plm7p&b;yLSQ|5`+hE&J&+d0)3oSU38pqMl2-a_SAZ7cS8&jV;geEQPeCkhY*LXbaj>NLvbNOCfD3q&-+jv%~a^*PaoZ>X@aGkND(H3Y`B@XIr6^<>JQ`w9Gv^=7H>3ort9;JH_k{%AF?C?gPg>^Hr1!pj@VPJhOQ$O<h5~4o`*N((whvWZd31vzmbJiPY;|FBGC?1diY<@1PmiiVla1g&^!usA%0lw<l^)_dIwZs7~<s+I#@z)FpKwI(N=Or(QaxuDjv7`l%x)_9uF+CXZw<0<Jd6qc?JOsu~}lF)WSA(pUm+VNX>4K%HF_m~eZ`s%&YEdY`01IJqvv5<go}3=JfFT`LH8GFcm1Wn4E&1PY2MW2$Q0sdgS;LO=1BoI(jyD--;^fTdffo^2R*a62!aX)SkaLb-G8<R*R@$U(4s$Z<F|m}azM!Dtr&ntL<-_)y*sRZ9YSD$A9(EU*(_D1i<K$EY3IeaY%}N=@PpP^BZANLrP>0&97b2&eVXzKh_v->fZTWd$W_8ez7jK0pA)HJHzXM#`YXp@A%DLtdcf1WA4z4s_fH#Ppl}o|@|H9A1y0*|;LG89_Y))qXSO7V6r^dgq&J?%E!%{)1p_fK){8dBsiJkB<x(bCM@>E$;2)p$phl-}C$C_aj(EY2^F{#<)<zd=Bb(&oUI?yWH+-X6h}X`|e%AQnb20=mH1~P&xGg#@fFIlOLhsA_4o?Y@orUNPH9eafsD+zJZ6a4AsL#eH)bNm|QF3kQa@PH^q7_9ckPq)28>^jqF9A?mW@)-hue(=~^3JS|X$2T{FYoW{@;O`fr`ovKaHm5FE+92YXr;OEB{gnw*e(SoMnCLw^D5OtO}C_6a;}B#c`f4`8iD74%Lg_xh>Ab~=Z(8MhJT?B}t$lz1FCBYSLbWNl36r%nUgTp5-dvHaH`I`7Fe>Tm#<6s%gW<Y4tpV(haKLS(SnbAFcL_}lbQ9LH1C53yv2=Ot;Sa5hJDoh#XMl-OU!4{)W<mo#`Ao>m&ROwy9FR?{8SzHsB6>M+<yKc{4PO)40o&}J%urAlQxWG5?YN4gkWQ#**W!TUMxsf?E|W|VJ}7?6Hy1@aDB>9(MF(-oWbL}SQW=pj$k$ku;)MYmg>z(I-&e)gbD!!Xx(_2H^#6I5~)+;tasO+X9z8nArQ19t2q+CNGNY*evXW3?=)8|S_M+*JA2T`kYA^B7*-_iLZpI!`?%48B>rzvm3BDwssZp*N8fj@!U(+5`@A5O(X}I00syj~Rxu=1vdUdv@Qa-T$>i`inUayS~ZgTCn;Kk};h06bWv)!zHjF*E7O!*o9$yL8FCnxWDIAPSla5y@2S*f$LO0WeFX~zZI^N1J{QSx(q7Ta=>gvOD0gAY0ealGja%rJG$mbS{DbLwn7C*lJq`6IFj`HPs5q>Z3j9tpZ%=4=ESO2S<^YZW6j{vIkLcuuaeBok!?<g6e>D|TOlP~#p}daMJLYDz1+b?YC4{$ceW*#%$A%Ps8h39jLRIT*+$mQ28#-U4dz^PC0p+(`4kzA)B7&T)psdwzDq_iy;6Blt@MAC6pB}}>`SSHVxm#u5sf1}v>bIrzcoSi*ilpjklKj_oI+L{Xbf>ei8IfEZ1RB9@sYR1EY1#IxcxL_G&T)YoE+&DTkmq~;d;Z}`*JWS1_4t^5zSOk+z7~kwaJLYZ04bEf0DOQzB!WQSe#(HE2`W1V)-s|wT`$F9nWUYIk2M@J<d6?X*_-|pLIJ@jxd+v6G_s;vdZFh!Mk7<`t1y_W@aFs-g~%aJ+}n#%xkHxmHC6QTAn}iv5_uUP5wPGw@+z^PlGwTYEMW+3@T5Fd*~|9T0Ij9KKs)Q4{IX6ol2rxL3N_dLG&Zk5;t>{7ZE7ZPo`E$q%-8otq`=E2L)0p9&D#p<3!!RO-qN(_)`pSBOhU?3c(P-CPM8-RS0%Bj_3U}H6a*+)c(i#PU}Poe{&x!AMQ3vLU0@>d#6&nT0w=F7_5G&1T%-J#x1plV2I>1W-fGuAZDT=eg@@2P_tRPopS5a)M1U#QeLIvaZbOIpFvN-X72IKjN}B~R48@vGf38E2jC-OhUG%A0aUf4+-G*3EZ$V`{U?FMX6^_>PInvb!32gdgAQpkOTv+%gOTk??ZIqmrHGFRfv1X&*iwxP8C^x2iT1yuHZvl0;)!x72X_&hT3(7{#9d4koJrW07PN(GBtqaw9PL<QOLr3W&ijMhmku&gs{5nhR<1zm6ktM7$sLrOa41~`+u##Ia8Pk^D^Ljb3QY$Ak)8U}@kvi^oN|r)(SDB09?WpF$D6jaGDJ5<*2)XrY>QSl=vG75$^qRbT`%*q)A6ubk?fWe3xB!CJI#2U-xUk-B0MsJTd@8uShTPBufvKFUuwbn=~!UD`5%k5@WwBK^}A}e1&c@y)C<->g*D5o{B5!LAi2StcbK$JOr=!8Ao1SU2cGJ9&mPnc5wV_1i^>*dU=(~CQ%Xko8>+P0>X(#%$568PCtoW{`|^5uy}VvtFRy>`*Z%@jgC*T3t<Q5BHdE5a(y-CV920*(#c5_LKcn0@`LiMYJn3`uBFlM)eBYKXo7pLw&TG))mM&T?&%f_6+-R2_>*mtrUl)fY)L>yZf%Y+Ud8ASzv=id&qjDqRW&0p&aoJL*Jna<1$Odf~_1NuF?IB#7hGBVI&MM@vJafCw;)%ND4q<}|v<5qJepdv$|4USd+^tyR1>|l^cFnTCUYmH}3ig>K@-`lR``;R;4fjDA4fc)PVSiXxc!aea?$mk_`F^k4C>@0+Cg^vLoRyOH!FgcctgYBZwz?g{!gW+6%58K)tIS2I)areNG0-iw)@TEST5Vztk4QM6%M!;#?g;9{xoV{yV3Vg7nw@N|e)durtl%E{Dh|<@Q`?+Wxwn7zLYGZ^Qfz_*bU?oV!e2-uBlN#JyOTy6tN69+{bTs<qxg@0|D*Hw==wd%KacXSAU~m={5&eZLKm{G{zx9wUytg~NA<VB6T0?ezWpkGiv1L3P}hF*T&?RrjO~6i{TIFuQrCYHMyBh(@hhwCKdy}8G5?i!fOY+6aeRdT-ohN>H)8y->f?t(DSkNnvHOSOmlb;2^W>vqSp=3o62A>%23?e(8b4lV!t3MLX4s@&mxnZ*mx5u+b@TTu?;gv7G29=|9ESB^E^H#CGt*%c6;#h&j(bwfoV}h8=EWXQjg6*cvs#`%?$OG~`w+}RVnX8fR2p%>;Is<zyO3B&EF=~Z3yFoqLgF7F(SRh5$_b(yiA0jPqeGw;jI+2XoGxr%K(><fBN@tBaDcGW$QG{Q8IPeV4)P3{p*8$xY6}McbJ!hT_s5i_ZEI;dG?1}HE=?)!WU~qE!sU)vAhv6#@N9}XOq4%|93VK~9Dh~@xgIgT+Dv*HkHL{NBVYRm<;1S3*%pF=)WDKut)-T0?XTNliMW|`t_vUuwe=m-SQ*wj+|`n4x+J0srQUQ>j17ghgih9H<H-*3C=^mMA$34yu9y{aV({*rHji}roD6r9W@X)WmlR)BWJ#!dj-;{4o31UBDPGaGt$M53`aY?p&sY!TB%L!&OIP6}OQyWtpEGUs)-mk3lN(B0>{Y9QL}f<NHcVFoKgCpaHU|xz*oGZ(jM|twQ*o7NZz{W;^0tT#W6ee)jrzul&6x|Q2SPdNvF)02J3HsOJb&{OiyGS1f$l3Uz~AhLNeI{W%^)FO-lb0hJyHlH!MN3`iopP3wCeq8B&elTBtc%#rAPuSn`)9^Z<U=#0zWNEodnwNtw92-uIP~HyoX63OG}UdHob$l-V!9@t=iI3BvydmnQ4-M9D`Jogjp#pElmQvRLj>R!QcD?Ev<|M<Z5wCD<uIP=XW&pNJy7ffrM;nRY*Wf8|jgdEUgj=Xlcg=6*Usj(l(YJ32JFoNvwb-kX)0*s=z{2brR6hZuLljOB?8s;BRNYEv*g-aA|El6426CrXC4!X-z#6(9#|>Ntl&lphh@pcJnX^XlZpxAhE9&3D9NLBmph0E(suCrAq=@T3r&r(rS|smsX#Iu(UHs@JkyLE8eIr?JN@P(#|5mF6}%L%+k&zF<n~8<cCGu9j6V4_P*|#gL<CNxaN4r!zpiloXXj?J)ch>T?NHHy0zfijEkvuaQn2!JD-?gg@$>E36Da_A(;0SruJ93#9XM}<Z$3uWMnAScDh@$Z!PeJMt5b;ofXsNyKlNCTW+`gQ=X*>Z|UP(NGv245(|li#6n^r@&C7XZQBasFw{a-<R;2R?*9K@&N+IxG)+o^vu4eMJSU4%(sXAhP3PxZ$2ULUIzBLO-#Wg-w~lX#1-^BB-#Wg}>iBe+<&XA#*te_8TM{tpr2H7W{`%P!iEI8;<g$Y<zu=2irTylQFG5>4>RDDd+|4QTVP>|zUbJ^m`V{3I6?XsH7U&~zGs=yEic$nUJRVk+QqZG{>9&{hABbYY@ouZmg@jwAHcY<*irSo)!P{hna37j%lbYxUx>#a=Tq%M^5N=>nt`uPp4xhn$z1$*r;l@3n-K?0(N<8yf5qho-x;2^<t=1<SY_mTp!jZOIw^VYgqELv#D22j@%!aloE6)M<aCXI6fP=8>lZCu?6e!F3B$3&>|3Y#1P<Kzx?%%Q70D`?H=QE4^{=H?je<4HH!M-XSI;)Z0s-oHXKZFiBTnc);!O8U#``l5w=?tp~6>f7WW270jvAW{j+FU~o*XjaLPR9igbDNnH0avICnlsxh6ON@%Yu5<9(rwKU4{iYnw3-yD8->@Luv0}Xz3wQW>!0F$S?*{*t+?MCim7zi8-TgOhkC;U`Uw`Wv>D4)AET^z{7vLo7g;E5DIGeQh|L9G?ofO$@;wc5?xGVv*3#Y4VCg72>9l4)Wc&1DNPpgm8LG$4{nd+D&x?t<FC@>MSj1A~?tL*<@3}{jy}g@?ouE6`F}hVvH$2C_zF(M&<8{o<3g`;f&#VwH81wK!Y(?hYjR|I^zJFEnV?qb-808}yBqmSM*&i1Vx_QK9?K=>Dt7l?b&nj!L`O7mjUfjyO*D)>IejJCcx_*m@{$Gy{uX**R7=Jm&>Yj!ibMoU7#R}t(Ki0cx#-CMiCyB;^!7*c0W6Yx(ZL(26EEY6A``*FRr%U!29dzRbjI}VWUL`H13Q%f;FvjtSs)BC0IXaEHK~%3irr)z^$A}vsEjQ8`37Tc<{Y@k>sj5~$1yzRXl}|n{*}wO^jr_Q5c`eF$_$=J?n($E)f6hDrMtf``zlDZurEzvRsUF3#JxN72d<V9h!}x$V`GBk0&kr4h9qIoa9_$0|?E}8=1CH?{)ei>Dn<o5B4(sRO2Z328fvWNh5mn_~&48+k79CK9_%-LNN*oMOwcHwC)pDjszUq~q@_?#v<EZ$ma0QGWUlneWF<%vaZ6i=s-1;p9uK^g+DZVQ7#&>}#{M=Ze3V~iMP=(7N_cjwBB&Z!g&la6J67Ud8k5wAH=u90X_trx3=Y0Ua%Pe=Tu8go@$b+51O0Y9TVr(m`+K)LfQ(HUFNw&%Hc+Xr2kP6vw76iwnVM|6;)A}z~GPpDsRWXM%%QKs%PYfp)y-jgfr)2VXCUBWfPjXw|`>kj=Q_%@`INt}(-zB+M?;8upzI_x|I>q5dIaWm1-A<TutLVODjkSqp8?|}9NE}`ik}WR$H_hegOJ?pSW+S3M@o~NPMTWEOeM=nlGBVF{mzH?!jN8sYymgbjB@mB^DB4C{8D4qp3o{8lqiA;Zv?AWYtX=P9;-gF)DbtSLWtO<1nNt_!8(3m39=4mvVG;K$20)p`k1R;zS?t++#_~`rWM(`xy|B7t7Zo>i@#{`XsJQv>^uaBzX=(-&kLeO~O#DX2R+xA}8wMs`(PoE<mo#tCA>t-Uae{d?_ov1fJ-QZ;$oTJpi32+8L}s}>#62u$%@e|aL8LTXPoC0oP1(EZsQPWJxSMR2QmGmhw@bVJd?F!k*7&}WVQ`?u4_;<$MRkPOj1eKJ@K(Q*tp)2QC>h|F!F?InmqC3Q&=<jc8OWDGd>O!(!Fw6FmqB|Ou$RI5FR0(~oRXi2{&kq6ecWRg18?J$?nZb90;Lp)xUR{>sg=-*Mh7qf7mOKfR(0`zocr2S8$DH1B#ma=@Lds@cm@v!-#0rcqZn~@@auwYY$dfj4mJmQCRy0hhTs*+#itg%scGbSv9@EAFdPi4vS`SfF6;MUm8fzYb5Jm$adssnM*vY`m+$}vow*q60Su9I8RQfP9!kFOQ&j?CEfGFSh5@fmcAkHQQ|FG>63MBSKyp6Bd(tMl5n#HH)>^4GY-5dP*nQs4)aT2$H(L|^S0i>ssBxbf#oP5Z?ljjQ$}KQ2GahlArO{vBYYf5NhzxnZ3aieIWd;fuYI8knrTlX`ITf?1>&<D%4Va>fBkZ*cR>+c{#|dZaZ9=QdXk4m-w0QjT24mkfWd_Th{sBSHucH"
SANS_B85 = "c-ri}NweEX(jZ9e1c`-Mh#jEWcg{|eo}Qkb`meP0p{;F>eVVzA&3_*fK<w@j!OX0xT!<=5NrVH4@bK{6J^tVS`al2m-#@?n@?Zb!|Nh_q_1}Md`{lp>&;RxR{ICD|@Bia}yuJPU_U)H1<bVJ3m;dqp{_FQ&zWwsw-oO3w{`SlJJNxnbFaPcP=P%!W{PO+hFJC|3KOet;`Sr^V{O$V#`2EYbuiQ&0{P*uazKSpZ_W6MS@#FjZ{r7DcU)KlT-hR3N_vicDhxEXYUp~J4^7YG)FK^O_zCRxL`u6kfapUWcUw?e=cRtq}??1n@8~^QXz4P_^FF(HD|NH*+gG^(8*~j|K$NdiYvd@pVpZ6OdAHROQKW^Ly_Wj2%_y2zV`Q_&~ZeTk~zWwrc|H`{Gm7kBfzkU1i{!@Blo#Wg4kB{%r<ljDiem-uzabJJ?x_;#6+n4WTCU4s#ACHfG`||b6r-0$Fk4L`0{qpVW$4?%U_toA8{O#?>=R0}Vm-WW`mj^L?dw=_U4EXzo$*=3J`{J%o{`~j}KJ)qh{zJL(c<9U5w;wzSJ>I{P+}r!-<Hq-Izuu>Cf8_gpc=y>p#`g2;cY5bzz4N}^`S@HBvyJTie&@c7U)PoS`Rxn4vp@6sc;@@t+t)YnZQtKNSBiQ6{PmMQ^JTsB<L$@e&c}+){W~iKeE<2r-Vwg@@p$Ir?R_PTZ3TX;ch&)XeE;(HjbPyG`uiON_cz{&@8g?1vLEXsKfZnZAZxbW__lrI=SJikU2b=_|Nr><^BX*{ANP&%gHGn#HkpsdWPbeMmw-pj=a-KkKh<Y`eEsF~+n1j|K}3K4`0|4-+xE<3IzN8-{P|;D&<)XFxrzRK`}Xr481=`UG5lOdAdttm^_d^vzdzpg<NL37^4{+JSZDh6%a`{bU+6>IhaU9txb=Qt2jtd|_wQ_YZ`&YNq<;PS<?Vy#miK|(H}!o=U++}??Yp!@`!jcZf08>J?L3&{{i9#+<oiu}+voPS&!6Av+ja!Kt#5m~e@S4q-`5e`-}d(HoiSndo%`F~zJGlE&fodI-g&(3$B(yna6WH$wEhIg_U-G>&o`d1f8Oc(E*ieQe|`THf4~2_-gtZa!r!=0<>zDZ?sx86Te|c4nCbn_=f~q^U%&tQ_PLMwPAZSje}DV(F7W8}&gbLKxA!mf&i2gD{m%Q!+BOEdt>|6eY_~q%Kj^Iup?5~P-un3R{>I;Wdw<+|jN#+`jgrBg;vP)lvFi65-`9=$xwF0djl29^Z+w3HLErWBe&<foE7pE|`}%{T;L9cozpb+Ne(UEaede9qdI+#@pFh4ciSUI8(8sO!FYliW+nWr#<88h5_VwEr>09L19d+v_`ugkF4MTSZuu;$Zoy+o*{k}@E`)BXV{r;2f$v3)(?(_YACzF-rK7Rf2w(|LpRWf{8h3}8A5M%s$*A@hIVW-B&>pt#uPha<tS}O_P|Nr&-=eM8hm%jb_^Xn=D*U!8?p8EOY<DIO=*Dnu>yi3zNW<S1st~B)a`RkW;boUqC(f1&Uk2~qDx4t}x=*Nnq4MiVcKi?k9@%i=FJK)E9=i}$&|6f1e?zG3Fh%$_iANT!#zw>Ry>$a2Me*W_I&^7LCLD*rdM1ANwKfc_hq<H7P_traif&W!l+@FsXT>pFD7xF_tw}(Eq9Yb}epAXiw-udKol*gSPE7Q7T_0I6cJ0JAU+sC(`iVpaA+vi<;y(`Mddgm^{-lehqcrfX&pP!!_!zXP0$CroHzyJ5^&pRGIcxiP1@qNE_-_IXB8XiA>Znr+ae|+$g>hZ!=Qhoh-=UX4VaCy9Nz4i9x+vk@z;MRQ}cg1t%MD*6j=i}CW+28Kc;PX>eKYl#4vv2Pog2wO|#<%rbck2KA4z2s0Oa6TSgx3A-&fD*U_@DpZfxDbzR(0dFEc4jcS>zm$>sZe>;hHZ#1Q)h9;JT>qO_m#Y_3~>kH|!c*0q{g`OxH`ABw5kXZ?rt1OQzBt>2KbJz@C9`SHg#){rQ1I<Ni}G4W5iCW{6aN*{^>4y_7#bE2vB5&mXg*Zu+TFS7ZMex~%NlAw4tXKGnbsIc|{0e+#5@OpChhhH;#xd0yz!OOQd{WAr3IM(qv1I7p|w-K-$p4!VEecrv8J0OxCdiUQwt9dPb+YxE~QmVCMqP530U$&HwwfSn~$$WbK1SOs*&xhELKvu$$}X5Imig$TJ%=&Axb69`$WkjV}Fy1L)oNrK$B>Zm|gGKIwZKV|lpF<Lo^NGnyqvEFWF`)?h9diT11H5X@lCiIw6j+oCI>)UV5u1E*>ua!xBN{am>y+g^Y*||srv+c*-fqbuThnyiw6b0Tvy0en+Ns%0dBd}0L=zhh+E;Z#@UVoFfgqKwPxZLKkEl&c!JYUC$cx;PsU$j)qpk6>PAQ{L#SKTz<mZ_`GE({dZBB}ZSP%cycl8Hdc;ZOq`sg{5$a9>tD(0SkWLw(6E6(_n99_YdDmVyk`FR0w|7|>&<4ZN}t5hhs(d~ozYhQGKxP$;1}XQQG(rNZcE%C9Mqs=V&(e{m=fAlhQev<VPE2F{IeVFCo{N&~_A4zxgIbR{FHVEvMpcq0M2LO>b$N`+vFmjX_OsSBJ=>s6w#0THDIB5UmHwv-I?+doHuT;1#l3J9Jm2q-0rN`+|xY*_{ZG-?*Op`_vhKt0(n6|PD-)O@M9?S<enpg_|B+Xxf4Th5s7RB=F~17qo-;jkSn5ofS4<m^C?-CFVQ@<xvL?EEc#JU1}y`b^a5)hgP7;*IF1GC4(YQc&e=i8$0p<S){-5o1FT<}?7zPG&8$oeCLbj>Sb>Cl(5yoC_BgB6pRfo0f;zkW>=R!b|IZdT1?Ol|Tl$lMTXf+LJ=?ld5<LY}SGC!)-CxwBbq6Vb;`eEsL^YAI&AbeW8wpBYh|m)XB~V^y867vg8@aIWpdvz#=27V+^)MI3!ciJyeQJgi=$KVPEH=YpNn9bXRE9h)K}=q07A)&GE?W1vulDmxSn119H&_DRGrM4M>R_mJ&$!`#yA0+&I{zr-Ko7w}W{BeDgBKW@5-SAXgN3r)BKhYn4&1>|*%1Qu0nQNtDq|qA>lCX=*XzbZ9v;>A`vDys}9(LC7;VID*^a)<iqQIrk#-;N2=yQx;XbC@kpUV!ok^i5)JY#*xehrfS8S1qR>43|`}*^IkwNARZ{luEV@6^Ki{01n4M;@-cN(AXnJ{Lns4z1F%Jol!dK8?f`D2Pyk|DSDT%p<2m1$$LNj>=zNp>PWN}O458qFM#!<bdh*%8&!D^i5HU{SQAJ_GwA}}gf5Xg>fdS!+IAuUrRE)U{XvFOqvYeiK!&M2QdU>HnnIOpVP8xNBNIEamC=^7zco&UILF^f?)F~B<X!dp5jZo<n3j$O>@up5YCf&g4><SGED4uc+GRcy8iDp@-$$r!<FcG?*uOXF&65Wgw-AsX66j4V;z85t1R5PFm3rzS6w>c-tS1k{F1tQ;T;Q4Pr9(k=`ias8lN2bkDb8jFDjB{GIc-Ar?XJn>cU1WLD%)7_D;q<}~42aGFVFBBc9Ra90qPFv{V+4vG(+6y{5!F&gfZ1n?LKfxCINw&W5o+X(8(*5cc)6Ra{WXh_F!EI#|5T_tO#nsSN@+z?ID9;YfSCY`A{D5=oR3kQR3j&g<OtA}jW;Gp9$k?VmlI^H5PPywhai9j{H|66h|_Z}U0gWqyJfi(vb*4xMNjqoM8k&?x?O6G@6e}iOs&znBR6!lHqkz_L~pw8^jw^^R@y%NYj(4^+KUa;P}o3?r47_%1vL{vk?5|og-Ofwi%Ac4()gtT`J;t$ZdL*QLF2tu!X~ZN@J$0-G)8sNW`Q7xX5eM3pcu;|hl?5|=$!kzDmn`m^5EoJArQY)i%(O|G{zLpO^JK0cN8u+*V!7jZ72tw0yD?F&7qn5%E>z*C!cd=Ge@=bzCHszqE39d_Nzm5Y)i}<4lnIPTHS?E2o8jL5sti#PJZ<T!~HDlA^fjYLs*)JM>7`JqxB%4x(g}i1-J=Lpz|jLH7(!9Jp4Vsj?ikK|5d+w{^Q!m5c%8X{Hx~n`t|keU;o#Yd8Ku~`giISlX^#iB{$(gRr%c-%&!rQ2OrqDohzCl9=N$XM=)sEaQZxn@5=YQYnYt<MBO1>KwYOR?<LMEpG)TAndv&pzNbJb7=z@;=~10n_V0we6DYtO<i$<#?<|Taqxq-IztiAOnLE&gszt#~_U}Zv&VBPDO^}&{XgyslD3Sa-gD%`b{5!4IxlwA877kKazqWA#)w<vb@$cw?v~QYi2EK^?okkb)A^x3Ct6!%Y3yu2bVvW5-y?lYj2}EpK&%r|fTsEmkbd?hKCf$M1{0F*e??5MvesgY15nEP9XCQcJuYB}~Vf!)Gg#tx@E8yTiU`o#aOxY6+(L3qtGj=&3_VwkOKAhD18)Cteoq!s1F8aiICzKFr7l2r{16ARV2L<ThmAqO#WzGQrdU&kLZjCTC#Ze+(S8F@jB$s<Ore<u88&k{>-@F^1ebj(_tbAH`Gw7e>qp`4FE~W!eS7n7zW+HgnODLvF;-u8;Ih<5K5_QoOTmtwdP14Jit#=9dH0A4R;R6$gd4gp1pty_@Inkp%gNuGHn&Dxm%|lc036Dh6D9s`F7sx*iB)T-?U3;B|hIx-OPN{Q5clD4sJjexfdv_iOlC#nsfp-QBB;$j9{Kp&$l6o5l9V^b2zrTJ5Ij<6^qS`7=v6>wMQpwJ08ZkX_DgUDn>H-x5SpwM6G%%19(H0g8qQo+(i1#zR9%M&Um?62jOz}KwqJh1Tst4*ood|L@gH&da@&)n&d4c>(L3Ud!vHde^)+;{zLD#e2fBmWdQ$p(>|Ia^~0RC7qdj0eD&%fk9ui`&j(X%s(-e1uVlL<zCyb$fOsmp3$Y5s!J90>m`5Bxt{hyQ2!c<psd8fkN%_d})@5#Sfh3&tLXxN8~*g-JLnMPP`BwRh2P5fgH&LIGidStxphVEjq60Rb2ixtM%(?j&Dm4p97%+8i#zufSaS!YLSr)KA9vTI5h-p$L<LZf61J1iE(x7?LHI;j|IXh+)fM$O;rVjgb{7aXO?m1t|)XwQ9zh48u7tMi-0SAU;3^W<iF;!89bqCl9IOtGh^4Od3)plx)CZw;g5*1qu_FOrjr>^v#o@LWdDBB!!+cH3d}NJB>0V6^0Cn#Vvq+N<7Zg%?#~#c}O7NXhe4m2t%7tL>hibhvaE^X3h@@<C!ftBn-xzlu}T2HyqiJa6V6lL@T1x*PnlnKP3m`qg3UQ#U(UM*gGjaoW$2O5S87{L&^t57FJg)hQju=hmr-k<b<|ye|aqXixVzB<3Y`-CZ%Z!$7?S{L56~XEf>fYu8@*_xP=<W>XKb*RziE+Ly*h0$nugo!5jKu^l-^^ksR%5R#(lmd(sbn%~W{e-VsG4k$21EcI&Fa<(%_g3!%3Ym)*y&C`pcQ*@GRNy&(I#sZ%+-!5--Hb^`@?ASE#<2?}%-d^q$UWv~juDwGXgZY6og!`$q<SUh8esAySFEk3B^U^rO*HR%$PVL1?34oN9KSYZzy3=bB_gUjo|*MqMIUk|<>{5L%)OE(}u&nsU}D%O)Fj;v;dO3Clm<Bcg)P<`7Ppr@)69-t>m(r#@GK!Bd8L#tRVeI@;c1?US-3&aETgJ%rT%L2AB2j~-XfIg4|^o2P<52S`pVt{^ei~;)I91?8IAoVL$`T}`@{HH+#6XaaBd--m2Il-Bqj+_9vG(eRn&{0b0)wLNeSo)&C$h-kfa%>o{;yOt*`RP%^Td-eh*_OI31>@R5BXeP5{7oSk8rVw!N$T<(z)5X8+7mR3`pQ=a3@C5qJ4pn1N;Z)y9dnV*P+o4rjJH;kzV5Mv)J0d4NgGf2+WO9hd@9z~WYUHSskZWz+Worr5p1dlZ37AFmvFT`9oWdV{UMZQg})ChmTDvh!xVCDvNhEz5-ob^OO7^+)$z0fTrG75%$h=5ax*(<3SxxbQfP4vw*fdpP5`ih^Ha1af@6MqF{ZIOgYbeLiRP5z4vt_}Q_5~B)*6pZmu8L6z8uI~>k#7T&IU{7JL8te!P@mnoeLbePwZ`!6-g+2d;yvoD&k|jAa!bfQa-A9AFU7TRM&K3ZIP&U*2SAGE|o9Qrgs3!E@(e5+5l45S(mnwg!=+iys2~~)ee=^SvTdpZ);)fk`wG`I_vW01+8c<g*crQoU`k!dtsxhZb$(Htz>Jpopmc}Ts+lT7Z5pWXWbCr*tJb(-Oi@7?xgLkOQqHC?yM_!vCVCO{tTUUWg+^f?5qpvLrQ1eBTjU`zq2kSC$?J@_4$wMtUEL0kXSoOxst;<t9&F2jCI!S`RKsLF!#>7rPNuMHX4U@{8WrfJ1tW4CIplnyt6J(<DtN%xz4&kLw2>Z?yGVA3+Rso;&vlxz1UnLQB9>BKx)0Xm1~v)TS8hd*1UfYGMVQiRb)cRVCHq6fT%<PpKC%}FLpaKVg>b3>%~n_5ChylAgvdVT<b-jy-0Ela_(RsZ@rjt)xT)#Mb?FlwO;fv<5J&x(PKcG){C^1`ggZpq*eE?){Fn{){8o1QjF_bFVfO{UF${K0a4d_v86;eqiP6gXQgeucw*$6qZ^@NKxpg5klS};Cn&8KJ09o)8vtC9GS+%=J!fkk*l;hbOnC=$wst~k&w%*Wi`O+AwCq^n-h{PY^aUWe^<qdTzM~Lny(m}Rr%>xfr8J+lUSwk9)!Fz3^e+cGRl|InyWMrN8qfiaf3lb_+c>9+IF{KNXtz^I-pwiRr~U7~$L*)nzMI3#7F8(kTlGrLC|eH<qCWfm$BW>t%Bg{q0<ye?1pE>Bv4>QF3-n_I{pbKcPLO)hLO))iA8Y8x3i`2p{rGqIk#nxadEGw}F6Obnf)Tls)J^xc$Y%&d;DH80V-K|9=|xdeHPJej-q}}Kaylh>%_Q7eP{8@{8?)CprTz>g_;ZfUjC1TLme-ybGO)lDkj_w0W5PjQ{=sb-n(|SO=HhxJT@F{HA<ByBNe9!5^**}b%x%)ViSgAwL0LcF47bDDI*b1QnWbDKy4yasDpv4*QbWRXC5I8590(kDO4dqTtBP2ue9?(ZIV#b)V5FfIzS^J$e5ZJ)ATWxKS<^g;%2HjYTX)nMO`>~NPkj?^p2%wYonZWP(H1%w_cEga=KWhUu~{#87_TE+XNgf`CuenKatMz`r+AB@J9C3_&jTNfXF2yvSLJDvq<O_oh~5v9(Y1f3I}>YvOZv@hvxE;2p2X;VR4W~6+C)Wcl$P!Ah;uz;L4NXJZ?_Mvg%2eZ_>ht6LmS(NVk_d0E)@8Qp&u{Ok3b-D{+Imd0S#q^z2QR}=Jn(2NBUy`{TM-k#{^=UEht$p+g5i3H{Wf#R&_UTs=vEH0p|kx(dmI7MV~P<C!(^SAE!z+c}yx)f!G(}(1#bu3*-gzn?XD?h;If7C6E}^2N%M2PN=h)f&jTu<ct#X7c~)quqB%HP@^WsLade%({S$~CnTSPnjj1H$zL%`W??ZG-Z*p~6Ye_#Lg8s5(0*jkUOT$*4Vv%PY@X%i?lsN{J`Pwr*Q-zw0rlRzveps~AIg{P?t(9}3&hl;{a}M!6jt83?8Yq<N-_HiO-d*y&5A&q%f}@-^mrOSTeP0#YJwjo=W?ek-g44pm#n#djpoBwjy}$KL4$B04jID<joeJaoUZ6*DFhs;ANHj9&xj=Rrc&JIg4m^<MCk#X5$P*G_u#hAmHDOMhX;j1T&P)a0C+ze;KLUnlyw3$rV&uW9MyFlfk7`dR$qcXB=zYD&N3aP561{qUL-5OMz)tPet4hQgj(RffGEJmPK6I&(a7Vzc0K=(PP4asPESoVdo^S0y||ja-?GmlyriTrNwmBvqWiefB|#GcuE=LEdRN;-W`v%vyszEv$kd!Sy!iw28Al!;?VmNsJ1CYxt#j>g(&K31OS<U~d1m55gFMMf@!>G_g2t~0OvxGu7l|<8q=vg<!edfIo4MSu%8G)Z&DV2bAe*tLj=2$>tczmXWvsXaCmRdla$x%<3@8V-)7ltao@~WM%@>sO7Y#7kkz*n)ApSfq#y3Kn=fZ1pkt&4ua}9iTo9xg5Fxh(hoTu)$TJV{Us<fH*JvAzOYZA6wrA#&;a;27;P#}`nNttX)_)H=*oK#$ESD9=>J{HJg?J9AlR-Wuk=QBz2f0n+IOOuV*w`$P`9m;c)f5_PkQ&H{D6y`mN!)V$4KoqWx!U=0(vKv*`+*=!w>zoz3Ba@AJ8WJWOsk)CVOt#=DSD0)L2#k)OY|rl(VX`f-wJ+RcU6CbmlijBp0<v@AB5-E`h1;DNl&dq7E0vVu!q8BFEV5>^7)7QZusc1do+os&z8piHs9pi6rIZ;xrj*LBzLGm9B=FLcDP84Prvwcp64$wq-)A|ZNGCfWipFsl2cfDe?~`>=sXcFNmZ_@KKG_(}#oy-WH7XYOmA#-Q+qOKXStanDj9bh&+t;&!)QgRb7d$35po-4b6uV;%Re4mLfgWhBVs%u3Nui?Yda6!Bbu27BfF|fgh^~&R%5+NV0>F2?8IO&UsQy}`aK<ZCOTodjtEB3=D^ji@@es-SEvdKb<VA=<tCrQsk%bmZD#!^woR&bG=_R1;U7=?cNiNSW6#|VMT95F`USJ1<vMi)6)~-?X4rY{X$lCL>mH>C$WU$e!IPM<3EsokCbwuv&WHMt33A+lO6oy2JeOYEr36Z!gVEqiTzay<R(^y(PxFG`Od*CSt2RS0GD>jJ4M1B;1`^urTBDqXTG}V~5L^`@rVFPpT$nv0<7_3PYITufVH7Z_2dIosTeu6H+My&7xaaYS;nig~jaPrIr&*cjjWerY1Ij{qrbzI9Vf~&I@_TMBkrz5=bCy6bR2eCeLgk{xO;uGOnSKdVm(c77;Ec0}=-wj)qR#$I8Ueal+{<z$cI@F6nkE#m2rn-}wr6a4LcXj(Y7aZHDzi8zSx;llNV-BIY+V#Yb0nix&p>`%g{qmwimdr%mT#`e!M8tsXQVkK0kkWFhhk32ykcAJfKPvLU0flX)GX4_aJNv@}6pV9Kc9>}$^=x~25LfFJ_3#RZO+tB>$1qMyX_HS#SdkI~>KW}sVo0!p??jYq4W=Q84ty8Y9mz~GPGEx}rGTflPNP0^esmw-T688k-H%8Y5sp9xt*9=^wh8tA-GGpPVes#E`-dlke|MirX7cauGg&mvIz)vYCIQF@GAKGMaZ8&f%W4j1Z9*fZE>wAuXA&6T!kfv(uQ*{X6w1XhfcZvUSFmhC1K6G`*&gh$65AnVFn~FO&C*hBKz|e{YaXT7*y-`|m<@fbF8PIJV4~`<80???gALpi9Bkk^?_dEpX$y^`=Fz!p9_o{pn9`f}3jaJ1VFq0l-vmWtmukrDYM=;K3WQ;j^q-u4(;#A#C0XcWj~Z5UG+}~v+>Z@fGH%UYZif7Gu3^7n5J%G>a#IMgF$FD0Op=nc-v#3pv>j4r8pPGW@ht`s>irrT8^1J#de1l2dK4w`Y;X?{CXI`(>Sho|iD~-~zszhL#L0w-F+;9Hdox^r8VG}K^~_0lRNpb^S*R%T?4RN?jdSaVco)@V{Zz#}tZebIn=pH_g)KgI-XBzEtyVF>2f~RiRu3HsFrMp!ORs=##FNEC9?S7L+S5nQ@x;j*AADj|VT+HLA5~yWAB}*4&JG{G`1ZsOA5xN<Guz<9k?RIZ8+@E)nHwTKParXRRyOF#Y?$#@RBEm`D^>l8BqI4n))WHH&cei+dT8U|_~=17I^fO)%$ajQ%C!|~SR;<bK*yTUuw9{3-3M&*z_##!DmD|258_Jp(2W4$qsCPvAH|2a+>BR&YR9@u#m8vzl!A}g<{?E*Z>*k@@IkON4#+h_mdnND3IQ{)Cxa10i8KL}+`uTGI+ZnbX8zB;IJjB3P?V$hikpQ)MedI5%r@>7Um8$i<$vJ2GIK)8<SP+tAwrAbA1`l8o;B(6M+Ky<_#mrZ8-*{wK&ee`sepi<v8M3}6*a^=5ou&jMe|>+^jnI!4BE1f(=Xa8i(xr|v4_mFhJ7@s^{ip}vgqt)&r5A!36jC)CXVaJS+fW}8w_@TBAvuE84c{65?g^uYGGNEr`!xnnN4E>OM2rBHn0t+TAE<1=V7hJaODtef*m+@)Br1VcQ?Qat;+SVk-${7utzZiNdrro+0vs~VEXlf(}e~c=qWDdeZd+{WTtH#Snm1x;@b0)+tTO$6a3-Uh7zo(RE(3Lg6$pGQ2aVk!nw;m<GMN21-~AKY@i*d<Tj^?eyLY3v4Ew`Rcv4*>VPuC9%#E>3s{=CU;#_KuQsqm0=pKl1jM(1rOhcVU}?#y8I~1!m|;&hYy46%a5lqM%uF!Ax)mo6^|YQ$e8L$5yGl;3Z`10Q&g=|^leO%gkJfU&^=)~{aI)k(b9FTHv&T7NWon96I#F6SYv+?`?3*G94bf6JX%w4su1~lc98`!6Iv23M=v6xITma)c&j!4P7$4MpNHhl=;oRHya*hJu506PHbVCuUqB-AmD~1idYy_WSbz~i2_b}?0>pbw-ibsb{A}6$^=yEi<|B1;q7@y$E$O9n`de%{1&jnnFaiuYt`QXOL$`yeeXLUMb5pm{`F>}D*;h7yanvw|A{g~N%`@5$D1cb$R_8$rDvTGs3@QEl%@qDafSE}d3(+C@$cw{iUUJ(b#Gtr*O5Xi)Bp!)fNU7w%+Gjr*!Qbiy?`SipirCIgCc35QpNNnlk0gSTd`Gr}Ym`r8CDiNK{f|jdY$kJNo$bwDmM+;T9pJ}O;72fP-lXAR>Fu&Qi;rwgYzsQ(Sbl`gMr=oCe&}T@WCKBQISil#NF&-H_%{z#3tz)x&CROlr{&w|HCr%xzA%S~GNhy3OEN7%_U1(}G)!8Wuf+$XF{;-1j@QmjTmM7t$ePDw02<I|uls*LgZVo@Rlp68loGRt1CNcVP!=z}2?Reg<&W`TEjHqRvhPJ+(1053sRpTc04^J*cdwzD|#^gEp`*sVTgXbN|kh$h~;VHig?Ln{3!RUetFWe)YV}yTbGEC!c9SiuasS&RR8%<t%IM}9MnoVzi;*-oQTmU4$XdRISJZl;p*unGZM^^A8zPPw{@SIP{4xR~NJ9r{Z7F&42dqYcj>Ql9ZC#PW)mhe=!vxO%$J+|;Q$?dX)C$4l`_+6iy|5fnSljFZWi60VAwS}LaTQAa;<nkoFoh{)nPttQojIZbRV{Hk4v3D8rG1kSigU^}PVgpapAwoO&hRZ*A!litRtl(2Yz!>4Fmbf*(Ho!B_&+TZIUrsv94k=v-i0>m_=;XEQ-PI<cYijnC{;-^%(l<K)8T~{|`8UDuN66U0kLA%$f1AglDL@6$(q%1#QU1=bzGu1|TbXaC&%Iz@uzvwqn+*7W0_=+(Ua&7%71k^_J<nbqGdt}c414{%!5L`8wWYfk+zalX3}^7r|Lx$yKzI2sdU?UU;Qk<ePL2g7#kHU2WzXA7kEVCHXZ0ks+tOy5sJmaHG1&&m1@lU)Tu9+ErSIJq^{n~If=@}IY`0ZY_`D#D)3OHxkU~blW6DzR4=)+uZ!ynn13C6$7K%*dD2U+k6lY9>_q4kJ?SnW5W*_sO#6fd-C*MY%#e(N~32h=XTfz`M;>D10vo_3|>$Bj~Hl`e%hk_E|U|$}kL{++Hw%q0UOdXm;^-M+(jS)SQc|@rpd*-3vkV(a8)qUon=K0L9-;{y&o3i$PQ{LWh%G{$T)mFNNm#^cb`4ak&E=v%7sMl-^^r4m(e?0LJDFl4#p^Q&6R<?k2?KF3cpV_$ku#WysvryPWg!rbX9x9*UVDzEW&7S(`L!@SN@t=5zCT&#DJmlZ3c?)}pwvQT|Cm!-iSodnlg^ohBwzT@t_7Ihyq>>9(oH{Y~8ZJ<TQk3sGg_*_EhaSt7Lm%_FFzgg66918s8OS;yf1o+9Hk|n)jj>AOz;iwSt{he30q3>A^pBH`S53~gcWZMMARt@f!MYq!c&tOqLUK)(pl}>D`9^m!mD3#DV_J2?xSk~ZsJ~J5ax0}jlo{R&`UU-h{%1j3UH>rX_^7$k7gfEWU(he;|131=DDwLAuk|PF-r+9yFAKqf`Ki%+cYZ;<AYKqJh~Eg2Fk$JR^183lu*0EP5XW&r{HQcV3326hRP1JmPrsu4aYRBU33KvE(JJDO^q6!P%amh2yhh81Ilodc(M)zeWH-^43a42NdNJo%n}(hra(<}Ylj@?KHfgn`k2vNy4{iXu(}ZTAK%10NZUrH=cNsH4MRMayJ50+m57#_=#uMg|G4>YCtysZ#Z&M&cL%SQasRbTcg~7ELJMI0VG(LmCX>S=uH#%@alcQ&YNJ37dZ-e&=fX2Z~FqVvg7jWbm0Vm#h`H&A7JV&5maPp(tA|C=L3ey}OEWpn=GyqOq{Bv}$04K}_K50P)j~5-Z41Ofg$AblUWPldILlSk04;J8o5t;`V`Kt-s2f8od;2y_l&4clIwv4Ar&^Cc0U-b;&JAD&2gf+epz*~>9#H$(n!r>lilFh*9SfEI_qf(|sy;2=I2{>y3$=b*THoJ-OT>zcX)~1rQvy0MD^jz(NIx&x13#OML=)_nmVeZm4#K5T#6VZwCcS`@lu`9UrpkYoPof_G60<x!ck}p@$sTITYoaVC?IBiHqIi_AGpr`N5zLh>hm?qI7O!^Exhi&UvVbqo`f|h4?SzURx(W0y5z=|?$f|!)o-qC5}KcncGY+7d?UNA417t9Oh1@nUWv%>fmHFcV6_-n%$^6GdE<i??6HdZn$&|}7<skp>A{xMUYa1TFbIGifHA&==#)+n&Yw8wZjlls`w8&gU*^}83pb}=TEZr-Xwd~8do*PMp3wceRh@v(j6sbMEonfRDn8uG$7RW-gykL~W)P`hZ0BhAg*J;@k7m%B+=ijVpG4+uT)skmqLv7?TjPXy7G_*g)^+>K_@>Vy1PNPmGG5FRzwYvr*Br{|33K&y}KOEaR2R=|&CSc-JS62gJU_Kr_AvS{4_er)GV3O(<OmSB&?uyg6my$yP7C$Jt{H0-eplnn3jm;xX3As<i9uM7Ct-YZO`=aHuZ__0K#=Sbk8@MDfj&lO+FggmCwGu>(0#}s-#i?c-@Q|P%B11;EN5<UA;t~~abM9;aDxPUz-(eo$;%+SXKdOpgCMIRIBxssO=e~hE&y}|j(<}sfw-B}?~{IPwhI*Ok1VD;FU;9(zQX!jT;!;`w%HIME1tM@-s+sC4v2~R2`(>=D+^BHh+Y9Grur*>@r7<WM7bg+Mn(;P3)JjS{+2hTi4Ldi;5l;N=p;vF|Uw$rmBeGHH7^jsgFeC!NM)>>9W3!M&{D_OnaQ_%fW(7Gx|09sS-1VC#{0tgy6JV0plxC#+^n)EeSBJ_CH7h8$YGfAF6s;s1O)B3912AX!^gHJ)1pj~QUwHDBxe5RQe+Gio^*|UOn@j6QhI^g3Mu?afl)H&cN5fGXny|99&)@^77jaAkn&`6360!_~e^{t>CuwWO1rY!tq1x*Bnu<LMW4>+t8ho(r6tf1+sC5{zzpzJywG?6uI*J+^%(pxKNK2yp9nurdv>kQDYSVwJumJX%K4A7*X^XOPX3%f2gL9_1RY+M>>5<%;k5~+cvtS+ORMh8s~R;3OEEi_?u4f%`~n#LkefekdR_P2v3NUyD+rIZL0^r3$WI(!QHP(B6CJL=5PTmi5RG^Z2WK(oV5z~eZ=?O3?wQO4SqX=KyC0y-ORX;Q;cP$70e+^yD(-`5rqw^&D%)Nmj=TxsoI&5rM0ou<c=-b_2roHF6a3#EGtpLTSO#qk_DWJxJz4*S{_(094cJd+2K&5S6r5giYob(Bz#KdM~Q({VT@#-D*CSq0y{VnkG6`YoE0K@7FPoWCXTS^`(;^QKe=&<LRkbAJWeA4fPa&!WS^g-2;)VQYzQ!PQemPLH!{tkST6#}P?q0<VN++C9}~h8;0L^PB9N=ZthxJzUVEpWs6C#4WqPkYJ7PSO>gBt<kfJ2`S=$wkEMW%#3Qxp)OfZy~t{xpL~v*Xu)&iq~G(*Mm{vZ*nNgPnND*&*zZ1G{|KKvQ;?l>w^N+uiHEGaPGJ>$l$=%#n`!dQ{wo;IsGr&IF?Ax^b-ijh*g{U&GxM{CC%M6%e<p%*XbK+F&N;hlnM~GrE@&arBzcXASCCZ7#gn7gTGY^l){CP4>P~NEd9#ix5%D~1)=@78)pLZevE$(`kk$BL;eeoU3(P+!oV0ru7bGm1zSJtwysMz7=BLp2TtA4@nos4vI{G+0a={CH9Q99)*eW@NMso#EMW!1CJ6UhO7&LR}q`bL4SxMvYTr~Z-+7Iio(q==Bo6bCTbsjr5uypm#*04AJ=(}f*m9aY+JhF$~GmWv6%soHOxpSvi)mNK-<gq4FtvOZ6Z=Xo$rMct1MG6$B+?vy+a>^~tu&gtpMH*Ho*AO~pHtkrz5)jV<mdFX4l;-q__vUhvkYm(4td97i9x5}eM;V<NwxEP&geA_P*|9J9E6lV`OCLP@J(Ozprt2Rwu9@1^e$R{9{MxH=Y<bC&Tk|v4l-2+{m4Qn1lYHITdzpmb26-L9@q&H9{<&Z=UvK}1_<9qAMj8AjU$0l&@w2CWy@&t2ua_$Wy`FxHuNRs=cV_tboUfO4^z0yC?}+<)d)3!VLky#hua`wGpY-*%vak1K=V$tZe7!e&U$4(2^WWg>9XMaFl{57B`g#+_jI7$R|7KtB^!t3h^KbR_dQbX#v;UN@H~4$|dQZR6*Bk$4U+?&oub0xxla22geU>*oFCX0x9ovfMXZByo{#re=-_I=UGTUriuAdHNyC?Hwgw=LD>2&t1m-6u;GiTyXq2_Jv!S-`I3TbYuVb9a{<$+|}>qkmGGL<}Tuw8=UX616?XrjS{3zrIVK(k{@kX7{B8x%v}W7QCWCo>ds7WJj2lm_djBck?5iq>r?Pr>?L$B*-tQxk!pwA(1&$yrt`8!)FcGwGig&kGu@zN^tUq89ts)u1+bc@H>MQ=2nB-1u_sM%sfviJr1U!si&W;;LHQC!fonlN<~~a!AJZs%}q-4wWyIPd-Sa6ZLbrajEh@(bo7@YkA~NoTjR--CS6GF;!^J?m6{A%jdXcmgk;3INA7{o_nC@(vI`(5eT`QJhSg@3x6D+IBuSVK%8gb*K*9~;P33%e-5689j&{4?+@TUjWsONN?{SB55&8$GdS#gCVtP`lNLS}x8puw<CF0@3)0GmldEQyW24?xwmu@J<l4cvR5P-JuW2fS9eiUSbK*ljw&N$Zacv17t0_&6jX53I!5=wA(*mA$qe`scscUBq@|)lT=0ZA}_G1uVxWiH|&+Yf}IsQ;Q#eY~h-3Fd-UTK8yiX+6ImG}rE{84;numO(ae*jBdaQFyxcWLOMf-Fi6JW(SiyRKo(IInGe+O3*)qJ<}=6x@jP^nX#5QbT)C#kMr;ucMrBW7>~3LjS0|o5h?<BYz+o)!<mh6gqIfJ4Qu+b6`FZlkY9zsrj2*%HI>`d47tYcee6(p#sBBer2>^(K4npAne79^ST=zhU%JtQ|iu#4K6?{;HAw#JLlM<id&@^rk>W2T_j)O(R2>1;6jLb>v|d5rmnB;upsck!Ud_gaRw<j#9Tq^QYuIYXfTQfEQmL30`r^c(Q2(^xCVM9W8b-<$w7J%W}BI;V#2C6h{{y)dLZp&B5ng{3{r2rUe1BYB5W<~_BnI+YV8LU*oj^8EEP(YRy&Ob)pp(wN=04plrP{elPm&2%!T;i=$FWTIGZlfWcrUdjmj@Bx+ADBpfOp**dt+!xUsMZ^ATe;S0sJa2OM78sIYujKfQt+s=*yXVR}_NvCmq!u79p1cD%$U&(x{nzcO1;__1aLWwn90kaBEA;HTxe4Mf?VrO&Fg4<GQRuq`hdpW{WXAaMfIpc(=moQrNT#&mZ|ts*<;(@ezKj90&_h>xkFU)h9kT&B<^W-i)r+7k{>HGo)Pd59Y`y9pG=T!M3<>;NaB-a8T;;Y&A%;uI2A<i{DG+7c_V4)UI997ZV=z=uIh=_hyPU*O9@YcP~uTb2jvVvm_+Eik6}n&8Sp^hgaFcRjMZ7D<38^;Vbj4+1}^Js-(t2-RD<jp;wfKwsc5@E7<C{0063e}TWi|1;o&Rpl@-Y+leW=oj=0`UU-hmLy2k8$%SFzpm)4e44~V*4SkBl2r4QbXe0u6CYii+0<*$TH>Qk9(+r(!%4J3=Ue5PcUY8;unJuo&Z>>kh)2#hEp9m(M!kjCa)Xnac-iLFCq*+7M`-A*e?uzykQX)kopqgP<vHI8;EZ|JCJ%~{%uN=DzUzmv;Na);t{qbynKY$bUo<Rxh@u|vKmgTXBm)dvxLAN-QmgxPp{+12+i_ZM%QSXXro@7>C+bQFb@%QQeX3IWfy%y6YM^u+S?AjFkiBi~L&c@|+g4~eeANSK9AgUBh%Yat$^zu-glPm;Q3e@`bX#z2f;PSs9?->0$jlq`2Tk1Jq%b(&$X=&sqDDSY<6$iMxd632CsTB7g3`7oJt|`GrMbSesG&)kkT}V;!X|^GMey-8Ig+ao>&jn7OgN2rLEll#g;LoPlrB-Dx&dKJ8F~le!07vQDH{<s@<GS01~`rvX&GY*52MoZ9eBcob0vCi*h8EP<)tAs`p(3vIu%cWktqU0DUAvjVM~efi;lY$GJ4Mz^@7R_TASdulwRXoIeShbDlS&aILX923rxzCHz2(GsAC)|{}r;C%r&+Rw^XxjRZq;u7h72{99w#fud*+U&dK<860)jp-V2l(>=YvS+BvjaKT}P$uTDBYRl2pYrP*3L6ZAS;Jy2jvPgF8<N}6RctH@NJE7PLdd+@|Vi9VwyH&%^~CT>aVb3>C37#NFUXS!yS0hA_kcm^EjY>j+_v57AGg^7`q9@L>kbk(oo!~tLRiWu7T)8%t-S}hfFi71g-`AxM{G0Jrth}N=o^3<xs+s#R%EldLW4w^l^4Z57rgs@OF{0j{MZM^<`MQyH3B&j1#75gIZ$=MZ7euK0Lt{4lQ=s8U&`4!UUoG~S$fexfXH0lH;pn<5iJ)+~5GI4qsRe1Cp1;V#foxMY-BB5k>;s_Ej#1gZebETv4V9g{|9}E$reP$ZR07?NUOBp_9CgKER328sh4Cpr%NEH|E#~9+6M@XAKfd)dyt<g?lDa2AIkbHB1%O(6~X+R$_sIPSZm-G3x7O295oeL?DXIcs94pokMzJXNd15_a$7CI|(v_^Dj)oKf*3DnBom=IO3P?jW<W}V0+9%7PJC6!iM4Nu;B87lE*65h!qm(ftmEVV#oQzvn`Naj_uOp`}kX1W3bXO)LW;y-7NEI$b|x~iKa7g=hpF<>hM)5>ZL8s}mzP(=c)cg|zM*JWgff&yCu>mBmUHPN~eMxKnp({^X>$69OVm7GioK>p4TR&R~O9KuqN10)PZq26*Q#1{w>2#}Xtxp`?YU{i{&4CW>!gN+Rq)|H|wgi+cvW7#p7;}b#5grU?WA8U->d4FH98bfJJRv|U|S<XADoiWv|AOh7lntY{)DxLXG?4#Lw-!R&rP-S>OmD;m#%I_Pa#346gDRkC@B=K<Lq2>T)s|YGiI|)|ihcZN*c0BG~XDdI8hIY8HnZY#@Fvvh3W3?!`p?2ALFd39aZx^)}tAokV4RGK2<XQOc_7%x*W;bCdy|=xY_Aog<jdC(l<Gci>sTT^~dP8A$@95ql5cdR(f;PC)>>Sy|1gg{(&HRe&8`Z!h$Wh-`V+L-6j+vY*AxG^KjYA+@AX@hq-3|bIGj;lmfkriDGsEsDtwTpw9&BxLc~S_n!lP^66=!k(M;7dDn{8yZ$H|#m4}HS1>{EDR0lUhkN{ll#moT=jy(4>em@G=mq<tXtBY46~yjZ%HxdaW%?vw0%6;lKR@@`r;9P?*`gHJ0IM?2rOP?2lp!9R-mAQpv}WS<p{Es4>NKaMwBmXC7B4WI0mGvtGowGGj@!Wp%M<7-J%Is-K}2MH1xv85>`fb0~ud}RA$(i-Agk)EVWh!ih6X?+3-o_rdT)`a3^sZ1saNb3%JTZTz%&6qn_@*Opp@j+=#NCT$y6q44Bem^y;w9X8>mTVm+F$u-vyx}ZqrnI9?WF&DSooWj{M-%!Yp5pcDFxff}nhh)uSS%@us3vBL1JW6v=-*=7M`E?1kKPVl*RHe*98yKu<poe=6J3l2{0$ao+SF1g6jwYH`Umx3FgABmmbNpn#2TQwR7?8;1Jv)z8r*;<P3$j5?p@KXOejSe0j{RwXW^ZZ{U2)B6{6es8pM#HiFA`|w-aO#5K3wEWWh_|*3ij9wIUMZE>9)pz(&DnMQ&4DFduQYvC*oP?G;-EzGHdPr5#VC%(Lc?7C+c|NaDf1SxC>jjx_uL)%oqz@yqj>Aza_-#WwRIwD+_qL$gj;VLr0t`A5#LM_!M-9(g_TJ0Gd+TALJqci>G}yPobkKj8;b-HjRv)ji?FDxZ)U=iBohxZc8*L=IuJ={lxSka4BRrqg=#M6WTj8k0>Q|JImOsVeL?+RMq1SqM2ttjMQ-f_&;H$R~Y*e8OkQXMBQunkPEYU7ql|#!rxsKiiWJT@4#IZe?XEh}O>aiPadMSPd)X`1*th%Ad%QrU(2u_M6#;eCUBW@e`~ye_}H?Pq0?2%{=^u&73~5nQiJ9q9@3Qu14?#YfU}l<s?sZUQ4pSJFvJu`L&;x+dOp@dithch{e1uB!8WY+8nS~D9;D$j^$R)!Gw%m;Kn`&HMC7P!5#n_+iLa$GCg+CQ>3U1<B^||?3JZHEf3_UxhTpNu2S&D>9q7c!MuGb|MCIV$p(HuK*D%pd0DQeSg>R`K5018k@+S{jmAQ<LR{+5iFA&rJ5yaq>q8Ag%}AcisAWwxnL(?S*gb(q)RKUtqZL|ZfLKOOt=Hg4hHRtPn@CP!r&o4&B02VYsk94$)1cQx_qUuzE3osZ4<mFUnCWenW3!uSY{1*T8;*9XKn^lN)|8y*>0Pwe21$h_lBm|&AtRyBPHT&`<h8R_g)Qk^Je^jYP!<yF&=yi<tkCS3nN3DhptI_qq$<J3$tdCU+Y9>5ji((277HlISAkdx%v~FaW^V**=B-4c;sJ<`(l~|arZcDX`kiVU(Nw?gyiFu37a$Dha6Ny=zT=KB5LGCrLt1@E^4S4T${tj8EKvn?35gUp7fwA}N>sDE>miTxCg!ohyShKtdN7rL(!R+U2zMeQ0&?VL2ZA^SKPw1C(sKZigv2)%1jMarr<V~1p@-33-2)5~@d_3U67%h3bRbvvpa-E^916mE)?gr9uWlIRn5rUBXWzU)ULY@!7s$UAWHK7z<zEbh7k<b5(bIoDkTgHS#a)%;3%Dw(J$PKfAgWo|3CI_~Z>3&WNA@(X8rtv}yPCSnBzkk+^yDBNq-50y^lK17zW1&gl+SM{;ZIwPF^?ag(1a(wHngHdbBukY<d*rkm6H;se$ZHR#o>6VntobpjXRf8ilcE-mo|=Jz308Rh&?!qMX!*PMZ+9|@xsRMtaBw3&rW6GJJ#moBo^*k8^7|=!k<iz;?cQf$#~|-9N^NxP~BW}k~}d1ZX=GMnC!ORGX@Cdoysp)bu&g0UBbu~oEGWn@e>{h^ocUx`(~I1UoPqu)t<6u4o^^<F|mlKoh>41iA4lW7yEQ=YCtNB&|zp3q-yPV{OsBU9d%c>SODdJMj(Om&Sg7H%Q6jJokrjaIEm!{p8=0R3LTRsost${9*r|3b9E|2!~rd1f1d!5Nyv`2AM=efIZ-~z=KU24XE?c-WJpMT3g9iUx!)QrbjN2}`}i&%nIA60y8)%FZnMUjhR>9sQR7-=(TsC;sjltdYn-%(BnKPmt{=^FN`S5%gQ{%m!{(7q&IjS-+I-m1BDujQk!IwWKgZ>dyNAvWR21>XKNz8!qc$kJVhN2W@=$YIBK|&kTyyDJK;01mY=<=&D~RHZYfIed*!Gdy75XfcXt0WfyLPz)gv}W8eouDQeUnuNOKFvuo$1TT#lXaTaQ*0%V&{hLy5cfuMJ#DHqCcjU$oovIe3L#=kuIr+CAAM41-zv!Kg07(=waAgfAiKwROVHOKU4cu;AZ|+tYc-$#7InU|IC@U8^&Eh$j+lE)2Pkh>P`&I5NEgWW`UYRP$Vx(Tp%oEu{>U&o$Z84)jfv3%tKoyR)@;i)l2XK-3VFVEFn)fOGt0Fg=}t?kjc#w(wl7|_wHI|$aJ@CjF5Y2OBxv=yM6Z<Au~euCdfT+syG-Sd%E2WkU7&U^pJZ7-Q{3{+!MAoiKB%qcnd}c840^t1G#^@I~XBLkvZa!GDV<}d)i=oFhW+cK7>KWiUNs1?u?*07$Ixb9S1|60Gk+u-1FV82P5PaD)NIM&!CzCKzeZRT>!Fy9YiW*ifAPYq`x3$ivrnV4lEfmu+4r8{wk1OfnB>qYWIJ7MpMKhr}G8*mxMGVw$8GvQxA5r11s&oYCEvT4s2I0O*q=5*kS@3EqwmerD5!zZdcms+GTnBcDdD|T|)fPt_bF2m#v=I(Q0Ow*nhE0r!VbV*;Le(^*BtZenk0}sjJff3@-TxHyg#+W9F)6o(r79&YzF88(Q#TO6<_3QA^@9jv?Ab%h>fJ|M}75$!#MhGQEgPwCZ?rd*~N}>6FZZ^OiXGCV3fr;@Ma=J^#91wU5UV45UcvNEXLxxlJ`*`)LKn4ba+EQj@b}ENwj3YS-O7t37NwFV*sGWNePr<}`RZS>I_dI_G86r&=FVNw|Hl9oh-YrxbYnokCnqV-LQm#}#$x1biA`h?U?|=YK6Y@Wn0T&``*({IfP*OC4{d;2bZ^vlvSxzb76@+nHfB!V@rrprVf*+BQZO5tQYkP==exE+CN$a@*~6X@&<&HThzkxM)_^J6!W4=CYne?~nRPpqNBCmd+paSs%Ix5bv`K7|h%?-Js@%a4SAvf*o^oEzZ)GA&HWL=0z$<Vvt}H!Rdx22~>QFMuL=8d3?BIz&2a;aJ(0*gZ_xBC4THlpFUb>OQVerTi7TDM+?SokS4PQ^Y?8kQ)7XDxTmsR&noQ7v#S`uD?tQ83e<89Mc2(^a)4vCas}NvJb2KS-_vOKz3aQ9Cb@fm-rITWSQXi&Y}wc*pXn#-c$R|fZs$Dmp-a-A>9Ku0VXtyN<LQQFRS=)}>@qz^jjfdQRWqJDO*Y6tKiA-b?naX)Abpe`KsM-v?2hTG)#VE9tJz*PnN&pnjoPRS2}Y*6H$^1uryCPVb?|lS4M}4l*bFoxd?fbTS)*ID+On#e-1G6kG}qC+N52=b=yi$~nbr(F?u=MDA<vXAaLqOC9_;hs12KqC>pd!Av2Qb{%hJRJ>PVz^a<d0QS*-_~HQ#xtYnq;uYaB0iF$F<b2={8v<v4&f9=$3_qzVtXHuQnxt-j-K)QEMa=G@c!$o`B#qfK6qg^E4777^9hBBoPYgp%|fRL>S!7dz#*7BMq@f>mr0o!%L}zA0jEfuh~xe6>K4z75*ZCZ;}c>A?D^nchdTpM%)jSgu-SY3F>cjn)<YQ7_Vt$m(Fi%q9zHv_SUBM(b=f(ofPAJDd623|sF=h-^HD<r81?EW8ne4YgTeQoAEbT9#*lfYF9Zt~TzB+y+bfJ$bW8Ckt)dL?;`UQ)+{Oiw#v)HpFzjS@TINd1LJNLvu#QzRuvB(Sw^xmi|%!*a!1fJ83ruh=L^Mj2#z?q7vHK<j#ER>=YkQNy*-RmE`4pUvY|2Sj!p$Ni?rT6r73E)Z^KYx`>J3gS`k30UowZ<?hiXia9TxgZpD0t`T~mv7dT2xJcuqY#CjJn!Ryl!}iT@E4Xp`_}DTIJ7;{R5r^Iy<ySL*+9jY*)B+R5&U1^z=Sk*{v|J?JKbL*29k)ju62@p9#U8(PS>!p68=Pq!SkLpV7)zqAM67!Sv};=6Fp%>oJ0^jJiLdH+M>$#iI3Qyavc;)?Vrlc_6en3lALA@D;&~VnHm`tMVkhZcr33Pn-D*Vp;}SD&;7i47RHa{E5Tm<UNXyifC~*hZEjs0_A=+)Ejn(AD%s*?TQ$p@$+87KuBHSRx2wiI{)mU;Vq3_8M1vzPhEA*uKKpT}}3ps0Kqt6`wwPsBV=4goV<YLlCuH(M124-my&xvR2GLaDHAVEE?dK%7*0K5y?kfaWb>nbrfm;25-r$xU=HIoOiONAnMPr%Gg@r@9C;Zi8n8dbApd?U*0Zk*R#(?%2D@RG8<gDvyeT#oSOkV{<V0(jebGN-L0ZW_V&$|}nglyP7#2Q&|D$MN66l{fz*#u4r@4%RwLks3Akei|e{3s$0RCP!k+{|gc~J_;wlPB+8_P;f=JN7TdXa5W<Q6Sxi0;c?|Xw({VLi^f!F2#a-f@!g!DDA2`iW5Q}9owY#w03CI~T{0X``!14R5NXFn5ulx;L*<|jUje0-P9ww4lw3*;XTMU8sX1iIr$kJ<4*^vkS5B8Nu{bk3II3a2`(<OC%hI~?Y%b?M>aI+e(+KF{Aa^djZ&H6_!Artvf?SMw>FTn)(rCwtC**iRe7=dGJ{|#O?@`T`i}J;9K|`yMF&+yg0bR`Fl{ex1^xDsl!ofQAMUkpcwAl5U$tumlka(3^Rm)s$a+Vy^F{ivjV;GjyrOb`aXLJW`9k9xFf<G>p<Q<}+o`n6J!aWFlQOzMSXR#8-m(MIA48P-eMLfw{h6<0R*!7IKxv6?k%w<+Q0wN0-+ecFxI~R-<idQY;Fjk%Z6J!^sq6#pi2qgq*)vd`AeVxI1YV+^?lW;EQ5Bdw)P%~MCfzU}qhFy@z`)Q}Al@_~w{f_(oSp#YvS)wCnf&Jd09{w@cAH1eFvZfOexC8mhmGI;Xk)QFtbPs388mOp<q&x0jua;lj-%H1Tx25~N_}KX-X#qzZ5TuzPX{6y?cU5n%oY_fc+!<p}kD5+*VU+A@%4wGs@vcNfyL1e9vElCu0m*><jem9=^SJCpRPXx8w6Tz2H_wX=e3cKoN^-ZKSDmZagxlVTAtVY-!xwTLcf+<L0{XNQ`%JX)nt0<9;ut&<3nU;cZN&xk0sW@GkP&9Q#7%dP<-q$TJHjp_9yHiT+46GzO0=PvPi%?yXC_{W9uFL@sVP+wqCE4jJ&|o6@iCH+V8iFF0gp2a3f_{)9p3Fg42In0fA#(|zY3>PkwZHFqd#7U8y8|7nckD}QH6Y8v4Xc$%bo0NUa!0Et2psm>%5Us$ZOcqE~rbMw5n}uuEdn`R`7WvA=*c}*bM76>-NHHrP)T;v`0#}8}pFH<^9`!^p5J~+@83yzasGYi7U9hu0Pdv{(~=K8F|0+FLAkDF6?dcKsU|+JK7b;&jecA0c>7paBfNiM*er#K?vse%y5ML3I`7pc;-Gh^AVnT3Fji5U_;*peHR@(^9wxlBRF#fsTbHu(Sz{@7fzu$!CsmQ4nL2er!auYDTO0T4M<M=%;RTf-ohdD9G-ay&U}VveuZbAz%%#3nUC<y6>^$Ea*AMby1?Yrf#l@EX=B=%H}K3;*iRdPGoN6Ks)A>JhG*`9Gw<P<7x2uF;LH_rDq(UOEfPgZkY9Ru59`R4`Hc{ylUxNc=$XEN?mgKjzF|RbNtT0|RRJ9GZ9$a9peK|#zymN;BT@LCDk<-hGn~)VgTpw&f#n*Ets?nrCpd-;9}I#VeSl=WWpFI`3Wt6ta9etCTpyWv0(+=0aD)sw`~*3T11U{HIxf#JCqQxt;p{sH@ed-oddRzxks#wnW{Kbg!61TfWOa`4&O=t7KO4w`st_7PC>A@~1DPkXcd$&+8cuvg=8x=oj6)#&1mQjyuOd^r9<2Bv#x)Thi*aO(e<R!;lMQ5)O50yV?l378z}fal7IqG=<L<aTf{2y_QjwNZ$*g+-%M(Hv`4u?4J>(@9Z@{Mj?ZhN!0_Gqskt72b97YC?d2(#{3%q%eDlGV{r3;vY2ycI6-}d0xN)T~pkRya({NIJyJIt@)*}+V&1UDaiA{fl7a}aAOxEv|SF<@Buz3>>|@xpV1@c`ot#4o%S@Vdck4ATQh*D#&IGznu2oEf|?;62nqFM#(ZxR3WLRH>0PSZe|Ek_)uDghx4Meg^WsJy})alORt8`R~qWC0-5kbx;O?@&cAEv7DRy2mWwz$fcC5y?%K8@cQBPgZ>AZfBdmrN^SvH{1HDKq#+lwdG-3?^~39j*ALhaGXMD3a4Dj_UfOZF&BHZue_JwE)bZ75x&*=wNn@7+@y26^8q*tu(hSLBUmzC<GkGqj<GIo|JZM3e3$cXu%D!OK<T|HtIAa%jjc8baC0$#M8&DqENS?P6bgeN+prN#k;}Fa3J|olEjgLh3ly>&h*e#_%9<Q32eMMtHjZ&v^(Zm@+G!KdyoInnktxg$k*|8`ukD(FQu#=Mc-mfaPUI5~O>jXX3@D5c+$6js?SLgex@gJx^Rk}I=;1%jmN3O;bn+Pz9QgL%)y*L~U7Z=%sf;VbV*-#{{UxZX%iN2p+vukz_KxE*jlgbB=qTh<3#yMAOp-5LArS)<Y=aDO5hD;;lDqMyb{w86BljsQ9?z<f*g+iJ5U15!KZqXg32|>XHkp`K^o_NQ{?r^RMt54Em;+<lJG?Sj^I6cSDg=W%wCisS<O}x-$&-oE%{G_fT_pQ0L-`=;MWS8;IEnym-#I`m+SkLd|TXV_EQE-}dJX%tjPuHCEP#QU0`G>9o`*me1-X|uNMC~;pk_?{Y@TthHe6EypItw!RERaj3gyz^w{ru5$aPF&<BQWwt!%;g;ogWikOqEcj-i{qypJ}8=QdPR(0vwjXxvF=RT1KME;9QNb6=29soMx&>+DH|?$SY2&DuIpyp2#kPef1RpE?^N?1A;kKUs2&Tn=zzH0Cdry^?6%AN?DZvsIx~aJ4#KGRjr61s2$Z2Q6*#^tIA$U28RfaU4uf!78_MN6G<TlYW5;jmEd_Ln}@3K>tt{x5`Bk2UNox2#t8Q|#e21hI*3rKO6=bMK07DH#%+NU?|Qu|p%lx<$Y=0|;f{D>!J;l`uoyHVv1?*ub!HVXkkehuxh+$hYnzdE<^tKj9;_3lbvx_@v}21lg?e;|QEQr)8e+~TtXHGb&(hbOMj>v1P~RnzuO0O{(4pDd>|D8uRbK2<?ee;I7T<B^94oaaXu{WC3;6ZOG-yO|Pef`QU@eN95Csn8nqOhvu0mKekuf8{k}fv9YRXANksb<OL#yQM8xc0x%H0ba*u%9r2hv9(8=B1JNUa7omJ{eSu<lI?y6g4@VQZ-cEbVfC_00RN6t|2PmTUBKo9lD0-N&wa3?R-19rY}kp*&&lK0@8wI*du4z`fifwb)+T04)+G?5GnbF4V#Ffx&Mmu&P)Kd%E!NUm^of^-}hQ$usibfQq`(f>)pReY|)Ue4W@_nT-s{bUhFx*gel<v63wfpVa9bBOPo>s5D5bUQ&H!*qwodB<aM}z|s?G8a2yChV4kgOnOsNK_pm@X10*N3pEN`GWk-<Y)68PIlYOzn6)_*U`bcPfio{2Big$~@pRTm>KIe8=JM<_`4(l2eyOuZ=rXcwhiCMH*roDJR^ANF9FkcBIZN(+x5WBELPrui3DBKt>97_M_n8a&PJVR$?K;<A64pHxkItd<*jI^X^MG{h$Tc)Rp&tHJ7#61jh@{m%!<rKgEu(E+Qy9`*@VYTIpY&bSbO3H;gJxG=XLM+Rn&lNPns5;1<vpNfRC?c03K;Hahv^<L%00NIQ1GKk9xPY?$P73)BK^QdK-IbEEzVAz%dRq`NUkwQ4Bh}cRe}pw6TyU1?j-3dq3bX_^OJG1ohV1oxLb;iYZ4o6vgjIrr&~9po2Aol|2<=};0|QDn0Rb1E170y;R?)RI9V_xo?G;1^8+6LKy$R<dBQ<Z${f70kYD19imF1o$!Y@dPbr62g(jCI?L{`{J5T9AT4IDi{rHb6;|rd^%2Dh-@hRe5d7@XTkY>1x?ZM++p5lI=L<^QQIQ1p1GnMIe6r-`c5xj4B&RZ&lQDZe_Sw8z|SJymA>kCvaK~=><5;Ft94~hA{O~;iv6G$N^-d@S2#r0szU?1*dbrkj&z^sb)(RFupb&BXx><>Z`?NM<MdPrdm?S{6fQhC9|0na-`U;c1Iyu7^kGKX*j7*i~YD0zpEw;P-v!g&Z9P<R1d5Q7m`pgHf8DDoUZX_9Ud&3NXzurkh16L9vCuix`1ds(j8G4z9D$~r?&T-UeqQr6vOp$52XuJ@Ig;Py2S@%$~1CXF(W^C0$0@#I4<^w@kQ$HB<8zZM!M@(bwQwOx9osl;J}tQjANk@XcILz3ok1x86xm?HHrxEI_X2j|%}J?Z}JaBd@A8#C*qUyBzVyx{&+a8dfWJVX&$YU1tR1uaQ9+Vzof_k#}mpFQc_zbii-ISG(Bcy}jZvuh34z3Q*t|Ex%};$7P<Ng^>hZ)<mY<hurw6D5!MDfVi;bl<nh9%LcysZS2k`NThuyBZhmCP#E2`Ge!GLKCxo*#GQz(cJGIf)4B{@btCI{r<Q9DaIx)*Zy%l={$C*KT(OEF16}(h{5jiy$Fc(sei1l3o4Ro$cHLGfi|d0oC*Aar$d#V<M^D`+)z77sa{G>4Gk+%)s7Ke^$?AG5Oq*I&diFwQ6-(ctOJlvPNeSH@ecvMgYPuvXpcB2P0ZsXX5I@HXPUu18YKHLui*|4l7sW&ctLc>`cdnqGPSjln_KH0c!u+U4QH0fLo>A94$&+Uf%M0l-j688G4x045h!g3@^G~95Fd#54WL$zZW}`kP;~Dsx>cgZ3u9<TJ<wPivW2xDq~Wa5=8#G8L?d;9MnlDgVDT=26)VpT?!ueF11~rrYLlPuhEzg;!G`$ox}LhGo8I^T0uxAEx77$An{nAt?_4XKaS2lIye*t@IaBW((4X<$!K6WT!=P#|{|kevg&Z*$s+Jf$fl4$m5L68a3K^;fg^37NAp)o363r@9C^4u?Be=-D_NL>CV%Rj->mCN~T3NtQho@GIvNvTGFgTPryG#qyYoIDRuL^~#xVd9cm4F`@s*-RBK~)N#Rj3MB3mK{c*Gq(|kTvC@Ds<f$RJa)NJ3716)vVMS@;U3*eDZg#K|?(>*s0SgJkGFd$N4soZF$CHo_-;CrH2ckk_ClxQIlGRO!4J6$k}ZjJ*em4ruWU%^tg3brKeMJY1i-VaMQKCT(*O1;OhZ5<@6hVa$OL(B^OmFC$3emeC3uv5~6bwL9e)i?i}-Gm><W(UDMx~)&1AMDE&2sJ^l3v{Q>9o4i|A7IN8!5VVORsZ}lFT02=z6n@gJH``NrZTwmr%n%BLS{zm2=b59kVF?Q{jOm3zLfR-Tr9pcJ1CCQ2I^f%q+sjoKr^HFBk+>p{2Vx;-6XaC;M?)xHb#zkt1z;S)1fO|sDN8^fKExsFpqogr62mTB^dL^`hrjSjobimon(GvQ#Y_NR^aDxt%QJ`b80gnVD4rV!(1#p1&EG<APH&Rki*Q5=(+;`6hbOp&u&lPuAf%3!~2JX6=<CUDqx(%#;{qg$4;2rW$`6I)4jRy=}m7Rho#lCmGLYuidS$A7;&UjtbQinFLaP!F!iZyz*oLm;n%dCj%t6sZ1a%^$B=BIE|5gac{ik3TyQ{(yOYF@fbT?_YAFGfEpi%k^Rc)iP{&yPGUBnwZsj&7-IN0W*bM;gENfF?s1aMnFIm<Dl&UaT@fB|}e2(L9@7=767C>;SwUaa`G})SWV+J>#i*Vu$XbC0|w&<S<l_UWaLIpApmCLH}{B|H`HBo}g-?GcRhVUH6^1@Wv=q3PJr?q5-O#^7-gZDj48ED-+<T@P{p(@NP+m@7NP4tL1{G?dVDkU<xi5tCs1;?P-Yd<T(d7%=&#j#okE~bG!L+z9J0|6>M<Zv8b_BV>HoVO(Fa7D?Z(oQqn+E7YC7S9~j!YvkywFK~BK-XSGcALfWI8BtPe#C91R}XG&rseb3#8#5KGwu&^L$D9@#~hCAhN!BSRv?xFda2lYrve<#wTSYS)5y?~eGivQ5vH^D_p-kWeoW2!i#oPA+iacxeTz)h+I7o9y^I*W_8(a5BU4DqqkEt4Yhr3Kb8CnXhkM{IBu<F|oS$PC1*3nj4Yr6P|zYidg!mBF93+QDtvq-n#4iyqZ1%zTTWm*PV;VvjM_H7exSY)`QpEz&uG;k;J-*O%>Gj7)l59gI}Jr?=BoBMyJSW5QQ8j-BkASQ^QIk_kCj&XrBtmiShsNNSA_WK?F8?wfX&B_SGG6?SGumi!{7^^^#mkS0a^OgFJ}r8_f_;>RJZ0*JOg>qvDJNjbQI%{XcrV_{p>XMNjTDL^v;DdKAd<rImm*Wuf4Od?0U+!UJK%16#(CoxAjnMvxl<jJ{0?&cV*#Cj{Q6_n6KVj#q(pNcs2qh!~h@9K}w$llv6YkHoACoR7NmY2IM+&TAD?T(~9#{`nECOU1#z3g|GLYaqiMC3_hnfGONMcqlzyEo}5q$lv*NM@#A@VV(7c*H|1`hCl8T-C;tpio9-Ki`eYHdiZ)7OTV_!<Ff4-z~2_;_&;t_MuI-iJ&!UGDzm5)hmK4oH2CaDiaJ>bVZ}|#91{&2GhOMB`;Auyp8eD3G;Fz;nrkfApqbzVai8;2JB0`T`^rR=g_~a<c{k{r>yFPXv3K3yabC)=J#MQSN+oT8n{=@Gj5OhdbV}JL>Gv;E$!v_T<WTOOv|<(*X+`%Z>s$C)V?Ye8u0Mc#a_uNIHCO?gtM<1X~Lu*sl~nR4Qp_fsY#Q|4ea){3%6Qj93HCHr3!z5^>a_%f)%PSp42qR0gY7`igx7U$(Eg>86NTU=S9)+b2L{nRCW0)YG<UXE;gakrdCMKSBfJAH04^7t8ccK_oo3C(R5L836q?!TAVe?!cQuh4`>R`McGmgo|f1uWPZfA)U1$shUPr`Dw)^lmO85}V?^gyC}ghLQmsPfN4y8dtgsAxeu2s|uG;xYEMwHNjQ+Q?j98i9UwKohoF_$H3V^VyQ7Huoy8%rPzrb7^-ck+B#qlkra&gU;3M@$unBSx&xz;2RabbSKrIb3q3+l}YR4LV>`SWL$3}#eHmCF1ATuOBc8Jtm)1C*80nBcqUvczXyEyk#;a~SX`?PeOLOlsQ#HOk^TsVjJj7@d0$T3D)xZN43Cem*|9`N{%@_3>(#jLvCykdb<v$K%Di2LhVv6mTg4!(+5F7bm%7c)O|PPCQ`-^qyPVoV31lqMVB@-a18TcSuVO&>kQWy!wDU!63Ta9RI6rrqn!azLI*gMdkLi)$Ux{>MAP01Wu^~m*09J*V49?8g{sRNBmIgR&W(umZk8oE#-v<ezpJw;|`CGpJ$$Ri>+QxJkr|49LY1+YEYYbHbtyYH%qSr3DFqipTxyg8?C<5s)~gUaxwS2*#<e8qy5_;dy80ZC8W-1uJi4tI}1S+LCf!STm7jn=a^O9-Cln*O4BscJsjn%+4%x8;}DFR0u7at1?#{8yR#r4i;M88>3T_%BrBL#N04VOnM%j?*`b+lXW-i+kBVlctdB$<dt{5oa@a@}pS@gccex=^g;f6hF)Qk(pBl_9X;Xg;nS&Yuuj$t>Nqb{q<{t#<9Mht1yI~xsX`UCl^b%x{qglNIWYlW(dk)emwUz*bbipLV`^J+Yxh%^0nxCS;cU=dZJKY-nNslG}hSuOnkR@ImBSC6vyk-GXQ!DF=b5Cw)y!9wTUT#>}j*8EtFd@Lkped*#WR3de<*zq*ypKSpSXFf;Q%HP+1J>NRUndc1CE$pZ3adK+^;<puF&AfhCiF<%2VTDC2b{Swca9Do-5!$oloX`L0F9>I8jo|Ns%+akuzLBWZ-@K<CJFB%p1-q_?+I<Y*-MZIzgh&3dH}@F$d>Sus(&04H?~q3>wFy_;;}74jeTLVnaDCOy0`$r*QATNkd9Y_*0bIS+1kjJo9nyj&ePWpZ-X)gu38&yb=_R8A#kzomdYg7dW#+df7Z*5FU^{jJN4HLp@*YX^)vz5o&hAsN(sFwtc;1(`lz7e59=<u!k+Unij#`63zqbi0NJ#0&ob<`y-UpL6KJiL0-Y~M#HbB;36!Ds4zm&=nL=7ec&v?QjJYV*oswvpX(Uv5)SB(Lv(kmi*^^Ei3f-F~-HFUBiL~nAE;x&w-%m&^c3-*7#t+(FtYW2w4b)iLKuuOqb3p>Vy6b$gY2QHv)MRC>FM6oZN)2~zR_gL#)n%o!D(OGj4Q$c41&WrWvy<*oz{}Rmka0b}FT@=tSMD=cOtszDcuO25+(c^8?MQ|2lrxPq1Nz{mM6077B}Qa(ovlg`^U!hmu{bTxp_%*2rZC9KXEn<ss-^e!87NI@AE@cB@+3Y^8gv5?C6Ootq-7EDRPAR;F%e%&ey2ooFYV>lx#-2?IQ~`g38j+jXMF+h;c09gIluEtWyiqlhu05($saWSV!hH&{S<mjgfKz9N`Jc9*dn@CEs9oW@}HMh&hxXC=RBBg+~ym9H2TadD~Gvn=PmyeU*5TFcN3?%Ak~6SBDu|$2Efc2%7Pmt^~lAF3<Y`N4S3N%TV5{Dw#iQqJEvg3)Uuv(TM9-$?97`~606c`5?y3hlZd-&4iMKuDLi$?l%`D|8n7yH>cq(oEE)fddl)+AM*y3ZB`lx6z2QX+9`jUb4~QCxy5?(j;D&rE*6OV#!9uFl&NJedylCt?HdXdoEvs`Y+=<CK1ie}dMjWGl^+$lwkCs}~hfX24u@x8g7o8hwqJz{fR>#u{=44t0+^maH&Xmfon%v`%R{B#Caq$_<93dyTK~{0Y9Pl-W`G2IaETJ#xZ*XB<DemA1W;Lbk!Xy^?a&c7;4GX)oBe<4p8b^0FSTc7{45$jK??~Y0PKDV1vI7h{vU4e1v-lV<h$Q!u^3l8o?4XYtpqdkJQlrB+T1@Hww122?^7CqxtIViaMMkA+i)&~Vs>Y~H<wiy7XjY;+tE7WJ{Z(S&ILai#7sw0b1@hZLMl;A{23d?C#PuE)aOowdd=Zce)gW$Rj%p)B{Dx?BfyP@yRFk5{N9ZA%MZ&c=+HokIXwDsx6T;bpj}t)Wih$5zwN$Qd*%fI{wJYY^9P3M#6*Vb~&uDpBxFAVDT!s4?i8r4)W8tVab#V_;4ZU}nf#xws(He5%^@zzw6Rivrd`UaqrY`p-?>(ac)@FihbaUeEAEEBFi8%G|C{qssdJH%0_?&%DLEbXXqRyA@KdZL%nWvuVp|SZQemDx5*|=N*=*SzG%m#F`QO$Qe$_n(U9+$blcz=G$9_H6!UY2R#YUgr3W9lq87^c0uPRfeEy%vtcCKQj*F$ik}^h{{j2g?FykCOR$r>e0ovb^9LIMoy+S*=~xbdVjd?Gunk5u>2KI;@dzd;=mPD=Cs}R1V~b#BLZ!i7`7rzG2Lcgri~taz!P{ImTTb`<&AFhGxEzyqg%$V3I&aJl;Y;dNWA-0(pVFK>np5J6~Tf%3{3rpFW@~=Aw<){mnuCPS?wXdV#z^URL?bD*u~X<*PtX>qqv}Ja!eB{N!X}B)C0UM4fvfa^S#6-*J&mw=>10S%~E}T+5<t*hh0ESVQJ<qz^>`2?}S}k+|{5)3H=jm2+0nt|~1);F901l@_tpSaE}gCaO*(ZkD3f&vhQUrYd3*e$gd*Y13u}77-XDBf9#jGj8!oh#oZ{7j49tU**oMzqDqM?)QDjA~7~IXT=h>a4;``Z(hdOObod>q6gsaw2Xawtuh+Yb1{5e4<4F0)ziJ-g6vy}HOEL!Ys-;I56(O1!_P-321!z~_p0nt@hqNuk$LdZ+o>swiYqo}nVVQu-NnQXrC!*{Y+$NZteG(Q?Rl8NGprj<*(;2BX)A&0gU0dZT)igvw`hNn38Q6a0gEm~n1kaTx9(ztc|?XX&e629cBM}X5}7{ar8CYThoS4bQIm+oRivT)PdE^?KU}x=z#py`toq80^SU4BwO0BHCaj&5Q*&j~jKF;&j0vroxX3J8r#P@`=)TI5(<#a8QF7>$b1nJov_nX!aB?^vEjL*_&YUW9MR;Ds^_Jc~wV>_YeOlE35N&W<hNgT3QCwV3x{^ScwN$$p)dR|5N8gmxK%ycTc~he36VD(oH_@9TyhKconXhSpi+C=^P{j(~Ppa-ZS2E!{P<O#j*&cDN+5n~UMJF!hq@51RTJe)w_$qb;Uyya6N-cv?bj+Fr<X|wqh^6DSX0B?WzR992zoWLIe=gcW2eSv-U@^A$@+B7J1(AWP#^<W3TaxOLQ~FZcV9?|(k0bf+%niz=v9D6JX_v0b(<DiAt`X<1pXe&c=*~>hW|~~S5!{;MHi<GNQjdpg0ht}8WxGx0E(`J#x~&7Vda+K?bezL@Gn@~-i`lz|k-A3p|2`&^Upd_T@usc!C60>4WY$m})R0iu<FZ|Z(Pzbnyw(bD;Z4&(tdefzRE<QV?ih*{7|ehUxY@Lg2G%wT$j&%POLBsSSxZm)++L!;EwY?#mFa8>eWu!LTu<rk)Rx5qCcj*h$oGO{)`F(`5!{I`B3yZeD#A1fET@#%6^lNjbl<LAkH7hXZX`c#?t0)f)Yc7l{|uLZH;5kE>rkf{zd8y$vI%+BWT!m02HP(byvYbOIbVf+#j+ff6XbR%hp3YQCv_gGQ=Y_evbTyZ$&H5qpba9rfZB)aVjnxETTVc&$2!Wsr$8x~CBTo<qe|f<@pR4&>d~@^6em>=&nKttiS9snZhFChCRB9^D3B|f^q_6zMW};=sh*zB;YB36muVbC<SX7qqfU8JAp+bZk^og`r7%<V^+1zYY@r9zzG=1@I2lu+(Q(O=dAY_RM+?SNjgyf$+Pqlf&m;up1scC7v0gm~H^_ZPnFA^(a|TplBWGtsdeoea&==i-NOJ}modLf&Y3{x#IbC)b(gP@h+${bBrkq$1hq5PHdf==I#_V!H?CZ-lJw?a!{)YI#0ddMOf8_@O2$G2Fz88QFXIX`vjt2$k;0Z10#k0D&5S4Q(yERVI6i11C^}_FFVdQu=y%S=ybDUy^=+SO?_EE*`vGQr%&7e8NyPQizG2vq#RF|m`%1rntq`hzv^Cyph-bl-CsOnd69)L@lq?hXqsHFIjidUVp030S%ZUZ>d<YJp!3+nXVxoC!IQ-2G44T?yh`5B$(qIjw;u1v2a!dJqFEp0E-6(oITPJ5(xc<P|ea7O$xx@$``olnm^vnx#9lLx9)8t3invb;*8;jT6Ko8Lh0H>;kJvi|VYhUDAGP0tb3ZFvqKy9TkJ1lv5vFM`S#tW<^3K*XCJ?H>v7zG`;(U?x>%;rABZ);;^G4L)+t7@4f`F>;ht*y1DRM-|x8M<ZaMv%`lkzCE$S$3?U`$wt%TgJ`{hw5j#@ILo$F2-~TkQ}?WFP#r!3wc0<mPCO{p&8EQz!C0txxOB-M38XI`P59_Rn|;v59VwP&BR<pP1F;`HZ9)pcR)lPB7#}HSh{u|q4Vunj6ONA^!;6P*1PC8BZYKLEK0J#vxC-3n)Lbe)MvJEue8e^nDHeTW^^}AUf~9dlu32Mv;Gu~O0+>v-<b+5QRmasO006BQTXPnYT8|UxefPqGma^w#aV+E-#Rp+cm5tn>14=Y*IF%4O(b^pBjES9FhBiH%IC)d@tZ6YCF$ISYvg*d84TJ?swH;hAb9*o+)5$6-%XPKUIoZP2&*--%#AWu{GF7e3XS|<`;XK)Dv@y(fThT@(-AfTCi$&ZW>5YYbytP+aY<l-@$!UXCBdm1|s^?BL{99bv&GtI|BVc{cbU75(c>=#L*ca?y8P;_DQ(#~8@Pd88s<39c>3R0@_%{EYVI>a?Q~YT)9MMFH9Xk^*LL{r|L?Nd>4PREfiE{0sD)go(^G7<YBdh;i>TsnPv9DiVzr23=d;DT{W?4eZj^SsITO`R5&qc?nZ}>^?Kx*xNf!sFF#>n?$T%V1SZ{ozpMI*X)W?OfSy57$vH2f1TCrry`nAYmCp)J$MhS1zZJ^6QOQiBUItg!G%t#On2+T+bzY&)ffP|T7;6Lqg<4GK8n)#Iz@=Js-q0^bY5Q+DM`hLkR}d<ySXs)ago$eKm;aE<q_z)tm8?$qP~(F~j|M07m81Gs(hcE4VyMz`o;4TFX(Sb1(J@o@eSW$25O6srm>Q%oWWuDa>+VY#aml2J%#VKK5wnl>HqTDRGSPE*7RURYW9lRd6~0x8VxpAm>YOZc;5=?RPIWOi{RF$h&Np=u}PMmnkfDG^Q%WuwW^SG(tk?Dn0TDbNT>;alWAms>=lCr95hR(22#wo_;mZ{&Cli55Tk9N9}r@Z31*_dJX0Mqqxi`wV$9%l3G%-+jD$Atceg*6z8IQgicEYG_M0Zei{(!Ce#OOy_47&}R(ByV*ucx&8j&po2|}TH1bGS&pf=j^}3$PjZ7j|J-oV-z+oCNSt+#s3$k1Ee6IUF5+uUyn+<y(Dan_W`i11^UH04-qeBNz;*56rb8v-f{ISo3^)e8^9WxH2e|tI)989YP`CwFW6kv(y0vF<K|-!-Ksj|l=<u;L`6={0*AL>f=Cf$74!)|I3tr%(AwOqC`(zXv&2=d>WGJ<v;wuIXnz?hTlt<_KWF?KmbJ39Q6HSpkbMg~Ct;mM$&~7g_2BSj{KekDdxPl#D^vvBZ2Y=^5wQDbKEd2@_r|<2&3Gq`o_78C~Ka;8bH@pTb!rWPI^@4suzo1{xFX$JvBtfd)swQLC7K_fDUVLCD$Tc>`5HXh1in>26Z2CB}@i-A6?`UJmx5OGI-m})i?5nMuUj;Mo5~ET{4&8p3c+@?2GK_jNa&m)rvJ{#+k#cJxybV|-sp#K;4rgPwRIA!1g9v|YAP+F#LZr#!(0BbXPI(VCe}t!F@`OuM(ibr(YIxM+848dWDS?kaoeM;>KGu^GpGb82Z<v<txScxQRoPLiD!X|<FQfRr7$c!@0<5qKsXGWbGi)h$_(!2W=wK1cnwRqN#<hW3t8prF$Qu^adfzB$9#vZuFsN29a~G~?7lA8;!;s2#zOM~X&c6F!7(w{d%7=pyg)~4nZKq{!(|>Yqwf5NgecK+HFDHBox_=5<CmsN3O>hN()`(aL8fW+*^yFGWPm|umEJBZGeY`}3o{1nF9Gh`dF_+sw)5P*6uz+@{Hq=@`bA3w^Gc?!WV)m?{iI}a8&;id0V-s}9yRB6RFbGYMURXg>Z*OP?O_1K(L5J|JL!fEBnQsM6y0kV{&@47(1x;LX!mh)iJ)r0fhh}j(D`;Bg=2$@o%C6Hv6AvNVby{dgZuO~!rh&G^3Yut$WY-y>iRN5eK?_kMDxFYhu^YJ&TG(}|37Vas!N#S5cDO_7&qip<>N3h{bkMXw&nK&;g?4GIFS3B9@xW7H15H@nWCu-<URyy+1rH|ZL;n<X_!P9zUdRmXOwT~`nzjWrOUto>_Nav*gh94rz$mx$fn&fFk3b@h;QE5LhJHmpULL;}^b7h0{epf$zak&6$j2-4@lS|+YzT_Bl99&~Ys#15k^jHE>spc(hoKjfW0RU_!~g%~b~E4{<ayZLs>{<<jn#m$rK6)@U9|`q3v*6XY$_BXoj#o_98S-ixsuqwvC_CD=$(mxQgKnhx6L|!ibA3!t9l`9!^;Tyjbip)*z8&vwzL-whg`9xkgCg7udzb<*gKMZYjb94F9m!yKrSl%W<p_vHSLvFzKpzAZqKlN__*)eR4y`~d!4;Y`52okD=)govr3d59&~E_^5FUBf;TyRYC$~C$xi(8>{Xf%bamdZ@^B_TEti4K$}~V`_7K@Ym`Awq=}k2dk8FMM!QTF_@AEFJN4b#*GO&k8?^P`%>@bhc*|}d)%cTTP|0&x&Dkvn)S;9q%6TFs(+sHmp)jem)*T^FN$!5@3zfQ7APT1SjoGw~GHG+@kzYuAvD{WMe$|ihsYFsCy3@u>1qeG0IH5Dk+TFE1k7MiJDT#8l0&w)-A2y$>})EV5*l=Q-#lAdTKr1}RuHbol8X<m;!C>^atzwT-+AYXfFbN+*tSU{g)`q4`-M6+$Qrc+ZNF;&i_{-o-ryPNhhHW~6!iGJM$zAoe8R}tTM8j!~z;H87tc(AYxxPbw;;-JRr^V30GZ@#$W!IOj6B-Fl;;KoFLB8%^X-6v#$8a~u`U6#$KG?>A2YaO^j#JCw1uk7Q7o&?VW<n)b1hnTMp%$)-|$;iBOEu2ABbC=S#b}|3)112_E_wipZ0Jb^CGDhD6liOWz#aw=opwV30RC6}=;jXPhgUeO6t<T#vYM|O6Zr(dN$v$^~b3syEb?+6E<7QlHCrN`!^|;XUm>bK^je4UsoeZlYv~wb}?rtvPMN@?r41m67k|{&8O1^|~lGnYk=!KF`em_i7@ngu-aQwX($usE^=W<5dR4Q9?7%*=@jUden%8Xq^G#dA|HBYwCi6ek(bZfvDOnnS|0w|@D9lp}V3X}VE%H{+bpmJj;d~Leq2gjA3-oyv19xr`_R)1fP1}S`e#y^=qVe~5>n5|VWa5?$=^uOW`e#N)^igEcB=Ryyp8*Cq5zA|jNlTpaV?-+$v%f>JYu`U%JLbeE;QK;bwVr2_R*S+Sl+-KtsQlpi@N9b96*h{GQ&|p-k@F<k0LQe~dBk~ZU{@36m6rEt*!h~q%+ZK2TJt0i@_MNziZckV{j)DI=)P7pM*Ju$l^4O8P#y)z%i;j6HtisWmEPSz84o);~8EIn~1HKP^^Rbc-ukAyf#~}*8A<;qf2*kDp83w>GBJ&n#bT`n@*p}SN2OWa}1m%k{p!W)GUWO`nEUnYAL0LU4+s8rqHqV=S3odV^n3~0{#b7`{+s?UR01avbjDHIYl5r~uVt!KsZh;kTU=4{Twa=Xu%D`xt8Xon^iC-k*e|rU4Gb}s48o7*(xesI}yOyNY>bYdrQori&R)%Q*8W}c`W_KfPwBxffz9-REO}8AUE;K<MmxV31ust*oqSczkdr|XI#mDNdh6qfqfcV^ignRks#N_d@+h<KTPAi^_Oe|of!o#t|g3q)#J^NQi23g&W^G7l77!z_Fryg>}FJmf>FfyGjridHqND*Npk=9CmHl92(U<1kfRitr*P@sKxx;56qK1-1~1|yB^&CR`}k=PvcBf`kUoE(6}cdyI={!AR%nthl~9N8OjBTXd{M~((6U%mUJr#kqNwaIN7<Q4LGFp-I<p)^0zgWB)FeH5X=qM7=iZnxP>eA`k<X9|B}X2bI@g2Z+3xm#c5MfK!xt^tdLhav|fsqK)XbdGi2UQ(!muIf+@LR`zYP%Ouj>$S?k#z@F1JH}W6QEW?u)v)g0qvhvbqyfwK{xy#?7XeF8h(AZ^NC#5sVe#`CmY0(gP%ciq8;flPw7Gy-v|w~soim=%$?9L9m^eMy3pFoJ<92;)&!*`A`GxX!+Ai{ceK!XDp1sAbfID@{;u+w48Tw|6Ij=@T$H$M@ptUWtG_QtT4NXyf%5}2NSIJp=T>hibZkAqf_mvP<&$CF0$zys#XqOgz8*R$H-M`&Bk>w0;c4%*9VawQY&7*~!h$wZ2ZTZ^w<R-{qJ$|nH&8pN22XDjKl~#i5e*8D+^qIMZjM_TLsJ(}b!k|&)zT;lmuCfJX57r<;uz*w}(3NV}$^nc`+(10R05U!W?7?i!C%U=0?eA!A^l*jp_det1Vl*!37x%Yn7N5=rh}R~km=_+5qBPY^JL}AkYAk1w^;}AObAce1?2co%#uS_T*DzODtI3JV8>XZ5duyX5b%MNouRkRKb6@fI`Ug+jH82"
SANSB_B85 = "c-ri}S(EHIt|sVOU8~Er?{c&IoLv^nIT3OCuUxwiZEf?|Pcv_0^WVpJ0VF`uqcSTqZ@DV1ERGA5C=$f-0R;cw|M)-u@jt&_e*2IA^?(2G|M;Ju@4x-W|M|cEpa1nA|MNfp^X=^)Z|}do-2V4pzy0TrAOHCI+uLvd<H!4Nr~iIje*F5!*Vk`9fBPRlzkd7i`rFT6zrB9_db?4-U#MSB)IZ)|U+)dxL4%K%&sW^w{nx3%*N<PPH@toP<KxF~ujdADAHN;{|MlhV<pVzI^p4l#bAEe${e1l)^y>JqQ=1>JpQk&Q&$`@seLLUz`0@U6zw<xdF1LRD_WAR-<I~>n-*WxNmvfu1pFcmzr@g&=eV*=ozW(F&$LY?oZy#@`0egG>`S}j}cKy)fogZ)Szr^o3kMP^iU#}lRo6DEJeSW=skz?@w^7e7M^A39O_Ve_>_qWftFJU6jQ}h1*_40ln>X+l^yq$;o*yQKWkG0c3j&0t~ZH{+7e*L&l+soy~@hxw^y?=dtoNjzv#`E=j>-gAn%b!2RHkTXk*AYMuJMzYlpU3e$-FW%O%lRvh&p*HA$LHsd)71R@{Kx0l>0^E#>5rd#y!q?xb-nZRa_8lA=jYq&*Lvr~g6D7i`FU*l>z!%y`RnIt0Divz<Nf1$=f}tC&XH|j(0rcmyq@nIzvlfu0@wGP9`)PD&mUi3!h3#vo!fkUyuBli`g!K4pTB*+zFnr^G&Zm28z+|jINtbmZh|^}Y4YRs<x}k1<<7^ikJFux^Gsjce4g+8dOI_&+_kT_ALju@pYw5Q_Vx4S=NmaVU&ls2<Tjsgzx{goJTFAK*S~&zotO3HX>aE?KYpFw^Xv2DV_gO>m-qZSwRwGc`SJ7D{c%6;w?2-y-d}(IxIgdG>NMS_RzJUfo#x^5=Rc0`zTEo!xZL{sdVQx`y}teWwcdKYeAL_dU9UfXf#rB%#}fyiS{=vY1<1D}`TO~+UXOhG>n9X1$NT3Ie|>xZ`3hI+X(V3GFM9j=@$v<^;p5D7r>A{>{rJLs^5eW9Uf*Ai@(Mof!l=imy}y0D{FL8weA@d__(G|?_U--i_3Kq=bLqkRk%eB#r~P=n^!m=-N7lan_v8KRi@5c66!|}Xyqs6%MJ#<DSN~DMzn_Nuc<cS`MZ9$uO~+fmew~=*_18aM-me_-`g#=1$6G&te16D_?CtcxpC7;2TfaVDZZha{=k3?!&d1x^4}9nS<$CA1p6~rTsg)x~zaF{kc<b}$+Z!0AxAXX&G}Pzk`E$QcPkTAvIBMq8jpMplKlb>Z_xJngeSN;X+`Ij9QIc<GRd|#%=OuXW!s*tJvs(N4a#VUq-XCwhUv9nr0=ItL9(ca>{_*vTY4!8{EWa;W?=tltU+1a+`T25w;EgRm&f4SS$b26!zka-s;`sIB{qyt8%OC$Zij0%o|2z%S@xRxPkI!Gf;LM+S^30hZ#|7|$OpK4S*gL)J*Xw1e$q)QIN{O?ueE-L<*HaHqYVk;O9Npu5oE7GIM!wFh`EeQg&mTWO&-45BkC(U82fv>O_c$D{pFiK<t_*!#=N}i_;PoV4j<>$f9sE4EIt}jUZ=Wxx|6V^oJ};UctlrC4eZ791?_BixMIaqJcVx8JulHYgDW1)V)8rp*rypqf{yGVr^PMC6z1}(I$NARV&2anrz$V)LdB0v?UtXXcaJuz!xpicV7ux1JuA491>Mjv}eZBvX&BT*o^YZe6)(5zAG;Q9*{+&nm?d9i>H)IZczMjm1&(pg9`uY9^mDKUaA0OviM>%_$#oJh%=`XjAcFz}7V4ts71@`v(c~l=z<(wY)>wN3&_2t(KRBoqRU*`wD{rGrAtv-I8Tb<;^*U@B?7sAmRe|tX(Cb1ho&+mFa^4U*n@{gv}+bZwj<R2CJ*T>KQ`mg_QgRX5_bi=e9=CQALTWiBz+hRJPYbiXE&}$CFRoOD-?m%DTR-`Ns+_i+5vN-V9;zP>lpt=Sy64nfE^y$|1!h8Wg?dVU+ufMq?__UQ23}<`)(Fg5=`_O|Q!ROZUt2P<<TJQz&`g3>xt*Gj@8^(D#^k7)rm2{S;%t8zT`o%NO<pM)!Ye>OxIsZJVW!bjlxbDP~THCZdF9G60q<%3gI0lfqwUW00X|fy)Nq2{XAt}Mw%QDZiOlqSgT^~8y=EgOHOTbf30c3YH*U}U~ZcoshEFx*j@tP-nR=)l)p@*gtDUd5YBJCy8id@8-O$dk36=e`ygw_a2J!x1Ya%tb!d`w9vTM)L{`Bw-2)ScgC?=JH{iq9CZ*sGh{4{fsk-1xS;MdOFK%k_m{gl|RPD5#O6cq7-q4$tI;bdwO2>G_jqk#rMGj9v*Ak#ytau>F|cr_JwV7O|tE8|S0OZ1z}F`MaY`t@2%9!?7xqBJ4@{B>Y_oy<K%wX3N}Hi9-@zjD-k_xTSI#LZ=lM`%Wg@A6cJJjg>^0Z9GzimLlQK8fXEMii9~Ul!TADEc&sn+EMN%AUxC6mxb+D2SH|I8Mq{riFKZfRPHvR$!7}_Hmnv3Fd;H!k;=~zVZ+;D9U@ExLZE^cMCkG?cyLor_nyQqRB0(?{mLfjAxT9pVGPh6=11WI5`UkH>XNZh@{}JPWaSh}!igr_sZ8YjJ0BxS3JXqe%JT%Wq2iP=bVOrk3nyN*>7iX?L&8`fY$3y>vhcWn3;5_75iTyvjyt?&3T^_AJe?92*G4oaPZj_soL2)N5!SnCEoB#J>>^)wvJl~=PfJ_w%T6|jfZ*8mjM(di(NAgX>ad)x!abarl(X3IAcPx=a)~5Q{UoA7(FPlQS-zZ&Ejz;&m_q4UVbLDlwMDYOz~#h6Gt4JgqpMP%dr&Hj@|00-WI7S!QivX}%S_3L5sHBKA)yNtsvN^rc6e(4F(O@$BYzb&`ek-xUSD>XMZN7Lbpi$SbRS%+7WGp}p&3WQ0WWiVVb*AfB@C~H2K31-t6OsTA}CS>MG!61*mq4`=KC1IFIzKPOo?$63LVL4;9f=7DO4#lNR1(=QvV)wrtj?ukczs1%R8v(N@&3-uIyk2IE6Gf%c6(C0Pi|}o`$|XGFGv-;RpAuLY|S77VN$ZO+8$eXhz`jPqEU4r~`b_;t0Saqv;9>uUN7R^ShO-q_LO2G{wH`Njo`ILtQnkb;YX%GFpMO)ku_Y8R%jWRg$%*9$C3EN7$L*%}lw=Fprm%?Fo{dr>@%h8{?~{jh83klkoe5LEerhR&0yV;t8z`+DG$c`4fbJxUi;>Bur_yzY+;k#)uLLLoOO55ZV(XAG#6~;%L-Sie<%BqE3j=JrH8i*$Yn(anK6LS&UO22~i*l3hr1S3^`4Jk>wD5ihyNe!hu)1P@9DIfp<tD@DVaWEy*7Z69x7FUEwfOg`+_K!$RTVLhB-|RF($h9;K-UUKchhTP-&wEKFZre&=J9!viKe+^YtBVx~|G8bgK&1BSmP_{dSPS%Elf<iBP_gcWPv#ds;i9K41x%MkfB2>2*O0f6kMfD4d^*djX|_7{=j)v`$0w4#vOS65T3!(+_4kVPT%K4TnQdoTL1Wc+j4!VkJwQx=gda2kMEc6RrYSoSbi?CA`IJ{Emez%XuF5A$J}`fBItOe{YwyQ68g%wt=`jHBS>f|6?p#cNYZ3Z3}=a5gbRGuEojX~SN+_M9!fEF>m|_@xZ&6V}qoPy*nx(I<@XLIkcSm&CJO!8MF&`IcjqH8398Y@yY+<IJECX$+rp^b5#V3#-L?_(3C&(%PBA1zy=<TOLfVxG^HjdLy!8Fe0l*BeKSftOYM!M)s;ZGbo}lLrO|BAYx~R<Ai3gkYk803}&Ih+^lmx8v#n^v8&5{8V4R;fRjTb3xg1c8f?<Mh{eFxbQdhGxPEb3!I-CUvhRq5E=_JsW|ABRN3$@Z;xUCqh;q>RKm=0YiAi=NlVrEq?yByDfgfk7OnICj+_&Q?7(DiM4h$;nvH`<U1hMaTobkZiX%Ebu;K1E!*gH_?O~rA(vrJ}GjMo63Tk!fySm1HTB6K?z6aKyKu)@3lE8hvy(*^jrNiSFQuNt@Ko#&nB9XS@7x8uo!>552^gKMMwwk3B2^yK#BSadq(2-_w*UPJDXlui_yG=WA@%wu^+1s`KV)>-Wm?9~cdsjmyd{S8GWRk%cqo^a7a26;OYI$T6o%rHpUES&}u)}|QUWQftZiU1YD=t2cX=Q7zmYK(5Lipc@nBP>-QRQ(<Nt5I3?|13t=eIKK%zVp?&Y8)Zfxl;u<;mkw|{{!K%-ht0e$`HdW{AYKFuw?_BTg>4ZyJlKU=y9ts6W4V|uj^D20C=UB7rT5*L2rVmJT&)|Lo9pvC}*7u3y(3(W~UGct&WtV!A2z9*aYQi07_}iTapw%?*J$X;ou|LH6+q11OjAtf!>BX^W>!vYz$KXwj0Bo0#`}6D4=X+Dco16<pyz9*z8g`<+vny-Ayt(;@EtGKW(%)$!rT~UBzS$oqxBXPH)`13%E$D4lj;o7Y1QcO@#Yv>EN6D1_gIk(gDzKJ1OW!=mt9-4?hXBkkB3NWmMLR8_~9ytAI;D+g1H|cE5+VOt;_3-F}ii$&ATvR+^oZ{Rz$)s?=r4+!8W!<5TJS$A2$m96%r|ncN$kLtSw32bAy3r0N8SEOi+Re?(+4yTdL-pKxiqkHc69%rs)k|9r#jcBlh(%E>GAIYD|La7if^mZb;IdV&^94ap{p(`aqVM?rz1-KVU11&x|9<!wsfXiO<@)wwiT&4+v^MS8zQlNC?0C)tziPbB*z{<fU^rQ09=t?Q5O|MTy^=HIfiF8@kD{n2dy-RrM9UeBMNKmCn=BCOq={8J&zuU_&6Au_r<m1S{KlpP$1`CA7kkfZK_9GVGaC`b6|w098yG;PIr|0TJ>Ylmq*c4Hpuo%@jU`=oo){cGtUay~jd9RR6kkAEJFbZz<fCSvq~rh}1!nEwt~g<;2kuQSQe5<zG61j0<vHB?YWrUPQFvv|54okAwkF`1(x9oYUndpsWin0isbx%S8gM3FPo(ZMH?u2uvP0o{C1#9_IjJfmesCq{r-IsrQ3={iF?oNy@6!3qeo!_l28`t&r=1nEj^!&Xs~RdPuVqRh{5Gh?ojFR&|~N)8RgAX0PzF^Hr*sN_K;>6}Gc>9ic$NrOn!!L1ONL1g4#DB_`<Jgu?)!O}texKqjdJ&q9bdSOI^$m^L11>_X^s9}KPr_=uY`|k#<z=aZ>gHuzR3t>|)YfdR@W3zMRC2)-)z#1DP$W%tvCu&y|YZDa@t}J@n%Nz-I$SKU>N)h5llASl7N=N{*kc9-|VdRFJ^A`9F#_*}6juTZtDa!^+Uw2EY)Pf7m<Ekw_9YLQhCX>Fw5x?^!Wl<<pp}7=$>33n2;Z8VWuq`L@_D|aMT2IR=u}hjB$gtU-njcZX7P$3loLCcM2DykFwcav`M6*pQsu{Izxy-$s_6H6YTc2yD`-Hk~%jGU*Fk$ABU|=P$nM*^%>2YArJ+{18$%&AjZe4Lnbs3lb<*^~foEc5XFCHu7a?YlIwtlvLwtlvLw*F&UQ`;GcJSfSer1PKz+mXwI!bT#S2ZgLbJ`W0+eS97iwC~LFpnNtDDniLu7dY+TArC756Y`+CXCBm(>`C_TKqep?$)(EZsV0bO8@9U_t0zn)N$plNq%QAr*s=BOgrin0RT+p8hEDA6pt{ydpUf^3Nb3*~^huz0by2l5881NRR!oU~1(ndq?PS*-r2M0eD(4D@iXB6xpfun^Ct(N&h>_r}Kw?$E2uJE_+!9|C^mAcxuS%Nk61wBQ6b)o_8FJ%^9WYSYMg_0;P8Xa7@Ksa^PFV7~Q^dG%$fMR23I$JUG_^-z1y~I!te&dr05CZk&1Zp^R+_<rQ6%NIK2$0zRn^qO!LC5fF1T#1k_lUwI)Z{rmZGbByePy4BUU$^Sd-5YLOTdQthreJ1r|gi1JrIt=Noi{Ai8Z8vQc`?;t^8h*x|a!%N9%Kow3j?jYV-~EZ}ofwK0W;%4pt`8{}NE^3|bB`IJU4y_7j!rlH9r-7!x`!#k^Qhg#53>$y)>0+q#5x`gyRO`I=k<9ku90{LT95$;0b+K}1DS%^4s#BGL41ZHL{H=TpHu#*2(i)#<HxGa&26|u!nmkzZ6D>M_nCzT@|^1w-lTC`j^RXo&!&Abo}wGbq(wQzv_j*q-9bXcB<bMsKR5Wfx;F5#bgs0DMf#NYl<i`}1hsD<;bLoI5aahq=*YEiO_%M+Gs#4OiAI@BVdvu%h&E%pwfDP~-&{~~P9#lDF{Eg<)BCFXi@%V9v%U9>V{vy_X5N;@Zs(B~48TP)>6Ej(r~CVQxbytk7%)Z%%p)syhAL<oJ1ePd90$V#D1x>g=?Wo;$dWan&+K+-KSVUz6;3Y|z^Fub=D#5Q+6j-O*fw&X!qU=b@ENCqko;p*THdhyj(bqiTip)`k8)kIQt@QJZ}#L7bfYf1@~hYCq#QvT)fR?i}2xYCPt;0+&CJ7%lUuF#zgW0f2H&sGPQD`!5dga2!*gF}Y-eX4`!h;e_1>fjMx3Nh#SprWT@b?}7gp{hE#T%u@8*=Alv7(YUFaB$$5P@;%0xV95yL&n);nJ7f)m}QK8Y8Kgu#nZ^hT(HYQV+A3<JfTF9B`yWvv!%BZMLPoTQ6H)CBzzM7*@S-HPs`lzh13Z9)@ZJf^jiVSxj=}=N;ZR~hdk$b5B+ACVF;5Npp=F;&<O@J5Nt@e!W(A+w$w@B2l2iVL}BOBGO}T8qQPQrgp3u{bIy6j-Qe~fEu0xXa5oz6M#bGI%}o90jeoxzC}tDxs&1H02R;pL!9=r(GHFze@`NttR%1$+J$eA0a^cTLp%6`}xt#JyXhTGDAg6kt#8I5)u*28QVe8}Oc$Fj2%D5a*&%xX^_QgWZvIk}Sa1=mvq{^vp$}9<eApovCq!IYVi?UK;Lcm@mI)LUqWDx>u77_&V$kl1Oby`xn3rynNRK+%r@#9N4v_)~;#t?C#Oo>n72n32VH+mEei+OGpLJV%&EM_sljTK}KwOGjc^pc|2J@C$>5wh)7$8)-k%0HwR$U%8Vk1J&NIYE*)L#awn@a?LbSJ0Y`T{r+C*z<vg8F@h=>m1hz{kfeCcU?Ea@l1Q<r{!rBhGD!b2XUA!{fR0Ux#P_mvYY4)W+SrW6BXP%LTA~^m`Bb#OGFJ@Stryn#V1y<E8COWI_a&hOanUVJOa)j;Uu3$Tzoc8=Ce}IXHglSWk;XIG<;ST`m8kdsemH7{J->_^XU>jj0#>ZN0JIYD=(gRo_ExDw(OmR#Xw8eFcD0rT#gZ1k`;B*<Yn26wVWp)7;Zg#CuZ-+XYJH%j?ro$S~)T$7O3-_v_6G>=CQ4IfdvuTS)sYZC*70oN%zOnHHLI8O}8i#UQy^y70rQkLSCPPkTo`-f+8v*%pgkHVZouChD{sAu}XYiSc#Fpl5uzfA()cV(HQ}>2=SKh`Q|sCkC0oC(=ZBgmT((g&W~Sk$c6P^ixAP-jL|*W0d_T*jcKUsF{x9o(5EYCPb!ObkF$fX3H@S>>beU}237-fUdQdwg^8FcFKdQNdIIS-?0G&F@6VQZVC@1ieq7)@al)U*9$Ct<qZkw)gcTI2dXWj!RH=I52quJ-&7FxMO$geAywHesrjskbG+@K;8S$8jv*db0y5tOk;Zi|hpNS0b4ipkF&=>_^R+s#cjO;~6cdjRUkuZ|oC3=B5EFscG9FAu|xVj}^<&YK4w$wE-ts;^>#^JFhz<Q1J86KYtu~>qN>{XCuBz$tZQRK>&c>NH|7)X-|4^OQHvOtn(L;)KeWTuE;#KMeqP~p)*0S8Xv#DWo$@e%o21aKX#G9z=A=qaB%rOf8g+J?mp0~Y?LE-9!nD}c*fBrX-$rB7pZ%q67CjfTL!9HCTAxgfNt3t@Dv;#ocitV;7Z0<k?X%g^Vh%Yo~?V1_>9XC;E46ESSu@`Im4X0~M^cxLB?AL9-USx;KXp_tN0J$lBy$#}-BNeNivH#J-y6ZS54c*cb8;3-;KnK>F^R61gmZla^z%VJ{^W@S&X$xS}&Bk9{*kt+g1Lf+nSKSpt}WQ7`w^U+I&*D6xCvgmTe0lB{<T_4zpcE}*{>rN6V&H6!^U~bs5()C5*eE*^tjE*HTW+*T9N*GZGJS!Au%a#oZVMYhI5OZN&c9g<%5JweI5cEP{_mrI+p&^RUa&hojZ7H3xNAkr+Z^UPyE*6D5w$PsG@MM;VvLTJU1&Y@_9-R@1-W_d>c;Fv_Fgh+2y*@3`leIJVFPzqU5n~<}U`>|d7gj5G<&3WrfkiQhUzn`#>=*}cT@|)1*_rnNan_~oat=`t%3nB2Hq*!&5?LmH;cZ0L%~g__abK2AEq~!{blQ?NGVfnKjk3<Z-JAzX)zJwT!-m%;gjp_y)eDuGmFtbXXv1q$D&0;{*!T;Dn~SBhlf<|^9-Wr5voZ-mVQ*&ITnrIy+Zx!Nv+4_%g92)lk-A2KT5^`UYELIJa8ugJAX@o?3B*TnP?gW|H2K!R&SoZ!rN1!UgQ?Y-{4J;#J;fpPE&%WdP&gZwd{3xUnTTF6_eXSG3Ry1A9y}q=Vn;F&da#JjJILoc_o7i@a50+A<e+r00U#BFD&8ZNIRHw&&#i8q_zMk;nmA_c>L*0V0ajR%ow!La(>VE;D;++xJE>P@?O-oWy{SwnqpLjoHy1%{<4;p%z}b@`zeORhINl`^eKq3-q(Pmi=K~DaabdK|fx{K{z;crZE)e)|#}6DBu0{0J6j7Q~`cyn{2_aVZG{ce4fO0t}xhtdf9t9Ei%rM>tE;umwh9y;;f!wv{ZIe_OuEFA=t<y&*D!mQg*;`Q36D$QIZn-Ylfp>s)YUwqiFHe*~7ayY{FvyUojKWsvRjUHb67fwAkG@__ou2Q<PJ+u5z8{^$aPSiy#_L!ef`VIP3Bg`I*N=vRo_e|;z_=xSYSfR2940DmfK)Jo%S*B!GaZxgseS~UIP8gj6dZ<{68#vtHB7__d>%tBrGD%=V-g7|NBj(VP4q%PY*kDm72X>2!9w(j4*rNh3Be~6D#v|djqsMe8u~u1&7B6QPN4<Vu!AgqVgdL*VT^!kb!G!q;79mGcdr;^@e`9?ZxP*xpyi@#^eid|S+bIu=$gXE?lunuFp>uX7>oLxO#F$JI(~saG1L&lPn<ToYcv~VW%yXvjZXXE+Q6Pw1mpRuG<6xU5L<MmzTC;wX*fQ2G<fjVvn|_;DkH8Za_C3v0pf6DPMmMdiJOf%ach|q?@d|wD4c!uWbCSLoX(r2tHd>T4CTxJZ%N|K(sei-G%@u^%K~uE8wp<^?`PR+Bj!6zxSn&OA(+K<1PHms*NS6WTqW9$_}Y%xk98!`B9fK1BLlf6;c0>lf>3J{6L#7R16bjv*LGy~w4evwkxUEsY_;GKM6PC63xq}5j^tWR&Y)PjO`=CTxc_$~QQHj%^`1XIY@yC~VGT#KT2=l7Svw5YX<{GJDMGbDBe{O)VsIKfQAQ=vHd^iD=>aox6}w<BsH<zWt|3r;DKoZ07m#*47;{q%?Ut=6H=&|3g`qWjazVF-TvcF(n2fjzz(W!75ax;m{Az2&Rkf(jMgy(_-d3o^G6>yy8#CV^<*bv{+@R$umq3FuEm!RcKhM?5s*z%#-drbcDWy(xRY~Gju3A<BZp!I_t<^TDPfsGnRSh%7j!ISmZrXE?>r|GQ#~O<+50xn{k*hqDMiN);jarFZHJY_5lqd{$VXi6-TOqEpX46(R<4CA4$W_4j>}ui~DXwyKd8{!7r0jI)3e5L#32xeHm32mNlcN*mcdp9y(PB6?Tgfa*4ZyHM;wHzycDZm>WfIO7H;}+lO^i^d8qc6gwFQ{0F~e0hC}YAg%Miz>+@o|3+Z0=Ldt>VnbTO;=rL;^#TV|o719%BpmirI3IDL2cXp7@aIFGhi&!aJJahUx_Tio!!2U=W}7d#%LKv&g>!u?Wwq&gh<NQskR-zV0#5R)Y;lNRVhd!rVvnE$110o}O8tVQ$iJ46b7i&j{7`WCYw_q8ozQ7P$KKs>zO7_<mSDTR!0VY^}06Aq*~x9=WYgH!a_I-hg<5m_>qvGt(5!snG6e@E^-EPa;!<Fcf4L|L-OS5b=6<cxZ1xWrC6F=n9W_Hf4dtiA;*HZ)l#EfB;T8@0gaXc@IAVJOe21+?PLT0mshe)t`(QH%P~cR<5yG5U@axi$~Z`O%Uz;HwEc8JZSWgfs9)m9C|<?Mcc#vIZ}%z(Xz0=c7K-;$oRR&|+{OlqI?Kki1$d_aT|s?i@oYy39vw^i(=Vb9qT#cc(+5=4t4geeCI4*hwurrE{e^oxm%(`qoRqxIC`<<8sQ*PZu4(NEseh{ebqp4M1l!wFMUqGX_H%W3G#7TlBoB_L1+}ju-4|VR-II=Ud_T3?-+<1Bo->UrSp(8KI<fXb;qbk8Nd$hIR^_QOKW(Oi}<~RJRa@d$6>EdMrbH0-p+GK6P+uu5~nH(fH?7Tfbk|Z~0IFf|w-Ru#IJ$U&I6*bJIq#skhJRd*8HCVS=%!d^FQG=p<6(M$IEBPybY-Z*{K{{79n<@~dUqXs<&Pb*5}!+9=c}K~Qq$fuuLmZXUlgyJ|MCs(@S@xhDEI-lV)|7_+@<mgb`92W>VB&R3ao7x!;=Og=plat&JpsW3`$<x(FHK8sZ0upnYE(78w>6=UzE!&Pz;-4{Y56`W)%8EI@^swz7a@z!-5Z<~rn8OX{Bja_G-Syrkm;s=O*k94lgq&MB=c%Y**kXn+*LX|BxM69;r%)U{nj=iiWU=4jDhJ7ixd#(X_w9AQd-4$*2AE^tbJa45zp@RoooIYjmJ`8t*BV&ynpJn$jKz``mhXJScP)1{y?{<74YB61}nOqLH0(P_uZn<G5ZA6@PAmhf~2_ATFX@N{jIH))?fIdC+n#DDMS8>WyX#(M*-Ib@bV?DqT2w!3VqLetGY|sL!2-gVO!TFXZEyBa2P#cWw4Q9X@WHHOAMgA~w22riRs0H-gBBK^?+GC>@FjFo0gIa7K?iD)Y*r-MF@aRJO+ItlGT&zc7Vlz(kkfmeNB16WfNs9pi1O_c47W(8`^cefmw?I2?JcAbK5Y6Vnu-3&l(zNhVgI2E%Fv_!NgKc3)!ChPnH<XUMZ+TsN)V7pWV?P@3b|16=2KPamp|u~hebNVQpZYQTYN@<OY`CRK9YZ^D;m?YA0EDle)W0wFq`r)#mnsS1N&Te$U8&Vq@TC5|sg?3!`{dXs^<PawOuB3PP-?-G`d>ypKM9QqRSZ5DFP<milkhJ}sJyHvp)sLKQdm!Zd=fqhzhQAoG1{W(r(5!59{c)C7oUg+AC@Ljr6pMjzmbx!7?Y@j>J8b@({9;Zb~+fCd!em}C#k}?HXE~3UY*56K6L%0Gt@3pwMqlev0XpfOX&djGyq4yp=%UZclUU(W{1doIUEML)?_7OdQ#LApMOnfa!8d#*)vnn*XLqXi{E#c;ixLs?|k0RJ%Tdqw_;3Fm7{eYfp+H-akNRb9@{zroK;9s38Sl*M%LuQ;acO%#~~)uE2fxKf5G_F*1Q>9)sA^HxU3%#!QV<~)Fn@Hc}2lDo2fg=HdE(avdz?)muxe2?j_p{hWJDCW+4jU8aH!kIelYvxMiz?@aAmHCLwIrDnE{GmdRq;q?vy(6(*<|%8;+jo9!h8*r*vQM5L&XE;PeVUe9KuTP1Ghaw%O{GWO!P;KD*Pm0#}HG6-&oNmRnV7H`*6*g1~PUtpUwaBa(W{3xp@Hp-kF9=S%B(y>}Y$YGKWlou`z5}6gE=tV{08f=yssmX~or8&CTde~MT3sow$zo#tocCX)MaLd&^`2k~B?Gyi7eun#CmeG^`N&lq(??-QPJ?Z~C^m9&M#gm_(^iTRH{U1&L{QLR$U*T^BfT+Nvo@C!6+gSH2Q$l{^gP&wivM1S->`}5ziqp73n%6_iMuC=1bi9AXM}>23k@hH9w0(e4NA{Qu7lp@Qu?AGL7zU_f9Ki#}6re*!9lVusMO4v-sZ+HS8{wo&5jeIR;*fQ06#Kq}1#KPddL5@oO;u1)PU!+?+9-nTErjkfF7RLAd3IY8EtaDWeld%w5p>|i@{^*w?2jLsePlm~wOV2TT;E1&qHklh(k$rO5KXkD+K48aHe?gcUh!5+2hg=)nyA`vO%!c#lf4Na@J-k@R>KEJm^QdcW)crjHlf?7n~-gAlbuPdLf3?7qirI$!A(+=d@X|}VjEoaEj7st!%eiu6`tD|HNkCA6TSu+XfxG}q*t^#u$fB_v|&!UQs?qA;o{0Xk4w>J)}}N`Z7RFfv4YU%v=<j1<V21GZZrClJwc2EYI94KOVr~~k?X5ejsqiidet~E@(mWylg5FQqoINySb3fC<G|~Mh8+h*spgRz2Zhdpr?R1OQ0c~)83&~fF6ePk>uoyKPi-II!|hWuyJ}0x2c5l>665et`E-*yH|KE}q;b&Oe2B%*<6vN0hGKq*NsjSe$PRh9hRbmrjM`upFU|9xpOjC^C*_m!N%^FFQvSh|>iz7oakfhOr2GaYn<Ksz;aBk$Tpo3<Ysfk7gRUV{{8>6hPin|)>d5pB>Dt1bz9C&5@}O@>)<8~88t!#wGuM#Vmt!xghIbcQ&QXsg8rZPlF|r%Fvs6^W7)BnjvvccdQ&SD24n#I+-(}a3Z`^Yj!5ww*TB>2XT?07yn(lnuQ4M$N-VK{xiX~VhpkcO((}Z4%G1xf)8t&KW!dpznwIdVNFkg=YKw+-?QtaVbR*(U};)$uHxaS*YR4A+mOPp)CCHm?>p~5v>Z-nwvEL9CF8I5V-v)G1_B$)3beJ)wfHe5H_1>#aX@04L1u25_tEX7N~YrbJD2<CeiF5}EMT>HAkOYt(Ze8Uy#%JEW+bq!-I>~36rJw;K`aFv8ET#DEAqG-7GHHDx@qHmbM;pheVrE2H^=CMU7q-wY_r@xL=YSJ)WrB@|NT4h6L9mz?Q?aGFC0W$lNHc>ac$Ng(bf2kX~QaE>G)=)YYI5TZ1+9sZ9Lyy(%nudb?wKs3L=j<0<L!YylbPdr)!2FShIb#)S8*UjpRND|}(BiR%1#N5V8wRw+tZ#VlYpHK|;E(iKIZ4=T5I;!I>}qG}NgG&2zqpUl)4NU;^rY*dqVFE0r^ZxCPmHOOo)}X#{o<I=FN!fG=}Uf0$^L*aWM@R5v13Zo2iCf<M@vs1!$4T3r%$1uiN}<r&yb9&wDkD~1@3(v{Yg-`^q8{rP&LFR^fo!BJUxsXXD0MOBd=qsq7R6OqKX~{V|^2PPaabxJq(RTCiEb)?mDJwdWbe;CiLL`rRIr_J`~1OM-O2PAI%{{4-AVIHD~ByCP4(JkfV3dm{wYPXwU6{5yH}g-TAYV>FHr!WSJPyLlA3cLJ!7tG@&PRT~zeW@)$i;=}1X$O^?wNB@5K_lDV&=4<4l7)DP0T%VYE+daI?kr^o08D3i*^I@K6xt~CaRw#)*P^Blb$QGTJ%Jawz6WmB;f$211YBTfgVe2T3-fVH7=#taS&BTjqWL?(60WaH7eNJpy315sWPmrisREM;;!<jvj2#mHyjS;8`_kv+H-#(A|Pu)L7Vj%`OWPJ!1@L%1Y%LwUeR{?&A*4r<uQU_;MjM&cA7U;Mg-t*L{Cyu|J)=RQe-;e?vO_|U9ap(v6N;chC=Pc5+5)oDT`B&cxoe;4DJB%FQ6<1*^hvCJ^i2scI&?ow^Eic}iK12xEC^r?BE2pKviw=xJF%CNzqf8-2Tc&^en+l}=%`}xQTuz<BXIG(oocs3b{@zEK2a6u%DNYy0iWx;`SLZu6ClZqhowCZ*>`XsQb7Rz+{j+C|O2L@PzCXzs9t`ciA=U^saY<w&p7EFzq{OqK(*w{#3N0Jpgy9WAUl;`s>(!zq;Vt@;Ujjm4r-Lv`eR;^hQhueWkC=fh{K2qs-Af2VN=O^BtK)KcKY-+v;dE8sWhLgxq{$$c@kO$kO%veiFAWOFqZ|3xs*Q%OT3bnK4Y~H2Nln`}N`K5Ceo45kj_ToQWPKeDDU#GN%t{t6@BJ~ZaZ(S>c2dEKGo2BmDd;`NopUcTL#^vUh#}3h%y+^3e0s&Gl;3CLX2b$VmT;e5nv^~|E0``L6qDfK<79^;3DQ(DM(x;_E0i{34az}gC3^g=-_gZQjT9Nw1Jt%PX8xS6Pw)0TG(Q)=#Y839%QKK!$wvIYS7LkTJd4LD)!kEA9FrUR(4P0p>xF%_>P4*+JIDBNy=a0yf>JeF$KOhIE$Xv!Qxos?whn;PxNsj8raO2lMnNa(reo{ZF4K2fmkY)E<$a2_x2U*_s-$ItP0*geJ{qbAKa`-)DIr<*594y8PDpEOgcVszHA<JTBcY~4ThC`Ndw$>;OS}>9>D~@<kUK`%EeZwUR9Uv{%eQ4y@aeMCZrb%BkLl@5kcfEY!Xa@Bb0<!E0|7Kl80UF5&>|TrfR5(X|Yl<{Y2sWIIfysm8>avMwBrOWrHDZn|2M-|2>QfR}WU^5o%JBOj%V6gF`T>M^{_~LK;hV^E|IP7izd3)^H~D4%P5w+CSPvzVOpEaZ4hUH`Uhgi(yp82chQSQqP@W-q=?ec=MCKrn+?z)N5ssWlk;l$t60W&~)j=OEO9&nBQJx+DajU|`P-bmwQbPh-xg90}@eF!00KAcR!;R}%3DP+k2w9dZTrPc6*G(@0#{wc>7+O6N9&gr=I9|l$pbhfWEp3Xz!~}5cLS@~}dw#LF<znKSQ|}~z<)zh`^H;QG-wca+V3-vqi~T^u&P)m@h3w*)w?in{@IX&<P2|GJjyo)c|E(9E7^bVsvTjG+p=LJ2uiC@V!f&=?Y9JaMzE*v+9r?zc$)E<~_u6f&bWnP7s+5ggJxt3v@>1?XgGk46g4V<!jUg&HSK-5LPI5MRyv=bL_>Z?aEXm_-)>(S!c!%g4ZDy%-5sK*0L7h^I;MiU)R>X8oP#<fzNQ*;{6rsRvZ-_1-W5hB<qz1vAezZhVWY{JWz!#G?Tfqc0X%l>-Z?RyEnY1Z|%qEjkr;|Wq&}J_(slE+jgRMy$9Mb8vYr%43!N3V0UvuT-Yx}0|A82zoTg}^a?!)pew;q+FrTd_~ZWH@qz0iC^|A@#a%LfsT0-7P=4eL$wZBT-1Xo$FHBoL}@gR+teLu5ZV(Ehq|%~dqgsceG|GtLa74m38Zkq15HXFpPM(6CG)lA*I>)&|-CjbY>^k&Ozy9PNZyv`HHoWj2uU#o=-NgPerXdR)()@QlYx8~SE#P+DLw$GOs?>Bsp<bk2b)QdOkO*|n6#)@8H{=PULxG~0)RQ>D<etu`?ZyOt*5C<v|iMggTY@7@~C^v#}zo|bkW2U~v|B)Je<x@|wS;Ch>OP?S0tAIS;4PYmp#;hUw^OPopW&64yV)QCeW^=Z){s<%$feVvNQM<kc!V_RnN)~0fVjF1J32@D!x?zK^aQ4#IbJM$(^b;6_!^2mn3+*28802~4>?D9yF(&^9{uVa<^29Al~Nj5uA2VKc;DhL)!)T??(CEU`}<k3#@lt#nDQTCu-9s+MqoEsIR-a;4A#iSe!ZB#Io;hvQIYChY_>SECHWilKHcSd=|lR;Dge-DxLu4yru2iIhK&j?g?rSQGw$NPHVBS_HPbx)+%#bOzVI&UuqbtvNjde&RX2vY{MW*p6Kw6;?#XvEsmBr9YhB0Na^h&N!mlF~g4`z<)%Mo8eP8MQvPO;tCoe8YRdaDbxSbXR2cU~UamPyV2%$9S=|*Sw^Y1i7<UY;$PIwQPl?Kw8?JLVdeYb~;^rx!A2;ohQD)EzaSw>)GHBY9JMAg&Z<VcQs~#QOM`n;Mw5W;Mw5W;Mw5W;Mw3$Y~Y)C%K&_zo(-N2o(-N2o(-N2zTKc=8nAVSKr+DSnZzDC7-cibI|Ud|XC3qr6bI25?4XHItf|wZuN8{Q6imVa=n<~x67xwHM8ssop)7L$LMTQFH3xBelZZV=bfEF}{8>i(G4$5KZ5*BuzV%6{a>zs9u^cbli(wM!kN{n@_J-iuW`We%V@86bhvu25f5(W;IY(DcrIDB*ogWJu9Y3ALPsfxi@D|szS?CLfW=>)M>4u)}BMEASxiqROP63L%z-h3}LW#k~BoMK|JF9SHf{$Bmh1CGkY4{RTxv;2Glj!Xz<muQ3L1Ir@-L<}dAi{Fp91!WFWxdoHm;hO7!%>kuakDPyb&o>%LQ0KFm#mU^P>W-SO!eBS)kI1LBI!rnua*vvG*Y$&T*gciLad59Cd`V1X&=5qaVMP3AnJkjP!*BOwtS>E;&s=^s@jU5`HYP^&HNm?Tq;wjnvIsp2q{%2Lc(a?iBG0NtG=a$q~<tnhZ2&Dqc#>2YAPCy5N#-kBGL%Nbvx2tUgxZEi{&-V#k6}#XnLB2A+)S-?40R?`(Uaf@!kBknOax`u1T^{BnZu&iDm`MAixV<RV=hX%V1sT%6()$TJ)jPM%@qs+J)~84U-}gz^s~0xej0oSFz3+$v6WB(IsN60(wne>~#>}I#t<Zp0stBJ|ngI4a_Z_@k0t|^E@}PX8LTB^&*~sWVY{7u&lR6jd04FVVM_u;nN-Xt2#WIR46z~oyI5|m7<1bC+L5Mn&Q5bhGU>XZih-n!81H7KdXnP2C-mcDtm@DR8Fls)qs}xS*gku2oZP7miEA9-N<I<sd1p-U0Za_6w}-apS)Ay0~9Nc0&BOt4<haQj5YRk#+%lXV_dSP<7KS3>^E3a#?ip`TRK=z_=fviX2vINrJ-&(r{n(hC9^aZ$wuFCw(9*Q$w)2@UtV55$E~xht~y3Y)>0d6l&^*sD1>RzD=a0rcSl)dJy_!by}~@gJF6+-TY@fT<O-W8>vN(OND79bCDm(1N>7(qAU>GVg>-NdQkBH=0$GsW-BMnjOHOVfi}Dspj2-bcqt3JHp$BQpv*R*Lew0&XEzAakq(EY38J9A*26#P}5-SyqG9-@G%J5ew(wudSBywbh+Thu6MP35Jt>6^SEH2Vmn6*(-XA!H*Jz*`l;-Ym#NoBK=JHg{KN{coY_`Bydp|HiflB8TAuu;w%8H2R21%ccNvlS}vJ{$GZmlVY!42rEV`a<~6nGg#;dbe!R0Cw3!xzG^eDnVniSDDx?<kVG;T5zzzs{@s1FhkA^i0NrzCn-oXfZXa*lsOROnbLCxy^hye>PUWefJ`ObfEF-gPVu1whG<s%E*Y5RmRz=X{@r;Rgmnvsb0($ST^@qdy%;ZX?RQKYsP`vyg)Szzj%Q2Tf%h+4dR>Z*TnkA=J>-DTtVK6CN26Be%`*eWyjAXbs>hO;w{CSECy{M>k|e{L$6P$|Sz865ssoCId6GrIUOmsO8%~LUP~#u5=m8-y?SnDCAb=jB(kIq|A{eW&)xJ6rkdkV=ZPd^~EAb+|zTr-tYpFQ6!H=#UR}znnHQ-f1et`Or7i%E1@L&h!9ZTH#Qn4Zv0Pd#7N4eJgf@#?R7~EBc%d92}eu)?eOZ~YuJz14<V1@lz#5$`rsTel~h1;lRN3*<d`4qWUj@nWj)6?N@LI(o@!r&{QRe0`GBP0=aaF3>FPynhBGVy9tY!r6za4<y5=^AIFWsYtdV*eYm>Pe-?Y^4s)2DRow4Zx+%v@!+PB^73bc}rGFpl@UKY|0FO5w#k%wE;b1-=DTHAX$*Sd$@B-lS%9xJkw%!%pwdulC8B#tm>>&I+OSbERa(Oo#pn-Lj7<lle*XDq9NfE$~thX>s(D}TauevYJ^L*=u61CBrFKnxtZpgSY`1w9Dg>vMVYWG0geymCMdQ=$++W$S)*FrJuNn4r5y1|0j*a1Sc&G8xk5=swCmZIwPvdoy1l`qZ)oGQGRQy`jnBxy?#0Wd!J1`j7N3kFBmE#m|5_7CFBq{<cJu~rOd(D-t?^*y*F}-SVW9Q?US80#W{w=H_nlgYm(+ClN=wG47fhkzx|Uw%a2RUEbf(+{Y}x4?SbpkQ_6+zBjhN}I6azZY(<$c`!Kz*<Ih{M@x|*odkx13j%YxX~S(972>#bIsS0ayudZ7g6iziHHW?(WjcvKYj^Z@4^GGS<x2hzjoR2r;6&Sr~t0OWZ$wji@_I22U%ENz;K?1i*?GrD=yvfYR$d+U>r2)|%5Dv*tb!N_O9y00@#PuYAU59ZnC+2+~i+2)UKV_3L%c@qCih%XR?#a<9Y=rn2`BHoiG-_`0Kz{d&$pONyibrl?8F)tn51~;zFI;*02z|h%0fZl}<SVItW88!9^#FrLbX@uG=q9*|;I_wk$haO<H+5H_^t$aZ2CEsN=+nm+325kEPtK|<^xzPixhLBLr!nYx-Z69DY-8mxJ1FRN4z-n+EX<4m*AY$?etECSFF1CyL!iVcfyYSlwyce|P+EQL(s<>KTl~3Y-2{B^pFsp}YKFm{BCfpM6OPoMMo^b0Bedr}Az*PShR6koLGv@@aaAmZ}J@DZ><*90S6a<IZx~gm@>NB8)c0J@QghqxXfi!pd4r|;dqN2@7V6hkQC<G1)ImiwJJ4W~;Vn*|Te53};IfsEtXM`AztSIqdGJea7$QULHl&t9A!+!`8*n>lmvRcT2;7rDAVwjs%@G1fzcTo3<3k0x})g0J_JHSj%%O{$_eErUhtmnzVEm)P-<;k{&PwRizPcR%e#V%(c?kvMO%~%C$!F05Q<u?}^WdZ9r_>lb_Hi&@N^UUFl8Tz=E%a6oco%h@{j3{goFusI~RgoZ4DE}f9`rwl9yhzoM6c35?>qyKOG_O3_I?K;84jo6<koa$3*Bw$6K4p5V6tlv`hu*Bk9w(3eScfShJqzN;Zb|JYJ1RT5c1c0mqs|`b$E9R_p6$LF=4F}3CJz;6JBWa=DM+aDKSzZRm7}TL)*$IAUG%9@PGgWj70>!KD~GJgBd&eg#;RDiV`(@l;8u2Sq@`L?Ma795RqJlFRC6LO7lP_`9D|B#j)|owQq|5zOSOw==~@~2*-xq`)syN;byrdFg6RkFcgyIoh~P;@TJe5bc9%nk`+CovlH}#0((Mx2`fwZSb(08NCR`D?&gJkk(H`?@L{}zsDLt;R7M)o$czYR^J(+%eCzy_x1TYs5#Kka<dMO(iMnKy899X58`7klKrcn9K<6z1V8`}wV${GCP<j5B+me3>TCEV?cvTpk$KP4=1szk9n!@$aD2KmE*@XW#jszNZ1;n`@0!7p@ls979BfjT2Furnj$0dKs6EH(KAUc_72PvfGfHZHZ%al!~Al|4g->wz8`%j84Z(p{Mnh-HM<6c_|Pj$hy!WeQZ5(bH0s*w<kWOad*GPfNrq<>MF0*bzIUc;Ty}>~I<sK}49)rivdnW|3zoHfM*8;%qt-^?L|?vj9Z6ebSM1Sho0SbuwU<Y3QnS%dw7E2%3E<snDxOB0Exi#>zNLtFROj4VxS=IlEUHCpH;?B(8=LSMn9h3*|H@L)Q!AG!inVy+BVMK9==7FQ^3Bs=~Lk7@JO+9Ew1Ecf&>D;o`M08Xd6;)I|{sVZ*kA%_A#_(=4x=BYX9HnwL5~0St#S5N(OsODq6rnv{?m#@2yRv#2r`AdjlD3j&~?xvXH@33ia>$utN9AeJL+-Hi!hAM3ODj#RmClJ0jHi`0zpOq_dWgs0JV3<(btH9q6<nnZcEuy(2CC&-UeCPg5ZZ!k{1NlbIc)Q|KJe0YuZ7mVMXZEP=y(tTNXqr5U|2<fZr{T3RRvtkX6Fo50g9*K*Ly&Z4D6i7I`tPVx6fsM_WC1sHJUJBC;7xwp(PPRuSJvhs?Mr=*8f?(jLI=Z`f+-rP)n@rY|tpJCSa!M26Xe-c|LMyLTE0xA+DwySGNBjC(<9=w1)L@qf+Cr;Iq1qpeY5jvaZEsGyI~dc7+gBRH3@#0AaxkWqVWY;#=g`pJ(@Q!n?R{rezt_^<-O8ZQ(S|GBQEF)KvE9W5!m&}i$vZe6jndxf(d;!!2KTkJdn7ZJw0Dto0ST3~Jx*9r(e4DuK|y<G@LPhFg0>Y!JWrcQs)(h%Gx%!Jv9z_U3OU+{K+_o7JA=bbtqg5N>3W(rB#mj37BaYwwxH1%igwFjb_DI6!9`4ipxtxEKS67TTU^Y8C+*|3uE$)fKJ2c)m}oA2-IgcqpFwNsIYGu5l!Trs;ntKeG$o8p2~$(T%#<((=~?t80pFSe`89G|jNCuXj*reL5VV0AmzpgZ6Y%~FAtm*m3Cl3%2H8=)slnrOJXw(HWC%HN*^kT7QEB!<(i$p|>Z5qaT(~rb=jJMx3s~(`Hs9bG`Fap*+UwZ%mPA-+8T=ZwHQ1S0(!RnX0XY}^vBS`IczTbU403c1{?vMO(C2)d%E*K|rD$Z5-mZiPe3W(2AZDxvd<p^bHHw)kks%jDzKTw=85I1oQxiI-uQrCcpvStg{V?90z^h>{6oJJ7wi2Nx81OF9Snc?Ui4pT)_z=#^34G6)kYp;xWO1dAD!5`G2vE4#<--1&rEj}|tZ(6Hk5#;7g@lFzKqpjS-b$hp6W+!MYN~CcuvAY7YdaAQ*tz1k)d{n@ALr#Tk6pD3lnc+_RVP$x9{VFDyOuKiNmEX-wMAr4FPZdqm$t;kv;coLh{Gw!uz#lHo&ClzUgy%xFg8uU$jSg0FFI6bCb4&m{J=exFap2qvU=gsdkKL$-99;C<oIpz&HW`cp<@C`>C}~3?Ax;3D-5NXQao0MR^Vu6iP?ssf)Lv{8-sib+blkE4FLLCGtNhi-<63&+OlU|iIse_B`nnAEP7Iaxw55UX*U7E{kMZ+XYi6mA>Dv|!3eI)25AGwxiNC8E=ZGj6wzEnp6f>?>gpgp@1E0+_Z|cSUBP7KRQNkO5)i$l*Db7Fkf0SjvPoe$E3fCRD|GZv&8N8JP$eqj#TgukgnwQN>9+hb-@#iJyPpxtvAwuil8MEo;$|({#X8;bxnw@*Ogq?S-ZHNph0lVyNukI`P>ioBQ7A=XE6MROx~k4a2*Pc|8p2akRP92h%!G#NBkHVLSl~c${57`xDy^S&V-7k3*h|ouPbgQyJ~&xWHGbxpagx}M^5$geoTM&}sTC%2=<uX^h-y*P-6>39j;&;?t0GfMhpaF$4+3p!%LZ+wk4@g!n!Hbu#%PTu(9yc26~zj*r{xM^+}0?7>zgDWl_v0=B10)K%6D32`DB@xY<#gLP?~fyN?7H41q^XT@%J6Cc*$NV#wsyFW_l9~H!#9(DwAP=IFM1_JEJ)N&Ir?SO<p*f@TiKDXOs11hWDh%x-=O0#%QK<6X00^D7!}R*VZV3GCG(r1jLFqCJS*f%6plOQrR?zJKMpox@@mfX6b~rbbwJo&_=XF)d-{xYm_Z$EqE#r1IPt;GJvY(^d9+2Xq0SdTa0(yq#y(+4pVyhF=%A0C8qHld4o;O@LePR&Q;6a3ZG*gxZuf**Obe0e2a(DW0}6jv*R2%WI?D1ZL#vC5eBm7)^0DzEzViA#6G!<@RW~kr4L($PV`nzwz?xUc1yUMsB&=P*_IRR=_6{CLCg_OL&O7w0vzj<j3*;Yen(FHn=?Y^I=fbW=3I+=F}XLNo@$wW%W-skW^_)=btXMH2xJV`y`+92@5K?%5xL1D;Ar<2u{2hRBw(39V+yvIpu8*AhJvytMC*UcYx*3nR_XM&3|cCoLT8|Tn2ExmilGwQDeMvy2}%`84Jps~z+;tgizJeQ0dINr$im8bYp+5ei!g=4P7(I_7?gzR2%B%g%N;2X7GV>^6>atQh{?Ai-<`+3Z~KYVo7(h=`~Ka%X>3UyTtYFUfY;a!o>*&7%YZ?S8QFx8s+c?gJ3M74pMaEkY|EVjAm1Jhq-j3W6%l9TZH3BuhlaAAeQN)Cw^dkz=)!)2RT~&QWI8X&o`sQNqyy+~nTNu00#j4gIM!big8Mq99^!U?BW4Ax8)Z}Rf&PJ1o@hiJ;on=vjM(9^>$uoThmEn6MRaXsd<e5%LgDW6Sp*2&_Ia0K3nhrp%U2J|XvOoOEoXVWLj$|++Po9xBLTgz2|mez2`SX9&O0(IJb%XFx_6x6h|2&$izeeX4GJjqUJ%qbQ$}=m_F_8RxDWkpTrEVHwlM%HvyHsPfR!Jd+|NZ8rln9GN>jBX1xqX|;864qPt~DP0)?}7P(4iN%A0#y^9Ol5p3v|%zlQxQ6aN@RAJrLmvsqBqGYrZafsUwqlVNtyt$WTk*;kzqv?y_?#cA#tCl#|QCn5F<1r{t2y%!h4c=zC(PFjX=+0Pe$*-9qD48lA7I<XMn-8j+Ym4?&^C=(*A!3c7YsyrN6c#SFAw@46`wO{nu$z|Ge{PLw{k*sZ6o>F7Z1^LA4IY3M{e}%u{flYtX-$N<}FH?X`W?+6R04_``@ZbYrq*$G#YaC$@hTU7mb^};`yGn@@zg<%q&e0sm?AD+EkIlc$^{0<DI(QBCX@vG@2d&)-3epUEv;pAjD<&`in<@q{+SQI9p^#5NRHX;GW*6)Pp6&K${r%sS4gU&byDH`pY+6{gYqy#L&1$n%tKCzs5;k9r#B6=XZjIO_tGy7d7FM`ABU>AoQvgF=R$Fme<<+n<NWU71?cM)@vi}eMy90l>VAa-Or4?WS?|?BH0+D2|woMQ8Oa|7gyXu*0#lOy;db%22*G;5%uen}*fq2zMS9x&OMk(+D#<d4q356elYrO{`yua$p1;F95+6A_Ml{0@Af56}1b5=AVS^dxJXsnqJ*I_<er#lg}sa9|3iscTX`%r-wh^Fhsg6;&D<(iyU03SUT(O7RCTaZ6r0+o@AF7*JkMkC-F7W4;30b+Hbi?#@U&K5uhmKa3>zW8K|H)ELG_0Y}aZ+jC4=mHVEu>X7C-HLZDc-I&2UinLmAa0=p?TA)u2$xbI`r13VBr-9VsD^H1C-{&S5YxAA2Ew9TY~X=SA^_PyX_AZS1~C*Tt`LYEp`}oWNL2!|G1q<STj=jJf)qj49p&@x{w_c6a{1btB@5#7BmRvD^V#gO4$td(J#fvx^R-+5Y+zjb&-$ChkYf_M^{9-ph0OZu$sk2ZMx0VIk#I|<M%olaJ(4LqHJPoNkvTRIiJ`bu?0hDH$(F>#3o_|1A>nwR%ucYV#DRg#5~#?T+>x=dfOOVvDz-b3(W{2s54I;~G9qWvrDk#=XR;$Bp9Q(0Cn2K*TQX8-Q8PJ^Gf59_MlO?(OuTfcWipY=q#>6{PR?XZ&ZI}p<U-D5PtIgXE|Zj8CR;Ma#HOM;BRP{bxlA&0nS|sraj9i8lgp$fXEG;eGSTNm2XqX$pwns4UWfWXE|HLl9S>6Sg1l9XOkYQt@OvDNy{}e~IByxG%8zv1I%a}P%t312fevo&nOu_bKrSbgLqI<!HRui4KQ}UHX30E0W@7RlonnC!+-znL0w$i9&@;#$2v^X|3fa$NQcG-R%9+fOnF&ZwO!7NUwga)Pf9iMc`CNav{&U~kG2_FHCpZ2X6N%^McgygD%?-pz^V^0yu5izEC}ds?*2~0+N00g9l!@lI%pN10Zq4lla=D@Cm`{$GPlJ-iWzr%FCh2vtnXc}QwihK_e12d?HDsh8WXO19ppW=hLw#4$Tmp8^&JMlvq~7S2AMBf@A4YBz8BM%l&i&+$O=7fMDyM-6Jb-j4qlP@j3F{AP2L$uH!?1iuKZRN2oNQraCZpl@^qj`@+<6S&GV*(%1Nsg9oh6wM#PyIllsBS>Jfy!Tpt*wCz3<a&&7&uRp=O@V^n~d*^Oek)Fe6yf0=A(Iwn0L~6*KSA5`^KZobDgZCX5DSEH7s5&?}8umpgi}={3(th@6}m#)4-Icv`YC<~yx<Xvc$*$h6x5HZ4PG4<;+rX%a^7Fj|V-B2fReex2`S;L>nU^5^r{=daISpTGWl|2k*)EBfoob-Fs2_ZRwkRX2MrO85Nv`SbJV=g-fdANzS#Rrz022{1q3;D@XkPCJYHDs{e>5gwtvMKxQg=Dw>*+74}tI}8`Dbk3ecbT@cA7>OTCc#B+{jI2XT6(_TL0)`MBXP9R~jBG|Br`XxA0@sbnnD~_q7w+*X1`(`|#IGU3A%A8k!1gYQ?*kY@E}i5^a7{zT0`5CUiGhkFWH2Q|H}}~~c&-^_bj_!RjVjnyOY>!u88tHz#}%QVLdL~10?;BC!6Y{rWk4{d&}ZqTI~fP6B)Fcbskg|T?4=>9sYtIJ=1UaMh^Y9fSwAWPM`Ei3&ir^3Lc$7Lm~G_eWsfo1p53(8@%*vFh#0?bx8nIUMDW?AS9VgKN|7&PyWdK(X_VKC13}dDh6ESY(HUY9XthN-F@a3s3xuDDdrq(QH|`j2A};b0f~EO}+$nx7Ze9xv<im*V?YmCZ9wSP0HyB>O4q6We=&sfRq4u~4Q{E+c6S`h9!kc?A@oOqr>{?!qLDYbJeg{75wD02{t-2P@jc`Y(y0z!E(E~<FL`$K@B1JA$yM$mKN}>rEM~B92$1PB67X>|w>*~%FH>I+LdV4-^)W5H!2x+cR5)mtI?(LfMCjPF7EX1xA?zyX2Y2qcQwNwsr<r?X>a(s+OY?k#eyGcJ06m%gsV05aa4DJfLl%qK*755?3S|S4Z0}<S%Wn?Uw8j5}_>MwDnEDmBk==u${taFHY$;ea{L9Mlv)n-Xuqxj>l)?6wO=t{k%YDbimf_CKfGVqE#q)iRUPO-^MnGIA1qJl2PuTQ8LJRYfxvmdv@(wB!LU<dp5G1sz*d-hZAYE4$q_h{XeZM~>Du(oDS<&+4Imu2^c$|oZ0J(C9$WURMFm!*p2hm@?{&6P`)DsW}2kHeQ^wsY8(#{ZrZYsF=MI=p45cgoX)yzO@Dnmw{UXwL5Vn~~a4b~@zyvH-`f+->POv3JB_GjqAs%pAO0fulo34MvO=Xbvpf>s<8%5rEepw|!rM_=vH#JT0OTLldo(-*FgY>ox`MUOoZ?WEs{LoGn=Xr4hpU*9CK*SWl=MEgyWh@_>-c=Sr~AN(!n{H5eJQCC<7jqOr*_sVkADV_WP(&yo@@LLI*@V&)M~+KWTLlR}fZbd;pH8c-ctinS#ylzHMwsUkyTk+>?9Ot^-8%iA*2HRYmOu@v=-I#Cs-ibc~1y>=C6{mmlA=H`6eMj87F3a&&FRUFYxipdbayAGXn)L_NSS1S}MG`cELY{mV7NidbAHr!0v>jZp5r`u7aTQT>`i}%gsk!oZ8wqTo<*IHQ#NxF)uh&UsZBhBPITtvEn4#;V8kTigE0J55VnG_wU0|evbi=+h-#_%k@<$RRNopjp?_%hlFJ6Fl}G()8y<)~Kp83C}ygTa-sB7?>^Oir?0VXH_(*#eZ=SCu<o1b1S`t?Z?cR-hF%vV>WhggzR=+U}}$ICJPcv{jz?*1wtc_Bd(QG)-zo>Zesd&Zh$n%hWTow^M8tb+Nw9R_6UqXN!~e;G#Tolsk2DQJrAtvuaeqXh0B8P2J8KaWA~6zkEe9A9$}=GzdCNvT50|=w&sv*Y<CbK{5ZJ03Z-D0882**r<{aj*5xj>IWKye1J{pUP^=t6Wu_Rgu~(JhJ4saVwpdJro{7Pfin{M)e$3?I~-ItlsppSu?bXS%EP$tV^ttspgzDm*1LLyP$BfkpaldZYneVD4R=ozMWr@)9*UZ<)=EmdQZ})Nz5H?Eq&7%T%6r&*x~Mf-x^)0Y!cjqlo&?R-2vDZ>v!P+ulE%h3QmkExPl92X<79>h8EjkqRuR!YTu<{{h4W4tr*<PbrkC?C))L6~gZ)O);n+*C!TQU!rfe)}k3mumRxeo2y-48@>G}Z6$k6DzqBw-eWCq<POWsMIkgFOTb?fhCr)PH{<UZOZw#b@eM`MLVNqE2^D}NUnKRG9WW6`0i6&l{-oI9&mc%L)3Sn&zUGq)!-RtdDxr_k`@_@FI*l51by`fuTiOZUTbogD?r_2oV<n>iG{gsIx^vO;~*bGT8QfT?O^sn1ke$VMBxQ-O+ZPd0+;Rdl61qI~i#gt8@H)?IJo7&?f%NM|}A9M#FVvxv64vb!A7+1K*H5>AwrbzSTu$yu^)^=n$4{eDnpm^=xegx?}GUH{pWP)V4z=(<av8UNnKPkww7{t1Nj^~zO%4L*1az%nzcw+gMl5&mO<KyME*nhsiOEsStA(5SCr1&#{F%t~0Kq=49S4(+);tU;1NOKJyg`V<DE5@<QcFfBQPUP%Z|zyM0lEp%pl2rqlkZ*!rg=s+XihSOj{`x)B$3v^UwXk1RvA|Ih!H$Ygr-~7(k4$k(U{|_N^AT8SAa@ZFiJ3o?1;jN`MKF8}g+9G_z+pEH9@vai72YSMrOo9&^?UAUfp=<S8g*G{~$2JX81g^l2_$7XDIhn^3P-kZ&9Lmx-q|<v|uIK=!oCQ!?3?P?0=DT17*k;m^E^BpGWyye^`JOVs2wb_qE6S>AyJ4JWB6o1$z#!?GH4#n9JJy_!P~hZN#Uqyk2_wi@8u*^YRuO8$t~d6Eyfi2vLzKNT@k4}{>dXU|c&Uz_*_#io(Rtx&XciGpia1I@<a3i3!Z?&uSP8ktM!^^*Azb`BQzjoYQ7R)ST^LKp6r!Fs&x^bG6A+)2e;-PP3bCN1+s>?*vKk;fw=*lytOkhLOImEs(cLM7g%y%k14MVQu;SEefRKmTg*iue%2$W~5-QX+*x=wOMLLdBrlTn-I*O8}lPS@^EB*_4I)QRhC1zQ)1zqv;s!#MHC@Y@#aBPp~W-~fr`;kIT2~W%o>6GipgpxciI5(uDC~Ib}a|K<=uOm#yuOpF;rL4`?5kfuJb<|3f70p)?WyP+e7QHD^tfLmn9$+ZR>!?L0YpGaAEi!FO#X4${30(4gf1(5jjh2dagbyTDC@Kq@-fnU}ymB7ueW=O{h+2b8wEcGDbwt`)EIiq558ExBLAz9-8%}W~+VTl`OS20-#}9Xx&TVz6d#lU$$5Hlq9QfNPt7j$Uk^@V?&zZbOKa#SEH(Mf!cMLZHX^sat!Zz&`b8H1!Gfc}e4NVq2?QO6+rlH-3Dz7@kDxxKeO=RTiIJDwYavFAZ9EsN_JGpvw9J>8qZgmWK9QxaESB>h`Q39@acfI-Qa5K47#uzZGLs)lXs*-?yTA%ik&ttO>BtP8Z{O(*zPr7T9XY*(CzgzSBl5EG*dDmFZoz?YKGv}*N^CuF|3j`5&HD6pwZ(cA(N^)+PZ2gd_cGJRu7qlbnkd`n3vvDA1w%4T$eH1XV&L-vjV$uDt$yBflg58qjRG8wLg|`(3`o8Z4AG<!R64nOuyGP99q|LZ2<7ySIFO8mmKL33F`Her-DF)jludhjPW8W5O@Nj)IKkEqTGvuN9vGeYpx8vr*Y$tipXiUdut9{0{H84RnN$if0Bs#Wrk?-@eYVkMDs<=lCgz8+UC=PD<yA}+1!3{Imh<fyfNs45(h&x*oM4K|+b6N8?dy43;xtG1Ij`iFKTlu5zdZyRz2yi+MUGZjvkfk($Li*QD6{^E)l0}5~$KIm(^VW2c)WkPcg3dMgsPUfUA{b`k&MhY{`lB|Ux*}lXcXA;#%+&$J_AXnou9b;g7{PXh??HH@E8?8Hjc^JuJW72-90Yz^P_l^H-6DoHnx|VvN+%}_lRL)!E9DM{?=PPe%5%1!vsWZhyu0qt?Cg6Y5==ozL01+c>!QE0pmQ0yLP#6PSFqHVZ1Rv;3({ftYm~ZQ#|U)gR$nJ&Lb2<^oqOM|mA5L1k29KAQG9y34R0h)kSF$AOn3sqr@M`IB?gQeX?@_dj9yAp32vQQ+190S^YcaE<kj^Peeqj!HeF<v1ygbTCB2#cc)+Ms^+kSud9@iz;aj(CtllC*?$vc%dLfpTv2lE#5N^%YDVYTZYuUWGgy6*sj^jGw;Lh9(-BzeC4b^h%riXc&Oko)03?3IJU)n+z2q9)&f~DiD(2DQLhDeONY{uVS{>a^R$YyZ}i7Dy`dvd&vR4P0rrH}#eL8zDht#Lv>#pY&+IEl8rAKNaBmpm@F<Tp6DS3i1t7mk)7ECVh#rjVrHxGo!8VDpqq#R2Ix&RQD66BzQULWL!LuSEr?=(2{+Wo|5yS37E8>U)$h5cwwoe4UG;zLo~1>d;eSG}^WB1+J8}=bXE~xFZ~}Yfo;w)-o|s?dAj27Xtgb`zpRL>To9X8bPUS#Zg<+<@z!&+BKEoGGfy{$yzx-V-h78wX43^2!$*}ekdeeUr?5dyqA6s<-9Vu;)QLcLqI*faR?cPcGUST83qDLd2L8bWh`pFT{Fzf+!u)2%lr9MUW}-ZaND;0&C+FpOc|_y?lIjh5B{IJZj4s^bC0=AZDsaRLFcO+3{?gs^0pf$fNbL6Zr0L0bZ6E~)K(Eh^ov=Y@L{j)+LN(nYm0(6p4OK>ogR-s5--}f$h#Q%Djf+1OXt3As;X{!30zf1ST{~>5-U^3q0Y0Y#XFkF2m-1Ub*#FbF{ETgC6x_7l(GG2#5KyQZkSFr`=@g$o9zQn@FWA%<<hYeDSbWW%<WP#6$=iE7$jco7%b10I(9V<<S`GVj&1LD3Mo)>$%G`bP#URYHJ7(IOC1}T#Ccb8DIC$O5v^en&geM19%eA-Ty9k_8G9{-1g%z;CAn2DgP9DH-8YGDu=eu*UZnf(a$VN;)U6l(#S_^ok(Li3S|>@142&pu<i*0R>xfw_#Jb)yi-lmTR$43-_f@mRL?gpi@?x=N?}%G0A@^0e1juBZwCbeAQge}qMRMpS=Bs>Zu{hFqmZnJ~e=pMgaJnuGFb(T<`DMQU+sBI~l%(>GTP%+BOTe(zDEsa<vsh#qJaCI8lYS|=#UjgKR<qdBFTU|tv6`ile(AWyB5Rg{`>L(9d{_}+qFFp?xIMK9C?yl7;l3(0F<3;Gm)n4oXwt63!+}LBfnUq|U7nmiPiO#n3xSQb`JF+n%SuU>(nFAGdW9FJ`aY=_w|82BS?`qQaK<K_n>}vd_6vshaAgcZ_xV<bbu9wc&^aq0=LBxWCay$N?YZ3~ox*w_&Q(@}tR-mrB65Hum9;qjYcsGN7bwICMZ@t9os_<2wB*FWJ)or1um&e0Ii`0KIQIf+YedW$VKPh%Qod0z?}kj>C+vbaZQT108AP0}M|qqV&awh^t07pfgLHXB1i`@(3+>}08aS4PIKnO{7;d$i)ZF!pb?5}#3Yw|iyVjHv><O4O9bK8KGu|IqSVka`Q2vR!?s;RQ4wt&;sWm!J)He=N-?(<xN20Gh+Z&eU|GQjvxU2f{oNeBfiKhUYYC(XFJ9-`>DiviROevd7IB7&abO#=zaTpArxbTr!YX2*zB;#3r#lGvusOzo-Yo0$j5Lq0Ff~|;0iz0lc!sej(sx{-pL-GAJDGk<l<)>}={R!ehvSbH$?#OIl(c_}SaY5dtu4oIu<@?`()Us^baovz7wZqei6XZ6L9)oKt)DV&e>hjq=4T~yCEiKa6E4;d8ndez1MT|WavF}*ixWd%`(pF6YjH{GH$_pR`jJ-G;nzMQwn38xclSoI-#Azi`t`@Q@k1Mx-wvb6Dy055E`X~)6h!Wvk;YC`*YY(;p-0O)+C^s|4yC$B@!q|A2PrACf4POdgn7Ov+Z8&+|iHSWmR}_A7#5*;U6?9JP8l*I8Vg+7G<VSMGwNwYTwxw9xO-%ae!N9glK;8Zui?~U3+MhKK6+Xqs3ioAQm-~b@WdL6*tTMRih_{No*~G*HW~jov17%ATrrkX<g$ngBi1tBQG6YDeT4m1VM&|BKXU&0u1*fa#esdkHzpqi}r{}ty%RIJ4%*?tY?saSk8`v(W<t|Pub8eDQM>{jJwe|`Px942hWf8ZX2x$nX`3&q+N+#TI>_|4#>V$y9LJQG~gT-|s!3+cfJto=x{Ix(w4kW&EvGfYcL===kh{UAN_+h6rpCpYUp*|-K7D+lv4Aq>W!c1Y%t?aNhLv7>6h%D=k$cn*;tTsC1<j|OrwXpEh$X+#LptCZRhw=nduQQO32X$p1Xb!4MDIJWo7-Y-BM8vB*=hNvvCnlfA?x=OsIPmZSoS^6fN7@X6y)f9MR~U<S?{pU|t+;-1GSQf)ak7V~<E>7+=HR%DvMR|OC_Nn-^MpYtMMdtCE>1-t=Hl-6v0$|Qc2{-NwIE^Ys{tFPtY0V_Gxr0#0D3lfva?iMvdG-Y!v`#=Jz+1Ugmn}VLwLiekmZvb*g1dT1vtHW{`may`Qsn`qh1R;Mp(0yJ4&eRRjv<ew+1+snl#7NvDBS}v&!R1vkPl=Fm*wO)yd3t19~%(7Hy7QDQXC9jKe@$4+kzu;O~5SNzq&j2)CTRKI`YbXl73(NzEL)*~uKUW5cKwo()UoFN|;<s7~LwV@Cqt9a!v&j2tXoT~zHXAYwA~f0(ZMvsN@n$>{h{DZqU2$jvKAnz2FNQgEu_LxsY>Fi>)GHDlJi#$OR53{E}^Zh`_4hA1kP^D-j?I#vn9gPYQ!7s;1B9HN5vc~2Ldg_?88rSB>_wbunkwjR_Wl8*K>DbEnN9Ib}5quo-f1Hip$G@k`tT4@FgOnaUyrvTOgNfTurIRuUaHM^w9kySDwjtNu>*0wPc6)6_X9;a_Y<`E8Rgy*+*qJvn|dhwRVfJ6pxOq^DhL`V?bHoe*@lv?-G#W7|x)kR(k$tyc!p;;P>;>uXS=ca073JsOfyeBOpS1JeBrMy|-rDc1m12HstWR|iI7{w@^LJg4sDXFruK*1kX9>-cSR++@H`svCHj@49b%*vu?Mu{+*#EqMr(qwJi)PxT6pNy>Hzw>2L`3G_mLHMM5(mm<^Sh~iLuBGV~g{=qa4hmBj(K&n=Al&dVfe6vftkqN_x{<S6p~ZBh>ro~z;|m?>O2&W)gvcQ@9l-(K{w&ZT!2b?LpJDa|0oT}s=yu^Yx|GITc8HFR3=|=vvzdCflO16DkU3u*bv+jN3`HW`14iX318$EE<Et+#8d-BJxLY^n9-tV>E#Y<|X3EQ&VLqIS>BLGU?e4qzFm>qYVMk)iH5>w>-m&O-peY$*wA^emFm)zOth<vwkxtodRN9-*SF;a8S0cvJr>2p&djiL$S*;qWy4Ozd>~4<9w&9Y<g{YFZo+b+ICP&N+Ke`#sw9I|(|4nToJ1P51x=-rLviX|xh0j)Pd=V+Sa6-C}DGdb{+C<R279yn<6Z*?BK4f!JAVA#hx{M1oBHzPj^B*Hfc6soykHc7Spc+WFtb#%G;cQ&i6XaW<&j}FO;xo!5OX(yM0W7K^nc$`aEz_pFD+=7XK0UBm8Ng2)Q(j>MSumwMHsjJ{H4k4vvXXZIAX)Jwdy+lL{>5aXypZr9o0cn2x^K}v(VHjTlkQ3PL~owx%@e)(Gtiqei^P`%lzHqbHvhy*h0mEXD&mz=)v%<X7k4K0h=WVPY=F$5lq~sLQ5SDfhC^>WX(0|=+OoiT>$gn|a8J{6-I=@XBqYZrlV8wDc)qy)0y=Bt6tIQIW*|dWNG0b}HU{*`Fv$VWQ4U{ZEiyCS<khJRf7jGyzK>DLz}76jsx%1;vp6gihRQ9h9s9X#Mu~ExttKzzVLH?I_Ug<LN+%8`>3Rpv3EtVkETuB!^&6`c#Vmt)o`$|XGFGv-;Rp9@`q3;Wf{<Nr@v_8OA0yVdEg>QV<msFw200&8$cI{`ko5L)J)r<4NnA_CI!O2}O|dVr)J%!7J}^M04CRRzJij2}C1s67`IgzLBL(cOJ@rUpm&3*uk1?Bamrb0!vhCDWJ0;fbl1W4IwKK^TzAe8o_BE>Y&YI{{H|46D4fpp5XEO++y|J92G)?Nw4df;;{YD*KYWBQnrt#2KrXN>+*-Tn7GIIG(Dmq2t383p#$u7-!<mvgyd#O6t<y7#a8%_u4O+#BS29^~!;tHYm_aqa&Dm^3fN?4fwY?K}5&Pw@`^YJ!(#S#{OnCg8JM{%0N4qqz@b-)~6C(COD0qAfBM~yXP$SHo{AUMb}5jm-x`lig1&=+!oYXgx2<T`T!;jGM=N4xoJ{=^~+&)U-Ek*ibv>$DKnteJ?_REd>t`5kw{hG)fA)gfY{JTjlc5eO9fReK~bW1d?DgUU^t#VjrIe2y%&SUg&L6}|3(cOJ!sP*kRz3*A%8&}R1Z%5$}-oFK`Yq2!YF&UALwT?c~LP6HR*K!*vjVK*Zc8M1gzjo^+29sdMfvq<2nrOneQ48wR=4&pFd`rXJEx#P_mvQ+QYVk^Z{a5Ji;W@XGHXR#)?mC99ZmYReJtYBB(^4^E8Oaqml7HK^`z;jv);_7a;k#6(QU6)MiW4gea7!^_&ok^)$WG4eFYzeP`yjnW$#F>G$j;_>MI+s4~Xxwo9+O8^#>Yix6a3g4Q{HdhlH)%n-T4A=^{bdt#TO^J$`jQg7BfNhkBzvT=8la51mP!=rtzKCVo?}*!^LJCkchK`*3P0pPk$$)J{OF$F(y82kxR42@J?X%+yRey5*ctNKMF4bSt>g%HbXKlW|8%;>34+X{zi}OyQ%Rz{9WThM>O<@t?F7j$9KJ{(TP#ZUGaEV592GS5>5G$IFlcHh*y+qMzl$GZLKal*60C0pz0=o4b!CnYsdgM-xSpixmJ%wDag>ls^|=r_9OtJ3VRGQWw+0i|EXe6&!im==a5zF&VFN;IIt&lI83Z2^DtGL`fXiM5{J{uViE`8wAvz@#3!V}-Dh#ur30n@mc<hPFK33oPYUQRoU{r=X6@m(9CQ?ACFpDnqxLi8{uMOejdmb1+61FUgy2TvM?~H9Rp~tPlOkCF;y{=P90N|B=EqA@GWl14awL1*W{bXA#dw3|d&V_}?_^z{42!!;8y(QR)gk-$%GytWv<}FEzpHG-A3E|))*)=56Dg**#SD!<ML!Ei@Qc%}4Zp^|yNTjGyv&GPh^@tT}xj~$X#iTQgZJiF0o+xt&I(&)XJ6N1#wgq^-V#1S^fH)mjjeB?E7HQQ9^~HB#5GEBe)CwwSNdYRB8JY(&f47r@4%ORncrZn*>X6VK?L!kpbglx<=(^NYKDrA-Tc%rca}7*R^qoeB?Kc{Y-)U4Cr_M!-lxXotqt<!6(egk|j(elwf&B>)n@eC2h13;fCvBAazgeo{zw&Yqrf}tkH3dvpmZ03t4knb2qBP>F;y@S|+H2w?vStBv4L(C#q$*#ZL%k-mqyiyc0bp!xss2?_gc+AmqTr^*@{G9(1!zW7t{R|sn;UY~7IYB)OU+dUW{Am%t3X&MA|9fXo>vrWYs6KxXwHlVTm>-HP>kMmx|lH-GvB~a?BrP8pyeu;uxT?bSM7;BBv&h|$P-C=4OeZ+$L=&-Rg#XXtCm%On{s+!Yb7^f=P*@rRl|(2qmosCoA%t}It4e0k*!3*RYtXLGleIvu)bMtG6*a&i4N>lP+1$=3v-p}*>4yqpG{lUR18OZL9T*OPfc7S#Z}HhBUEAvK-%eY?O<}GOK{UptE@AEn;e}ezjIZtPiiENE}0BMI+e&(fl2;fC~{S0l648Y7z(4BXsz`dSH)%qQ-H}D!?eo@cFB=*TeN0l2f0aY(ZQjH2|cy3wVCO2QuG!Z>ag<wai@KB#^aVMVgv6vGs*Lkh)ulZJ8|Qf6C2ep${>`dy{-(A|E*(X|Lj#6tB#We`=tIosVDVSAnNg<xqMPTsegZJ^%Xp+e{X7~eAqrY_DTI$lMs{c+CHE!kB-)p`k$qyd?@0lN&e|(pMy$IsYKPw6?pH3X-nDPDCJn(?WZ}GJW?1(n;(vn{r)EM`26kp+w-^QZ{Ph*d4U?&@dNS+rcwmoYBqhZS!I8x+5Ek4>)h`&Te8h}nhpN9nibY}noZ$j`lv8R&;E@rJJ^-YFwK`eqGcACFsHX8(ysbU10P20vDTe}w*%z~j|0O5cC9n;NInQAy=6$O`e-q-DPuN~L35>=1P%6ru(FgdKbFbXbsTpa7h-&GS<PQd2u{`r0~eEC*E~fWXdEQuT-d;W3mxLUo(&-xY`h7?C*T%3P+<|(Zc(~W&&VNbkY0%P@UbEmA4)64NK}!BT!=lQ5)X<MinftOxSP3Qpy&j*c5D{5aKUV*38l_zbT^!R#}kLi%xOl6>Y8jLn8dwH&2znAEUd^)Vvuscw}CNjjcA2sygGP9jZP+m7-rubh@269)Nc4@yRrUeKf(7cx_0pJoKnbtHXP3eruk`<6%-6r!iZFL1p1H#2ZNBP6uvw}ka=2lyBd8GSXGN<I(<jV+VlehEJ68=OMI;Sq|KaznSep^>?CG8vlqgJ+DWM%v5~x%&s~~b1N|_{^LZF)VbKse9;ee&TZXazyJy!&IHyJuhucBM%&9;{AF1>^JmX0|6OgqhI>?N!ak9>Y$8Braa1uGnpG=w&hibZ=zFA92AS>4;J#qTVYn7o;h1%J2Ht$ksoIr=zn?Fm{HE7=7Ui^pCcIm#!lZOlc?~O&dL~oQj4d`3<A$l{+be(83?-ykDS`X11`nz{}!(9Y7`X$*sL~jf%jAp6U|4x^0qHaql(4GyR4W1324W1324Zho;Vj8fDAMQVf5DjY=b<mhLLAqeULrV+bVZX74Pyz>6L<j)u^!|T^{KSGlD1{zj4>i^Tbp`enZ6VQ72`HQgvgMKCv;Tm69Z&KM#kmM)85I>Op+msi6Pyg6grtW&^c~Cb!oBD~6$Eafbjof<vTe2pW%ihn;OL>z?&;ql9DM8O97Op9+*IYoP82p_@3|&p%0bp~Ew>p9HQ2dLi{@1M>g3CH^*&Nt_<k|W%hc{1iCNWrzmz`yanY^ALv!u-WuwNZfp^cYUbqH<2w_5$=AW8d0mYsE@rQ$2l3XR{*tGJCIu;a7&lA^E*^QJKyy0J{)D<afw*u_79uP?TxRHc#yID6aQ<wdF2Tu`Ga#e;`SS+ay2CySbKUt5_GisKnrvq0!J*l5m^ki^FMc+M0PmQUPo)}XlJu#+gdU>M~MZYM<l%y~DF(v!69_TKODNUcTV@lEo02s%$X=wTwT1J_kK84049#fJ&Low1yOP^yC#MjXmI5gdv&_n1kHler4G3DuD_$4!;2U|neF;&qA1oE$<hc1I}Lhs3As-%bJb7VpfH2rl<)$~x+XD0OE{-rR!jy@E|R7VdDejm*tL+|6@VXLEuo@4~4kfV3dm{wYPxZQFG0C1Kb1i@w})6+v2r%Vj!p(nUAp$B6+n$VM*S5)-Q@)$j}kzYw~O^?wN*-8I@dsnvPDh@-Nov=gLxBUNKPDldrBFUm_rsm!%{Mco6z}V8!ku1^k^(qF2`Qgd=n$KvOuhxw>&HpJ+&bQ}t^A$fL0jQ8x%Rs1T?&K2qp9QX{)kVc#0++xga0y%jSJdi?T3u1AD{A$pMy)<ew$<RC-j|++wun7bDxRGHPqx%lpAGN6qWPFe7{w*8sIMh-G*i>vBmKUT#o5M+y0m-NMwZl#Ju;6=4y$j&h%vwYdH9RScWuWDvqo8-qj_bZ{9OudS+V@+jmGu8s3x2K7&m}N0UO|m|F+Y085}rrCQ4&sw|&Iq>q=Sf5#7xPZ!z6(iuNb6Qnv?O+fPHkm=QYLMm7|o1)zloGe1@SNZhNomLUiQYaYgWYa=#C1c60)z_AK)h&G!Yw-q%In;AHB{|7qg^M5P!tH(QYHwi+w5B8<zLc(Iqk<b|e@VJo}jDcQj_DakWUOfMG>1|#M?HDrVDcqp_v}<|MF`%vyd@M`*HuNLMoe*MLuLjZ?WPQk2kCcl~9YZTj>WN1#Qr<LUBu5^gs+IBj(7vWzF<+}3soa0L!6AZL{K%HlpyTkSwDy)`6>k@fydYIU*<`~nO2R6i40^yL!WRhr9o5BUTsB{H=<ApO65K@NMq#lL^}f+&wG(NMy<9J8J(uR{sarLIkL2{k<<UuX=>41;oe7Je+OUmI{nP=U=A2*ZLZl^}U+8K+j<J3$H|ozC6Y)S7r-VvMK^csAc|yd>&)_Wg)s(bf8CKy(3l5zEbdu1@G{n+{WbW>B#=Vg#>oVWIe`50=A!|QCu*NliQ*rkMs~I!wf#dH5x@a*OWzqV~x&M@O<Bp`f0DCSaZW+5aC1wxV=ppc>etvva#V<UU$x21TyOjJK&oJK_j{g0fQ~#y$v|bw(wbM#v?3-7`2Q1~&X-=q*U?q6N2)wOvLc@&~6!eU(DWDAEl!J#fj<MuHufaxLE^<hB(2ECqw8Y7r>ooKn+w~)jGXC-vjsj8}$;7(F3KLW^&eIF%*fo@!D<{>|mQgRcD%d~`bFA@85{HHsst{d;QRNtLkLXa>WAS=-u`2`Ry}nkU%Ur+@n5pyFHHi(ACnv5h55Mu{rB@sIKjxn_5Wsg#_+ptMubT#Y=U6EDSf59U=cpbNt%P}8;V;GLheX9_MhX?9IVn_(W~ETEl%$4Hu^Y*(pkgkpr}vFs2t#TpyRf&(O%&^RytgWrvl%o=%zto|i6kb)4r;!bWD-NRnB>gN4p&UMOM@bC>n@AQ4%dJzi$AFEA~#S3i)s3DSnMUHcDEfApzCGub*(^eAe)A+ZP|_=<&BQS_U5<A<IMP$2g*-K^$x7m=^?xL5w8@_5NJ*|<E@~N6B~lueQce^%2P#=%zgnO^R6(*Up5x2`_$B&`nn*B;(T}aX!8weZ}KY&N-e7Aaxnov;qwjV?3iQa>l3ktug74fP>$}<tC_2EI*8>ptnkc0Zu<e47?@^{@1CR9{$M}%)AM?r$Nrw+T$B~7(f28XcX>21Jxd#d0$Mp&7bm=xZ)Q={xLgyIZXr-&ah4|bT|aISdoHNNV@F3Iv=2a(ltW+!E|Uc`<CA{BfuZ#ATjjlOyJ0K$B{@YI={s5$ye=lq6!NKTpO;&}ooZRO?YQm@pK9OoErAH!G17mEs9YOyYDgQn0YpUfRI7V%rvm?TU6*Cir%D@pu43P@uyq}fTp4|;kFgJdHdWZz^1V>~YoWarb8YH`dD5LWbwMzZtFP;dM5Zf!>I^@t#IQ`-vI@+#D}l;YJHy{62o(6~$uX+e8od6m_udujqO6VFd3Noac3-|!>@4cqo`<?_y-L9~YDSjeQv~W%n7?~POZCJp-~_%aL`HhNS;NtL6}?gqP0Rj57eY+yx^EFTsmG_qT*f++(1mp??oD%-FydDsw-%4IpxiuBUz9uyM#oWv{gbe;m&sW^)^-h8m`hBTrSO&soE-?&guOE+?%r4CZ>*Bxr}r%*_8lxlUcf08Bh>;Q)~=xA?%`es5e>~*SgT;Ut%+*hzzh|+Wc$_)!HGMauI{1S>SR?EWu!a!%AZ|Dp~tXuSjsjMYh%74y$U7L8u4XEG}9^-Uc$vGM^CU|5uWTNBv#rv0qDNlA>c)HVqT(f&g!lHsCcQ$4KJO)<xT5^A6+MOGzdT^>_Nw4)_We^Kl8{yD%sXya*HD`qEYf5&PO9g>2_D(UZip8$p=tkFa`E+RPcgmGHT`gid*ie+AG#|9<`@?9-K0b6Df+gQx+LBdA?#M=2y)0{RD~Pt_nrtf-X+2lPF#_s{|Zk$b+oz-<d1@J(cv+KRS0A*8"

def _load_font(b85):
    raw = zlib.decompress(base64.b85decode(b85.encode("ascii")))
    head, blob = raw.split(b"\x00", 1)
    meta = json.loads(head.decode("utf-8"))
    glyphs = {}
    for ch, (adv, xo, yo, w, h, off) in zip(CHARS, meta["meta"]):
        glyphs[ch] = (adv, xo, yo, w, h, blob[off:off + w * h])
    return {"m": meta["m"], "g": glyphs}


FONTS = {}


def _resample(src, w, h, dw, dh):
    if dw <= 0 or dh <= 0 or w <= 0 or h <= 0:
        return b""
    out = bytearray(dw * dh)
    for dy in range(dh):
        y0 = dy * h // dh
        y1 = max(y0 + 1, (dy + 1) * h // dh)
        for dx in range(dw):
            x0 = dx * w // dw
            x1 = max(x0 + 1, (dx + 1) * w // dw)
            s = 0
            n = 0
            for yy in range(y0, y1):
                base = yy * w
                for xx in range(x0, x1):
                    s += src[base + xx]
                    n += 1
            out[dy * dw + dx] = s // n
    return bytes(out)


_gcache = {}


def _glyph(fname, ch, size_draw):
    key = (fname, ch, size_draw)
    g = _gcache.get(key)
    if g is None:
        F = FONTS[fname]
        adv, xo, yo, w, h, bmp = F["g"].get(ch, F["g"][" "])
        sc = size_draw / F["m"]
        dw = max(1, int(round(w * sc))) if w else 0
        dh = max(1, int(round(h * sc))) if h else 0
        data = _resample(bmp, w, h, dw, dh) if (w and h) else b""
        g = (adv * sc, xo * sc, yo * sc, dw, dh, data)
        _gcache[key] = g
    return g


def text_width(s, fname, size):
    F = FONTS[fname]
    tot = 0.0
    for ch in s:
        tot += F["g"].get(ch, F["g"][" "])[0]
    return tot * size / F["m"]


def text(x, ybase, s, fname, size, color, align="l"):
    """Draw text; x/ybase in final px, ybase = baseline. Returns width."""
    wdt = text_width(s, fname, size)
    if align == "c":
        x = x - wdt / 2
    elif align == "r":
        x = x - wdt
    size_draw = int(round(size * SS))
    pen = x * SS
    yb = ybase * SS
    cb = bytes(color)
    for ch in s:
        adv, xo, yo, dw, dh, data = _glyph(fname, ch, size_draw)
        if data:
            gx = int(round(pen + xo))
            gy = int(round(yb + yo))
            for r in range(dh):
                yy = gy + r
                if yy < 0 or yy >= DH:
                    continue
                row = data[r * dw:(r + 1) * dw]
                base = yy * DW * 3
                for cx in range(dw):
                    v = row[cx]
                    if not v:
                        continue
                    xx = gx + cx
                    if xx < 0 or xx >= DW:
                        continue
                    a = ALPHA[v]
                    i = base + xx * 3
                    if a >= 255:
                        buf[i:i + 3] = cb
                    else:
                        ia = 255 - a
                        buf[i] = (color[0] * a + buf[i] * ia) // 255
                        buf[i + 1] = (color[1] * a + buf[i + 1] * ia) // 255
                        buf[i + 2] = (color[2] * a + buf[i + 2] * ia) // 255
        pen += adv
    return wdt


def wrap(s, fname, size, maxw):
    words = s.split()
    lines = []
    cur = ""
    for wd in words:
        t = (cur + " " + wd) if cur else wd
        if text_width(t, fname, size) <= maxw or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)
    return lines


def para(x, ybase, s, fname, size, color, maxw, lh):
    for ln in wrap(s, fname, size, maxw):
        text(x, ybase, ln, fname, size, color)
        ybase += lh
    return ybase


def chip(x, y, s, fill, fg=(255, 255, 255), size=8.0):
    wdt = text_width(s, "sansb", size) + 12
    rrect(x, y, wdt, size + 7, 4, fill)
    text(x + 6, y + size + 2.5, s, "sansb", size, fg)
    return wdt


# ---------------------------------------------------------------- scenes
# Each scene draws inside (x, y, w, h) with clip set by caller.
SKY = (198, 219, 233)
SKY2 = (243, 236, 214)


def sc_kunar(x, y, w, h):
    grad(x, y, w, h, (190, 213, 232), (238, 231, 205))
    # mountains
    poly([(x, y + h * 0.62), (x + w * 0.22, y + h * 0.30), (x + w * 0.40, y + h * 0.58),
          (x + w * 0.58, y + h * 0.26), (x + w * 0.78, y + h * 0.55), (x + w, y + h * 0.38),
          (x + w, y + h), (x, y + h)], (148, 163, 175))
    rect(x, y + h - 12, w, 12, (178, 168, 128))  # ground
    # blast cloud behind depot
    bx = x + w * 0.66; by = y + h * 0.34
    for dx, dy, r in [(-16, 4, 13), (0, -6, 17), (17, 2, 14), (-6, -14, 12), (10, -13, 11), (0, 6, 15)]:
        circle(bx + dx, by + dy, r, (128, 122, 118))
    for dx, dy, r in [(-10, 0, 9), (6, -8, 10), (0, 4, 9)]:
        circle(bx + dx, by + dy, r, (168, 160, 152))
    circle(bx, by, 7, (232, 138, 52))
    circle(bx, by, 4, (248, 190, 90))
    # schoolhouse (left)
    sx = x + w * 0.07; sy = y + h - 30
    rect(sx, sy - 20, 52, 20, (252, 248, 236))
    poly([(sx - 4, sy - 20), (sx + 26, sy - 33), (sx + 56, sy - 20)], (176, 42, 32))
    rect(sx + 21, sy - 13, 10, 13, (90, 70, 50))
    rect(sx + 5, sy - 15, 9, 8, (120, 160, 190))
    rect(sx + 38, sy - 15, 9, 8, (120, 160, 190))
    line(sx + 26, sy - 33, sx + 26, sy - 44, INK, 1.2)
    poly([(sx + 26, sy - 44), (sx + 38, sy - 41), (sx + 26, sy - 38)], RED)
    # depot shed (right of school)
    dx0 = x + w * 0.52; dy0 = y + h - 26
    rect(dx0, dy0 - 13, 34, 13, (96, 88, 80))
    poly([(dx0 - 2, dy0 - 13), (dx0 + 17, dy0 - 19), (dx0 + 36, dy0 - 13)], (70, 62, 56))
    # ambulance (right)
    ax = x + w * 0.84; ay = y + h - 22
    rect(ax, ay - 13, 40, 13, (253, 253, 250))
    rect(ax + 4, ay - 10, 8, 6, (150, 190, 215))
    rect(ax + 17, ay - 11, 3.4, 9, RED)
    rect(ax + 15.2, ay - 9.2, 7, 3.4, RED)
    circle(ax + 9, ay + 0.5, 3.4, (40, 40, 40))
    circle(ax + 32, ay + 0.5, 3.4, (40, 40, 40))
    # schoolbags
    for i, c in enumerate([(206, 84, 60), (60, 110, 190), (226, 170, 40)]):
        rect(x + w * 0.30 + i * 13, y + h - 10, 8, 7, c)


def sc_balloon(x, y, w, h):
    grad(x, y, w, h, (186, 214, 238), (240, 240, 230))
    rect(x, y + h - 7, w, 7, (120, 118, 112))  # street
    rect(x + 6, y + h - 20, 16, 13, (168, 158, 148))
    rect(x + w - 24, y + h - 24, 18, 17, (158, 148, 138))
    cx = x + w / 2; cy = y + h * 0.40
    ellipse(cx, cy, 21, 14, (214, 62, 48))
    ellipse(cx, cy, 12, 13.4, (246, 244, 238))
    ellipse(cx, cy, 5.5, 13.8, (64, 110, 190))
    line(cx - 8, cy + 12, cx - 3, cy + 20, INK, 0.9)
    line(cx + 8, cy + 12, cx + 3, cy + 20, INK, 0.9)
    rect(cx - 4.5, cy + 20, 9, 5, (140, 100, 60))
    for i in range(7):
        circle(x + 14 + i * (w - 28) / 6, y + h - 4, 1.8, (70, 70, 80))


def sc_drones(x, y, w, h):
    grad(x, y, w, h, (22, 30, 52), (52, 62, 92))
    poly([(x + w * 0.60, y + h), (x + w * 0.78, y + 6), (x + w * 0.86, y + h)], (240, 230, 170))
    poly([(x + w * 0.10, y + h), (x + w * 0.30, y + 10), (x + w * 0.38, y + h)], (228, 220, 160))
    rect(x, y + h - 12, w, 12, (12, 16, 28))
    for i, bx in enumerate([0.06, 0.22, 0.40, 0.66, 0.84]):
        bh = 8 + (i % 3) * 4
        rect(x + w * bx, y + h - 12 - bh, 13, bh, (10, 13, 24))
        rect(x + w * bx + 3, y + h - 12 - bh + 3, 2.4, 2.4, (250, 214, 110))
    for dx, dy in [(0.24, 0.22), (0.48, 0.14), (0.70, 0.28), (0.86, 0.16)]:
        cx = x + w * dx; cy = y + h * dy
        rect(cx - 6, cy - 1.2, 12, 2.4, (200, 210, 225))
        rect(cx - 1.2, cy - 4, 2.4, 8, (200, 210, 225))
        circle(cx, cy, 1.6, (240, 90, 70))
    circle(x + w * 0.92, y + 7, 3.4, (238, 236, 210))


def sc_clinic(x, y, w, h):
    grad(x, y, w, h, (226, 222, 205), (244, 240, 226))
    rect(x, y + h - 6, w, 6, (178, 168, 148))
    bx = x + w * 0.10; by = y + h - 26
    rect(bx, by - 14, 58, 14, (252, 251, 246))
    poly([(bx - 3, by - 14), (bx + 29, by - 22), (bx + 61, by - 14)], (196, 190, 175))
    rect(bx + 24, by - 17, 4, 11, RED)
    rect(bx + 21.5, by - 14.5, 9, 4, RED)
    rect(bx + 6, by - 9, 10, 7, (110, 130, 140))
    ax = x + w * 0.66; ay = y + h - 18
    rect(ax, ay - 11, 34, 11, (253, 253, 250))
    rect(ax + 15, ay - 9, 3, 7.4, RED)
    rect(ax + 13.6, ay - 7.6, 5.8, 3, RED)
    circle(ax + 7, ay + 0.5, 3, (40, 40, 40))
    circle(ax + 27, ay + 0.5, 3, (40, 40, 40))


def sc_lax(x, y, w, h):
    grad(x, y, w, h, (178, 208, 232), (238, 240, 228))
    rect(x, y + h - 9, w, 9, (96, 98, 102))  # runway
    for i in range(6):
        rect(x + 8 + i * (w - 16) / 5, y + h - 5.4, 9, 1.6, (245, 245, 240))
    bx = x + w * 0.06; by = y + h - 24
    rect(bx, by - 11, 40, 11, (226, 224, 216))
    for i in range(4):
        rect(bx + 4 + i * 9, by - 8, 5, 4, (120, 160, 190))
    poly([(bx + 8, by - 4), (bx + 13, by - 8), (bx + 11, by - 2), (bx + 16, by - 6)], (60, 60, 66))
    jx = x + w * 0.58; jy = y + h - 20
    ellipse(jx, jy, 26, 5.4, (248, 248, 246))
    poly([(jx + 18, jy - 2), (jx + 27, jy - 9), (jx + 28, jy - 1)], (64, 110, 190))
    poly([(jx - 2, jy + 1), (jx + 8, jy + 8), (jx + 13, jy + 1)], (64, 110, 190))
    rect(jx - 24, jy - 2, 7, 3.4, (90, 100, 110))
    for i in range(5):
        rect(jx - 12 + i * 6, jy - 2.6, 3, 2.4, (120, 160, 190))


def sc_tirana(x, y, w, h):
    grad(x, y, w, h, (206, 220, 232), (242, 240, 226))
    rect(x, y + h - 7, w, 7, (150, 146, 138))
    tx = x + w * 0.60; ty = y + h - 20
    rect(tx, ty - 12, 34, 12, (70, 110, 160))
    rect(tx + 24, ty - 17, 10, 6, (70, 110, 160))
    circle(tx + 8, ty + 0.5, 3.4, (35, 35, 35))
    circle(tx + 27, ty + 0.5, 3.4, (35, 35, 35))
    poly([(tx + 2, ty - 12), (x + w * 0.30, y + h - 16), (x + w * 0.36, y + h - 8), (tx + 4, ty - 6)],
         (140, 190, 226))
    for i in range(9):
        cx = x + 8 + i * (w * 0.36) / 8
        circle(cx, y + h - 12, 2.6, (60, 60, 70))
        rect(cx - 2.2, y + h - 10, 4.4, 6, (90 + (i % 3) * 40, 70, 90))
    line(x + 16, y + h - 26, x + 16, y + h - 12, INK, 1.0)
    poly([(x + 16, y + h - 26), (x + 27, y + h - 23.4), (x + 16, y + h - 21)], (206, 40, 40))


def sc_rig(x, y, w, h):
    grad(x, y, w, h, (188, 216, 230), (120, 168, 196))
    rect(x, y + h * 0.58, w, h * 0.42, (58, 116, 152))
    for i in range(4):
        rect(x + 6 + i * (w - 12) / 3, y + h * 0.72, 14, 1.8, (90, 150, 180))
    px = x + w * 0.30; py = y + h * 0.58
    rect(px - 22, py - 6, 52, 5, (52, 56, 62))
    line(px - 14, py - 6, px - 14, py + 6, (52, 56, 62), 2.2)
    line(px + 22, py - 6, px + 22, py + 6, (52, 56, 62), 2.2)
    poly([(px + 2, py - 6), (px + 8, py - 26), (px + 14, py - 6)], (52, 56, 62))
    line(px + 8, py - 24, px + 8, py - 6, (52, 56, 62), 1.4)
    sx = x + w * 0.80; sy = y + 8
    line(sx, sy, sx, sy + 14, INK, 1.3)
    line(sx - 11, sy + 3, sx + 11, sy + 3, INK, 1.3)
    poly([(sx - 15, sy + 9), (sx - 7, sy + 9), (sx - 11, sy + 4)], (90, 90, 96))
    poly([(sx + 7, sy + 9), (sx + 15, sy + 9), (sx + 11, sy + 4)], (90, 90, 96))
    rect(sx - 1.4, sy + 14, 2.8, 3, INK)


def sc_vial(x, y, w, h):
    grad(x, y, w, h, (206, 230, 208), (240, 242, 228))
    vx = x + w * 0.40; vy = y + h - 8
    rect(vx - 9, vy - 24, 18, 24, (240, 246, 248))
    rect(vx - 9, vy - 24, 18, 8, (120, 200, 170))
    rect(vx - 6, vy - 28, 12, 4.4, (90, 96, 104))
    rect(vx - 9, vy - 15, 18, 1.6, (200, 60, 50))
    sx = x + w * 0.62; sy = y + 7
    line(sx, sy, sx + 16, sy + 15, (120, 128, 136), 2.4)
    line(sx + 16, sy + 15, sx + 21, sy + 20, (70, 76, 84), 1.2)
    rect(sx - 3, sy - 3, 7, 7, (226, 170, 40))
    poly([(x + w * 0.10, y + 8), (x + w * 0.20, y + 5), (x + w * 0.24, y + 14),
          (x + w * 0.17, y + 22), (x + w * 0.10, y + 16)], (150, 190, 130))


def sc_heli(x, y, w, h):
    grad(x, y, w, h, (196, 222, 234), (238, 240, 224))
    poly([(x, y + h), (x, y + h * 0.52), (x + w * 0.3, y + h * 0.30), (x + w * 0.52, y + h * 0.55),
          (x + w * 0.74, y + h * 0.34), (x + w, y + h * 0.58), (x + w, y + h)], (110, 158, 104))
    poly([(x, y + h), (x + w * 0.24, y + h * 0.58), (x + w * 0.5, y + h * 0.78),
          (x + w * 0.8, y + h * 0.62), (x + w, y + h * 0.8), (x + w, y + h)], (86, 132, 80))
    hx = x + w * 0.52; hy = y + h * 0.34
    ellipse(hx, hy, 13, 5.6, (52, 58, 66))
    poly([(hx + 11, hy - 2), (hx + 24, hy - 5), (hx + 24, hy - 1), (hx + 11, hy + 1)], (52, 58, 66))
    rect(hx + 23, hy - 8, 2.2, 8, (52, 58, 66))
    line(hx - 13, hy - 7.4, hx + 13, hy - 7.4, (30, 32, 38), 1.6)
    line(hx - 4, hy + 5, hx - 6, hy + 8.4, (52, 58, 66), 1.4)
    line(hx + 5, hy + 5, hx + 7, hy + 8.4, (52, 58, 66), 1.4)
    rect(hx - 3, hy - 3.4, 6, 4.4, (150, 190, 215))


def sc_flood(x, y, w, h):
    grad(x, y, w, h, (210, 220, 228), (240, 238, 224))
    rect(x, y + h * 0.52, w, h * 0.48, (146, 116, 82))
    for i in range(5):
        rect(x + 8 + i * (w - 16) / 4, y + h * 0.66, 16, 2, (170, 142, 104))
    for i, hx in enumerate([0.10, 0.34, 0.62]):
        bx = x + w * hx; by = y + h * 0.52
        rect(bx, by - 13, 22, 13, (240, 234, 218))
        poly([(bx - 2, by - 13), (bx + 11, by - 19), (bx + 24, by - 13)], (168, 84, 56))
    bx = x + w * 0.80; by = y + h * 0.70
    poly([(bx, by), (bx + 22, by), (bx + 17, by + 4.4), (bx + 5, by + 4.4)], (120, 84, 52))
    line(bx + 11, by, bx + 11, by - 7, (90, 64, 40), 1.2)
    circle(bx + 11, by - 8.4, 1.8, (60, 60, 66))


def sc_boat(x, y, w, h):
    grad(x, y, w, h, (196, 220, 234), (120, 170, 198))
    rect(x, y + h * 0.55, w, h * 0.45, (66, 122, 160))
    for i in range(4):
        rect(x + 10 + i * (w - 20) / 3, y + h * 0.72, 18, 1.8, (110, 165, 195))
    bx = x + w * 0.16; by = y + h * 0.58
    poly([(bx, by), (bx + 52, by), (bx + 43, by + 8), (bx + 9, by + 8)], (150, 96, 60))
    for i in range(6):
        circle(bx + 8 + i * 7.4, by - 3.4, 2.6, (60, 52, 48))
    lx = x + w * 0.86
    poly([(lx - 4, y + h * 0.55), (lx, y + 8), (lx + 4, y + h * 0.55)], (238, 236, 228))
    rect(lx - 4, y + 14, 8, 3, RED)
    rect(x, y + h * 0.55, w * 0.72, 2, (226, 214, 180))


def sc_skater(x, y, w, h):
    grad(x, y, w, h, (52, 62, 96), (30, 36, 58))
    for i in range(5):
        circle(x + 14 + i * (w - 28) / 4, y + 5, 1.8, (250, 240, 190))
    rect(x, y + h - 8, w, 8, (214, 230, 240))
    cx = x + w / 2; cy = y + h - 16
    circle(cx, cy - 12, 2.8, (240, 214, 180))
    line(cx, cy - 9.4, cx - 3, cy - 2, (220, 60, 60), 2.2)
    line(cx, cy - 6, cx - 10, cy - 10, (220, 60, 60), 2.0)
    line(cx, cy - 6, cx + 8, cy - 12, (220, 60, 60), 2.0)
    line(cx - 3, cy - 2, cx - 8, cy + 6, (40, 44, 60), 2.2)
    line(cx - 3, cy - 2, cx + 9, cy - 4, (40, 44, 60), 2.2)
    line(cx - 8, cy + 6, cx - 11, cy + 6.6, (230, 236, 240), 1.2)


def sc_myanmar(x, y, w, h):
    grad(x, y, w, h, (216, 224, 226), (242, 238, 222))
    rect(x, y + h - 6, w, 6, (150, 146, 120))
    for i, hx in enumerate([0.08, 0.30, 0.52]):
        bx = x + w * hx; by = y + h - 18
        rect(bx, by - 9, 20, 9, (238, 230, 210))
        poly([(bx - 2, by - 9), (bx + 10, by - 14.4), (bx + 22, by - 9)], (140, 100, 70))
    for i, sx in enumerate([0.16, 0.42, 0.68]):
        cx = x + w * sx
        for j, (dy, r) in enumerate([(0, 5), (-6, 6.6), (-13, 8)]):
            circle(cx, y + h - 26 + dy, r, (140, 138, 134) if j < 2 else (164, 162, 156))
    px = x + w * 0.84; py = y + 8
    poly([(px - 10, py), (px + 8, py - 2.4), (px + 12, py + 1), (px - 6, py + 2.4)], (70, 74, 82))
    poly([(px + 2, py - 2), (px + 6, py - 6), (px + 7, py - 1.4)], (70, 74, 82))


# ---------------------------------------------------------------- layout
MX = 22           # page margin
CW = W - 2 * MX   # content width = 980


def card_frame(x, y, w, h):
    rect(x, y, w, h, CARD)
    outline(x, y, w, h, LINE, 1.0)


def label_chip(x, y, label):
    return chip(x, y, label, LABEL_COLORS[label], size=7.6)


def pictured_card(x, y, w, h, num, region, label, headline, detail, source, scene):
    card_frame(x, y, w, h)
    set_clip(x + 1, y + 1, w - 2, 24)
    scene(x + 1, y + 1, w - 2, 24)
    clear_clip()
    circle(x + 13, y + 13, 8, RED)
    text(x + 13, y + 16.4, str(num), "sansb", 9.5, (255, 255, 255), "c")
    sw = text_width(source.upper(), "sansb", 6.8) + 8
    rect(x + w - sw - 4, y + 4, sw, 11, (250, 246, 232))
    text(x + w - 4 - sw / 2, y + 12.2, source.upper(), "sansb", 6.8, GREY, "c")
    yy = y + 41
    for ln in wrap(headline, "sansb", 11.5, w - 14):
        text(x + 7, yy, ln, "sansb", 11.5, INK)
        yy += 12.6
    yy += 1
    for ln in wrap(detail, "sans", 8.8, w - 14)[:2]:
        text(x + 7, yy, ln, "sans", 8.8, (58, 50, 42))
        yy += 10.4
    lw = label_chip(x + 7, y + h - 15, label)
    text(x + 7 + lw + 6, y + h - 3.4, region, "sansb", 7.6, GREY)


def build():
    rect(0, 0, W, H, PAGE)
    # ---------------- masthead
    text(W / 2, 23, "KUNAR SCHOOL BLAST · TAIWAN VOTES · KYIV DRONE NIGHT · MACY’S PARADE TWO DAYS LATE",
         "sansb", 9, RED, "c")
    text(W / 2, 62, "THE WORLD IN ONE DAY", "serif", 41, INK, "c")
    rect(MX, 70, CW, 2.2, INK)
    rect(MX, 74.5, CW, 0.9, INK)
    text(MX, 88, "Saturday 28 November 2026", "serif", 13.5, INK)
    text(W - MX, 88, "ALL TIMES UTC · EVERY LINE DATED · SOURCES NAMED", "sansb", 8.2, GREY, "r")
    # ---------------- region chips
    chips = ["EUROPE 13", "ASIA 6", "AMERICAS 12", "MIDDLE EAST 4", "AFRICA 3", "OCEANIA 1", "WORLD 1"]
    widths = [text_width(c, "sansb", 8.6) + 14 for c in chips]
    total = sum(widths) + 6 * 7
    cx = (W - total) / 2
    for c, cwd in zip(chips, widths):
        rrect(cx, 94, cwd, 15.5, 5, TAN)
        text(cx + cwd / 2, 105.8, c, "sansb", 8.6, (90, 74, 40), "c")
        cx += cwd + 7
    # ---------------- timeline
    ty = 114
    rect(MX, ty, CW, 30, CARD)
    outline(MX, ty, CW, 30, LINE, 1.0)
    text(MX + 10, ty + 19.5, "THE DAY IN UTC", "sansb", 9.5, RED)
    lx0 = MX + 118; lx1 = W - MX - 8
    line(lx0, ty + 15, lx1, ty + 15, (196, 186, 160), 1.4)
    events = [("00:00", "TAIWAN POLLS OPEN"), ("05:30", "KUNAR BLAST"),
              ("08:00", "TAIWAN POLLS CLOSE"), ("≈09:00", "WINNERS DECLARED")]
    for i, (tm, ev) in enumerate(events):
        ex = lx0 + 26 + i * (lx1 - lx0 - 40) / 3
        circle(ex, ty + 15, 3.2, RED)
        text(ex, ty + 11.5, tm, "sansb", 8.8, INK, "c")
        text(ex, ty + 25.5, ev, "sans", 7.2, GREY, "c")
    # ---------------- top band: lead + taiwan + map
    by = 150; bh = 210
    # lead card
    card_frame(MX, by, 452, bh)
    set_clip(MX + 1, by + 1, 450, 70)
    sc_kunar(MX + 1, by + 1, 450, 70)
    clear_clip()
    circle(MX + 15, by + 15, 9, RED)
    text(MX + 15, by + 18.8, "1", "sansb", 10.5, (255, 255, 255), "c")
    lx = MX + 11
    label_chip(lx, by + 78, "CONFIRMED")
    text(MX + 452 - 11, by + 89.5, "AFGHANISTAN", "sansb", 8, GREY, "r")
    text(lx, by + 112, "BLAST BESIDE SCHOOL IN KUNAR", "sansb", 23, INK)
    text(lx, by + 139, "KILLS 10, WOUNDS 110", "sansb", 23, INK)
    para(lx, by + 158,
         "An explosion at a depot storing mining explosives beside Shagai Middle School in "
         "Asadabad tore through morning classes. Most of the dead and wounded were students; "
         "the Interior Ministry blamed negligence at the depot.",
         "sans", 9.8, (58, 50, 42), 430, 12.8)
    text(lx, by + 199,
         "TOLL: 10 DEAD, 110 WOUNDED — INTERIOR MINISTRY VIA AP · EARLY REPORTS: 7 DEAD, 90+ WOUNDED",
         "sansb", 8.4, DARKRED)
    # taiwan card
    tx = MX + 460; tw = 252
    card_frame(tx, by, tw, bh)
    label_chip(tx + 9, by + 8, "CONFIRMED")
    text(tx + tw - 9, by + 19.5, "TAIWAN", "sansb", 8, GREY, "r")
    text(tx + 9, by + 44, "KMT HOLDS TAIPEI;", "sansb", 15.5, INK)
    text(tx + 9, by + 62, "DPP GAINS GROUND", "sansb", 15.5, INK)
    sq = 15; gap = 3.2
    for i in range(22):
        col = (52, 148, 74) if i < 9 else (172, 170, 162)
        sx = tx + 9 + (i % 11) * (sq + gap)
        sy = by + 72 + (i // 11) * (sq + gap)
        rect(sx, sy, sq, sq, col)
    text(tx + 9, by + 116, "DPP 9 OF 22 CHIEF POSTS — REST: KMT + OTHERS", "sansb", 8.2, (70, 62, 52))
    para(tx + 9, by + 132,
         "Mayor Chiang Wan-an (KMT) re-elected in Taipei over the DPP’s Puma Shen. "
         "The DPP’s nine posts are its best local showing in a decade; two tallies "
         "differed by one seat. Referendum passes: the “nuclear-free homeland” "
         "policy is abandoned.", "sans", 9.2, (58, 50, 42), tw - 18, 12.2)
    # map card
    gx = MX + 720; gw = 260
    card_frame(gx, by, gw, bh)
    text(gx + 10, by + 17, "WHERE IT HAPPENED", "sansb", 10.5, INK)
    text(gx + gw - 10, by + 17, "2", "sansb", 10.5, RED, "r")
    mx0 = gx + 9; my0 = by + 24; mw = gw - 18; mh = 148
    rect(mx0, my0, mw, mh, (238, 240, 230))
    outline(mx0, my0, mw, mh, LINE, 0.8)
    land = (172, 192, 152)
    def M(pts):
        return [(mx0 + px * mw / 244, my0 + py * mh / 140) for px, py in pts]
    poly(M([(8, 28), (30, 14), (58, 12), (74, 20), (70, 34), (82, 40), (76, 52),
            (60, 50), (52, 62), (44, 58), (34, 50), (20, 44), (10, 38)]), land)
    poly(M([(52, 66), (64, 62), (74, 70), (78, 86), (72, 108), (64, 124),
            (56, 110), (50, 88), (46, 74)]), land)
    poly(M([(118, 26), (130, 18), (146, 20), (150, 32), (140, 40), (146, 48),
            (132, 46), (124, 38), (116, 36)]), land)
    poly(M([(122, 58), (140, 52), (156, 58), (160, 76), (152, 98), (140, 112),
            (130, 100), (124, 80), (120, 68)]), land)
    poly(M([(150, 18), (185, 12), (214, 20), (226, 34), (214, 44), (218, 58),
            (204, 60), (196, 50), (184, 58), (176, 48), (162, 52), (154, 40),
            (150, 30)]), land)
    poly(M([(206, 96), (226, 92), (236, 102), (228, 114), (210, 110)]), land)
    rect(mx0 + 196 * mw / 244, my0 + 64 * mh / 140, 7, 4, land)
    rect(mx0 + 207 * mw / 244, my0 + 71 * mh / 140, 6, 4, land)
    pins = [(1, 187, 50), (2, 209, 57), (3, 64, 38), (4, 147, 30), (5, 159, 50),
            (6, 24, 40), (7, 135, 37), (8, 80, 122), (9, 149, 76), (10, 52, 90),
            (11, 44, 80), (12, 110, 56), (13, 226, 44), (14, 193, 60)]
    for num, px, py in pins:
        cxp = mx0 + px * mw / 244; cyp = my0 + py * mh / 140
        circle(cxp, cyp, 6.4, RED)
        text(cxp, cyp + 2.9, str(num), "sansb", 7.6, (255, 255, 255), "c")
    text(gx + gw / 2, by + bh - 8, "14 STORIES PINNED · NUMBERS MATCH THE CARDS",
         "sans", 7.4, GREY, "c")
    # ---------------- day in numbers
    ny = 366
    rect(MX, ny, CW, 32, TAN)
    outline(MX, ny, CW, 32, LINE, 1.0)
    text(MX + 10, ny + 20, "THE DAY IN NUMBERS", "sansb", 9.5, DARKRED)
    stats = [("10", "KILLED AT KUNAR SCHOOL"), ("$13.1BN", "BLACK FRIDAY ONLINE SALES"),
             ("1,246", "DRONES MOSCOW CLAIMS"), ("18–3", "SEA TRIBUNAL OIL-FREEZE VOTE"),
             ("114.81", "MALININ WORLD-RECORD SCORE")]
    sx = MX + 128
    for num, cap in stats:
        text(sx, ny + 21.5, num, "serif", 19, RED)
        nw = text_width(num, "serif", 19)
        para(sx + nw + 6, ny + 13.5, cap, "sansb", 7.2, (90, 74, 40), 62, 9.2)
        sx += 170
    # ---------------- pictured cards grid
    cards = [
        (3, "NEW YORK · USA", "CONFIRMED", "100TH MACY’S PARADE MARCHES TWO DAYS LATE",
         "Storms pushed the 100th parade to Saturday: 100 balloons and 1,000 clowns over New York.",
         "The Hear", sc_balloon),
        (4, "KYIV · UKRAINE", "CONFIRMED", "162 DRONES OVERNIGHT; AT LEAST 9 KILLED",
         "Ukraine downed or jammed 141 of 162 drones; strikes hit Dnipro and Kremenchuk.",
         "Kyiv Independent", sc_drones),
        (5, "GAZA CITY", "REPORTED", "MSF MOURNS CLINIC GUARDS KILLED IN GAZA",
         "MSF demands accountability after Friday’s clinic strike; WHO condemns it, Israel disputes it.",
         "MSF · BBC News", sc_clinic),
        (6, "LOS ANGELES · USA", "CONFIRMED", "QUAKE SHAKES LAX, JET ABORTS LANDING",
         "A magnitude-5.0 quake off the coast shattered glass at LAX and aborted a Delta landing.",
         "The Guardian", sc_lax),
        (7, "TIRANA · ALBANIA", "CONFIRMED", "WATER CANNON AT TIRANA PROTEST",
         "Thousands demand PM Rama quit on Independence Day; police reply with water cannon, 30 hurt.",
         "CBC News", sc_tirana),
        (8, "SOUTH ATLANTIC", "CONFIRMED", "TRIBUNAL REFUSES TO HALT SEA LION OIL",
         "Sea tribunal votes 18–3 against freezing the UK-backed Falklands oil project.",
         "ITLOS · BBC News", sc_rig),
        (9, "UGANDA", "CONFIRMED", "UGANDA BEGINS mRNA EBOLA VACCINE TRIAL",
         "Africa’s first mRNA Ebola vaccine trial opens, against a strain with no approved vaccine.",
         "Africanews", sc_vial),
        (10, "VRAEM · PERU", "CONFIRMED", "HELICOPTER CRASH KILLS EIGHT IN PERU",
         "A rescue helicopter crashed in the VRAEM valley; eight soldiers died, the pilot survived.",
         "BBC News", sc_heli),
        (11, "PERU · ECUADOR", "CONFIRMED", "EL NIÑO FLOODS HIT PERU AND ECUADOR",
         "Rivers overflow in Peru and Ecuador: 47,000 affected in Ecuador, 2,000 families hit in Piura.",
         "The Guardian", sc_flood),
        (12, "CANARY ISLANDS", "CONFIRMED", "EIGHT DEAD ON MIGRANT BOAT OFF CANARIES",
         "At least eight people found dead on a migrant boat, the latest deadly Atlantic crossing.",
         "Horizon", sc_boat),
        (13, "TOKYO · JAPAN", "CONFIRMED", "MALININ SETS WORLD RECORD IN TOKYO",
         "A world-record 114.81 short program in Tokyo seals Malinin’s ninth straight Grand Prix win.",
         "Japan Times", sc_skater),
        (14, "MYANMAR", "REPORTED", "AIRSTRIKES KILL DOZENS IN MYANMAR",
         "Witnesses say about 20 died at a wedding venue; strikes also hit a market in the west.",
         "The Guardian", sc_myanmar),
    ]
    colx = [MX, MX + 248, MX + 496, MX + 744]
    rowy = [404, 510, 616]
    for i, (num, region, label, head, det, src, scene) in enumerate(cards):
        pictured_card(colx[i % 4], rowy[i // 4], 236, 100, num, region, label, head, det, src, scene)
    # ---------------- briefs
    text(MX, 736, "ALSO ON SATURDAY", "sansb", 12.5, RED)
    rect(MX + 132, 728.5, CW - 132, 1.1, LINE)
    briefs = [
        ("NETANYAHU OFFERS EISENKOT FIRST TURN", "Rotation unity deal proposed; leaders meet Sunday", "Reuters", "CONFIRMED"),
        ("RUSSIA CLAIMS 1,246 DRONES DOWNED", "Near-record claim; nine hurt in Bryansk bus hit", "Rus. Defence Ministry", "CLAIM"),
        ("KYIV BRACES FOR POWER AND WATER CUTS", "Infrastructure strike kills one in Solomianskyi district", "The Hear", "CONFIRMED"),
        ("BLACK FRIDAY SALES HIT RECORD $13.1BN", "US online spending up 11%, Adobe data shows", "Reuters", "CONFIRMED"),
        ("TRUMP-LINKED CRYPTO TOKEN HALVES", "World Liberty token loses about 50% overnight", "Reuters", "CONFIRMED"),
        ("PENTAGON DENIES AIR FORCE HACK REPORT", "Military says cloud systems secure after reported intrusion", "Reuters", "REPORTED"),
        ("OPENAI COUNTERSUES APPLE", "Trade-secret fight over AI devices escalates", "BBC News", "CONFIRMED"),
        ("SPAIN QUIET BEFORE SNAP ELECTION", "Reflection day; PP ahead, Vox may enter government", "El País", "PENDING"),
        ("S&P TURNS NEGATIVE ON FRANCE", "A+ rating kept, outlook cut; minister calls it a warning", "France 24", "CONFIRMED"),
        ("44,500 MARCH IN FRANCE", "Protests against violence toward women and high prices", "The Hear", "CONFIRMED"),
        ("UK WELFARE DEPARTMENT HIT BY CYBERATTACK", "Benefit and pension services forced offline", "The Guardian", "CONFIRMED"),
        ("KENYA CULT LEADER CONVICTED", "Pastor Mackenzie guilty over 123 more starvation deaths", "BBC News", "CONFIRMED"),
        ("GUINEA-BISSAU JUNTA DELAYS ELECTIONS TO 2028", "Civilian-rule promise broken", "Africanews", "CONFIRMED"),
        ("MIGRANTS REACH CRETE; TWO DIE", "Hundreds land on the Libya–Crete route within 48 hours", "Al Jazeera", "CONFIRMED"),
        ("LABOR LOSES VICTORIA AFTER 12 YEARS", "Coalition wins state vote; premier loses his own seat", "The Guardian", "CONFIRMED"),
        ("JAPAN BIRTHS RISE FOR FIRST TIME IN 11 YEARS", "Uptick may reflect more marriages in 2024", "Japan Times", "CONFIRMED"),
        ("SOUTH KOREA BREAKS GROUND ON AI DATA CENTRE", "President Lee pledges an all-out push on AI", "Yonhap", "CONFIRMED"),
        ("PUTIN COMMISSIONS NUCLEAR SUBMARINE", "New boat joins the fleet at Severodvinsk", "Al Jazeera", "REPORTED"),
        ("IRAN VOWS TO BREAK BLOCKADE", "CENTCOM rejects Tehran’s strike claims as fabricated", "Gulf News", "CLAIM"),
        ("ERDOĞAN HOSTS GREEK PRESIDENT", "First such visit since 2017; Aegean issues on the table", "The Hear", "CONFIRMED"),
        ("VENEZUELA TO REPEAL OPPOSITION BAN", "Exiled González says he will return home", "Al Jazeera", "CONFIRMED"),
        ("UN: HUNGER TO DEEPEN IN 16 COUNTRIES", "Conflict and aid cuts drive the warning", "CBC News", "FORECAST"),
        ("BRENTFORD THRASH MAN UNITED 4–0", "Wilson scores twice at Old Trafford", "Reuters", "CONFIRMED"),
        ("PALMEIRAS WIN FOURTH LIBERTADORES", "1–0 win over Estudiantes in Sao Paulo", "FIFA", "CONFIRMED"),
        ("RUSSELL TAKES POLE IN QATAR", "Mercedes lock out the front row at Lusail", "BBC Sport", "CONFIRMED"),
        ("US WOMEN QUALIFY FOR 2027 WORLD CUP", "8–0 rout of El Salvador seals their place", "CBC Sports", "CONFIRMED"),
    ]
    colw = (CW - 16) / 2
    for i, (head, det, src, lab) in enumerate(briefs):
        col = i // 13
        row = i % 13
        bx = MX + col * (colw + 16)
        byy = 752 + row * 10.8
        rect(bx, byy - 5.4, 4.6, 4.6, LABEL_COLORS[lab])
        px = bx + 8
        w1 = text(px, byy, head, "sansb", 8.6, INK)
        px += w1
        w2 = text(px, byy, " — " + det + " · ", "sans", 8.6, (58, 50, 42))
        px += w2
        text(px, byy, src, "sans", 8.6, GREY)
    # ---------------- bottom band: date check + legend
    boty = 890
    card_frame(MX, boty, 636, 106)
    text(MX + 10, boty + 17, "DATE CHECK — LEFT OUT, WITH THEIR REAL DATES", "sansb", 10, DARKRED)
    para(MX + 10, boty + 33,
         "US strike on the Pacific Archer, Gulf of Oman — Thu 26 Nov · Houthi hit on the Jazan "
         "refinery — 26 Nov · MSF clinic strike and the strike on Nizhyn — Fri 27 Nov (their "
         "Saturday fallout is covered above) · EU budget summit failure — Fri 27 Nov · ESA Hera "
         "images of the DART crater — 25 Nov · Ecuador’s flood toll of 34 deaths is cumulative "
         "since August, not a Saturday figure.",
         "sans", 8.8, (58, 50, 42), 616, 12.4)
    lx2 = MX + 652
    card_frame(lx2, boty, 328, 106)
    text(lx2 + 10, boty + 17, "HOW SURE ARE WE?", "sansb", 10, DARKRED)
    legend = [("OFFICIAL", "the authority’s own word"), ("CONFIRMED", "two or more outlets agree"),
              ("REPORTED", "one outlet or witnesses"), ("CLAIM", "one side, unverified"),
              ("PENDING", "still to come"), ("FORECAST", "a warning, not an event")]
    for i, (lab, defi) in enumerate(legend):
        yy = boty + 31 + i * 12.2
        rect(lx2 + 10, yy - 5.6, 5, 5, LABEL_COLORS[lab])
        w1 = text(lx2 + 20, yy, lab, "sansb", 8.4, INK)
        text(lx2 + 20 + w1 + 4, yy, "— " + defi, "sans", 8.4, (58, 50, 42))
    text(W / 2, 1013, "THE WORLD IN ONE DAY · SATURDAY 28 NOVEMBER 2026 · EVERY LINE DATED TO THE DAY",
         "sans", 7.4, GREY, "c")


# ---------------------------------------------------------------- output
ABSTAB = bytes(b if b < 128 else 256 - b for b in range(256))


def downscale():
    out = bytearray(W * H * 3)
    for y in range(H):
        for x in range(W):
            i00 = ((2 * y) * DW + 2 * x) * 3
            n = (((x // 3) * 73856093) ^ ((y // 3) * 19349663)) % 7 - 3  # light paper grain, 3x3 blocks
            o = (y * W + x) * 3
            for c in range(3):
                v = (buf[i00 + c] + buf[i00 + 3 + c] +
                     buf[i00 + DW * 3 + c] + buf[i00 + DW * 3 + 3 + c]) // 4 + n
                out[o + c] = 0 if v < 0 else (255 if v > 255 else v)
    return bytes(out)


def save_png(path, w, h, rgb):
    stride = w * 3
    raw = bytearray()
    prev = bytes(stride)
    for y in range(h):
        row = rgb[y * stride:(y + 1) * stride]
        best = None
        for f in (0, 1, 2):
            if f == 0:
                enc = row
            elif f == 1:
                enc = bytes((row[i] - (row[i - 3] if i >= 3 else 0)) & 255 for i in range(stride))
            else:
                enc = bytes((row[i] - prev[i]) & 255 for i in range(stride))
            score = sum(map(ABSTAB.__getitem__, enc))
            if best is None or score < best[0]:
                best = (score, f, enc)
        raw.append(best[1])
        raw += best[2]
        prev = row
    comp = zlib.compress(bytes(raw), 9)

    def chunk(t, d):
        return (struct.pack(">I", len(d)) + t + d +
                struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", comp) + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    FONTS["serif"] = _load_font(SERIF_B85)
    FONTS["sans"] = _load_font(SANS_B85)
    FONTS["sansb"] = _load_font(SANSB_B85)
    build()
    img = downscale()
    outdir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "."
    os.makedirs(outdir, exist_ok=True)
    path = os.path.join(outdir, "entry.png")
    n = save_png(path, W, H, img)
    print("wrote", path, n, "bytes")


if __name__ == "__main__":
    main()
