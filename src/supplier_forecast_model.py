"""Frozen supplier EPS models; no 2026 outcomes are read by this module."""
import math
from statistics import median, fmean
from collections import defaultdict
from analysis import solve

OWN=('bias','seasonality','revenue_growth_yoy','gross_margin','gross_margin_change_yoy')
REV=OWN+('analyst_revision',)
WMT=REV+('wmt_eps_surprise','wmt_us_comp_growth','wmt_inventory_growth_yoy','wmt_gross_margin_change_yoy','wmt_guidance_revision')
MODELS={'own_fundamentals':OWN,'analyst_revision':REV,'walmart_information':WMT}


def prior_features(row, history):
    prior=[r for r in history if r['ticker']==row['ticker'] and r['outcome_date']<row['decision_date'] and r['period_end']!=row['period_end']]
    # Same vendor fiscal quarter month across prior years, not calendar-quarter grouping.
    season=[r['target'] for r in prior if r['period_end'][5:7]==row['period_end'][5:7]]
    return {'bias':fmean(r['target'] for r in prior) if prior else 0.0,
            'seasonality':fmean(season) if season else 0.0}


def features(row, history):
    return {**{name:row.get(name) for name in WMT},**prior_features(row,history)}


def fit_ridge(train, test, fields, penalty=1.0):
    x=[features(r,train) for r in train]
    n=len(train); med={}; scale={}; mean={}
    for field in fields:
        values=[float(r[field]) for r in x if r.get(field) is not None]
        med[field]=median(values) if values else 0.0
        filled=[float(r[field]) if r.get(field) is not None else med[field] for r in x]
        mean[field]=fmean(filled); scale[field]=math.sqrt(fmean((z-mean[field])**2 for z in filled)) or 1.0
    def design(row, history):
        values=features(row,history); data=[1.0]
        for field in fields:
            missing=values.get(field) is None
            value=med[field] if missing else float(values[field])
            data += [(value-mean[field])/scale[field],float(missing)]
        return data
    design_train=[design(r,train) for r in train];size=len(design_train[0])
    gram=[[sum(z[i]*z[j] for z in design_train)+(penalty if i==j and i else 0.0) for j in range(size)] for i in range(size)]
    rhs=[sum(z[i]*r['target'] for z,r in zip(design_train,train)) for i in range(size)]
    coeff=solve(gram,rhs)
    return [sum(c*z for c,z in zip(coeff,design(r,train))) for r in test]


def predict(train, test, min_history=8):
    if len(train)<min_history: return []
    result=[]
    predictions={name:fit_ridge(train,test,fields) for name,fields in MODELS.items()}
    for i,row in enumerate(test):
        result.append({**row,'zero':0.0,'supplier_bias':prior_features(row,train)['bias'],
          **{name:values[i] for name,values in predictions.items()}})
    return result


def metrics(rows, models=('zero','supplier_bias',*MODELS)):
    result={}
    for name in models:
        errors=[r[name]-r['target'] for r in rows]
        grouped=defaultdict(list)
        for row,error in zip(rows,errors):grouped[row['decision_date']].append(abs(error))
        if errors:
            result[name]={'n_pairs':len(errors),'n_events':len(grouped),
              'mae':fmean(abs(e) for e in errors),'rmse':math.sqrt(fmean(e*e for e in errors)),
              'event_weighted_mae':fmean(fmean(x) for x in grouped.values()),
              'directional_accuracy':fmean(((r[name]>0)-(r[name]<0))==((r['target']>0)-(r['target']<0)) for r in rows)}
    return result
