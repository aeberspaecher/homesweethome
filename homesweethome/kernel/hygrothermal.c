/* Time loop of homesweethome.hygrothermal.simulate, compiled to WebAssembly.
 *
 * The same scheme as the loop in Python, line by line; that one is the reference and explains the physics
 * (test/test_kernel.py holds both against each other). Change both together, then run scripts/build_kernel.sh.
 * No library is needed: the exponential function is below. Units as in the Python code.
 */
#define EXPORT(name) __attribute__((export_name(name)))
#define MAXN 256                      /* largest number of cells */
#define OVERSATURATION 1e-5
#define SUBSTEPS 16

typedef double real;
extern unsigned char __heap_base;

EXPORT("heap") int heap(void) { return (int)&__heap_base; }
EXPORT("max_cells") int max_cells(void) { return MAXN; }

static real exp_(real x) {
    if (x < -700) return 0;
    int k = (int)(x*1.4426950408889634 + (x < 0 ? -0.5 : 0.5));
    real r = (x - k*0.693147180369123816490) - k*1.90821492927058770002e-10, t = 1, s = 1;
    for (int i = 1; i < 14; i++) { t *= r/i; s += t; }
    union { long long i; real d; } u;
    u.i = (long long)(1023 + k) << 52;
    return s*u.d;
}

static real fmin_(real a, real b) { return a < b ? a : b; }
static real fmax_(real a, real b) { return a > b ? a : b; }
static real fabs_(real a) { return a < 0 ? -a : a; }

static real p_sat(real t) {            /* moisture.saturation_pressure */
    return t >= 0 ? 610.5*exp_(17.269*t/(237.3 + t)) : 610.5*exp_(21.875*t/(265.5 + t));
}

/* Tridiagonal system, solution in r. The matrices are diagonally dominant by columns, so no pivoting. */
static void tridiag(int n, const real *l, real *d, const real *u, real *r) {
    for (int i = 1; i < n; i++) {
        real m = l[i - 1]/d[i - 1];
        d[i] -= m*u[i - 1];
        r[i] -= m*r[i - 1];
    }
    r[n - 1] /= d[n - 1];
    for (int i = n - 2; i >= 0; i--) r[i] = (r[i] - u[i]*r[i + 1])/d[i];
}

/* All numbers of a run, in the order in which kernel.py writes them. */
typedef struct {
    real dt, rsi, rse, rv_i, rv_e, K_wet, tolerance, rain_absorption;
    real delta_air, h_v, c_water, r_vapour, t_zero, phi0, phi1, phi2;
} Params;

/* Arrays with one value per cell. */
typedef struct {
    const real *h, *lam_dry, *lam_rise, *rc, *mu0, *mu1, *mu2, *wf, *bb, *aa, *suck, *spread, *material, *leak,
               *first, *count;          /* table of the cell: its first knot and number of knots, 0 without */
} Cells;

static int n, iterations, capillary;
static Params P;
static Cells c;
static const real *knot_w, *knot_phi, *knot_slope, *knot_k;
static real Dv[MAXN], delta[MAXN], ps[MAXN], p_i, p_e, g_leak;

typedef struct { real phi[MAXN], slope[MAXN]; } State;

static int knot(int i, real w) {        /* last knot of the table of cell i that is not above w */
    int lo = (int)c.first[i], hi = lo + (int)c.count[i];
    while (hi - lo > 1) { int m = (lo + hi)/2; if (knot_w[m] <= w) lo = m; else hi = m; }
    return lo;
}

static void state_of(const real *w, State *s) {
    for (int i = 0; i < n; i++) {
        if (c.count[i] > 0) {
            int k = knot(i, w[i]);
            s->slope[i] = knot_slope[k];
            s->phi[i] = knot_phi[k] + knot_slope[k]*(w[i] - knot_w[k]);
        } else {
            real wc = fmin_(w[i], c.wf[i]), q = 1/(c.aa[i] + wc);
            s->phi[i] = c.bb[i]*wc*q + OVERSATURATION*(w[i] - wc);
            s->slope[i] = w[i] < c.wf[i] ? c.bb[i]*c.aa[i]*q*q : OVERSATURATION;
        }
    }
}

static real k_liquid(int i, real w, real slope, int suction) {
    if (c.count[i] > 0) {
        int k = knot(i, w), last = (int)c.first[i] + (int)c.count[i] - 1;
        if (k == last) return knot_k[last];
        return knot_k[k] + (knot_k[k + 1] - knot_k[k])*(w - knot_w[k])/(knot_w[k + 1] - knot_w[k]);
    }
    real f = suction ? c.suck[i] : c.spread[i];
    return f > 0 ? f*exp_(6.907755278982137*fmin_(w, c.wf[i])/c.wf[i])/slope : 0;
}

typedef struct { real uptake, Dv_i, Dv_e; } Surface;

