# -*- coding: utf-8 -*-
"""MCDX package builder v2: skeleton-based, nested math regions, draft units, title."""
import zipfile, uuid, io, struct, math as m, re
from xml.sax.saxutils import escape

MATH_NS = 'http://schemas.mathsoft.com/math50'
WS_NS = 'http://schemas.mathsoft.com/worksheet50'
SPAN = ('<Span xmlns="http://schemas.microsoft.com/winfx/2006/xaml/presentation" '
        'xmlns:pw="clr-namespace:Ptc.Wpf;assembly=Ptc.Core">')


def vid(name, sub=None):
    if sub:
        return (f'<ml:id labels="VARIABLE" xml:space="preserve">{SPAN}{name}'
                f'<pw:Subscript>{sub}</pw:Subscript></Span></ml:id>')
    return f'<ml:id labels="VARIABLE" xml:space="preserve">{name}</ml:id>'


def uid(u):
    return f'<ml:id labels="UNIT" xml:space="preserve">{u}</ml:id>'


def real(x):
    return f'<ml:real>{x}</ml:real>'


def scale(num, unit):
    return f'<ml:apply><ml:scale />{real(num)}{uid(unit)}</ml:apply>'


def _b(name, a, b):
    return f'<ml:apply><ml:{name} />{a}{b}</ml:apply>'


def mult(*a):
    o = a[0]
    for x in a[1:]:
        o = _b('mult', o, x)
    return o


def plus(*a):
    o = a[0]
    for x in a[1:]:
        o = _b('plus', o, x)
    return o


def minus(a, b):
    return _b('minus', a, b)


def div(a, b):
    return _b('div', a, b)


def neg(a):
    return f'<ml:apply><ml:neg />{a}</ml:apply>'


def pow(a, b):
    return _b('pow', a, b)


def parens(a):
    return f'<ml:parens>{a}</ml:parens>'


def absval(a):
    return f'<ml:apply><ml:absval />{a}</ml:apply>'


def fn(name, *a):
    return (f'<ml:apply><ml:id labels="FUNCTION" label-is-contextual="true" '
            f'xml:space="preserve">{name}</ml:id>' + ''.join(a) + '</ml:apply>')


def unitexpr(*a):
    return mult(*a)


def matrix(rows, cols, cells):
    """cells: row-major list of ml element strings, len == rows*cols.

    Mathcad stores matrix literal elements column-major (first `rows` cells
    fill column 0, as verified against Prime's evaluation of topology
    matrices: a row-major XML serialization silently transposes/mixes them).
    Reorder here while keeping the caller-facing row-major contract.
    """
    assert len(cells) == rows * cols, f'matrix {rows}x{cols} needs {rows*cols} cells'
    ordered = [cells[r * cols + c] for c in range(cols) for r in range(rows)]
    return (f'<ml:matrix rows="{rows}" cols="{cols}">' + ''.join(ordered)
            + '</ml:matrix>')


def real_matrix(rows, cols, nums):
    return matrix(rows, cols, [real(str(x)) for x in nums])


MATRIX_FORMAT = ('<resultFormat><matrix size="{r},12" offset="0,0" show-indices="false" '
                 'expand-nested-arrays="false" /></resultFormat>')


RESULT_FORMAT = ('<resultFormat><matrix size="12,12" offset="0,0" show-indices="false" '
                 'expand-nested-arrays="false" /></resultFormat>')
RESULT_FORMAT_GENERAL = ('<resultFormat><general precision="3" show-trailing-zeros="false" '
                         'radix="dec" zero-threshold="15" imaginary-value="j" '
                         'exponential-threshold="4" complex-threshold="10" /></resultFormat>')


def define(lhs, rhs, result_format=RESULT_FORMAT):
    return (f'<math resultRef="{{RR}}"><ml:define>{lhs}{rhs}</ml:define>{result_format}</math>')


def evaldef(lhs, expr, override=None, result_format=RESULT_FORMAT_GENERAL):
    ovr = override if override is not None else '<ml:placeholder />'
    if not ovr.startswith('<'):
        ovr = uid(ovr)
    return (f'<math resultRef="{{RR}}"><ml:define>{lhs}<ml:eval>{expr}'
            f'<ml:unitOverride>{ovr}</ml:unitOverride></ml:eval></ml:define>'
            f'{result_format}</math>')


def evalonly(expr, override=None, result_format=RESULT_FORMAT_GENERAL):
    ovr = override if override is not None else '<ml:placeholder />'
    if not ovr.startswith('<'):
        ovr = uid(ovr)
    return (f'<math resultRef="{{RR}}"><ml:eval>{expr}'
            f'<ml:unitOverride>{ovr}</ml:unitOverride></ml:eval>{result_format}</math>')


