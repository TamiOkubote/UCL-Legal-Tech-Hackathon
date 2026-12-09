"""Regression checks against the supplied fictional dataset."""
import unittest
from pathlib import Path
from audit import analyse


class SuppliedDataset(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = analyse(Path(__file__).resolve().parents[1] / 'data')

    def test_record_counts_and_no_join_inflation(self):
        summary = self.data['summary']
        self.assertEqual(summary['customers'], 300)
        payments = [p for c in self.data['customers'] for p in c['payments']]
        self.assertEqual(len(payments), 919)
        self.assertEqual(len({p['transaction_id'] for p in payments}), 919)

    def test_exact_discrepancies(self):
        flagged = {p['transaction_id'] for c in self.data['customers']
                   for p in c['payments'] if p['flags']}
        self.assertEqual(flagged, {'TX0512', 'TX0404', 'TX0899', 'TX0676', 'TX0677'})
        self.assertEqual(self.data['summary']['flagged_amount'], 49.95)

    def test_schedule_reconciliation(self):
        self.assertEqual(sum(c['scheduled_renewals'] for c in self.data['customers']), 614)
        self.assertEqual(self.data['gaps'], [])

    def test_pending_request_is_separate_from_effective_cancellation(self):
        customer = next(c for c in self.data['customers'] if c['customer_id'] == 'CUS0010')
        payments = {p['transaction_id']: p for p in customer['payments']}
        self.assertEqual(payments['TX0330']['flags'], [])
        self.assertEqual(payments['TX0512']['flags'], ['Renewal on or after effective cancellation'])
        self.assertEqual(customer['renewals_after_unsuccessful_attempt'], ['TX0330'])

    def test_exposure_denominators(self):
        self.assertEqual([(c['checkout'], c['exposed_customers'], c['price_clarity_complainants'])
                          for c in self.data['summary']['cohorts']], [('A', 111, 12), ('B', 114, 21)])


if __name__ == '__main__':
    unittest.main()