/* moisture_step of the Python code: w after dt from w0, state of w in s */
static Surface moisture_step(const real *w0, real *w, State *s, real dt, int wet, real rain, int suction) {
    real it_[MAXN], K[MAXN], l[MAXN], u[MAXN], d[MAXN], r[MAXN], gain[MAXN];
    real Ke = wet ? P.K_wet : 0, raw = 0, kept = 0;
    int e = n - 1, done = 0, cut = 0;
    Surface o = {0, 0, 0};
    for (int i = 0; i < n; i++) it_[i] = w0[i];
    for (int it = 0; it < iterations && !done; it++) {
        state_of(it_, s);
        const real *phi = s->phi, *f = s->slope;
        for (int i = 0; i < n; i++) {
            K[i] = capillary ? k_liquid(i, it_[i], f[i], suction) : 0;
            gain[i] = 0;
            r[i] = g_leak*c.leak[i];
        }
        for (int i = 0; i < e; i++) {
            real k = 0;
            if (c.material[i] == c.material[i + 1]) k = (K[i] + K[i + 1])/(c.h[i] + c.h[i + 1]);
            else if (K[i] > 0 && K[i + 1] > 0) k = K[i]*K[i + 1]/(c.h[i]/2*K[i + 1] + c.h[i + 1]/2*K[i]);
            real cL = Dv[i]*ps[i] + k, cR = Dv[i]*ps[i + 1] + k, flow = cR*phi[i + 1] - cL*phi[i];
            l[i] = -cL*f[i];
            u[i] = -cR*f[i + 1];
            gain[i] -= l[i];
            gain[i + 1] -= u[i];
            r[i] += flow;
            r[i + 1] -= flow;
        }
        o.Dv_i = 1/(P.rv_i + 1/(2*(delta[0] + K[0]/ps[0])/c.h[0]));
        o.Dv_e = 1/(P.rv_e + 1/(2*(delta[e] + K[e]/ps[e])/c.h[e]));
        r[0] += o.Dv_i*(p_i - ps[0]*phi[0]);
        gain[0] += o.Dv_i*ps[0]*f[0];
        r[e] += o.Dv_e*(p_e - ps[e]*phi[e]) + Ke*(1 - phi[e]) + rain;
        gain[e] += (o.Dv_e*ps[e] + Ke)*f[e];
        for (int i = 0; i < n; i++) {
            r[i] += c.h[i]/dt*w0[i] + gain[i]*it_[i];
            d[i] = c.h[i]/dt + gain[i];
            if (i < e) r[i] += u[i]*it_[i + 1];
            if (i > 0) r[i] += l[i - 1]*it_[i - 1];
        }
        tridiag(n, l, d, u, r);
        real move = 0, top = 1;
        raw = kept = 0;
        for (int i = 0; i < n; i++) {
            w[i] = fmax_(r[i], 0);
            raw += r[i]*c.h[i];
            kept += w[i]*c.h[i];
            move = fmax_(move, fabs_(w[i] - it_[i]));
            top = fmax_(top, w[i]);
        }
        cut = kept - raw > 1e-9;
        done = !cut && move < P.tolerance*top;
        o.uptake = Ke*(1 - phi[e] - f[e]*(w[e] - it_[e])) + rain;
        for (int i = 0; i < n; i++) it_[i] = it < 2 ? w[i] : 0.5*(it_[i] + w[i]);
    }
    if (!done && dt > P.dt/SUBSTEPS) {
        real half[MAXN];
        Surface a = moisture_step(w0, half, s, dt/2, wet, rain, suction);
        o = moisture_step(half, w, s, dt/2, wet, rain, suction);
        o.uptake = 0.5*(a.uptake + o.uptake);
        return o;
    }
    if (cut) for (int i = 0; i < n; i++) w[i] *= raw/kept;
    state_of(w, s);
    return o;
}

/* liquid: 0 auto, 1 suction, 2 redistribution, 3 none. climate: theta_i, phi_i, theta_e, phi_e, rain, leak,
 * contact, `steps` values each. theta and w hold the start and are overwritten with the end.
 * out: theta, w and phi of every stored state, n values each. Returns 0, or 1 if a number is not finite. */
