"""No remote writes: validate separate skill collection using a mock database."""
import importlib
import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
server = importlib.import_module('web.app')

class SkillCollectionTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {'ADMIN_CODE': 'test-admin-only'})
        env.start()
        self.addCleanup(env.stop)
        self.client = server.app.test_client()
        self.db = MagicMock()
        self.query = self.db.table.return_value
        for method in ('select', 'eq', 'limit', 'order', 'insert'):
            getattr(self.query, method).return_value = self.query
        self.query.execute.return_value = SimpleNamespace(count=0, data=[{'id':'test-only'}])
        self.patch = patch.object(server, 'supabase', self.db)
        self.patch.start()
        self.addCleanup(self.patch.stop)
        with self.client.session_transaction() as session:
            session['admin'] = True

    def sample(self, label='올리기'):
        return dict(label=label, participantId='p001', sessionId='skill_test',
                    sequence=[[0.0]*11 for _ in range(40)])

    def test_existing_no_admin_configuration_stays_accessible(self):
        with patch.dict(os.environ, {'ADMIN_CODE': ''}):
            with self.client.session_transaction() as session: session.clear()
            self.assertEqual(self.client.get('/collect/skills').status_code, 200)

    def test_exact_five_labels_and_old_labels_preserved(self):
        self.assertEqual(self.client.get('/api/skills/labels').json['labels'],
                         ['올리기','내리기','찌르기','베기','none'])
        self.assertIn('안녕하세요', self.client.get('/api/labels').json['labels'])

    def test_each_skill_goes_only_to_new_table(self):
        for label in server.SKILL_LABELS:
            self.db.reset_mock()
            response = self.client.post('/api/skills/samples', json=self.sample(label))
            self.assertEqual(response.status_code, 201)
            self.db.table.assert_called_once_with('skill_samples')
            row = self.query.insert.call_args.args[0]
            self.assertEqual(row['label'], label)
            self.assertEqual(row['status'], 'pending')
            self.assertEqual(row['sample_rate_hz'], 20)
            self.assertEqual(row['sequence_length'], 40)

    def test_queued_old_spelling_is_saved_as_begi(self):
        response = self.client.post('/api/skills/samples', json=self.sample('배기'))
        self.assertEqual(response.status_code, 201)
        self.assertEqual(self.query.insert.call_args.args[0]['label'], '베기')

    def test_cross_dataset_labels_rejected(self):
        for route,label in [('/api/skills/samples','안녕하세요'),('/api/skills/samples','unknown'),
                            ('/api/samples','베기'),('/api/samples','올리기')]:
            self.assertEqual(self.client.post(route,json=self.sample(label)).status_code,400)
        self.db.table.assert_not_called()
        self.assertEqual(self.client.post('/api/samples',json=self.sample('안녕하세요')).status_code,201)
        self.db.table.assert_called_once_with('glove_samples')

    def test_invalid_sensor_values_and_participants_rejected(self):
        for value in [float('nan'),float('inf'),True,'1']:
            sample=self.sample();sample['sequence'][0][0]=value
            self.assertEqual(self.client.post('/api/skills/samples',json=sample).status_code,400)
        sample=self.sample();sample['sequence'].pop()
        self.assertEqual(self.client.post('/api/skills/samples',json=sample).status_code,400)
        sample=self.sample();sample['participantId']=None
        self.assertEqual(self.client.post('/api/skills/samples',json=sample).status_code,400)
        self.assertEqual(self.client.post('/api/skills/samples',json=[1]).status_code,400)
        self.db.table.assert_not_called()

    def test_auth_required(self):
        with self.client.session_transaction() as session: session.clear()
        self.assertEqual(self.client.post('/api/skills/samples',json=self.sample()).status_code,401)
        self.assertEqual(self.client.get('/collect/skills').status_code,302)
        self.assertEqual(self.client.get('/api/skills/training-data').status_code,401)

    def test_counts_and_training_use_new_table(self):
        response=self.client.get('/api/skills/sample-counts')
        self.assertEqual(response.json['counts'],dict.fromkeys(server.SKILL_LABELS,0))
        self.assertTrue(all(c.args==('skill_samples',) for c in self.db.table.call_args_list))
        self.db.reset_mock()
        with patch.object(server,'jetson_is_authorized',return_value=True):
            self.assertEqual(self.client.get('/api/skills/training-data').status_code,200)
        self.db.table.assert_called_once_with('skill_samples')
        self.query.eq.assert_called_with('status','approved')

    def test_collection_pages_select_separate_mode(self):
        html=self.client.get('/collect/skills').get_data(as_text=True)
        self.assertIn('window.COLLECTION_KIND = "skills"',html)
        self.assertIn('기존 수어 수집',html)
        with self.client.get('/collect') as response:
            self.assertNotIn('window.COLLECTION_KIND', response.get_data(as_text=True))

if __name__=='__main__': unittest.main()
