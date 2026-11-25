"""Build reusable SVG illustrations; optional GIF export uses ImageMagick."""
from html import escape
from pathlib import Path
import argparse
import math
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent
DEFS = '''
<linearGradient id="skin" x1="0" y1="0" x2="1" y2="1">
 <stop stop-color="#ffdabd"/><stop offset="1" stop-color="#ef9d83"/>
</linearGradient>
<linearGradient id="pad" x2="0" y2="1"><stop stop-color="#1a2d48"/><stop offset="1" stop-color="#101d31"/></linearGradient>
<marker id="arrow" viewBox="0 0 10 10" markerWidth="7" markerHeight="7" refX="8" refY="5" orient="auto-start-reverse"><path d="M1 1 9 5 1 9" fill="none" stroke="#48adff" stroke-width="2" stroke-linejoin="round"/></marker>
<marker id="small-arrow" viewBox="0 0 10 10" markerWidth="4" markerHeight="4" refX="8" refY="5" orient="auto-start-reverse"><path d="M1 1 9 5 1 9" fill="none" stroke="#48adff" stroke-width="2" stroke-linejoin="round"/></marker>
<g id="surface"><rect x="20" y="12" width="260" height="146" rx="18" fill="url(#pad)" stroke="#354f75" stroke-width="1.5"/><path d="M32 144h236m-118 0v13" fill="none" stroke="#354f75"/></g>
'''

HANDS = {
    1: ("M104 147C95 133 90 120 78 107C66 94 75 81 85 88L103 105V47C103 33 123 33 123 47V87C131 79 144 83 145 94C153 87 165 92 165 104C176 96 188 105 182 120C178 135 171 145 161 155H115Z", [(113, 45)]),
    2: ("M101 147C91 134 87 123 76 109C66 96 76 84 86 92L101 107V48C101 34 120 34 120 48V91L127 29C129 16 149 18 147 33L143 95C152 87 165 91 165 104C176 96 189 103 182 120C177 137 170 146 159 155H112Z", [(111, 46), (137, 30)]),
    3: ("M96 147C87 135 82 123 72 109C63 96 74 85 83 94L96 108V49C96 35 115 35 115 49V91L122 29C124 16 143 17 142 32L139 91L150 40C153 27 172 30 170 44L164 104C176 95 188 102 183 119C178 137 170 147 158 155H107Z", [(106, 47), (132, 29), (160, 41)]),
    4: ("M91 147C83 134 79 125 68 112C59 99 70 87 80 97L91 109V51C91 37 110 37 110 51V93L116 31C118 17 137 18 136 33L134 93L143 39C146 26 164 28 163 43L159 102L170 61C174 48 192 52 189 66L180 124C175 139 167 149 155 155H102Z", [(101, 49), (126, 31), (153, 40), (180, 62)]),
}


def ring(x, y, anchored=False, pulse=0):
    color = '#f4bc70' if anchored else '#48adff'
    return f'<circle cx="{x}" cy="{y}" r="{14 + pulse * 6}" fill="{color}" fill-opacity=".12" stroke="{color}" stroke-opacity=".4" stroke-width="2"/><circle cx="{x}" cy="{y}" r="8" fill="none" stroke="{color}" stroke-width="2"/>'


def hand(count, anchored=False, pulse=0, contact_opacity=1):
    path, tips = HANDS[count]
    nails = ''.join(f'<rect x="{x-5}" y="{y-5}" width="10" height="12" rx="4" fill="#ffe9da" opacity=".8"/>' for x, y in tips)
    contacts = ''.join(ring(x, y, anchored, pulse) for x, y in tips)
    return f'<path d="{path}" fill="url(#skin)" stroke="#d98e77" stroke-width="1.4"/>{nails}<g opacity="{contact_opacity}">{contacts}</g>'


def group(body, transform='', opacity=1):
    return f'<g transform="{transform}" opacity="{opacity}">{body}</g>'