EXPORT("run") int run(int n_, int steps, int store_every, int iterations_, int liquid, int capillary_,
                      const real *params, const real *cells, const real *knots, int n_knots, int leak_cell,
                      const real *climate, real *theta, real *w, real *out) {
    n = n_;
    iterations = iterations_;
    capillary = capillary_;
    P = *(const Params *)params;
    const real **field = (const real **)&c;
    for (int k = 0; k < (int)(sizeof(Cells)/sizeof(real *)); k++) field[k] = cells + k*n;
    knot_w = knots; knot_phi = knots + n_knots; knot_slope = knots + 2*n_knots; knot_k = knots + 3*n_knots;
    static real source[MAXN], k_[MAXN], l[MAXN], d[MAXN], w_new[MAXN], w_wet[MAXN];
    static State now, wet_state;
    int e = n - 1;
    for (int i = 0; i < n; i++) source[i] = 0;
    state_of(w, &now);
    for (int s = 0; s < steps; s++) {
        real ti = climate[s], te = climate[2*steps + s], rain = climate[4*steps + s], leak = climate[5*steps + s];
        int contact = climate[6*steps + s] > 0;
        /* vapour permeability at the humidity at the start of the step */
        for (int i = 0; i < n; i++) {
            real f = fmin_(fmax_(now.phi[i], P.phi0), P.phi2);
            real mu = f > P.phi1 ? c.mu1[i] + (c.mu2[i] - c.mu1[i])*(f - P.phi1)/(P.phi2 - P.phi1)
                                 : c.mu0[i] + (c.mu1[i] - c.mu0[i])*(f - P.phi0)/(P.phi1 - P.phi0);
            delta[i] = P.delta_air/mu;
        }
        for (int i = 0; i < e; i++) Dv[i] = 1/(c.h[i]/2/delta[i] + c.h[i + 1]/2/delta[i + 1]);
        /* heat */
        for (int i = 0; i < n; i++) {
            k_[i] = c.lam_dry[i]*(1 + c.lam_rise[i]*fmin_(w[i], c.wf[i]));
            d[i] = (c.rc[i] + P.c_water*w[i])*c.h[i]/P.dt;
            theta[i] = d[i]*theta[i] + P.h_v*source[i];
        }
        for (int i = 0; i < e; i++) {
            real G = 1/(c.h[i]/(2*k_[i]) + c.h[i + 1]/(2*k_[i + 1]));
            l[i] = -G;
            d[i] += G;
            d[i + 1] += G;
        }
        real G_i = 1/(P.rsi + c.h[0]/(2*k_[0])), G_e = 1/(P.rse + c.h[e]/(2*k_[e]));
        d[0] += G_i;
        d[e] += G_e;
        theta[0] += G_i*ti;
        theta[e] += G_e*te;
        tridiag(n, l, d, l, theta);
        for (int i = 0; i < n; i++) ps[i] = p_sat(theta[i]);
        p_i = climate[steps + s]*p_sat(ti);
        p_e = climate[3*steps + s]*p_sat(te);
        /* vapour that leaking room air leaves at the cold face */
        g_leak = 0;
        if (leak > 0) {
            real there = 0;
            for (int i = 0; i < n; i++) there += w[i]*c.leak[i];
            if (there < c.wf[leak_cell])
                g_leak = leak/3600*fmax_(0, p_i/(P.r_vapour*(ti + P.t_zero))
                                            - ps[leak_cell]/(P.r_vapour*(theta[leak_cell] + P.t_zero)));
        }
        int suction = liquid == 1 || (liquid == 0 && (rain > 0 || contact));
        Surface o;
        if (rain > 0 && !contact && P.K_wet > 0) {
            real offered = P.rain_absorption*rain/3600;
            o = moisture_step(w, w_new, &now, P.dt, 0, offered, suction);
            if (offered > P.K_wet*(1 - now.phi[e])) {
                Surface q = moisture_step(w, w_wet, &wet_state, P.dt, 1, 0, suction);
                if (q.uptake < o.uptake) {
                    o = q;
                    now = wet_state;
                    for (int i = 0; i < n; i++) w_new[i] = w_wet[i];
                }
            }
        } else o = moisture_step(w, w_new, &now, P.dt, contact, 0, suction);
        /* vapour that condenses or is sorbed releases its latent heat in the next step */
        for (int i = 0; i < n; i++) { w[i] = w_new[i]; source[i] = g_leak*c.leak[i]; }
        for (int i = 0; i < e; i++) {
            real q = Dv[i]*(ps[i + 1]*now.phi[i + 1] - ps[i]*now.phi[i]);
            source[i] += q;
            source[i + 1] -= q;
        }
        source[0] += o.Dv_i*(p_i - ps[0]*now.phi[0]);
        source[e] += o.Dv_e*(p_e - ps[e]*now.phi[e]);
        if ((s + 1)%store_every == 0) {
            for (int i = 0; i < n; i++) { out[i] = theta[i]; out[n + i] = w[i]; out[2*n + i] = now.phi[i]; }
            out += 3*n;
        }
    }
    for (int i = 0; i < n; i++) if (!(fabs_(theta[i]) < 1e300 && fabs_(w[i]) < 1e300)) return 1;
    return 0;
}

/* the compiler may turn loops into calls of these */
void *memcpy(void *to, const void *from, unsigned long m) {
    char *a = to; const char *b = from;
    while (m--) *a++ = *b++;
    return to;
}
void *memset(void *to, int v, unsigned long m) {
    char *a = to;
    while (m--) *a++ = (char)v;
    return to;
}
