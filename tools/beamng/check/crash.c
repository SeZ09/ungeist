/* Beams and nodes the way the game counts them: 2000 steps a second. Used by crash.py. */
#include <math.h>
typedef struct { int a, b, type, group, loose; double l0, k, c, yield, tear, lo, hi, kl, cl, pre; } Beam;
/* type: 0 normal, 1 pushes only, 2 free between lo and hi */
int run(int n, double *x, double *v, const double *w, const unsigned char *hits, int m, Beam *e, unsigned char *gone,
        int steps, double g, int walls, const double *wall, int rails, const double *rail, double *work) {
  const double dt = 0.0005; int broken = 0;
  double *f = work;
  for (int s = 0; s < steps; s++) {
    for (int i = 0; i < n; i++) { f[3*i] = f[3*i+1] = 0; f[3*i+2] = -g * w[i]; }
    for (int i = 0; i < m; i++) {
      if (gone[i]) continue;
      Beam *b = e + i; double *p = x + 3*b->a, *q = x + 3*b->b, *u = v + 3*b->a, *t = v + 3*b->b;
      double dx = q[0]-p[0], dy = q[1]-p[1], dz = q[2]-p[2], l = sqrt(dx*dx+dy*dy+dz*dz);
      if (l < 1e-9) continue;
      dx /= l; dy /= l; dz /= l;
      double r = (t[0]-u[0])*dx + (t[1]-u[1])*dy + (t[2]-u[2])*dz, L = b->l0 * b->pre, pull;
      if (b->type == 1) { if (l >= L) continue; pull = b->k*(l-L) + b->c*r; }
      else if (b->type == 2) {
        double hi = b->l0*(1+b->hi), lo = b->l0*(1-b->lo);
        pull = b->k*(l-L) + b->c*r;
        if (l > hi) pull += b->kl*(l-hi) + b->cl*r; else if (l < lo) pull += b->kl*(l-lo) + b->cl*r;
      } else pull = b->k*(l-L) + b->c*r;
      double only = b->k*(l-L);
      if (b->k > 0 && fabs(only) > b->yield) b->l0 += (only > 0 ? only - b->yield : only + b->yield) / b->k / b->pre;
      if (fabs(pull) > b->tear) {
        gone[i] = 1; broken++;
        if (b->group >= 0 && !b->loose) for (int j = 0; j < m; j++) if (e[j].group == b->group && !gone[j]) { gone[j] = 1; broken++; }
        continue;
      }
      f[3*b->a] += pull*dx; f[3*b->a+1] += pull*dy; f[3*b->a+2] += pull*dz;
      f[3*b->b] -= pull*dx; f[3*b->b+1] -= pull*dy; f[3*b->b+2] -= pull*dz;
    }
    for (int i = 0; i < rails; i++) {                      /* a node that slides along the line between two others */
      const double *r = rail + 4*i; int c = r[0], a = r[1], b = r[2]; double d[3], o[3], t = 0, l = 0, drag = 0;
      for (int k = 0; k < 3; k++) { d[k] = x[3*b+k]-x[3*a+k]; l += d[k]*d[k]; }
      for (int k = 0; k < 3; k++) t += (x[3*c+k]-x[3*a+k])*d[k]/l;
      for (int k = 0; k < 3; k++) { o[k] = x[3*c+k]-x[3*a+k]-t*d[k]; drag += (v[3*c+k]-(1-t)*v[3*a+k]-t*v[3*b+k])*d[k]/l; }
      for (int k = 0; k < 3; k++) { double p = r[3]*o[k] + 1500*(v[3*c+k]-(1-t)*v[3*a+k]-t*v[3*b+k]-drag*d[k]);
        f[3*c+k] -= p; f[3*a+k] += (1-t)*p; f[3*b+k] += t*p; }
    }
    for (int i = 0; i < n; i++) {
      if (w[i] > 1e8) continue;
      for (int k = 0; k < walls; k++) if (hits[i]) {     /* nx ny nz d, and the box it reaches over: x0 x1 z0 z1 */
        const double *h = wall + 8*k; double *p = x+3*i, *u = v+3*i;
        double deep = h[3] - (p[0]*h[0]+p[1]*h[1]+p[2]*h[2]);
        if (deep > 0 && deep < 0.6 && p[0] > h[4] && p[0] < h[5] && p[2] > h[6] && p[2] < h[7]) {
          double un = u[0]*h[0]+u[1]*h[1]+u[2]*h[2], push = w[i]*(deep*2.0e5 - un*400); if (push < 0) push = 0;
          double tx = u[0]-un*h[0], ty = u[1]-un*h[1], tz = u[2]-un*h[2], sp = sqrt(tx*tx+ty*ty+tz*tz)+1e-6, fr = push*0.6;
          double stop = w[i]*sp/dt*0.5; if (fr > stop) fr = stop;
          f[3*i] += push*h[0]-fr*tx/sp; f[3*i+1] += push*h[1]-fr*ty/sp; f[3*i+2] += push*h[2]-fr*tz/sp;
        }
      }
      for (int k = 0; k < 3; k++) { v[3*i+k] += f[3*i+k]/w[i]*dt; x[3*i+k] += v[3*i+k]*dt; }
    }
  }
  return broken;
}