# ---------------------------------------------------------------- XAML text
SECTION_ATTRS = (
    'xmlns="http://schemas.microsoft.com/winfx/2006/xaml/presentation" '
    'xml:space="preserve" TextAlignment="Left" LineHeight="Auto" '
    'IsHyphenationEnabled="False" xml:lang="uk-ua" FlowDirection="LeftToRight" '
    'NumberSubstitution.CultureSource="Text" NumberSubstitution.Substitution="AsCulture" '
    'FontFamily="Times New Roman" FontStyle="Normal" FontWeight="Normal" '
    'FontStretch="Normal" FontSize="18.6666666666667" Foreground="#FF000000" '
    'Typography.StandardLigatures="True" Typography.ContextualLigatures="True" '
    'Typography.DiscretionaryLigatures="False" Typography.HistoricalLigatures="False" '
    'Typography.AnnotationAlternates="0" Typography.ContextualAlternates="True" '
    'Typography.HistoricalForms="False" Typography.Kerning="True" '
    'Typography.CapitalSpacing="False" Typography.CaseSensitiveForms="False" '
    + ' '.join(f'Typography.StylisticSet{i}="False"' for i in range(1, 21)) + ' '
    'Typography.Fraction="Normal" Typography.SlashedZero="False" '
    'Typography.MathematicalGreek="False" Typography.EastAsianExpertForms="False" '
    'Typography.Variants="Normal" Typography.Capitals="Normal" '
    'Typography.NumeralStyle="Normal" Typography.NumeralAlignment="Normal" '
    'Typography.EastAsianWidths="Normal" Typography.EastAsianLanguage="Normal" '
    'Typography.StandardSwashes="0" Typography.ContextualSwashes="0" '
    'Typography.StylisticAlternates="0"')

SUPERSPACE = ('<Ptc.Controls.Text:SuperscriptRun style="Normal" FontSize="24" '
              'Typography.Variants="Superscript" BaselineAlignment="Superscript" '
              'Background="#00FFFFFF" StyleKey="Normal" '
              'xmlns:Ptc.Controls.Text="clr-namespace:Ptc.Controls.Text;'
              'assembly=Ptc.Controls.Core"> </Ptc.Controls.Text:SuperscriptRun>')


def _line_break(text, size):
    """Split text into visual lines the way the render wraps it (same cpl
    estimate as para_h), so each emitted Run is one visual line."""
    size = float(size)
    cpl = max(20.0, 640.0 / (size * 0.5))
    if not text:
        return ['']
    lines = []
    while len(text) > cpl:
        cut = text.rfind(' ', 0, int(cpl))
        cut = cut + 1 if cut > 0 else int(cpl)
        lines.append(text[:cut].rstrip())
        text = text[cut:].lstrip()
    lines.append(text)
    return [ln for ln in lines if ln != ''] or ['']


def para(align, size, bold, text, indent=False, sup=True, margin=None, ti=None):
    """REM_KP-exact paragraph shape.

    REM_KP body paragraphs split each visual line into its own Run followed
    by a SuperscriptRun@24 space; that sup box IS the 1.5 rhythm (a sup only
    at the paragraph end stretches just the last line). Bold headings carry
    a single Run and no sup. Paragraph attrs mirror the body style
    (Justify + TextIndent=44) because Prime renders explicit paragraph attrs
    over the textStyles dictionary. Run carries FontSize only when it
    differs from the FlowDocument default (18.667 px = 14 pt). Margin is
    emitted only when a caller sets it (title author block).
    """
    t_i = ti if ti is not None else ('44' if indent else '0')
    b = ' FontWeight="Bold"' if bold else ''
    fs = '' if size == '18.6666666666667' else f' FontSize="{size}"'
    mg = f' Margin="{margin}"' if margin else ''
    if sup:
        runs = ''.join(
            f'<Run style="Normal"{fs}{b} TextDecorations="" '
            f'Background="#00FFFFFF">{escape(ln)}</Run>{SUPERSPACE}'
            for ln in _line_break(text, size))
    else:
        runs = (f'<Run style="Normal"{fs}{b} TextDecorations="" '
                f'Background="#00FFFFFF">{escape(text)}</Run>')
    return (f'<Paragraph TextAlignment="{align}"{mg} TextIndent="{t_i}">'
            f'{runs}</Paragraph>')


