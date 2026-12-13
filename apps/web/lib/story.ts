export const clamp = (n: number, lo = 0, hi = 1) => Math.min(hi, Math.max(lo, n));

export function track(t: number, points: readonly (readonly [number, number])[]) {
  const i = points.findIndex(([x]) => x > t);
  if (i === 0) return points[0][1];
  if (i < 0) return points[points.length - 1][1];
  const [a, va] = points[i - 1], [b, vb] = points[i];
  const dx = b - a, slope = (vb - va) / dx, s = (t - a) / dx;
  const monotone = (l: number, r: number) => l*r <= 0 ? 0 : 2*l*r/(l+r);
  const before = points[i - 2], after = points[i + 1];
  const da = before ? monotone((va - before[1]) / (a - before[0]), slope) : 0;
  const db = after ? monotone(slope, (after[1] - vb) / (after[0] - b)) : 0;
  return (2*s*s*s - 3*s*s + 1)*va + (s*s*s - 2*s*s + s)*dx*da
    + (-2*s*s*s + 3*s*s)*vb + (s*s*s - s*s)*dx*db;
}
export const fade = (t: number, a: number, b: number) => track(t, [[a, 0], [b, 1]]);
export function storyTime(s: number) {
  const points = [[0,3.2],[2.5,5.7],[3,7],[10.5,14.5],[11.1,15.7],[18,22.6]];
  for (let i=1;i<points.length;i++) if(s<=points[i][0]) {
    const [a,va]=points[i-1],[b,vb]=points[i];
    return va+clamp((s-a)/(b-a))*(vb-va);
  }
  return 22.6;
}
