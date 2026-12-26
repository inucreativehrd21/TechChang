// 전장 자료 풀기: 물건 모음 그림에서 하나씩 잘라 둬요.
export function unpack(d,px,sh){const ims=(d.sprites||[]).map(s=>{const q=new Uint32Array(s.w*s.h);for(let y=0;y<s.h;y++)q.set(sh.subarray((s.y+y)*d.sheet[0]+s.x,(s.y+y)*d.sheet[0]+s.x+s.w),y*s.w);return{px:q,w:s.w,h:s.h,ax:s.ax,ay:s.ay}});return{...d,px,k:d.w/1200,props:(d.props||[]).map(p=>({...p,im:ims[p.s]}))}}