def line(path, both=False, color='#48adff', dashed=False, small=False):
    marker, width = ('small-arrow', 2.6) if small else ('arrow', 3.5)
    return f'<path d="{path}" fill="none" stroke="{color}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round" marker-end="url(#{marker})"' + (f' marker-start="url(#{marker})"' if both else '') + (' stroke-dasharray="5 6"' if dashed else '') + '/>'


def tap_hand(count, phase=None, twice=False):
    lift = 0
    if phase is not None:
        centers = (.18, .42) if twice else (.3,)
        lift = min(1, min(abs(phase - center) / .09 for center in centers))
    return group(hand(count, pulse=1-lift, contact_opacity=1 if lift < .5 else .12),
                 f'translate(0 {-8 * lift:.2f})')


def zoom_hand(phase=None):
    spread = 0 if phase is None else 8 * math.sin(phase * math.tau)
    s, y = spread, spread * .3
    silhouette = f'<path d="M116 151C100 137 86 120 {68-s:.2f} {103+y:.2f}C{56-s:.2f} {91+y:.2f} {66-s:.2f} {77+y:.2f} {77-s:.2f} {86+y:.2f}L113 111L{169+s:.2f} {42-y:.2f}C{180+s:.2f} {29-y:.2f} {195+s:.2f} {41-y:.2f} {185+s:.2f} {54-y:.2f}L159 97C170 88 184 94 181 108C190 106 199 116 190 130L170 154Z" fill="url(#skin)" stroke="#d98e77" stroke-width="1.4"/>'
    opening = phase is None or math.cos(phase * math.tau) >= 0
    arrows = (line('M121 69 101 78', small=True) + line('M135 63 155 54', small=True)
              if opening else
              line('M101 78 121 69', small=True) + line('M155 54 135 63', small=True))
    return silhouette + ring(73-s, 92+y) + ring(181+s, 45-y) + arrows


def draw_hand(phase=None):
    segments = [((34, 66), (48, 16), (76, 17), (88, 54)),
                ((88, 54), (103, 99), (127, 99), (138, 53)),
                ((138, 53), (151, 12), (177, 22), (195, 49))]
    points = []
    for curve in segments:
        for i in range(16):
            t = i / 15
            points.append(tuple(sum((1-t)**(3-j) * t**j * (1, 3, 3, 1)[j] * curve[j][axis]
                                    for j in range(4)) for axis in (0, 1)))
    progress = .98 if phase is None else min(1, phase / .8)
    shown = points[:max(1, int(progress * (len(points)-1)) + 1)]
    path = 'M' + ' L'.join(f'{x:.2f} {y:.2f}' for x, y in shown)
    x, y = shown[-1]
    return f'<path d="{path}" fill="none" stroke="#48adff" stroke-width="5" stroke-linecap="round"/>' + group(hand(1), f'translate({x-113*.66:.2f} {y-45*.66:.2f}) scale(.66)')


