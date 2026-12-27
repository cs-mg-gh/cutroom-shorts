"""Regression tests for 2.1. No network calls or speech-model downloads."""
import io
import json
from pathlib import Path
import subprocess
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import app as cr
import av
from cutroom.media import normalize_youtube_url
from cutroom.selection import select
from cutroom.captions import stamp, write_ass

def fake_model(duration=5):
    vocabulary = "This is a real video render test today.".split()
    words = [SimpleNamespace(start=i*.5, end=i*.5+.42, word=vocabulary[i%len(vocabulary)], probability=.95)
             for i in range(int((duration-.5)/.5))]
    return SimpleNamespace(transcribe=lambda *a, **kw: ([SimpleNamespace(words=words,end=duration-.25)], None))

def make_fixture(path, duration=5):
    subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i',f'testsrc2=s=640x360:r=15:d={duration}',
                    '-f','lavfi','-i',f'sine=frequency=500:duration={duration}','-c:v','libx264','-threads','2',
                    '-c:a','aac','-shortest',str(path)],check=True,timeout=90)

class UnitTests(unittest.TestCase):
    def test_youtube_normalization(self):
        self.assertEqual(normalize_youtube_url('https://youtu.be/abcdefghijk'), 'https://www.youtube.com/watch?v=abcdefghijk')
        self.assertEqual(normalize_youtube_url('https://www.youtube.com/shorts/abcdefghijk'), 'https://www.youtube.com/watch?v=abcdefghijk')

    def test_untrusted_urls(self):
        for url in ['http://youtube.com/watch?v=abcdefghijk', 'https://example.com/watch?v=abcdefghijk',
                    'https://youtube.com/watch?v=short']:
            with self.subTest(url=url), self.assertRaises(ValueError):
                normalize_youtube_url(url)

    def test_empty_transcript(self):
        self.assertEqual(select([],15,3,60), [])

    def test_highlight_bounds_and_non_overlap(self):
        words = [(i*.5,i*.5+.3,'why?' if i%12==11 else 'word') for i in range(120)]
        chosen = select(words,15,3,60)
        self.assertEqual(len(chosen),3)
        for a,b,part,score in chosen:
            self.assertTrue(0 <= a < b <= 60)
            self.assertLessEqual(b-a,15.001)
            self.assertTrue(part)
        for i,(a,b,*_) in enumerate(chosen):
            for x,y,*_ in chosen[i+1:]:
                self.assertTrue(a>=y-.4 or b<=x+.4)

    def test_ass_timestamp(self):
        self.assertEqual(stamp(61.25),'0:01:01.25')
        self.assertEqual(stamp(-1),'0:00:00.00')

    def test_caption_generation(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)/'caption.ass'
            write_ass(out,dict(a=0,b=2,words=[(0,.4,'Hello'),(.4,.9,'world!')],color='FFFFFF',style='pop'))
            text = out.read_text()
            self.assertIn('[Events]',text)
            self.assertEqual(text.count('Dialogue:'),2)
            self.assertIn('HELLO',text)

class ApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.key = 'a'*32
        (self.root/self.key).mkdir()
        edit = dict(a=0,b=4,style='pop',color='FFFFFF',words=[[0,.4,'Hello'],[.5,.9,'world']])
        self.project = dict(id=self.key,title='Fixture',created=1,stage='Ready',width=1080,
                            style='pop',done=True,clips=[dict(n=1,duration=4,original=edit,edit=edit)],exports=[])
        for name,value in [('root',self.root),('jobs',{self.key:self.project})]:
            p=patch.object(cr,name,value);p.start();self.addCleanup(p.stop)
        self.client=cr.app.test_client()
        self.headers={'X-Cutroom':'local'}
        self.url=f'/edit/{self.key}/1'

    def test_get_routes(self):
        with self.client.get('/') as response:
            self.assertEqual(response.status_code,200)
        self.assertEqual(self.client.get('/projects').json[0]['id'],self.key)
        self.assertEqual(self.client.get('/jobs/'+self.key).json['title'],'Fixture')
        self.assertEqual(self.client.get('/jobs/missing').status_code,404)
        self.assertEqual(self.client.get('/media/'+self.key+'/project.json').status_code,404)

    def test_edit_requires_local_header(self):
        self.assertEqual(self.client.post(self.url,json={}).status_code,403)
        self.assertEqual(self.client.post(self.url,json={},headers={**self.headers,'Origin':'https://example.com'}).status_code,403)

    def test_invalid_edit(self):
        invalid={**self.project['clips'][0]['edit'],'b':5}
        self.assertEqual(self.client.post(self.url,json=invalid,headers=self.headers).status_code,400)

    def test_save_and_busy_conflict(self):
        body={**self.project['clips'][0]['edit'],'words':[[0,.4,'Updated'],[.5,.9,'world']]}
        self.assertEqual(self.client.post(self.url,json=body,headers=self.headers).status_code,200)
        disk=json.loads((self.root/self.key/'project.json').read_text())
        self.assertEqual(disk['clips'][0]['edit']['words'][0][2],'Updated')
        self.assertFalse((self.root/self.key/'project.tmp').exists())
        self.project['done']=False
        self.assertEqual(self.client.post(self.url,json=body,headers=self.headers).status_code,409)

    def test_submission_queues_job(self):
        with patch.object(cr.pool,'submit') as submit:
            r=self.client.post('/jobs',data={'video':(io.BytesIO(b'fixture'),'test.mp4'),'length':'15',
                'count':'1','mode':'center','color':'FFFFFF','width':'1080'},headers=self.headers)
            self.assertEqual(r.status_code,200)
            key=r.json['id']
            self.assertFalse(cr.jobs[key]['done'])
            self.assertEqual((self.root/key/'input.video').read_bytes(),b'fixture')
            submit.assert_called_once()

class RenderTests(unittest.TestCase):
    def test_pipeline_and_export_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);key='b'*32;folder=root/key;folder.mkdir()
            make_fixture(folder/'input.mp4')
            d=dict(id=key,title='Regression',created=time.time(),stage='Queued',clips=[],exports=[],done=False,width=1080,style='pop')
            with patch.object(cr,'root',root),patch.object(cr,'jobs',{key:d}),patch.object(cr,'WhisperModel',return_value=fake_model()),patch.object(cr,'model',None):
                cr.process(key,'input.mp4','',15,1,'center','FFFFFF',1080)
                self.assertTrue(d['done'])
                self.assertNotIn('error',d)
                self.assertEqual(len(d['clips']),1)
                self.assertEqual(len(d['exports']),1)
                first=d['exports'][0]['url']
                path=folder/first.split('/')[-1]
                with av.open(str(path)) as media:
                    video=media.streams.video[0]
                    self.assertEqual((video.codec_context.width,video.codec_context.height),(1080,1920))
                    self.assertTrue(media.streams.audio)
                    self.assertIsNotNone(next(media.decode(video=0),None))
                cr.rerender(d,d['clips'][0])
                self.assertNotIn('error',d)
                self.assertEqual(len(d['exports']),2)
                self.assertEqual(d['exports'][1]['url'],first)
                self.assertTrue(path.exists())
                disk=json.loads((folder/'project.json').read_text())
                self.assertEqual(len(disk['exports']),2)

if __name__=='__main__':
    unittest.main()