def xaml_document(paras):
    parts = [f'<Section {SECTION_ATTRS}>']
    for p in paras:
        parts.append(p)
    parts.append('</Section>')
    return '<?xml version="1.0" encoding="utf-8"?>' + ''.join(parts)


PKG_RELS = ('<?xml version="1.0" encoding="utf-8"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Type="http://schemas.microsoft.com/wpf/2005/10/xaml/entry" '
            'Target="/Xaml/Document.xaml" Id="R{rid}" /></Relationships>')
PKG_CT = ('<?xml version="1.0" encoding="utf-8"?>'
          '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="xaml" ContentType="application/vnd.ms-wpf.xaml+xml" />'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml" />'
          '</Types>')


def rid():
    return 'R' + uuid.uuid4().hex[:16]


def para_h(size, text, indent=False, sup=True):
    size = float(size)
    # Rendered line pitch at the 1.5 rhythm is 1.5 × font size (the sup@24
    # tail produces that rhythm visually; the line box itself stays 1.5×,
    # measured against the 2026-12-15 flow export). Over-declaring the box
    # shows up as voids between blocks.
    line = size * 4.0 / 3.0 + 3.0
    if not text:
        return line
    cpl = max(20.0, 640.0 / (size * 0.5))
    return max(1, m.ceil(len(text) / cpl)) * line


def auto_h(math_xml, base=44.0):
    """Rendered height of a formula region: fraction stacks, summation signs
    and multi-row inline matrices are taller than the single-line box;
    under-declaring makes Prime expand past the region box and overlap the
    next region."""
    h = base + 18.0 * math_xml.count('<ml:div') \
        + 16.0 * math_xml.count('<ml:summation') \
        + 8.0 * math_xml.count('<ml:sqrt')
    import re as _re
    for m in _re.finditer(r'<ml:matrix rows="(\d+)" cols="(\d+)">', math_xml):
        rows, cols = int(m.group(1)), int(m.group(2))
        if rows > 1:
            h += 30.0 * rows
        elif cols >= 6:
            h += 14.0
        else:
            h += 10.0
    return max(base, h)


TOKEN_RE = re.compile(
    r'<Run\b[^>]*>(.*?)</Run>'
    r'|<Ptc\.Controls\.Text:SuperscriptRun\b[^>]*>(.*?)</Ptc\.Controls\.Text:SuperscriptRun>',
    re.S)


def para_tokens(para_xml):
    """(is_superscript, unescaped_text) for each Run in a Paragraph."""
    import html as _html
    out = []
    for m in TOKEN_RE.finditer(para_xml):
        sup = m.group(2) is not None
        raw = m.group(2) if sup else m.group(1)
        out.append((sup, _html.unescape(raw)))
    return out


def flow_token_starts(paras):
    """Start coordinates of every Run token for the REM_KP caret rule.

    Verified exact on reference regions 53/74/132/247/275/389/629: each Run
    occupies len(text) + 2 coordinate units, each Paragraph adds 2 after its
    Runs, and the region coordinate stream starts at 1. A nested formula
    region replaces a placeholder Run whose text is a single space; its
    text-caret-position is that Run's start coordinate.
    """
    pos = 1
    out = []
    for p in paras:
        starts = []
        for _sup, txt in para_tokens(p):
            starts.append(pos)
            pos += len(txt) + 2
        out.append(starts)
        pos += 2
    return out


