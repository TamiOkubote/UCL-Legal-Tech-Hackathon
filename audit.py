"""CampusPlus evidence auditor. Python 3.10+, pandas and openpyxl.
Run: python audit.py --input-dir PATH --output-dir PATH
No network calls; source workbooks are never modified.
"""
import argparse
import hashlib
import json
from pathlib import Path
from decimal import Decimal
import pandas as pd

CUTOFF = pd.Timestamp('2026-10-31')
START = pd.Timestamp('2026-05-01')

def cents(x):
    return int((Decimal(str(x)) * 100).quantize(Decimal('1')))

def payment_flags(sub, tx, effective=None):
    """Independent factual checks, not legal liability decisions."""
    flags = []
    days = (tx['transaction_date'] - sub['signup_date']).days
    if tx['charge_type'] == 'Initial':
        if days != 0: flags.append('Initial payment off signup date')
        expected = sub['introductory_price']
    else:
        expected = sub['renewal_price']
        intro, period = int(sub['introductory_period_days']), int(sub['billing_period_days'])
        if days < intro or (days - intro) % period: flags.append('Renewal off schedule')
        if effective is not None and tx['transaction_date'] >= effective:
            flags.append('Renewal on or after effective cancellation')
    if cents(tx['amount']) != cents(expected): flags.append('Amount differs from recorded price')
    return flags

def clean(df):
    return json.loads(df.to_json(orient='records', date_format='iso'))

