/** Native shape layout, CJK text-fit estimation, and overlap checks for PPTX renderers. */
export function arrange({rows, box, mode='flow', gap=34, rowGap=20, weights}) {
  if (!['flow','lanes','matrix','stack'].includes(mode)) throw Error('Unsupported layout');
  if (!Array.isArray(rows) || !rows.length || !Array.isArray(rows[0]) || !rows[0].length)
    throw Error('Provide a non-empty matrix of object names');
  const n=rows[0].length;
  if (rows.some(row=>!Array.isArray(row)||row.length!==n)) throw Error('Uneven row lengths');
  if ((mode==='flow' && rows.length!==1) || (mode==='stack' && n!==1))
    throw Error('Flow uses one row, stack uses one column');
  const names=rows.flat();
  if (new Set(names).size!==names.length || names.some(v=>typeof v!=='string'||!v.trim()))
    throw Error('Object names must be unique, non-empty strings');
  const {left,top,width,height}=box;
  if (![left,top,width,height,gap,rowGap].every(v=>Number.isFinite(v)&&v>=0))
    throw Error('Use non-negative coordinates');
  const widths=weights??Array(n).fill(1);
  if (!Array.isArray(widths)||widths.length!==n||widths.some(v=>!Number.isFinite(v)||v<=0))
    throw Error('Provide one positive weight per column');
  const usable=width-gap*(n-1);
  const h=(height-rowGap*(rows.length-1))/rows.length;
  if (usable<=0 || h<=0) throw Error('Insufficient space');
  const items=[], links=[], total=widths.reduce((a,b)=>a+b,0);
  for (const [i,row] of rows.entries()) {
    let x=left;
    for (const [j,name] of row.entries()) {
      const w=widths[j]/total*usable;
      items.push({name,position:{left:x,top:top+i*(h+rowGap),width:w,height:h}});
      x+=w+gap;
      if (j && ['flow','lanes'].includes(mode))
        links.push({from:row[j-1],to:name,fromSide:'right',toSide:'left'});
      if (i && mode==='stack')
        links.push({from:rows[i-1][0],to:name,fromSide:'bottom',toSide:'top'});
    }
  }
  return {items,links};
}

const sides = ['left', 'right', 'top', 'bottom'];
const unit = v => Number.isFinite(v) && v >= 0 && v <= 1;
function validFrame(frame) {
  return frame && [frame.left, frame.top, frame.width, frame.height].every(Number.isFinite) &&
    frame.left >= 0 && frame.top >= 0 && frame.width > 0 && frame.height > 0;
}

/** Return an edge port for an axis-aligned bounding rectangle. */
export function port(frame, side, offset = 0.5) {
  if (!validFrame(frame) || !sides.includes(side) || !unit(offset)) {
    throw Error('Expected a frame, edge and offset between 0 and 1');
  }
  const {left, top, width, height} = frame;
  return {
    x: left + width * (side === 'left' ? 0 : side === 'right' ? 1 : offset),
    y: top + height * (side === 'top' ? 0 : side === 'bottom' ? 1 : offset),
  };
}

/**
 * Place a free composition in a target frame. Preserve aspect ratio and relative
 * positions. Never infer edges, ordering, grouping or drawing primitives.
 * Via points are in the source canvas. A host may bind edges or draw paths.
 */
export function placeScene({canvas, box, items, links = []}) {
  const width = canvas?.width, height = canvas?.height;
  if (!validFrame(box) || ![width, height].every(v => Number.isFinite(v) && v > 0)) {
    throw Error('Invalid canvas or target box');
  }
  if (!Array.isArray(items) || !items.length || !Array.isArray(links)) {
    throw Error('Supply scene items and an optional list of explicit links');
  }
  const scale = Math.min(box.width / width, box.height / height);
  const left = box.left + (box.width - width * scale) / 2;
  const top = box.top + (box.height - height * scale) / 2;
  const positions = new Map();
  const point = p => {
    if (!p || !Number.isFinite(p.x) || !Number.isFinite(p.y) ||
        p.x < 0 || p.y < 0 || p.x > width || p.y > height) {
      throw Error('Invalid waypoint outside canvas');
    }
    return {x: left + p.x * scale, y: top + p.y * scale};
  };
  const placed = items.map(({name, position: p}) => {
    if (typeof name !== 'string' || !name.trim() || positions.has(name)) {
      throw Error('Use unique scene item names');
    }
    if (!validFrame(p) || p.left + p.width > width || p.top + p.height > height) {
      throw Error('Scene item outside canvas: ' + name);
    }
    const position = {
      left: left + scale * p.left, top: top + scale * p.top,
      width: scale * p.width, height: scale * p.height,
    };
    positions.set(name, position);
    return {name, position};
  });
  const edges = links.map(edge => {
    const {from, to, fromSide, toSide, fromOffset, toOffset, via = []} = edge;
    if (!positions.has(from) || !positions.has(to) || !Array.isArray(via)) {
      throw Error('Link must refer to known items with optional waypoints');
    }
    const points = [port(positions.get(from), fromSide, fromOffset),
      ...via.map(point), port(positions.get(to), toSide, toOffset)];
    return {from, to, fromSide, toSide, points};
  });
  return {items: placed, links: edges, scale};
}

