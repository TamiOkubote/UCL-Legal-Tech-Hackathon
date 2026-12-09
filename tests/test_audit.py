import unittest
from pathlib import Path
import pandas as pd
from audit import payment_flags, analyse

class BillingRules(unittest.TestCase):
    def setUp(self):
        self.s=dict(signup_date=pd.Timestamp('2026-07-31'),introductory_period_days=30,billing_period_days=30,introductory_price=2.99,renewal_price=9.99)
    def tx(self,date,amount=9.99,kind='Renewal'):
        return dict(transaction_date=pd.Timestamp(date),amount=amount,charge_type=kind)
    def test_30_days_not_calendar_month(self):
        self.assertEqual(payment_flags(self.s,self.tx('2026-08-30')),[])
        self.assertIn('Renewal off schedule',payment_flags(self.s,self.tx('2026-08-31')))
    def test_cancellation_boundary_inclusive(self):
        self.assertIn('Renewal on or after effective cancellation',payment_flags(self.s,self.tx('2026-08-30'),pd.Timestamp('2026-08-30')))
        self.assertEqual(payment_flags(self.s,self.tx('2026-08-30'),pd.Timestamp('2026-08-31')),[])
    def test_failed_attempt_does_not_supply_effective_date(self):
        self.assertEqual(payment_flags(self.s,self.tx('2026-09-29'),None),[])
    def test_initial_not_renewal(self):
        self.assertEqual(payment_flags(self.s,self.tx('2026-07-31',2.99,'Initial')),[])
    def test_wrong_amount_and_early_renewal(self):
        self.assertEqual(len(payment_flags(self.s,self.tx('2026-08-29',10))),2)
    def test_pennies(self):
        self.assertEqual(payment_flags(self.s,self.tx('2026-08-30',9.990000000000002)),[])

if __name__=='__main__': unittest.main()
