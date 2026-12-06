"""Convert outlet nutrient loads to coastal river forcing."""
from pathlib import Path
import shutil
import numpy as np
import pandas as pd
import netCDF4 as nc

# ---------- Configuration ----------
DATA = Path(__file__).resolve().parent / 'data'
OUT = Path(__file__).resolve().parent / 'output'
REFERENCE = DATA / 'reference_forcing.nc'
TEMPLATE = DATA / 'forcing_template.nc'
YEAR = 2018
MW_N, MW_P = 14.007, 30.973761
TRACERS = ['NO3', 'NH4', 'LDeN', 'SDeN', 'RDON', 'RPON', 'PO4']
# Outlet node IDs and zero-based ocean forcing positions
OUTLETS = {382: [0, 1, 2], 384: [3], 381: [4], 558: [5],
          398: [6, 7], 537: [8], 547: [9], 542: [10, 11, 12]}

# ---------- Monthly loads ----------
def seconds(month):
    return 86400 * pd.Timestamp(YEAR, month, 1).days_in_month


def dates(ds):
    var = ds['river_time']
    return nc.num2date(var[:], var.units, calendar=getattr(var, 'calendar', 'standard'))


def load_channel():
    data = pd.read_excel(DATA / 'channel_fluxes.xlsx', sheet_name='FC_sd_mon')
    data.columns = data.columns.str.strip().str.lower()
    data = data.loc[data.yr.eq(YEAR) & data.unit.isin(OUTLETS)]
    data = data.set_index(['mon', 'unit'], verify_integrity=True)
    return { (month, outlet): dict(NO3=float(r.no3_out + r.no2_out),
              NH4=float(r.nh3_out), ORGN=float(r.orgn_out),
              PO4=float(r.solp_out + r.sedp_out))
             for (month, outlet), r in data.iterrows() }


# ---------- Nutrient speciation ----------
def harmonize(raw, ref):
    if not np.isfinite(list(raw.values())).all() or min(raw.values()) < 0:
        raise ValueError('Invalid nutrient load')
    tn = raw['NO3'] + raw['NH4'] + raw['ORGN']
    result = dict.fromkeys(TRACERS, 0.0)
    result.update(NH4=raw['NH4'], LDeN=ref['LDeN'], SDeN=ref['SDeN'], PO4=raw['PO4'])
    fixed = result['NH4'] + result['LDeN'] + result['SDeN']
    if tn >= fixed:
        weights = np.array([ref[k] for k in ['NO3', 'RDON', 'RPON']])
        weights = weights / weights.sum() if weights.sum() > 0 else [1., 0., 0.]
        for k, w in zip(['NO3', 'RDON', 'RPON'], weights):
            result[k] = (tn - fixed) * w
    else:
        for k in ['NH4', 'LDeN', 'SDeN']:
            result[k] *= tn / fixed
    if not np.isclose(sum(result[k] for k in TRACERS[:-1]), tn):
        raise ValueError('Nitrogen mass mismatch')
    return result


# ---------- Forcing construction ----------
def write_forcing(loads, filename):
    OUT.mkdir(parents=True, exist_ok=True)
    output = OUT / filename
    shutil.copyfile(TEMPLATE, output)
    with nc.Dataset(REFERENCE) as ref, nc.Dataset(output, 'r+') as ds:
        if [(d.year, d.month) for d in dates(ref)] != [(d.year, d.month) for d in dates(ds)]:
            raise ValueError('Reference and template time axes differ')
        # Common boundary conditions across all scenarios.
        for name in set(ref.variables) & set(ds.variables) - {'river_time', 'river_Oxyg', 'river_salt'}:
            a, b = ref[name], ds[name]
            values = a[:]
            if a.dimensions != b.dimensions:
                if 's_rho' not in b.dimensions or 's_rho' in a.dimensions:
                    raise ValueError(f'Incompatible dimensions: {name}')
                values = np.expand_dims(values, b.dimensions.index('s_rho'))
            b[:] = np.broadcast_to(values, b.shape)
        ds['river_Oxyg'][:] = 120.0
        ds['river_salt'][:] = 0.0
        times = {d.month: i for i, d in enumerate(dates(ds)) if d.year == YEAR}
        if set(times) != set(range(1, 13)) or set(loads) != {(m, o) for m in times for o in OUTLETS}:
            raise ValueError('Incomplete outlet-month inputs')
        for month, ti in times.items():
            for outlet, rivers in OUTLETS.items():
                flow = np.abs(np.asarray(ds['river_transport'][ti, rivers]))
                shape = np.asarray(ds['river_Vshape'][:, rivers])
                volume = flow.sum() * seconds(month)
                if volume <= 0 or not np.allclose(shape.sum(axis=0), 1):
                    raise ValueError('Invalid forcing discharge or vertical weights')
                ref_flow = np.abs(np.asarray(ref['river_transport'][ti, rivers]))
                reference = {k: float(np.sum(np.asarray(ref['river_'+k][ti, rivers])[None,:] * shape * ref_flow[None,:]) * seconds(month) * (MW_P if k == 'PO4' else MW_N) / 1e6) for k in TRACERS}
                for k, mass in harmonize(loads[month, outlet], reference).items():
                    mw = MW_P if k == 'PO4' else MW_N
                    ds['river_'+k][ti, :, rivers] = mass * 1e6 / (mw * volume)
                    actual = np.sum(ds['river_'+k][ti, :, rivers] * shape * flow[None,:]) * seconds(month) * mw / 1e6
                    if not np.isclose(actual, mass, rtol=1e-6, atol=1e-5):
                        raise ValueError(f'Forcing mass mismatch: {outlet}, {month}, {k}')
    return output


if __name__ == '__main__':
    write_forcing(load_channel(), 'baseline.nc')
