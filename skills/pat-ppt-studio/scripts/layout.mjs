/** Native shape layout: return geometry and bindings for a host PPTX renderer. */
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