def analyse(folder):
    names = ['subscriptions', 'transactions', 'cancellations', 'complaints']
    frames = {n: pd.read_excel(folder / (n + '.xlsx')) for n in names}
    s,t,c,q = [frames[n] for n in names]
    ids = ['customer_id','transaction_id','cancellation_id','complaint_id']
    for n,key in zip(names,ids):
        d=frames[n]
        if d[key].isna().any() or d[key].duplicated().any(): raise ValueError(f'{n}: missing/duplicate {key}')
        if not set(d.customer_id).issubset(set(s.customer_id)): raise ValueError(f'{n}: orphan customer')
    for d,col in [(s,'signup_date'),(t,'transaction_date'),(c,'attempt_date'),(q,'complaint_date')]:
        if d[col].isna().any() or not d[col].between(START,CUTOFF).all(): raise ValueError(f'Invalid/out-of-window {col}')
    if not t.payment_status.eq('Successful').all(): raise ValueError('This extract auditor requires Successful payment events')
    if not t.charge_type.isin(['Initial','Renewal']).all(): raise ValueError('Unknown charge type')
    if not c.outcome.isin(['Successful','Failed','Pending']).all(): raise ValueError('Unknown cancellation outcome')
    if not (c.outcome.eq('Successful') == c.effective_date.notna()).all(): raise ValueError('Cancellation outcome/effective date conflict')
    if (c.loc[c.effective_date.notna(),'effective_date'] < c.loc[c.effective_date.notna(),'attempt_date']).any(): raise ValueError('Effective date before attempt')
    if (s[['introductory_period_days','billing_period_days']] <= 0).any().any(): raise ValueError('Invalid period')
    for link,events,key in [('related_transaction_id',t,'transaction_id'),('related_cancellation_id',c,'cancellation_id')]:
        lookup=events.set_index(key).customer_id.to_dict()
        for row in q[q[link].notna()].to_dict('records'):
            if lookup.get(row[link]) != row['customer_id']: raise ValueError(f'Invalid complaint link {row["complaint_id"]}')
    success=c[c.outcome.eq('Successful')]
    effective=success.groupby('customer_id').effective_date.min().to_dict()
    if not (s.subscription_status.eq('Cancelled') == s.customer_id.isin(effective)).all(): raise ValueError('Subscription status conflict')
    customers=[]; payment_rows=[]; gaps=[]
    for sub in s.to_dict('records'):
        cid=sub['customer_id']; end=effective.get(cid)
        payments=t[t.customer_id.eq(cid)].sort_values('transaction_date')
        attempts=c[c.customer_id.eq(cid)].sort_values('attempt_date')
        complaints=q[q.customer_id.eq(cid)].sort_values('complaint_date')
        checked=[]
        duplicate=payments.duplicated(['transaction_date','charge_type'],keep=False)
        for ix,tx in payments.iterrows():
            flags=payment_flags(sub,tx,end)
            if duplicate.loc[ix]: flags.append('Multiple payments of same type on same date')
            row=tx.to_dict(); row['flags']=flags
            row['source']=f'transactions.xlsx / {tx.transaction_id}'
            checked.append(row); payment_rows.append(row)
        due=sub['signup_date']+pd.Timedelta(days=int(sub['introductory_period_days']))
        exposed=due<=CUTOFF and (end is None or due<end)
        scheduled=[]
        while due<=CUTOFF and (end is None or due<end):
            scheduled.append(due)
            if not ((payments.transaction_date==due)&payments.charge_type.eq('Renewal')).any():
                gaps.append({'customer_id':cid,'date':due.strftime('%Y-%m-%d'),'finding':'Scheduled renewal not recorded; not proof of debt'})
            due+=pd.Timedelta(days=int(sub['billing_period_days']))
        anomalies=[r for r in checked if r['flags']]
        earlier=attempts[~attempts.outcome.eq('Successful')]
        friction=[]
        for row in checked:
            if row['charge_type']=='Renewal' and (end is None or row['transaction_date']<end) and (earlier.attempt_date<row['transaction_date']).any():
                friction.append(row['transaction_id'])
        category='Billing discrepancy' if anomalies else ('Cancellation review' if len(earlier) else ('Complaint context' if len(complaints) else 'No detected billing discrepancy'))
        # Access is inferred from conforming payments only, not established by access logs.
        paid=[r for r in checked if not r['flags']]
        access=max((r['transaction_date']+pd.Timedelta(days=int(sub['introductory_period_days'] if r['charge_type']=='Initial' else sub['billing_period_days'])-1) for r in paid),default=None)
        customers.append({**sub,'effective_date':end,'exposed':bool(exposed),'category':category,
            'flagged_amount':sum(cents(r['amount']) for r in anomalies)/100,
            'payments':checked,'attempts':clean(attempts),'complaints':clean(complaints),
            'renewals_after_unsuccessful_attempt':friction,'derived_paid_through':access,
            'scheduled_renewals':len(scheduled)})
    flagged=[r for r in payment_rows if r['flags']]
    cohort=[]
    for v in sorted(s.checkout_version.unique()):
        pop=[r for r in customers if r['checkout_version']==v and r['exposed']]
        pc=sum(any(x['category']=='Price clarity' for x in r['complaints']) for r in pop)
        cohort.append({'checkout':v,'exposed_customers':len(pop),'price_clarity_complainants':pc,'rate':pc/len(pop) if pop else None})
    summary={'customers':len(s),'payments':len(t),'recorded_amount':sum(cents(x) for x in t.amount)/100,
        'flagged_payments':len(flagged),'flagged_customers':len({r['customer_id'] for r in flagged}),
        'flagged_amount':sum(cents(r['amount']) for r in flagged)/100,
        'attempts':len(c),'attempting_customers':c.customer_id.nunique(),'successful_customers':len(effective),
        'unsuccessful_attempts':int((~c.outcome.eq('Successful')).sum()),
        'customers_with_unsuccessful_attempt':c.loc[~c.outcome.eq('Successful'),'customer_id'].nunique(),
        'complaints':len(q),'missing_scheduled_renewals':len(gaps),'cohorts':cohort,
        'flag_counts':{f:sum(f in r['flags'] for r in flagged) for f in sorted({f for r in flagged for f in r['flags']})}}
    manifest={n+'.xlsx':hashlib.sha256((folder/(n+'.xlsx')).read_bytes()).hexdigest() for n in names}
    return {'summary':summary,'customers':customers,'gaps':gaps,'source_sha256':manifest,'cutoff':'2026-10-31'}

def serial(x):
    if isinstance(x,pd.Timestamp): return x.strftime('%Y-%m-%d')
    if hasattr(x,'item'): return x.item()
    raise TypeError(str(type(x)))

def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--input-dir',type=Path,required=True); parser.add_argument('--output-dir',type=Path,default=Path('results'))
    a=parser.parse_args(); data=analyse(a.input_dir); a.output_dir.mkdir(parents=True,exist_ok=True)
    payload=json.dumps(data,default=serial,ensure_ascii=False,allow_nan=False)
    (a.output_dir/'evidence.json').write_text(payload,encoding='utf-8')
    template=Path(__file__).with_name('report_template.html')
    if template.exists(): (a.output_dir/'CampusPlus_Report.html').write_text(template.read_text(encoding='utf-8').replace('__EVIDENCE__',payload.replace('<','\\u003c')),encoding='utf-8')
    print(json.dumps(data['summary'],default=serial,indent=2))

if __name__=='__main__': main()