const CJK_RE = /[\u3000-\u303f\u3400-\u9fff\uf900-\ufaff\uff00-\uffef]/;
const NO_START_PUNCT = new Set('，。、；：！？）》】」』”’.,;:!?)]}');

function charAdvanceEm(ch) {
  if (CJK_RE.test(ch)) return 1.02;
  if (ch === ' ') return 0.30;
  if (/[A-ZMW@#%&]/.test(ch)) return 0.68;
  if (/[ilI1.,:;|!'`()[\]]/.test(ch)) return 0.34;
  return 0.56;
}

/** Estimate wrapped lines, box height, and CJK line-break risks in points. */
export function estimateTextBox({
  text, fontSizePt, maxWidthPt, lineHeight = 1.38, paddingX = 8, paddingY = 6,
}) {
  if (typeof text !== 'string' || !Number.isFinite(fontSizePt) || fontSizePt <= 0 ||
      !Number.isFinite(maxWidthPt) || maxWidthPt <= paddingX * 2) {
    throw Error('Provide text, positive fontSizePt, and maxWidthPt > 2*paddingX');
  }
  const usable = maxWidthPt - paddingX * 2;
  const lines = [];
  const warnings = [];
  let maxLineW = 0;

  for (const para of text.split('\n')) {
    if (!para) {
      lines.push('');
      continue;
    }
    let cur = '';
    let curW = 0;
    let paraLines = 0;
    for (const ch of para) {
      const w = charAdvanceEm(ch) * fontSizePt;
      if (cur && curW + w > usable) {
        lines.push(cur);
        maxLineW = Math.max(maxLineW, curW);
        paraLines++;
        if (NO_START_PUNCT.has(ch)) {
          warnings.push({issue: 'orphan_punctuation', line: lines.length + 1, char: ch});
        }
        cur = ch === ' ' ? '' : ch;
        curW = ch === ' ' ? 0 : w;
      } else {
        cur += ch;
        curW += w;
      }
    }
    if (cur) {
      lines.push(cur);
      maxLineW = Math.max(maxLineW, curW);
      if (paraLines > 0 && cur.trim().length <= 2 &&
          [...cur.trim()].every(c => CJK_RE.test(c) || NO_START_PUNCT.has(c))) {
        warnings.push({issue: 'orphan_tail', line: lines.length, text: cur.trim()});
      }
    }
  }
  const estHeight = Math.round((lines.length * fontSizePt * lineHeight + paddingY * 2) * 10) / 10;
  return {
    lines,
    lineCount: lines.length,
    estimatedWidthPt: Math.round((maxLineW + paddingX * 2) * 10) / 10,
    estimatedHeightPt: estHeight,
    warnings,
  };
}

/** Check bounding boxes for out-of-bounds, parent overflow, and unintended sibling overlaps. */
export function checkScene({canvas, items, minMargin = 0}) {
  const width = canvas?.width, height = canvas?.height;
  if (![width, height, minMargin].every(Number.isFinite) || width <= 0 || height <= 0 || minMargin < 0) {
    throw Error('Invalid canvas or minMargin');
  }
  if (!Array.isArray(items) || !items.length) throw Error('Provide non-empty items');
  const byName = new Map();
  const issues = [];
  for (const it of items) {
    if (!it?.name || !validFrame(it.position)) throw Error('Invalid item in checkScene');
    byName.set(it.name, it);
    const p = it.position;
    if (p.left < minMargin || p.top < minMargin ||
        p.left + p.width > width - minMargin || p.top + p.height > height - minMargin) {
      issues.push({issue: 'out_of_bounds', item: it.name});
    }
  }
  const ancestors = name => {
    const out = new Set();
    let cur = byName.get(name)?.parent;
    while (cur && !out.has(cur)) {
      out.add(cur);
      cur = byName.get(cur)?.parent;
    }
    return out;
  };
  for (const it of items) {
    if (it.parent) {
      const par = byName.get(it.parent);
      if (!par) {
        issues.push({issue: 'unknown_parent', item: it.name, parent: it.parent});
      } else {
        const c = it.position, p = par.position;
        if (c.left < p.left || c.top < p.top ||
            c.left + c.width > p.left + p.width || c.top + c.height > p.top + p.height) {
          issues.push({issue: 'parent_overflow', item: it.name, parent: it.parent});
        }
      }
    }
  }
  for (let i = 0; i < items.length; i++) {
    for (let j = i + 1; j < items.length; j++) {
      const a = items[i], b = items[j];
      if (a.allowOverlap || b.allowOverlap) continue;
      if (ancestors(a.name).has(b.name) || ancestors(b.name).has(a.name)) continue;
      const pa = a.position, pb = b.position;
      const ix = Math.min(pa.left + pa.width, pb.left + pb.width) - Math.max(pa.left, pb.left);
      const iy = Math.min(pa.top + pa.height, pb.top + pb.height) - Math.max(pa.top, pb.top);
      if (ix > 0.5 && iy > 0.5) {
        issues.push({issue: 'overlap', items: [a.name, b.name], area: Math.round(ix * iy)});
      }
    }
  }
  return {ok: issues.length === 0, issues};
}