class Pkg:
    def __init__(self, flow=True):
        # flow=True (default): prose and formula lines buffer into one flowing
        # text region per page block, with nested formulas anchored at caret
        # offsets (REM_KP layout). flow=False keeps standalone per-line regions
        # for probes/regression comparisons.
        self.flow = flow
        self.regions = []
        self.rels = []
        self.xaml = {}
        self.next_id = 0
        self.next_ref = 0
        self.top = 18.89763779527559
        self._flowbuf = []   # ('p', para_xml) / ('f', math_xml) pending merge

    def _guard(self, h, page_h=971.5, off=18.89763779527559):
        """Keep a whole block on one page.

        Prak№14 / REM_KP place each text region at a page top so regions never
        cross a page boundary; when one of OUR regions crosses it, Prime splits
        the rendered box and the PDF export shows a clipped sliver of the
        formula at the top of the next page. So: if [top, top+h] would cross
        the bottom of the current page, move the whole block to the next page.
        """
        k = int((self.top - off) // page_h)
        bottom = off + (k + 1) * page_h
        if self.top + h > bottom - 0.5:
            self.top = bottom
        return self.top

    @staticmethod
    def _plain_len(para_xml):
        """Rendered character count of a paragraph's plain Runs.

        Caret offsets in nested regions count plain Run text across all
        paragraphs of the parent (no separators; superscript spaces are NOT
        counted — REM_KP corpus, region 53/74 caret audit 2026-12-15).
        """
        import html as _html
        runs = re.findall(r'<Run[^>]*>(.*?)</Run>', para_xml, re.S)
        return sum(len(_html.unescape(r)) for r in runs)

    def flush_flow(self):
        """Emit buffered prose/formula entries as page-sized flowing regions.

        Each entry is (paragraph_xaml, [(math_xml, token_index), ...]); a
        formula placeholder is a plain Run holding one space. Chunks are
        packed to fit the current page band; each chunk becomes ONE text
        region with all its nested math at coordinates from
        flow_token_starts() (the exact REM_KP rule).
        """
        entries = self._flowbuf
        self._flowbuf = []
        if not entries:
            return
        page_h, off = 971.5, 18.89763779527559

        def band_bottom(t):
            return off + (int((t - off) // page_h) + 1) * page_h

        def entry_height(para_xml, maths):
            txt = ''.join(v for _s, v in para_tokens(para_xml))
            mfs = re.search(r'FontSize="([0-9.]+)"', para_xml)
            size = float(mfs.group(1)) if mfs else 18.6666666667
            th = para_h(size, txt, sup='SuperscriptRun' in para_xml)
            mh = max([auto_h(mx, 44.0) for mx, _ti in maths], default=0.0)
            return max(th, mh)

        chunk, hsum = [], 0.0
        # keep a bottom safety margin so an estimated height never lands in
        # validate.py's 941..966 "risks page split" band (Prime may split a
        # nearly-full text region across pages in the PDF export).
        SAFE_BOTTOM = 50.0

        def fits(t, used, contrib):
            return t + used + contrib + 8.0 <= band_bottom(t) - SAFE_BOTTOM

        def emit():
            nonlocal chunk, hsum
            if not chunk:
                return
            h = int(hsum) + 8
            paras = [e[0] for e in chunk]
            starts = flow_token_starts(paras)
            items = []
            for pi, (_px, maths) in enumerate(chunk):
                for mx, ti in maths:
                    items.append((mx, starts[pi][ti]))
            self.add_caret_block(paras, items, height=h)
            chunk, hsum = [], 0.0

        for para_xml, maths in entries:
            contrib = entry_height(para_xml, maths)
            # If this is the first entry of a new chunk and it does not fit
            # the remainder of the current page, move the cursor to the next
            # page BEFORE packing. Otherwise add_caret_block's _guard would
            # move the first entry alone, leaving an orphan region followed
            # by the rest of the flow on the same page.
            if not chunk:
                if not fits(self.top, 0.0, contrib):
                    self.top = band_bottom(self.top)
            elif not fits(self.top, hsum, contrib):
                emit()
                if not fits(self.top, 0.0, contrib):
                    self.top = band_bottom(self.top)
            chunk.append((para_xml, maths))
            hsum += contrib
        emit()

    def add_text(self, paras, width=680, height=None, left=0, indent=None):
        # An explicit height marks a standalone block (title page): flush
        # any pending flow first, then emit directly. Otherwise the
        # paragraphs join the flowing block.
        if not self.flow or height is not None:
            self.flush_flow()
            return self._emit_text(paras, width, height, left)
        for p in paras:
            self._flowbuf.append((p, []))
        return self.next_id

    def _emit_text(self, paras, width, height, left):
        # estimate height from visible text
        hs = []
        for p in paras:
            txt = re.sub(r'<[^>]+>', '', p)
            mfs = re.search(r'FontSize="([0-9.]+)"', p)
            size = float(mfs.group(1)) if mfs else 18.6666666666667
            mti = re.search(r'TextIndent="([0-9.]+)"', p)
            indent_here = mti and mti.group(1) != '0'
            hs.append(para_h(size, txt, indent_here, sup='SuperscriptRun' in p))
        h = height if height is not None else int((sum(hs) + 10) * 1.12) + 2
        self._guard(h)
        i = rid()
        fd = f'FlowDocument{len(self.xaml)}.XamlPackage'
        self.xaml[fd] = xaml_document(paras)
        self.rels.append(f'<Relationship Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/flowDocument" Target="/mathcad/xaml/{fd}" Id="{i}" />')
        t = self.top
        self.top += h + 3.66
        self.regions.append(f'<region region-id="{self.next_id}" width="{width}" actualWidth="{width}" actualHeight="{h}" top="{t}" left="{left}"><text item-idref="{i}"><FlowDocument FontFamily="Times New Roman" FontStyle="Normal" FontWeight="Normal" FontSize="18.6666666666667" Foreground="#FF000000" Background="#00FFFFFF" TextAlignment="Left" xml:lang="uk-ua" Typography.Variants="Normal" xmlns="http://schemas.microsoft.com/winfx/2006/xaml/presentation" /></text></region>')
        self.next_id += 1
        return self.next_id - 1

    def add_formula_line(self, math_xml, width=600, height=44, left=0):
        """One formula line. Default (flow=False): standalone text region
        with its nested math at caret (like REM_KP); flow=True: buffer it as
        a paragraph of the pending merged region instead."""
        if not self.flow:
            h = auto_h(math_xml, height)
            self._guard(h)
            t = self.top
            # tight rhythm: gap 6 so formula lines sit closer to the 1.5
            # text rhythm instead of floating as isolated islands.
            self.top = t + h + 6
            return self._emit_formula(math_xml, t, left, width, height)
        fpara = para('Justify', '18.6666666666667', False, ' ',
                     sup=True, indent=True)
        self._flowbuf.append((fpara, [(math_xml, 0)]))
        return self.next_id

    def _emit_formula(self, math_xml, t, left, width=600, height=44, caret=1):
        # auto-height: fraction stacks (<ml:div>) and inline matrices render
        # taller than the 44-unit single-line box; under-declaring makes Prime
        # expand past the region box and overlap the next region ("everything
        # slid" in the v5 PDF). Calibrate: +16u per div, +24u per matrix.
        h = auto_h(math_xml, height)
        i = rid()
        fd = f'FlowDocument{len(self.xaml)}.XamlPackage'
        # sup=True: the superscript-space run makes the paragraph line box tall
        # enough (~32 units) to contain the nested math region (height-14);
        # without it the math overflows the parent box and page-boundary splits
        # leave slivers in the PDF export. Body-style attrs (Justify + ti=44):
        # a formula-only paragraph with Left/ti=0 renders unstyled in Prime.
        self.xaml[fd] = xaml_document([para('Justify', '18.6666666666667', False, ' ', sup=True, indent=True)])
        self.rels.append(f'<Relationship Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/flowDocument" Target="/mathcad/xaml/{fd}" Id="{i}" />')
        ref = self.next_ref
        self.next_ref += 1
        math = math_xml.replace('{RR}', str(ref))
        math = re.sub(r'<resultFormat>.*?</resultFormat>', '', math, flags=re.S)
        self.regions.append(
            f'<region region-id="{self.next_id}" width="{width}" actualWidth="{width}" actualHeight="{h}" top="{t}" left="{left}">'
            f'<text item-idref="{i}">'
            f'<FlowDocument FontFamily="Times New Roman" FontStyle="Normal" FontWeight="Normal" FontSize="18.6666666666667" Foreground="#FF000000" Background="#00FFFFFF" TextAlignment="Left" xml:lang="uk-ua" Typography.Variants="Normal" xmlns="http://schemas.microsoft.com/winfx/2006/xaml/presentation" />'
            f'<regions><region region-id="{self.next_id + 1}" actualWidth="{width - 40}" actualHeight="{h - 14}" text-caret-position="{caret}">'
            f'{math}</region></regions>'
            f'</text></region>')
        self.next_id += 2
        return self.next_id - 2

    def add_caret_block(self, paras, items, height=None, width=680):
        """One flowing text region with several nested formulas at caret offsets.

        paras: XAML paragraph strings (the region's visible text); items:
        list of (math_xml, caret) — caret is the coordinate from
        flow_token_starts() for the single-space placeholder Run that the
        nested formula replaces (exact REM_KP rule: each Run occupies
        len(text)+2 units, each Paragraph adds 2, stream starts at 1).
        """
        hs = []
        for p in paras:
            txt = re.sub(r'<[^>]+>', '', p)
            mfs = re.search(r'FontSize="([0-9.]+)"', p)
            size = float(mfs.group(1)) if mfs else 18.6666666666667
            hs.append(para_h(size, txt, sup='SuperscriptRun' in p))
        h = height if height is not None else int(sum(hs)) + 8
        self._guard(h)
        t = self.top
        i = rid()
        fd = f'FlowDocument{len(self.xaml)}.XamlPackage'
        self.xaml[fd] = xaml_document(paras)
        self.rels.append(f'<Relationship Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/flowDocument" Target="/mathcad/xaml/{fd}" Id="{i}" />')
        parent_id = self.next_id
        nests = ''
        for k, (math_xml, caret) in enumerate(items):
            ref = self.next_ref
            self.next_ref += 1
            math = math_xml.replace('{RR}', str(ref))
            math = re.sub(r'<resultFormat>.*?</resultFormat>', '', math, flags=re.S)
            # corpus shape (REM_KP region 54): each nested region declares
            # its OWN small box, not the parent block height.
            nh = auto_h(math, 29.46)
            nests += (f'<region region-id="{parent_id + 1 + k}" actualWidth="{width - 40}" '
                      f'actualHeight="{nh}" text-caret-position="{caret}">{math}</region>')
        self.regions.append(
            f'<region region-id="{parent_id}" width="{width}" actualWidth="{width}" actualHeight="{h}" top="{t}" left="0">'
            f'<text item-idref="{i}">'
            f'<FlowDocument FontFamily="Times New Roman" FontStyle="Normal" FontWeight="Normal" FontSize="18.6666666666667" Foreground="#FF000000" Background="#00FFFFFF" TextAlignment="Left" xml:lang="uk-ua" Typography.Variants="Normal" xmlns="http://schemas.microsoft.com/winfx/2006/xaml/presentation" />'
            f'{f"<regions>{nests}</regions>" if nests else ""}'
            f'</text></region>')
        self.next_id = parent_id + 1 + len(items)
        self.top = t + h + 3.66
        return parent_id

    def add_formula_row(self, math_list, ncol=3, height=44):
        """Several formula regions side by side (Prak№14 grids), chunked.

        The practices/SAM put short input definitions in 2-3 column grids
        ("R₀,₁:=5 Ом | R₀,₇:=9 Ом | R₁,₂:=12 Ом"); one definition per line
        stretches the document and reads poorly. math_list is chunked into
        rows of ncol; each column is its own formula-line region sharing the
        row's top; the cursor advances once per row.
        """
        if self.flow:
            for start in range(0, len(math_list), ncol):
                group = math_list[start:start + ncol]
                parts, maths = [], []
                for j, mx in enumerate(group):
                    if j:
                        parts.append('<Run>\t\t</Run>')
                    parts.append('<Run> </Run>')
                    maths.append((mx, 2 * j))
                parts.append(SUPERSPACE)
                pxml = ('<Paragraph TextAlignment="Justify" TextIndent="44">'
                        + ''.join(parts) + '</Paragraph>')
                self._flowbuf.append((pxml, maths))
            return len(math_list)
        cw = 680.0 / ncol
        for start in range(0, len(math_list), ncol):
            group = math_list[start:start + ncol]
            rh = max([height] + [auto_h(m, height) for m in group])
            self._guard(rh)
            t = self.top
            for j, math_xml in enumerate(group):
                # pass the base height, not rh: auto_h adds the fraction /
                # matrix extra to its base, so passing rh would double-count
                # and make a tall formula overlap the next row.
                self._emit_formula(math_xml, t, j * cw,
                                   width=int(cw) - 10, height=height)
            self.top = t + rh + 6
        return len(math_list)

    def page_break(self, offset=18.89763779527559, page_h=971.5):
        """Move the layout cursor to the top of the NEXT page (relative)."""
        k = int((self.top - offset) // page_h)
        self.top = offset + (k + 1) * page_h

    def add_flow(self, paras):
        """Emit a mixed prose+table paragraph list.

        Prose paragraphs go through add_text; each consecutive run of
        tab-separated rows (the old TABLEROW format) becomes one add_wptable:
        first row of the run is the header (bold), column widths follow the
        max cell length per column, font size is taken from the row's Run.
        """
        buf, tbuf = [], []

        def flush_table():
            nonlocal tbuf
            if not tbuf:
                return
            rows = []
            for i, pstr in enumerate(tbuf):
                txt = re.sub(r'<[^>]+>', '', pstr).replace('&amp;', '&')
                rows.append(([c.strip() for c in txt.split('\t')], i == 0))
            size = 18.6666666666667
            mf = re.search(r'<Run[^>]*FontSize="([0-9.]+)"', tbuf[0])
            if mf and float(mf.group(1)) < 15:
                size = float(mf.group(1))
            ncols = max(len(r[0]) for r in rows)
            maxlen = [max(len(r[0][c]) for r in rows if len(r[0]) > c)
                      for c in range(ncols)]
            tot = sum(maxlen) or 1
            widths = [600.0 * l / tot for l in maxlen]
            s = 600.0 / sum(widths)
            widths = [w * s for w in widths]
            cell_rows = [[({'t': c, 'b': hdr}) if hdr else c for c in cells]
                         for cells, hdr in rows]
            self.add_wptable(cell_rows, col_widths=widths, size=size)
            tbuf = []

        # In content order: prose joins the flowing block; a run of tab rows
        # closes the flow and emits one table; prose after the table starts a
        # new flow (old flush-at-end emitted every table before the prose).
        pbuf = []

        def flush_prose():
            if not pbuf:
                return
            self.add_text(pbuf)
            pbuf.clear()

        for pstr in paras:
            if '\t' in re.sub(r'<[^>]+>', '', pstr):
                flush_prose()
                if self.flow:
                    self.flush_flow()
                tbuf.append(pstr)
            else:
                flush_table()
                pbuf.append(pstr)
        flush_table()
        flush_prose()
        self.flush_flow()

    def add_wptable(self, rows, col_widths=None, align='Center', row_h=None,
                    gap=16, left=0, margin='24.4,0,0,0',
                    size=18.6666666666667):
        """Word-like table: WPF <Table> inside the text FlowDocument (REM_KP style).

        rows: list of rows; each row a list of cells; cell = str or
        dict(t=..., b=True/italic i=True). Cells only DISPLAY values (static),
        exactly like the tables in REM_KP / the KP ODT document.
        size: run font size in px (18.667 = 14 pt; 11.33 = 8.5 pt for dense
        tables). row_h: row height in units (estimated from size when None).
        """
        self.flush_flow()
        ncols = max(len(r) for r in rows)
        if col_widths is None:
            col_widths = [600.0 / ncols] * ncols
        if row_h is None:
            row_h = 26.5 if size >= 14 else size * 1.55 + 4
        psize = f'{size * 0.7857142857142857:.13f}'

        def cell_xml(c):
            if isinstance(c, dict):
                t = str(c.get('t', ''))
                b = ' FontWeight="Bold"' if c.get('b') else ''
                it = ' FontStyle="Italic"' if c.get('i') else ''
            else:
                t, b, it = str(c), '', ''
            return ('<TableCell Padding="3.67,0,3.67,0" BorderThickness="1,1,1,1" '
                    'BorderBrush="#FF000000" Background="#FFFFFFFF">'
                    f'<Paragraph TextAlignment="{align}" FontSize="{psize}" '
                    f'Margin="0,0,0,0">'
                    f'<Run style="Normal"{b}{it} FontSize="{size}">'
                    f'{escape(t)}</Run></Paragraph></TableCell>')

        cols_xml = ''.join(f'<TableColumn Width="{w}" />' for w in col_widths)
        rows_xml = ''.join('<TableRow>' + ''.join(cell_xml(c) for c in r) + '</TableRow>'
                           for r in rows)
        table = (f'<Table CellSpacing="0" Margin="{margin}"><Table.Columns>'
                 f'{cols_xml}</Table.Columns><TableRowGroup>{rows_xml}'
                 f'</TableRowGroup></Table>')
        i = rid()
        fd = f'FlowDocument{len(self.xaml)}.XamlPackage'
        self.xaml[fd] = xaml_document([table])
        self.rels.append(f'<Relationship Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/flowDocument" Target="/mathcad/xaml/{fd}" Id="{i}" />')
        h = len(rows) * row_h + 10
        self._guard(h)
        t = self.top
        self.top += h + gap
        self.regions.append(
            f'<region region-id="{self.next_id}" width="680" actualWidth="680" '
            f'actualHeight="{h}" top="{t}" left="{left}">'
            f'<text item-idref="{i}">'
            f'<FlowDocument FontFamily="Times New Roman" FontStyle="Normal" FontWeight="Normal" FontSize="18.6666666666667" Foreground="#FF000000" Background="#00FFFFFF" TextAlignment="Left" xml:lang="uk-ua" Typography.Variants="Normal" xmlns="http://schemas.microsoft.com/winfx/2006/xaml/presentation" />'
            f'</text></region>')
        self.next_id += 1
        return self.next_id - 1

    def add_matrix(self, rows, cols, cells, name=None, left=0, cell_h=26, gap=14,
                   width=None):
        """Standalone math region showing an R×C matrix (for calculation tables).

        cells: row-major list of ml element strings. name: optional VARIABLE id for
        `name := matrix`; omit for a pure display (eval).
        """
        m = matrix(rows, cols, cells)
        ref = self.next_ref
        self.next_ref += 1
        rf = MATRIX_FORMAT.format(r=rows)
        if name is not None:
            body = f'<ml:define>{name}{m}</ml:define>{rf}'
        else:
            body = (f'<ml:eval>{m}<ml:unitOverride><ml:placeholder /></ml:unitOverride>'
                    f'</ml:eval>{rf}')
        h = rows * cell_h + 12
        w = width if width is not None else min(660, cols * 95 + 60)
        self._guard(h)
        t = self.top
        self.top += h + gap
        self.regions.append(
            f'<region region-id="{self.next_id}" width="{w}" actualWidth="{w}" '
            f'actualHeight="{h}" top="{t}" left="{left}">'
            f'<math resultRef="{ref}">{body}</math></region>')
        self.next_id += 1
        return self.next_id - 1

    def add_spectable(self, columns, left=0, col_w=98, row_h=42, gap=16):
        """Real Mathcad table: <region show-border><spec-table>…</spec-table></region>.

        columns: list of (header, values, unit_or_None). Each column becomes a define
        `header := [values]·unit` (a column vector), exactly as in SAM_№_3/4.mcdx.
        values are row-major plain numbers for that column.
        """
        from xml.sax.saxutils import escape as _esc
        rows = max(len(v) for _, v, _ in columns)
        col_xml = []
        for header, values, unit in columns:
            if not unit:
                raise ValueError(f'spec-table column {header!r} needs a unit '
                                 '(deserializer requires scale(matrix, unit))')
            ref = self.next_ref
            self.next_ref += 1
            m = matrix(len(values), 1, [real(v) for v in values])
            rhs = f'<ml:apply><ml:scale />{m}{uid(unit)}</ml:apply>'
            # header: pre-built <ml:id> markup (subscripts) or plain text -> VARIABLE label
            if header.lstrip().startswith('<'):
                hid = header
            else:
                hid = (f'<ml:id labels="VARIABLE" xml:space="preserve">'
                       f'{_esc(header)}</ml:id>')
            col_xml.append(
                f'<math resultRef="{ref}"><ml:define>{hid}{rhs}</ml:define></math>')
        w = 44 + len(columns) * col_w
        h = 22 + rows * row_h
        self._guard(h)
        t = self.top
        self.top += h + gap
        self.regions.append(
            f'<region region-id="{self.next_id}" actualWidth="{w}" actualHeight="{h}" '
            f'show-border="true" top="{t}" left="{left}">'
            f'<spec-table>' + ''.join(col_xml) + '</spec-table></region>')
        self.next_id += 1
        return self.next_id - 1

    def add_image(self, png_path, width=560):
        data = open(png_path, 'rb').read()
        iw, ih = struct.unpack('>II', data[16:24])
        h = width * ih / iw
        i = rid()
        self.rels.append(f'<Relationship Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="/mathcad/media/Image1.png" Id="{i}" />')
        self._guard(h)
        t = self.top
        self.top += h + 3.66
        self.regions.append(f'<region region-id="{self.next_id}" height="{h}" width="{width}" actualWidth="{width}" actualHeight="{h}" top="{t}" left="0"><picture><png item-idref="{i}" display-width="{width}" display-height="{h}" /></picture></region>')
        self.next_id += 1
        self.image = data
        return self.next_id - 1

    def worksheet(self, root_prefix):
        self.flush_flow()   # no pending prose/formula may be dropped
        return root_prefix + ''.join(self.regions) + '</regions></worksheet>'

    def rels_xml(self):
        return ('<?xml version="1.0" encoding="utf-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                + ''.join(self.rels) + '</Relationships>')

    def result_xml(self, prefix_entries='', first_ref=0):
        # NOTES.md invariant 5 (T2 probe, Prime 12): an eval region with NO
        # result.xml entry recomputes on load and renders its value; an empty
        # "Synchronized" entry renders '?'. So eval refs are omitted here,
        # define refs keep the empty entry (they resolve from the definition).
        # first_ref: refs below it belong to the skeleton prefix whose entries
        # the caller already supplies via prefix_entries (never re-emitted).
        ws = ''.join(self.regions)
        evals = {int(m.group(1))
                 for m in re.finditer(r'<math resultRef="(\d+)">(.*?)</math>',
                                      ws, re.S)
                 if '<ml:eval' in m.group(2)}
        entries = prefix_entries + ''.join(
            f'<resultData result-id="{i}" calculation-status="Synchronized" />'
            for i in range(first_ref, self.next_ref) if i not in evals)
        return ('<?xml version="1.0" encoding="utf-8"?><resultsList xmlns:ml="http://schemas.mathsoft.com/math50" '
                'xmlns:u="http://schemas.mathsoft.com/units10" xmlns="http://schemas.mathsoft.com/result10">'
                + entries + '</resultsList>')