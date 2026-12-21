import json
import tempfile
import unittest
import uuid
from movil.centro import ERP, CAM
from movil.mesa import Mesa, SEED
from movil.enlace_pc import Link
from movil.ideas import Ideas

class Centro(unittest.TestCase):
    def setUp(self):
        self.folder=tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.m=Mesa(self.folder.name)
        self.addCleanup(self.m.close)
    def call(self,op,p=ERP,**kw):
        return self.m.call(dict(op=op,p=p,**kw))
    def test_separacion(self):
        out={r['id']:r['destino'] for r in self.call('centro')['rows']}
        self.assertEqual(out[ERP],'independiente')
        self.assertEqual(out[CAM],'infraestructura')
        self.assertEqual(out[SEED],'herramienta')
        self.assertIn('300 GB',self.call('ficha',CAM)['project']['idea'])
        self.assertEqual(len(self.call('evidenciaERP')['refs']),20)
        self.assertRaises(ValueError,self.call,'evidenciaERP',CAM)
        self.assertEqual(self.call('state',SEED)['lines'],0)
    def test_contexto_minimo(self):
        self.call('notaCentro',CAM,id=str(uuid.uuid4()),texto='SOLO_CAMARA')
        self.call('notaCentro',ERP,id=str(uuid.uuid4()),texto='SOLO_ERP')
        packet=self.call('contexto',focus="tesorería")
        self.assertNotIn("SOLO_CAMARA",str(packet))
        self.assertNotIn("catalog",str(packet))
        self.assertEqual(packet['ultima_nota'],'SOLO_ERP')
        self.assertLessEqual(len(packet['steps']),3)
        class Fake:
            def models(me): return ["modelo-lab"]
            def result(me,b):
                self.assertEqual(json.loads(b["messages"][1]["content"]),packet)
                return {'result':'{"steps":["Revisar el flujo"]}',"confirmed_model":"modelo-lab"}
        self.assertEqual(Ideas(self.m,Fake()).propose(dict(p=ERP,acotado=True,change="tesorería"))["steps"],["Revisar el flujo"])
    def test_1000(self):
        self.call('centro')
        with self.m.db:
            for i in range(1000): self.m.create(str(uuid.uuid4()),'Ficha '+str(i),'general','Texto de detalle reservado','','',[])
        page=self.call("centro")
        self.assertEqual(len(page['rows']),12)
        self.assertTrue(page["more"])
        self.assertNotIn("reservado",str(page))
        self.assertLess(len(json.dumps(page).encode()),3500)
        self.assertEqual(self.call("centro",q="Ficha 999")['rows'][0]['title'],'Ficha 999')
    def test_aislar_enlace(self):
        a=Link(self.m,'100.64.17.1',18921)
        phone="100.64.17.2"
        for ws in [False,True]:
            pin=a.start("ensayo",ws)["code"]
            tok=a.remote(dict(op="pair",code=pin),phone,"")["token"]
            for query in [dict(op="centro",p="ensayo"),dict(op="ficha",p=ERP),dict(op="contexto",p=CAM)]:
                if not ws: self.assertRaises(ValueError,a.remote,query,phone,tok)
                else: self.assertTrue(a.remote(query,phone,tok))
            a.clear()
    def test_persistir(self):
        it=self.call("ficha",CAM)
        self.call("pasoCentro",CAM,rev=it["rev"],index=1,done=True)
        self.assertRaises(ValueError,self.call,"pasoCentro",CAM,rev=it["rev"],index=0,done=True)
        self.m.close()
        self.m=Mesa(self.folder.name)
        self.addCleanup(self.m.close)
        self.assertTrue(self.call("ficha",CAM)['project']['steps'][1]['done'])
        self.assertEqual(len(self.call("centro")["rows"]),4)
    def test_idea(self):
        for text,d in [('Crear un ERP','independiente'),('Armar inventario','herramienta'),('Espacio de cámaras','infraestructura'),('Preparar viaje','proyecto')]:
            reply=self.call('orientar',idea=text)
            self.assertEqual(reply['destino'],d)
            item=self.call('altaCentro',str(uuid.uuid4()),idea=text,**reply)
            self.assertEqual(item['project']['kind']=='inventario',d=="herramienta")

