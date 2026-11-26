"""Regresi API, evaluasi, dan pemisahan grup."""
import unittest
from unittest.mock import patch
from bahasa_detector.teks import normalisasi
from bahasa_detector.evaluasi import ukur_transkripsi
from bahasa_detector.dataset import muat_data
from bahasa_detector.latih import _bagi_grup
from app import app

class TestValidasiApi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app.config['TESTING'] = True
        cls.client = app.test_client()

    def test_body_bukan_object(self):
        for endpoint in ['/api/deteksi','/api/terjemahkan','/api/batch','/api/segmen','/api/evaluasi-suara']:
            for value in [None,[],[1],1,'teks',False]:
                with self.subTest(endpoint=endpoint,value=value):
                    response=self.client.post(endpoint,json=value)
                    self.assertEqual(response.status_code,400)
                    self.assertIn('error',response.get_json())

    def test_tipe_teks_tidak_valid(self):
        for endpoint in ['/api/deteksi','/api/terjemahkan','/api/segmen']:
            for value in [12,{},[],True,None,'',' '*5,'a'*5001]:
                with self.subTest(endpoint=endpoint,value=type(value)):
                    self.assertEqual(self.client.post(endpoint,json={'teks':value}).status_code,400)

    def test_input_tanpa_huruf(self):
        for text in ['12345',"'''",'😀!?']:
            self.assertEqual(self.client.post('/api/deteksi',json={'teks':text}).status_code,400)

    def test_terjemahan_tipe_opsi(self):
        for body in [{'bahasa':12},{'online':[]},{'online':'maybe'},{'online':42}]:
            self.assertEqual(self.client.post('/api/terjemahkan',json={'teks':'Aku mangan.',**body}).status_code,400)

    def test_batch_mixed_valid_invalid(self):
        response=self.client.post('/api/batch',json={'daftar':['Aku arep mangan.','1234','Abdi badé angkat ka pasar.']})
        self.assertEqual(response.status_code,200)
        rows=response.get_json()['hasil']
        self.assertEqual(rows[0]['bahasa'],'Jawa')
        self.assertIn('error',rows[1])
        self.assertEqual(rows[2]['bahasa'],'Sunda')

    def test_batch_batas(self):
        for value in [[],['abc']*101,'abc',[4],['a'*5001]]:
            self.assertEqual(self.client.post('/api/batch',json={'daftar':value}).status_code,400)

    def test_segmen_dan_batas(self):
        r=self.client.post('/api/segmen',json={'teks':'Aku arep mangan. Abdi badé angkat ka pasar.'})
        self.assertEqual([v['bahasa'] for v in r.get_json()['hasil']],['Jawa','Sunda'])
        self.assertEqual(self.client.post('/api/segmen',json={'teks':'Aku. '*51}).status_code,400)

    def test_korpus_filter_dan_paginasi(self):
        r=self.client.get('/api/korpus?bahasa=Jawa').get_json()
        self.assertEqual(r['total'],45)
        self.assertEqual(len(r['data']),12)
        second=self.client.get('/api/korpus?bahasa=Jawa&halaman=2').get_json()
        self.assertTrue(set(x['id'] for x in r['data']).isdisjoint(x['id'] for x in second['data']))
        self.assertEqual(self.client.get('/api/korpus?halaman=abc').status_code,400)
        self.assertEqual(self.client.get('/api/korpus?cari=xyz-nonexistent').get_json()['total'],0)

    def test_distribusi_oov(self):
        r=self.client.post('/api/deteksi',json={'teks':'xqzyw qxzew xvwqq'}).get_json()
        self.assertEqual(r['analisis']['rasio_oov'],1)
        self.assertTrue(r['peringatan'])
        self.assertEqual(r['kata_kunci'], [])
        self.assertEqual(len(r['analisis']['distribusi']),9)
        self.assertAlmostEqual(sum(v['keyakinan'] for v in r['analisis']['distribusi']),1,places=5)

    def test_model_tidak_ada(self):
        with patch('app.dapatkan_detektor',side_effect=FileNotFoundError('Model belum dilatih')):
            for endpoint,body in [('/api/deteksi',{'teks':'Aku mangan'}),('/api/batch',{'daftar':['Aku mangan']}),('/api/segmen',{'teks':'Aku mangan'})]:
                self.assertEqual(self.client.post(endpoint,json=body).status_code,503)

    def test_download_allowlist(self):
        with self.client.get('/api/unduh/korpus') as response:
            self.assertEqual(response.status_code,200)
        self.assertEqual(self.client.get('/api/unduh/tidak-ada').status_code,404)

    def test_payload_besar(self):
        r=self.client.post('/api/deteksi',data='x'*(1024*1024+1),content_type='application/json')
        self.assertEqual(r.status_code,413)

    def test_dashboard_metrik_konsisten(self):
        r=self.client.get('/api/dashboard').get_json()
        self.assertTrue(r['info']['siap'])
        self.assertEqual(r['metrik']['n_data'],r['info']['n_data'])
        self.assertEqual(r['metrik']['cross_validation']['lipatan'],5)

class TestMetodologi(unittest.TestCase):
    def test_penjelasan_model_dua_kelas(self):
        from bahasa_detector.model import DetektorBahasa, buat_pipeline
        pipeline = buat_pipeline().fit(['aku mangan','aku tuku','abdi angkat','abdi tuang'], ['Jawa','Jawa','Sunda','Sunda'])
        detektor = DetektorBahasa(pipeline)
        for text, label in [('aku mangan','Jawa'), ('abdi angkat','Sunda')]:
            result = detektor.prediksi(text)
            self.assertEqual(result['bahasa'], label)
            self.assertTrue(result['kata_kunci'])

    def test_unicode_dan_apostrof(self):
        self.assertEqual(normalisasi('Sengko’ É e\u0301 你好'),"sengko' é é 你好")
        self.assertEqual(normalisasi("' ' 123"),'')

    def test_split_tanpa_kebocoran(self):
        X,y,g=muat_data()
        tr,te=_bagi_grup(X,y,g,.2,42)
        self.assertTrue(set(g[i] for i in tr).isdisjoint(g[i] for i in te))
        self.assertEqual(set(y[i] for i in tr),set(y[i] for i in te))

    def test_wer_cer_benar(self):
        self.assertEqual(ukur_transkripsi('Saya makan.','saya makan')['wer'],0)
        self.assertAlmostEqual(ukur_transkripsi('saya makan nasi','saya makan')['wer'],1/3)
        self.assertEqual(ukur_transkripsi('a','a b c')['wer'],2)
        self.assertEqual(ukur_transkripsi('aku','')['cer'],1)
        self.assertEqual(ukur_transkripsi('aku','aki')['cer'],1/3)
        with self.assertRaises(ValueError):
            ukur_transkripsi('123','teks')

if __name__=='__main__':
    unittest.main()