def art(key, phase=None):
    movement = 0 if phase is None else math.sin(phase * math.tau) * 12
    anchor = group(hand(1, anchored=True), 'translate(146 12) scale(-.7 .7)')
    if key == 'pointer':
        return line('M42 100Q48 48 87 42', dashed=True) + group(hand(1), f'translate({movement/2:.2f} 0)')
    if key == 'draw':
        return draw_hand(phase)
    if key == 'scroll-vertical':
        return group(hand(2), f'translate(0 {movement:.2f})') + line('M205 40V122', both=True)
    if key == 'scroll-horizontal':
        return group(hand(2), f'translate({movement:.2f} 0)') + line('M190 90H253', both=True)
    if key == 'zoom':
        return group(zoom_hand(phase), 'translate(10 0)')
    if key == 'undo':
        return tap_hand(3, phase)
    if key == 'exit':
        return tap_hand(4, phase)
    if key == 'wheel':
        # Two hands on the pad, like the other gesture cards: one parked in the
        # corner (the anchor) and one in the middle, moving over the ring.
        wheel_pad = '<rect x="58" y="35" width="226" height="128" rx="8" fill="url(#pad)" stroke="#354f75" stroke-width="1.5"/>'
        wheel_ring = ('<circle cx="171" cy="99" r="46" fill="#48adff" fill-opacity=".07" '
                      'stroke="#48adff" stroke-width="1.6" stroke-dasharray="5 6"/>'
                      '<path d="M171 53v-11M217 99h11M171 145v11M125 99h-11" stroke="#48adff" '
                      'stroke-width="1.6" stroke-linecap="round" opacity=".55"/>')
        wheel_anchor = group(hand(1, anchored=True), 'translate(12 12) scale(.7)')
        # Put the moving fingertip in the middle of the wheel, with the palm
        # below it and fully inside the touchpad illustration.
        wheel_mover = group(hand(1), f'translate({112+movement*.55:.2f} {76+movement*.3:.2f}) scale(.52)')
        return wheel_pad + wheel_ring + wheel_anchor + wheel_mover
    if key == 'resize':
        corner_pad = '<rect x="58" y="35" width="226" height="128" rx="8" fill="url(#pad)" stroke="#354f75" stroke-width="1.5"/><path d="M58 60V35H83" fill="none" stroke="#f4bc70" stroke-width="3"/>'
        corner_anchor = group(hand(1, anchored=True), 'translate(12 12) scale(.7)')
        return corner_pad + corner_anchor + group(zoom_hand(phase), 'translate(120 16) scale(.72)')
    if key == 'move':
        corner_pad = '<rect x="58" y="35" width="226" height="128" rx="8" fill="url(#pad)" stroke="#354f75" stroke-width="1.5"/><path d="M58 60V35H83" fill="none" stroke="#f4bc70" stroke-width="3"/>'
        corner_anchor = group(hand(1, anchored=True), 'translate(12 12) scale(.7)')
        return corner_pad + corner_anchor + group(hand(2), f'translate({120+movement*.5:.2f} 16) scale(.72)') + line('M187 24H250', both=True)
    if key == 'power':
        fixed = group(hand(2, anchored=True), 'translate(120 -20) rotate(90) scale(.75)')
        sweep = 0 if phase is None else math.sin(phase * math.tau * 2) * 12
        sweeping = group(hand(1), f'translate(124 {14+sweep:.2f}) scale(.74)')
        scene = fixed + sweeping + line('M271 44V125', both=True)
        if phase is None:
            pads = ('<rect x="2" y="34" width="144" height="112" rx="8" fill="url(#pad)" stroke="#354f75" stroke-width="1.5"/>'
                    '<rect x="154" y="34" width="144" height="112" rx="8" fill="url(#pad)" stroke="#354f75" stroke-width="1.5"/>')
            return pads + group(scene, 'translate(0 32) scale(.49)') + group(scene, 'translate(300 32) scale(-.49 .49)')
        pad = '<rect x="20" y="12" width="260" height="146" rx="18" fill="url(#pad)" stroke="#354f75" stroke-width="1.5"/>'
        return pad + (group(scene, 'translate(300 0) scale(-1 1)') if phase >= .5 else scene)
    if key == 'reset':
        return '<rect x="44" y="24" width="212" height="117" rx="12" fill="url(#pad)" stroke="#4c6c98" stroke-width="2"/><path d="M126 142v13m-20 0h61" stroke="#4c6c98" stroke-width="3" stroke-linecap="round"/><rect x="75" y="46" width="98" height="65" rx="5" fill="#48adff" fill-opacity=".15" stroke="#48adff" stroke-width="2" stroke-dasharray="5 5"/>' + line('M179 82H229') + line('M122 44V32')
    if key == 'click':
        return '<use href="#surface"/><path d="M24 144h125v13H37a13 13 0 0 1-13-13Z" fill="#48adff" fill-opacity=".4"/>' + group(hand(1), f'translate({movement/2:.2f} 0)')
    raise ValueError(key)

CATALOG = [
    ('draw', 'Desenhar', 'Tecla segurada · CapsLock ativo · 2º toque segurado'),
    ('scroll-vertical', 'Rolagem vertical', '2 dedos para cima/baixo; tecla opcional'),
    ('scroll-horizontal', 'Rolagem horizontal', '2 dedos para os lados; tecla opcional'),
    ('zoom', 'Zoom', 'Junte ou afaste 2 dedos; sem botão'),
    ('undo', 'Desfazer', 'Toque rápido com 3 dedos'),
    ('wheel', 'Roda de atalhos', '1 dedo no canto + 1 no centro; solte no setor'),
    ('resize', 'Redimensionar área', '1 dedo no canto + 2 dedos afastando'),
    ('move', 'Mover área', '1 dedo no canto + 2 deslizando juntos'),
    ('power', 'Ligar / desligar', '2 fixos + 1 deslizando; em qualquer lateral'),
    ('exit', 'Desligar de emergência', 'Encoste 4 dedos para encerrar a sessão'),
    ('reset', 'Restaurar a área', 'Use o botão de reset nas configurações'),
]


def svg(body, width, height, title):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title"><title id="title">{escape(title)}</title><defs>{DEFS}</defs><g font-family="sans-serif">{body}</g></svg>\n'''


def build(animate=False):
    directory = ROOT / 'gestures'
    directory.mkdir(exist_ok=True)
    cards = []
    for index, (key, title, description) in enumerate(CATALOG):
        drawing = art(key)
        (directory / f'{key}.svg').write_text(svg(drawing, 300, 172, title))
        x, y = 20 + (index % 3) * 360, 20 + (index // 3) * 245
        cards.append(f'<g transform="translate({x} {y})"><rect width="340" height="225" rx="18" fill="#14243b" stroke="#2d4669"/><g transform="translate(20 4)">{drawing}</g><text x="170" y="192" text-anchor="middle" fill="#e0ecff" font-size="19" font-weight="600">{escape(title)}</text><text x="170" y="214" text-anchor="middle" fill="#99b0d1" font-size="13">{escape(description)}</text></g>')
    atlas = '<rect width="1100" height="1000" rx="24" fill="#0b1524"/>' + ''.join(cards)
    (ROOT / 'gesture-atlas.svg').write_text(svg(atlas, 1100, 1000, 'Guia visual dos gestos do Poor Man’s Tablet'))
    icon = '<rect x="8" y="8" width="156" height="156" rx="33" fill="#12233b" stroke="#35577e" stroke-width="3"/><g transform="translate(-24 9) scale(1.1 .95)">' + hand(2) + '</g>'
    (ROOT / 'tablet-icon.svg').write_text(svg(icon, 172, 172, 'Poor Man’s Tablet'))
    if animate:
        build_animations(directory)


def build_animations(directory):
    magick = shutil.which('magick')
    if not magick:
        raise RuntimeError('ImageMagick (magick) is required to generate GIFs')
    output = directory / 'animated'
    output.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='tablet-gesture-') as temporary:
        for key, title, _description in CATALOG:
            frames = []
            frame_count, delay = (32, 20) if key == 'power' else (12, 14)
            for index in range(frame_count):
                frame = Path(temporary) / f'{key}-{index:02}.svg'
                frame.write_text(svg(art(key, index/frame_count), 300, 172, title))
                frames.append(str(frame))
            subprocess.run([magick, '-background', 'none', '-dispose', 'Background',
                            '-delay', str(delay), *frames, '-resize', '140x80!',
                            '-loop', '0', '-layers', 'Optimize', str(output / f'{key}.gif')],
                           check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            print(f'Animated: {key}', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--animate', action='store_true', help='also generate the small GIF previews')
    build(parser.parse_args().animate)
